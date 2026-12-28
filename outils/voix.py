#!/usr/bin/env python3
"""Voix de Duodi : transforme une fiche JSON en audio (audio/<nom>.m4a et <nom>-court.m4a) avec ses repères (audio/<nom>.json).
Usage : python3 outils/voix.py actus/2026-12-29.json histoires/2027-01-28.json
        python3 outils/voix.py --menage      (retire l'audio des jours passés depuis plus de 3 jours)
Installation : pip install sherpa-onnx num2words numpy ; ffmpeg. Le modèle (Supertonic 3, licence OpenRAIL-M) est téléchargé une fois."""
import sys,os,re,json,subprocess,tarfile,urllib.request,datetime
from pathlib import Path
RAC=Path(__file__).resolve().parent.parent;MOD='sherpa-onnx-supertonic-3-tts-int8-2026-05-11';CACHE=Path(os.environ.get('DUODI_VOIX',Path.home()/'.cache/duodi-voix'))
VOIX=int(os.environ.get('DUODI_SID','2'));VIT=float(os.environ.get('DUODI_VIT','1.04'));PAS=int(os.environ.get('DUODI_PAS','12'))
# ---------- Texte à dire ----------
ROM=dict(I=1,V=5,X=10,L=50,C=100)
def rom(s):
    v=[ROM[c] for c in s];return sum(-a if i+1<len(v) and a<v[i+1] else a for i,a in enumerate(v))
def mot(x,**k):
    from num2words import num2words
    return num2words(x,lang='fr',**k)
def nombre(m):
    a,_,b=m[0].partition(',');r=mot(int(a))
    if b:z=len(b)-len(b.lstrip('0'));r+=' virgule'+' zéro'*z+(' '+mot(int(b)) if int(b) else '')
    return r
FEM=r'(heures?|minutes?|secondes?|personnes?|années?|statues?|tonnes?|signatures?|femmes?|voix|lignes?|fois|naissances?|masses?|divisions?|villes?|îles?)'
MOIS={'janv.':'janvier','févr.':'février','avr.':'avril','juil.':'juillet','sept.':'septembre','oct.':'octobre','nov.':'novembre','déc.':'décembre'}
def dit(s):
    s=re.sub(r'\{\{(estimé|débattu)\|(.+?)\}\}',lambda m:(' Chiffre estimé. ' if m[1]=='estimé' else ' Point débattu. ')+m[2],str(s or ''))
    s=re.sub(r'\[\d{1,2}\]|\*+','',s);s=re.sub('[\u202f\u00a0\u2009]',' ',s).replace('\u2011','-').replace('’',"'")
    s=re.sub(r'[«»"“”]','',s).replace('…','.').replace('×',' fois ')
    s=re.sub(r'\bav\. J\.-C\.','avant Jésus-Christ',s);s=re.sub(r'\bapr\. J\.-C\.','après Jésus-Christ',s)
    for a,b in MOIS.items():s=re.sub(r'\b'+re.escape(a),b,s,flags=re.I)
    s=re.sub(r'\bIer\b','premier',s);s=re.sub(r'\b([IVX]+)e(?=\W)',lambda m:mot(rom(m[1]),to='ordinal'),s)
    s=re.sub(r'\b(Louis|Charles|Henri|Napoléon|Jean|Paul|Pie|Philippe|François|Guillaume|Ramsès|Apollo|Guerre mondiale) ([IVXL]+)\b',lambda m:m[1]+' '+mot(rom(m[2])),s)
    s=re.sub(r'(?<=\d) (?=\d{3}(?!\d))','',s)
    s=re.sub(r'\b1ers?\b','premier',s);s=re.sub(r'\b1re\b','première',s);s=re.sub(r'\b(\d+)es?\b',lambda m:mot(int(m[1]),to='ordinal'),s)
    s=re.sub(r'\b(\d{1,2}) ?h ?(\d{2})\b',r'\1 heures \2',s);s=re.sub(r'\b(\d{1,2}) ?h\b',r'\1 heures',s);s=re.sub(r'\b([01]) heures',r'\1 heure',s)
    s=re.sub(r'(^|[\s(:])[-−–] ?(?=\d)',r'\1moins ',s)
    for a,b in [(r'km/h','kilomètres par heure'),(r'km²','kilomètres carrés'),(r'm²','mètres carrés'),(r'km','kilomètres'),(r'cm','centimètres'),(r'mm','millimètres'),(r'kg','kilos'),(r'Ko','kilooctets'),(r'm','mètres'),(r'M','millions')]:s=re.sub(r'(?<=\d) ?'+a+r'(?![\wéè²/])',' '+b,s)
    s=s.replace('km²','kilomètres carrés').replace('RD Congo','République démocratique du Congo').replace('OTAN','Otan').replace('NASA','Nasa').replace('OK','okay')
    s=s.replace('°C',' degrés').replace('°',' degrés').replace('%',' pour cent').replace('€',' euros').replace('&',' et ')
    s=re.sub(r'\bM(?=\. [A-Z])','Monsieur',s);s=re.sub(r'\b(MIT|BBC|ONU|CBS|CNN|URSS|ADN|TNT|FBI|CIA|OMS|GPS|CDC)\b',lambda m:' '.join({'M':'emme','I':'i','T':'té','B':'bé','C':'cé','S':'esse','N':'enne','A':'a','D':'dé','F':'effe','O':'o','G':'gé','P':'pé'}.get(c,c) for c in m[1]) if m[1] not in('ONU','OMS','URSS') else {'ONU':'onu','OMS':'o emme esse','URSS':'u erre esse esse'}[m[1]],s)
    s=re.sub(r'\d+(?:,\d+)?',nombre,s)
    s=re.sub(r'\b(vingt et |trente et |quarante et |cinquante et |soixante et )un (?='+FEM+')',r'\1une ',s);s=re.sub(r'\bun (?='+FEM+r'\b)','une ',s)
    s=re.sub(r'\s*;\s*',', ',s);s=re.sub(r'\s+([,.])',r'\1',s);s=re.sub(r'\.{2,}','.',s);s=re.sub(r'([?!:])\s*\.',r'\1',s)
    return re.sub(r'\s+',' ',s).strip()
def fin(s):return s if re.search(r'[.!?]$',s) else s+'.'
# Même découpage que la page : un passage par élément surligné.
def passages(f):
    P=[('t',f"{f['titre']}. {f['intro']}")]
    for b in f['corps']:
        t=b.get('t');I=b.get('items') or []
        if t=='p':P.append(('p',b['x']))
        elif t=='h':P.append(('h',b['x']))
        elif t=='gros':P.append(('p',f"{b['n']}. {b['x']}" if re.search(r'\d$',str(b['n'])) and not re.match(r'[a-zéèà]',b['x']) else f"{b['n']} {b['x']}"))
        elif t=='mythe':P.append(('p',f"{b.get('tf') or 'On entend souvent'} : {b['f']} {b.get('tv') or 'En réalité'} : {b['v']}"))
        elif t=='frise':P.append(('p',' '.join(fin(f'{i[0]} : {i[1]}') for i in I)))
        elif t=='barres':P.append(('p',f"{fin(b.get('titre') or '')} "+' '.join(fin(f"{i[0]} : {i[2] if len(i)>2 and i[2] is not None else i[1]}") for i in I)))
        elif t=='scene':P+=[('p',e) for e in b['e']]
    P.append(('h','À retenir. '+(f.get('retenir') or '')))
    if f.get('raconter'):P.append(('p','À raconter ce soir. '+f['raconter']))
    return P
def passages_courts(f):return [('t',f['titre'])]+[('p',c) for c in f['court']]+[('h','À retenir. '+(f.get('retenir') or ''))]
# ---------- Synthèse ----------
_T=None
def moteur():
    global _T
    if _T:return _T
    import sherpa_onnx as S
    d=CACHE/MOD
    if not (d/'voice.bin').exists():
        CACHE.mkdir(parents=True,exist_ok=True);a=CACHE/'m.tar.bz2';print('Téléchargement du modèle…',flush=True)
        urllib.request.urlretrieve(f'https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/{MOD}.tar.bz2',a)
        with tarfile.open(a) as t:t.extractall(CACHE,filter='data')
        a.unlink()
    p=lambda n:str(d/n);c=S.OfflineTtsConfig(model=S.OfflineTtsModelConfig(supertonic=S.OfflineTtsSupertonicModelConfig(duration_predictor=p('duration_predictor.int8.onnx'),text_encoder=p('text_encoder.int8.onnx'),vector_estimator=p('vector_estimator.int8.onnx'),vocoder=p('vocoder.int8.onnx'),tts_json=p('tts.json'),unicode_indexer=p('unicode_indexer.bin'),voice_style=p('voice.bin')),num_threads=int(os.environ.get('DUODI_FILS','2')),provider='cpu'))
    _T=(S,S.OfflineTts(c));return _T
def coupe(t,n=240):
    out=[]
    for ph in re.split(r'(?<=[.!?])\s+',t):
        if out and len(out[-1])+len(ph)<n:out[-1]+=' '+ph
        else:out.append(ph)
    return [o for o in out if re.search(r'\w',o)]
def parle(t,sid=None):
    import numpy as np
    S,T=moteur();L=[];sr=T.sample_rate
    for m in coupe(fin(dit(t))):
        g=S.GenerationConfig();g.sid=VOIX if sid is None else sid;g.speed=VIT;g.num_steps=PAS;g.silence_scale=.25;g.extra={'lang':'fr'}
        x=np.array(T.generate(m,g).samples,dtype=np.float32);k=np.where(abs(x)>.006)[0]
        if len(k):x=x[max(0,k[0]-int(.03*sr)):k[-1]+int(.12*sr)]
        L+=[x,np.zeros(int(.28*sr),np.float32)]
    return np.concatenate(L[:-1]),sr
def audio(P,dest):
    import numpy as np
    L=[];t=0;rep=[]
    for i,(g,x) in enumerate(P):
        a,sr=parle(x);av=int((0 if i==0 else .95 if g=='h' else .5)*sr);L+=[np.zeros(av,np.float32),a];rep.append(round((t+av)/sr,2));t+=av+len(a)
    L.append(np.zeros(int(.4*sr),np.float32));y=np.concatenate(L);dest.parent.mkdir(exist_ok=True)
    subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(sr),'-ac','1','-i','-','-af','loudnorm=I=-17:TP=-1.5:LRA=9','-ar','32000','-c:a','aac','-b:a','48k','-movflags','+faststart',str(dest)],input=y.tobytes(),check=True)
    return {'t':rep,'d':round(len(y)/sr,1)}
def fiche(f,nom):
    r={'long':audio(passages(f),RAC/f'audio/{nom}.m4a')}
    if f.get('court'):r['court']=audio(passages_courts(f),RAC/f'audio/{nom}-court.m4a')
    (RAC/f'audio/{nom}.json').write_text(json.dumps(r));print(nom,f"{r['long']['d']/60:.1f} min",flush=True)
def menage():
    lim=(datetime.date.today()-datetime.timedelta(days=3)).isoformat()
    cal=json.loads((RAC/'audio/calendrier.json').read_text()) if (RAC/'audio/calendrier.json').exists() else {}
    for p in (RAC/'audio').glob('*'):
        n=re.sub(r'(-court)?\.(m4a|json)$','',p.name);d=n[:10] if re.match(r'\d{4}-\d\d-\d\d',n) else cal.get(n)
        if d and d<lim:p.unlink();print('retiré',p.name)
if __name__=='__main__':
    for a in sys.argv[1:]:
        if a=='--menage':menage();continue
        p=Path(a);f=json.loads(p.read_text());fiche(f,p.stem+('-actu' if p.parent.name=='actus' else '-histoire' if p.parent.name=='histoires' else ''))

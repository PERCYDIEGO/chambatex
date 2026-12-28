import json,base64,urllib.request,urllib.error,subprocess,re,time,uuid,sys
from concurrent.futures import ThreadPoolExecutor
import gm
sys.path.insert(0,'D:/proyectos/herramientas')
import enviar_telegram as e
TI='Hombre limeño de 55 años, de barrio popular de Lima, voz algo ronca y cansada, renegón pero cariñoso. Acento peruano de Lima, marcado y natural, hablando en la vida real, no locutor. '
RO='Mujer limeña de 35 años, dueña de un taller de costura en Gamarra. Acento peruano de Lima, natural, conversando en la vida real, no locutora. '
B=[('R','¡Ay, no! El martes entrego trescientos polos, ¡y se me fue la remalladora, pe!','Desesperada, casi llorando, habla rápido.'),
('R','¿Y ahora quién podrá coserme esto?','Suspira, mirando al cielo, dramática.'),
('T','¡Yo, pe! ¡El Tío Chamba Tex!','Entrada triunfal, orgulloso, a viva voz.'),
('T','Tranqui, sobri... lo hice a propósito, pe. Era parte del patrón.','Adolorido por una caída, disimulando la vergüenza.'),
('R','¡Tío, no sea malo! ¡Cosió la manga con el cuello!','Indignada, medio riéndose.'),
('T','Ya, ya, ya... no me reniegues, pues. Ahorita saco mi arma secreta.','Fastidiado, refunfuñando, luego misterioso.'),
('T','Entras a Chamba Tex, buscas tu remalladora, y le escribes al toque.','Explica con confianza, como un consejo de tío.'),
('T','¡Chévere, pe! ¡No contaban con mi Chamba Tex!','Feliz, presumido, riéndose.')]
def gen(o,i,voz,x,st):
    f=f'real/{o}_{i}.wav';d=dict(model='gemini-3.8-flash-tts',input=[dict(type='user_input',content=[dict(type='text',text=x,annotations=[dict(type='speech_metadata',style=st)])])],response_format=dict(type='audio'),generation_config=dict(speech_config=[dict(voice=voz)]))
    import os
    if os.path.exists(f):return f
    for n in range(3):
        try:
            r=json.load(urllib.request.urlopen(urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/interactions',data=json.dumps(d).encode(),headers={'x-goog-api-key':gm.k,'Content-Type':'application/json'}),timeout=60))
            a=[c for s in r['steps'] if s['type']=='model_output' for c in s['content'] if c['type']=='audio'][-1];b=base64.b64decode(a['data'])
            if b[:4]==b'RIFF':open(f,'wb').write(b)
            else:subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar','24000','-ac','1','-i','-',f],input=b,check=True)
            return f
        except urllib.error.HTTPError as h:
            m=h.read().decode()[:260].replace('\n',' ');print(o,i,h.code,m)
            if h.code!=429 and h.code<500:return None
            time.sleep(25)
        except Exception as x2:print(o,i,type(x2).__name__,str(x2)[:100])
if __name__=='__main__':
    OP={'A':'es-419-podcaster-14','B':'Algenib'}
    J=[('R',i,'es-419-assistant-13',x,RO+s) for i,(q,x,s) in enumerate(B) if q=='R']+[(o,i,v,x,TI+s) for o,v in OP.items() for i,(q,x,s) in enumerate(B) if q=='T']
    with ThreadPoolExecutor(3) as p:R=list(p.map(lambda j:gen(*j),J))
    print('ok',sum(map(bool,R)),'de',len(J))
    if not all(R):sys.exit(1)
    tok,chat=e.cargar_config()
    for o in OP:
        k=len(B);a=['ffmpeg','-v','error','-y']
        for i,(q,_,_) in enumerate(B):a+=['-i',f'real/{o if q=="T" else "R"}_{i}.wav']
        fl=''.join(f'[{i}]aresample=44100,silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,loudnorm=I=-17:TP=-2,aresample=44100,apad=pad_dur=0.3[a{i}];' for i in range(k))+''.join(f'[a{i}]' for i in range(k))+f'concat=n={k}:v=0:a=1[o]'
        f=f'real/muestra_real_{o}.mp3';subprocess.run(a+['-filter_complex',fl,'-map','[o]','-b:a','192k',f],check=True)
        b=uuid.uuid4().hex;c=b''
        for q,v in dict(chat_id=chat,title=f'Tío ChambaTex - voz real {o}',caption={'A':'Voz real A: Tío con voz de limeño + Rosa peruana','B':'Voz real B: Tío mayor y rasposo + Rosa peruana'}[o]).items():c+=f'--{b}\r\nContent-Disposition: form-data; name="{q}"\r\n\r\n{v}\r\n'.encode()
        c+=f'--{b}\r\nContent-Disposition: form-data; name="audio"; filename="voz_real_{o}.mp3"\r\nContent-Type: audio/mpeg\r\n\r\n'.encode()+open(f,'rb').read()+f'\r\n--{b}--\r\n'.encode()
        try:
            r=json.load(urllib.request.urlopen(urllib.request.Request(e.api(tok,'sendAudio'),data=c,headers={'Content-Type':'multipart/form-data; boundary='+b}),timeout=60));print('enviado',o,r['ok'],r['result']['audio']['duration'],'s')
        except Exception as x:print('ERROR telegram',o,type(x).__name__,getattr(x,'code',''))

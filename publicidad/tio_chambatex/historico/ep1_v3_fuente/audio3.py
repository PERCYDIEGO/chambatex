import numpy as np,json,subprocess
src=open('audio.py').read()
SR=44100;rng=np.random.default_rng(3)
F=dict(r1='R_0',r2='R_1',t1='B_2',t2='B_3',t3='B_t3',r3='R_4',t4='B_5',t5='B_6',r4='R_r4',t7='B_7',t9='B_t9')
def rd(f):
    c='silenceremove=start_periods=1:start_threshold=-42dB,areverse,silenceremove=start_periods=1:start_threshold=-42dB,areverse,loudnorm=I=-16:TP=-2'
    a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f'real/{f}.wav','-af',c,'-ar','44100','-ac','1','-f','s16le','-'],capture_output=True,check=True).stdout,np.int16)/32768
    return a
V={k:rd(f) for k,f in F.items()};d={k:len(a)/SR for k,a in V.items()}
A={};M={};end=lambda k:A[k]+d[k]
A['r1']=.15;A['r2']=end('r1')+.15;M['box']=end('r2')+.1;M['jump']=M['box']+.65;A['t1']=M['jump']+.12
M['slip']=end('t1')+.05;M['land']=M['slip']+.55;A['t2']=M['land']+.4;M['up']=end('t2')-.5;A['t3']=end('t2')+.35
M['walk']=end('t3')-1.0;M['sew']=M['walk']+.95;M['mess']=M['sew']+1.7;A['r3']=M['mess']+.1;A['t4']=end('r3')+.15
M['pull']=A['t4']+d['t4']*.58;M['P']=end('t4')+.15;A['t5']=M['P']+.35;M['prof']=M['P']+2.6;M['tap']=M['P']+4.3;M['send']=M['P']+6.1;M['rep']=M['P']+7.7
A['r4']=M['rep']+.3;M['joy']=end('r4')+.15;A['t7']=M['joy']+.15;M['end']=end('t7')+.4;A['t9']=M['end']+.35;M['fin']=end('t9')+1.5
DUR=M['fin'];N=int(SR*DUR);voz=np.zeros(N);fx=np.zeros(N);mus=np.zeros(N);T={}
exec(src[src.index('def put'):src.index('for k,t in AT')])
for k,a in V.items():
    put(voz,a,A[k]);e=[float(np.sqrt((a[int(j*SR/30):int((j+1)*SR/30)]**2).mean())) if int(j*SR/30)<len(a) else 0 for j in range(int(len(a)/SR*30)+1)]
    m=np.percentile(e,97);T[k]=dict(t=A[k],d=d[k],e=[round(min(1,x/m),2) for x in e])
N30=int(round(DUR*30));open('datos3.js','w').write('const D='+json.dumps(T)+',M='+json.dumps(M)+';');open('n3.txt','w').write(str(N30))
print({k:round(v,2) for k,v in {**A,**M}.items()})
exec(src[src.index('tt=lambda'):src.index('for i in range(6)')])
for i in range(6):put(fx,tone(1250 if i%2 else 940,.12,14),M['box']+.05+i*.1,.3)
put(fx,sweep(250,900,.35),M['jump']-.05,.3);put(fx,sweep(900,160,.4),M['slip']+.1,.3);put(fx,noise(.6,9),M['land'],.6);put(fx,tone(62,.5,8),M['land'],.8)
put(fx,sweep(180,700,.25),M['up'],.2)
for i in range(6):put(fx,noise(.05,60)+tone(90,.05,40),M['walk']+i*.16,.3)
for i in range(38):put(fx,noise(.03,90)+tone(110+rng.integers(0,40),.03,40),M['sew']+.15+i*.04,.4)
put(fx,noise(.5,8),M['mess'],.5);put(fx,tone(70,.4,8),M['mess'],.7)
for q in((M['pull']+.2,880,1320),(M['rep'],990,1480),(M['end'],523,784)):put(fx,tone(q[1],.5,5),q[0],.27);put(fx,tone(q[2],.6,5),q[0]+.11,.27)
put(fx,sweep(300,900,.3),M['P'],.2);put(fx,tone(1900,.05,50),M['tap'],.4)
for i in range(20):put(fx,noise(.015,160),M['tap']+.3+i*.065,.2)
put(fx,sweep(500,1100,.14),M['send'],.25)
exec(open('cumbia3.py',encoding='utf-8').read())
env=np.convolve(np.abs(voz),np.ones(4410)/4410,'same');mus*=1-.76*np.minimum(1,env*10)
rm=lambda x:20*np.log10(np.sqrt((x**2).mean())+1e-9)
mus*=.62
for k in V:
    q=slice(int(A[k]*SR),int((A[k]+d[k])*SR));print(k,'voz-musica dB',round(rm(voz[q]*1.25)-rm(mus[q]),1))
q=slice(int((M['mess']-1.2)*SR),int(M['mess']*SR));print('musica sola',round(rm(mus[q]),1))
m=voz*1.25+fx*.5+mus;m=np.tanh(m*1.05)*.93;f=int(.7*SR);m[-f:]*=np.linspace(1,0,f)
import wave
w=wave.open('mezcla3.wav','wb');w.setparams((1,2,SR,0,'NONE',''));w.writeframes((m*32767).astype(np.int16).tobytes());w.close()

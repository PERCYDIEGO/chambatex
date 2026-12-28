import numpy as np,wave,json
SR=44100;DUR=52.6;N=int(SR*DUR);rng=np.random.default_rng(3)
def rd(k):
    w=wave.open(f'voz/{k}.wav');a=np.frombuffer(w.readframes(w.getnframes()),np.int16)/32768;return a/max(abs(a).max(),1e-3)*.86
AT=dict(r1=.15,r2=3.2,t1=8.0,t2=11.7,t3=15.2,r3=20.5,t4=22.9,t5=26.6,t6=30.6,r4=36.9,t7=39.8,r5=43.1,t8=44.8,t9=47.9)
voz=np.zeros(N);fx=np.zeros(N);mus=np.zeros(N);T={}
def put(b,a,t,g=1.):
    i=int(t*SR);a=a[:max(0,N-i)];b[i:i+len(a)]+=a*g
for k,t in AT.items():
    a=rd(k);put(voz,a,t);n=int(len(a)/SR*30)+1
    e=[float(np.sqrt((a[int(j*SR/30):int((j+1)*SR/30)]**2).mean())) if int(j*SR/30)<len(a) else 0 for j in range(n)]
    m=max(e);T[k]=dict(t=t,d=len(a)/SR,e=[round(min(1,x/m*1.2),2) for x in e])
json.dump(T,open('tiempos.json','w'))
tt=lambda d:np.arange(int(d*SR))/SR
def tone(f,d,dec=6,h=(1,.3,.1)):
    t=tt(d);return sum(a*np.sin(2*np.pi*f*(i+1)*t) for i,a in enumerate(h))*np.exp(-t*dec)*np.minimum(1,t/.004)
def sweep(f0,f1,d):
    t=tt(d);return np.sin(2*np.pi*np.cumsum(np.linspace(f0,f1,len(t)))/SR)*np.sin(np.pi*t/d)
def noise(d,dec):return rng.normal(0,.5,int(d*SR))*np.exp(-tt(d)*dec)
for i in range(6):put(fx,tone(1250 if i%2 else 940,.12,14),7.25+i*.11,.3)      # antenitas
put(fx,sweep(250,900,.35),7.85,.3);put(fx,sweep(900,160,.4),10.95,.3)
put(fx,noise(.6,9),11.3,.6);put(fx,tone(62,.5,8),11.3,.8)                         # caida
put(fx,sweep(180,700,.25),14.75,.25)
for i in range(46):put(fx,noise(.03,90)+tone(110+rng.integers(0,40),.03,40),18.35+i*.04,.4)  # remalladora
put(fx,noise(.5,8),20.15,.5);put(fx,tone(70,.4,8),20.15,.7)
put(fx,tone(880,.5,5),25.5,.25);put(fx,tone(1320,.6,5),25.62,.25)
put(fx,tone(1900,.05,50),33.0,.4)
for i in range(22):put(fx,noise(.015,160),33.5+i*.06,.22)
put(fx,sweep(500,1100,.14),34.9,.25)
put(fx,tone(990,.4,7),36.55,.3);put(fx,tone(1480,.5,6),36.67,.3)
for r in(42.0,42.65,45.9):                                                         # celular
    for i in range(8):put(fx,tone(740 if i%2 else 620,.05,20),r+i*.05,.28)
put(fx,tone(523,.8,4),47.6,.2);put(fx,tone(784,.9,4),47.7,.2)
b=60/100
def cumbia(t0,t1,g=1.):
    ch=[(220,261.6,329.6),(146.8*2,349.2,440),(164.8*2,415.3,493.9),(220,261.6,329.6)];n=0;t=t0
    while t<t1-.1:
        c=ch[(n//4)%4];r=c[0]/2 if c[0]<250 else c[0]/4*2/2
        put(mus,tone(r if n%2==0 else r*1.5,.5,5,(1,.4,.15)),t,.34*g)
        for q,a in((0,.16),(.5,.07),(.75,.1)):put(mus,noise(.07 if q else .11,40),t+q*b,a*g)
        put(mus,sum(tone(f,.18,14,(1,.5,.3)) for f in c),t+b/2,.085*g)
        t+=b;n+=1
cumbia(8.0,41.9);cumbia(47.8,51.6,1.1)
for t in np.arange(.1,7.2,.6):put(mus,tone(82,.4,9),t,.3);put(mus,tone(87,.3,9),t+.3,.18)  # tension
t=tt(3.6);put(mus,(np.sin(2*np.pi*110*t)+np.sin(2*np.pi*116.5*t)*.7)*np.sin(np.pi*t/3.6),44.1,.13)
env=np.convolve(np.abs(voz),np.ones(4410)/4410,'same');mus*=1-.55*np.minimum(1,env*8)
m=voz+fx*.55+mus*.62;m=np.tanh(m*1.05)*.93;f=int(.6*SR);m[-f:]*=np.linspace(1,0,f)
w=wave.open('mezcla.wav','wb');w.setparams((1,2,SR,0,'NONE',''));w.writeframes((m*32767).astype(np.int16).tobytes());w.close()

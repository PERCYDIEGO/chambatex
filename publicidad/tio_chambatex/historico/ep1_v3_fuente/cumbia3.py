# «El cóndor pasa» (D. Alomía Robles, 1913, dominio público) en arreglo propio de cumbia peruana
P0="0:E4 .5:A4 1:G#4 1.5:A4 2:B4 2.5:C5 3:B4 3.5:C5 4:D5 4.5:E5 7.5:G5 8:G5 8.5:E5 11.5:A5 12:G5 12.5:E5 15:E5 15.5:D5 16:C5 16.5:D5 16.75:C5 17:A4 19.5:C5 20.5:A4 24:E5"
P1="0:E5 .5:A5 2:G#5 2.5:A5 3.25:G#5 3.5:A5 4.25:G#5 4.5:A5 7:A5 7.5:C6 8:A5 8.5:G5 11:G5 11.5:A5 12:G5 12.5:E5 16:E5 16.5:A5 18:G#5 18.5:A5 19.25:G#5 19.5:A5 20.25:G#5 20.5:A5 23:A5 23.5:C6 24:A5 24.5:G5 27:G5 27.5:A5 28:G5 28.5:E5 31:E5 31.5:D5 32:C5 32.5:D5 32.75:C5 33:A4 35.5:C5 36.5:A4 40:A4"
PF="0:E5 .5:D5 1:C5 1.5:D5 1.75:C5 2:A4 4.5:C5 5.5:A4 9:A4"
NN='C C# D D# E F F# G G# A A# B'.split()
hz=lambda n:440*2**((NN.index(n[:-1])+12*(int(n[-1])+1)-69)/12)
def notas(p,off=0):
    q=[(float(a),n) for a,n in (x.split(':') for x in p.split())]
    return[(off+a,hz(n),q[i+1][0]-a) for i,(a,n) in enumerate(q[:-1])]
def cuerda(f,d,br=.55,dec=.996):
    P=max(8,round(SR/f)-1);n=int(d*SR*1.03)+P*2;x=rng.uniform(-1,1,P+1);x=np.convolve(np.r_[x,x],[br/2,1-br,br/2],'same')[:P+1];y=np.zeros(n+P);y[:P+1]=x
    for i in range(P+1,n,P):
        k=min(P,n-i);y[i:i+k]=dec*.5*(y[i-P:i-P+k]+y[i-P-1:i-P-1+k])
    L=int(d*SR);t=np.arange(L)/SR;vib=.0035*np.sin(2*np.pi*5.6*t)*np.minimum(1,t/.35)/(2*np.pi*5.6)
    y=np.interp((t+vib)*(f*(P+.5)),np.arange(len(y)),y);y*=np.minimum(1,(d-t)/.03).clip(0);return y/(np.abs(y).max()+1e-9)
lead=np.zeros(N);base=np.zeros(N)
def guitarra(ns,t0,b,g=1.):
    for a,f,l in ns:
        d=min(l*b*1.02,2.0);y=np.tanh(1.6*cuerda(f,d))*.8+.35*cuerda(f/2,d)
        put(lead,y,t0+a*b,.3*g)
        if l*b>.9:                      # punteo repetido chichero en las notas largas
            for k in range(1,int((l*b-.15)/(b/2))):put(lead,np.tanh(1.5*cuerda(f,b*.45)),t0+(a+k*.5)*b,.13*g*(.9**k))
AC=dict(Am=(110,220,261.6,329.6),C=(130.8,196,261.6,329.6),F=(87.3,220,261.6,349.2),E=(82.4,207.7,246.9,329.6))
def acorde(k):   # k = tiempo dentro de los 64
    if k<24:return'Am' if k<4.4 or k>=16.4 else'C'
    k-=24;return'E' if 0<=k<.4 else'F' if k<8.4 or 16.4<=k<24.4 else'C' if k<32.4 else'Am'
def ritmo(t0,b,k0,k1,ac,g=1.,corte=None):
    for i in range(k0,k1):
        k=i+.5;t=t0+k*b;c=AC[ac(k)]
        if corte and corte[0]<t<corte[1]:continue
        r=c[0]
        if i%2==0:put(base,tone(r,b*.95,3.2,(1,.45,.2,.08)),t,.5*g);put(base,tone(55,.16,16),t,.35*g)
        else:put(base,tone(r*(1.26 if r in(130.8,87.3,82.4) else 1.189),b*.48,5,(1,.45,.2)),t,.4*g);put(base,tone(r*1.5,b*.48,5,(1,.45,.2)),t+b/2,.42*g)
        for q,d,a in((0,.17,.11),(.5,.05,.08),(.75,.05,.08)):   # guiro: raspado
            n=noise(d,4 if q==0 else 20);n=np.diff(n,prepend=0)*(.35+.65*(np.sin(2*np.pi*95*tt(d))>0));put(base,n,t+q*b,a*2.2*g)
        put(base,sum(np.tanh(cuerda(f,.13,.3)) for f in c[1:]),t+b/2,.075*g)   # segunda guitarra a contratiempo
        put(base,tone(845,.13,26,(1,.0,.5))+tone(562,.13,24,(.7,.2)),t,.055*g)   # campana
        if i%2:                                                       # congas
            put(base,tone(262,.17,20,(1,.25))+noise(.17,200),t+b/2,.17*g);put(base,tone(205,.2,17,(1,.25)),t+b*.75,.2*g)
        else:put(base,tone(330,.05,60)+noise(.05,150),t+b/2,.12*g)
        if i%8==7:
            for j in range(4):put(base,tone(390-j*45,.12,22,(1,.4))+noise(.12,80),t+j*b/4,.13*g)
b=(M['end']-M['jump'])/64
guitarra(notas(P0)[:12],.15,.62,.62)                                            # suspenso: guitarra sola
for i in range(6):put(base,tone(55,1.0,2.5,(1,.4,.2)),.46+i*1.24,.3)
guitarra(notas(P0)+notas(P1,24),M['jump'],b)
ritmo(M['jump'],b,0,64,acorde,corte=(M['land']-.15,M['land']+.55))
guitarra(notas(PF),M['end'],b,1.1);ritmo(M['end'],b,0,6,lambda k:'C' if k<1.4 else'Am',1.05)
put(base,sum(cuerda(f,1.9,.4) for f in(110,220,261.6,329.6,440)),M['end']+5.5*b,.12)
for dl,g in((.29,.3),(.58,.13)):                                                # eco
    k=int(dl*SR);lead[k:]+=lead[:-k].copy()*g
mus=lead*.8+base

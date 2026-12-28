// Convierte window.MONTAJE (episodio + tiempos) en cuadros: window.renderizar(segundos).
Object.assign(PT,{senala:[88,92,42,-44]});Object.assign(PR,{muestra:[14,6,104,150]});
const M=window.MONTAJE,EP=M.episodio,$=id=>document.getElementById(id);
const T=M.tomas.map((x,i)=>({...EP.tomas[i],...x}));
const TIO={x:814,y:1463,s:.81},ROSA={x:239,y:1472,s:.83},MAQ={x:545,y:1465};
// Mano que sostiene, relativa al personaje: en alto (pose «muestra») o frente al pecho.
const MANO={tio:{alto:{x:-270,y:-690,e:.95},pecho:{x:-105,y:-400,e:.72}},rosa:{alto:{x:250,y:-700,e:.95},pecho:{x:0,y:-395,e:.85}}};
const FONDO=fondo().replace('y="352"','y="444"').replace('y="424"','y="516"');
const GANCHO=2.6,PASO=.32;

const de=(toma,quien)=>toma.escena==='taller'?toma[quien]:null;
const anterior=i=>{for(let j=i-1;j>=0;j--)if(T[j].escena==='taller')return T[j];return null};
const claves=(quien,P)=>T.filter(x=>de(x,quien)).map(x=>{const p=x[quien];
 return[x.inicio,quien==='rosa'&&p.objeto&&p.pose!=='muestra'?'polo':P[p.pose]?p.pose:'libre']});
const CLAVES={tio:claves('tio',PT),rosa:claves('rosa',PR)};
// Queda en el piso desde «cae» hasta «se_levanta».
const CAIDO={};for(const q of['tio','rosa']){let c=false;CAIDO[q]=T.map(x=>{const a=(de(x,q)||{}).accion,antes=c;if(a==='cae')c=true;if(a==='se_levanta')c=false;return antes})}

function agarre(quien,toma){const p=toma&&de(toma,quien);if(!p||!p.objeto)return null;
 const otro=de(toma,'tio');
 const alto=p.pose==='muestra'&&!(quien==='rosa'&&otro&&otro.objeto&&otro.pose==='muestra');
 return{...MANO[quien][alto?'alto':'pecho'],objeto:p.objeto}}
const boca=(toma,quien,t)=>toma.voz===quien?(toma.envolvente[Math.floor((t-toma.voz_inicio)*M.fps)]||0):0;
const mundo=(p,x,y)=>{const a=rad(p.rot||0),dx=x*p.s,dy=y*p.s;return{x:p.x+dx*Math.cos(a)-dy*Math.sin(a),y:p.y+dx*Math.sin(a)+dy*Math.cos(a)}};

function personaje(quien,toma,i,t){
 const d=de(toma,quien);if(!d)return null;
 const u=t-toma.inicio,base=quien==='tio'?TIO:ROSA,m=quien==='tio'?1:-1,previa=anterior(i);
 const p={...base,t,k:boca(toma,quien,t),mood:d.animo==='neutra'||!d.animo?(quien==='tio'?'renegon':'feliz'):d.animo,look:-m*.8,hr:0,rot:0};
 const a=d.accion;
 if(a==='entra'){const e=pr(u,0,.75);p.x+=m*560*(1-e);p.walk=e<1?1:0;p.dir=-m}
 if(a==='salta'){const e=cl(u/.6);p.y-=Math.sin(e*Math.PI)*150;p.air=e>0&&e<1?1:0;p.sq=u>.6&&u<.8?1-(u-.6)/.2:0}
 if(a==='baila'){p.x+=Math.sin(u*7)*18;p.hr=Math.sin(u*7)*9;p.sq=Math.abs(Math.sin(u*7))*.35}
 const piso=a==='cae'?pr(u,.25,.6):a==='se_levanta'&&CAIDO[quien][i]?1-pr(u,0,.5):CAIDO[quien][i]?1:0;
 if(piso){p.rot=-m*84*piso;p.x+=m*170*piso;p.y+=50*piso}
 p.A=pose(quien==='tio'?PT:PR,t,CLAVES[quien]);
 const ya=agarre(quien,toma),era=previa&&agarre(quien,previa),e=pr(u,0,.25);
 if(ya){const o=era||{...ya};p.agarre={x:mix(o.x,ya.x,e),y:mix(o.y,ya.y,e),e:mix(o.e,ya.e,e),objeto:ya.objeto};
  // Un objeto nuevo aparece creciendo; si es el mismo de antes, no parpadea.
  if(!era||nombreDe(era.objeto)!==nombreDe(ya.objeto))p.agarre.e*=Math.max(.01,back(cl(u/.3)));
  const mano={x:p.agarre.x,y:p.agarre.y+(ya.y<-600?55:40),peso:era?1:e,giro:quien==='tio'?150:-150};
  if(quien==='tio')p.izquierda=mano;else if(ya.x)p.derecha=mano}
 return p}

function dibujar(quien,p){if(!p)return'';
 const cuerpo=quien==='tio'?tio({...p,A:p.A}):p.rot?`<g transform="rotate(${p.rot} ${p.x} ${p.y})">${rosa(p)}</g>`:rosa(p);
 if(!p.agarre)return cuerpo;
 const g=p.agarre,o=mundo(p,g.x,g.y);
 return cuerpo+objeto(g.objeto,o.x,o.y,g.e,p.rot+Math.sin(p.t*2.6)*2.5)}

const estrella=(x,y,r,o)=>`<path d="M${x} ${y-r}Q${x} ${y} ${x+r} ${y}Q${x} ${y} ${x} ${y+r}Q${x} ${y} ${x-r} ${y}Q${x} ${y} ${x} ${y-r}Z" fill="#fff" ${st(4)} opacity="${o}"/>`;
const chispas=(c,t,n,radio)=>Array.from({length:n},(_,i)=>{const a=i*2.4+t*.7,f=(Math.sin(t*6+i*1.9)+1)/2;return estrella(c.x+Math.cos(a)*radio,c.y+Math.sin(a)*radio,12+f*24,.35+f*.65)}).join('');

function plano(toma,ps){
 const obj=q=>{const p=ps[q];return p&&p.agarre?mundo(p,p.agarre.x,p.agarre.y):null},n=toma.plano||'general';
 if(n==='objeto_tio'&&obj('tio'))return{...obj('tio'),z:1.5};
 if(n==='objeto_rosa'&&obj('rosa'))return{...obj('rosa'),z:1.5};
 if(/tio$/.test(n)&&ps.tio)return{x:ps.tio.x-40,y:930,z:1.28};
 if(/rosa$/.test(n)&&ps.rosa)return{x:ps.rosa.x+60,y:930,z:1.28};
 return{x:540,y:960,z:1}}

function taller(i,t){
 const x=T[i],u=t-x.inicio,ps={tio:personaje('tio',x,i,t),rosa:personaje('rosa',x,i,t)};
 let g=FONDO+maquina(x.maquina||'remalladora',MAQ.x,MAQ.y,t,!!x.maquina_mala);
 // Con máquina encima, lo «de la mesa» va adelante, en el piso, para que se vea entero.
 if(x.mesa)g+=(x.maquina==='ninguna')?objeto(x.mesa,MAQ.x,MAQ.y-292-104,.88):objeto(x.mesa,MAQ.x,MAQ.y-88,.8);
 g+=dibujar('rosa',ps.rosa)+dibujar('tio',ps.tio);
 const foco=['tio','rosa'].map(q=>ps[q]&&ps[q].agarre?mundo(ps[q],ps[q].agarre.x,ps[q].agarre.y):null).find(Boolean)||{x:MAQ.x,y:MAQ.y-380};
 if((x.efecto==='brillo'||x.efecto==='magia')&&u<1.8)g+=chispas(foco,t,x.efecto==='magia'?10:6,165);
 // Cámara: primero se lee el gancho; después se acerca.
 const fin=plano(x,ps),previa=i&&T[i-1].escena==='taller'?T[i-1].plano||'general':'general',corte=previa!==(x.plano||'general');
 const e=i===0?pr(t,GANCHO,GANCHO+.4):corte?pr(u,0,.3):1,z=mix(1,fin.z,e),cx=mix(540,fin.x,e),cy=mix(960,fin.y,e);
 const golpe=/clac|golpe/.test(x.efecto||'')&&u>.1&&u<.5?Math.sin(u*70)*9:0;
 // El encuadre nunca muestra más allá del taller dibujado.
 const dx=540-Math.max(540/z,Math.min(1080-540/z,cx))*z,dy=960-cy*z+(z>1?-40:0);
 $('arte').innerHTML=`<g transform="translate(${dx+golpe} ${dy}) scale(${z})">${g}</g>`;
 const v=i===0?1-pr(t,GANCHO-.2,GANCHO+.1):0;$('gancho').style.cssText=`white-space:nowrap;opacity:${v};transform:scale(${.9+.1*back(cl(t/.3+.35))})`;
 $('velo').style.opacity=x.efecto==='tristeza'?.3*pr(u,0,.4):0;
 const s=$('clac'),dice={clac:'¡CLAC!',golpe:'¡POM!'}[x.efecto]||(x.tio&&x.tio.accion==='cae'&&u>.5?'¡POM!':''),r=u-(x.efecto?.1:.55);
 s.textContent=dice&&r>0&&r<1.1?dice:'';s.style.transform=`rotate(-9deg) scale(${Math.max(.01,back(cl(r/.2)))})`}

function celular(i,t){
 const x=T[i],c=x.celular||{},f=c.ficha||{},ch=c.chat||[],u=t-x.inicio,D=x.fin-x.inicio;
 $('titulo-celular').textContent=c.titulo||'';$('seccion').textContent=c.seccion||'';
 const busca=c.busca||'',n=Math.floor(busca.length*pr(u,.35,1.2));
 $('consulta').textContent=n?busca.slice(0,n):'Buscar…';$('buscador').classList.toggle('en-foco',u>.25&&u<1.3);
 $('arte-ficha').innerHTML=f.objeto?objeto(f.objeto,0,0,.98,Math.sin(t*2)*2):'';
 $('ficha-titulo').textContent=f.titulo||'';$('ficha-detalle').textContent=f.detalle||'';
 const e=pr(u,1.3,1.65);$('ficha').style.cssText=`opacity:${e};transform:translateY(${(1-e)*70}px)`;
 const abre=Math.max(2.4,D*.4),hay=ch.length===2,q=hay?pr(u,abre,abre+.3):0;
 $('chat').style.transform=`translateX(${(1-q)*102}%)`;
 $('envio').textContent=ch[0]||'';$('respuesta').textContent=ch[1]||'';
 for(const[id,a]of[['envio',abre+.45],['respuesta',abre+.45+(D-abre)*.35]]){const r=pr(u,a,a+.25);$(id).style.cssText=`opacity:${r};transform:translateY(${(1-r)*30}px)`}
 const b=document.querySelector('.consultar'),k=pr(u,abre-.6,abre-.25)*(1-pr(u,abre,abre+.15));
 $('toque').style.cssText=`opacity:${k};left:${b.offsetLeft+$('ficha').offsetLeft+b.offsetWidth/2-40}px;top:${$('ficha').offsetTop+b.offsetTop-10}px;transform:scale(${1.4-.4*k})`}

function cierre(i,t){const u=t-T[i].inicio;$('pregunta').textContent=EP.pregunta_final||'';
 [['marca-final',.1],['eslogan',.3],['web',.75],['pregunta',1.2]].forEach(([id,a])=>{const e=cl((u-a)/.35);$(id).style.cssText=`opacity:${ez(e*2)};transform:scale(${.7+.3*back(e)})`})}

const ESCENAS={taller,celular,cierre};
window.renderizar=t=>{
 t=Math.max(0,Math.min(M.fin-1/M.fps,t));
 let i=T.findIndex(x=>t<x.fin);if(i<0)i=T.length-1;
 const x=T[i],previa=T[i-1],e=previa&&previa.escena!==x.escena?pr(t-x.inicio,0,PASO):1;
 for(const n in ESCENAS)$(n).hidden=n!==x.escena&&!(e<1&&n===previa.escena);
 if(e<1){$(previa.escena).style.zIndex=1;$(previa.escena).style.clipPath='none';ESCENAS[previa.escena](i-1,previa.fin-1/M.fps)}
 $(x.escena).style.zIndex=2;$(x.escena).style.clipPath=e<1?`circle(${e*115}% at 50% 50%)`:'none';ESCENAS[x.escena](i,t);
 const s=(x.escena==='cierre'?[]:x.subtitulos).find(z=>t>=z.inicio&&t<z.fin),c=$('subtitulos');
 c.className='subtitulos '+(x.voz||'');c.innerHTML='';if(s){const h=document.createElement('span');h.textContent=s.texto;c.append(h)}};

$('serie').textContent=`Tío ChambaTex · Episodio ${EP.numero}`;
EP.gancho.forEach((l,i)=>{if(i)$('gancho').append(document.createElement('br'));const h=document.createElement(i?'span':'b');h.style.fontWeight='inherit';h.textContent=l;$('gancho').append(h)});
// Cada línea del gancho entra en una sola fila; así nunca tapa el cartel del taller.
const ajustar=()=>{const g=$('gancho');g.style.whiteSpace='nowrap';g.style.width='max-content';const w=g.offsetWidth;if(w>960)document.documentElement.style.setProperty('--gancho',`${Math.floor(118*960/w)}px`);g.style.width=''};
Promise.all([document.fonts.ready,...[...document.images].map(x=>x.decode())]).then(()=>{ajustar();window.renderizar(0);window.listo=true});

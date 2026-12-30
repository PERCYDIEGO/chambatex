// Convierte window.MONTAJE (episodio + tiempos) en cuadros: window.renderizar(segundos).
Object.assign(PT,{senala:[88,92,42,-44]});Object.assign(PR,{muestra:[14,6,104,150]});
const QUIENES=['tio',...Object.keys(TRAJES)];
const M=window.MONTAJE,EP=M.episodio,$=id=>document.getElementById(id);
// «vista» = sección de la página; la toma «celular» con guía tiene la suya.
const T=M.tomas.map((x,i)=>{const y={...EP.tomas[i],...x};y.vista=x.pasos?'guia':y.escena;return y});
const TIO={x:814,y:1463,s:.81},ROSA={x:239,y:1472,s:.83},MAQ={x:545,y:1465};
// El Tío va a la derecha. Sin él, el segundo personaje ocupa ese lugar y mira a la izquierda.
const lado=(toma,q)=>q==='tio'||!toma.tio&&QUIENES.filter(o=>toma[o]).indexOf(q)===1?1:-1;
const alVolante=(toma,q)=>toma.lugar==='taxi'&&q==='taxista';
const sitio=(toma,q)=>alVolante(toma,q)?CHOFER:q==='tio'?TIO:lado(toma,q)>0?{...ROSA,x:836}:ROSA;
// Por dónde y de qué tamaño se agarra cada cosa: objetos.js (AGARRES, TAMANO).
pintar(EP.color_prenda,EP.numero);
const GANCHO=2.6,PASO=.32;

const de=(toma,quien)=>toma.escena==='taller'?toma[quien]:null;
const anterior=i=>{for(let j=i-1;j>=0;j--)if(T[j].escena==='taller')return T[j];return null};
// Quien entra señalando camina primero y estira el brazo al llegar.
const claves=(quien,P)=>T.filter(x=>de(x,quien)).flatMap(x=>{const p=x[quien],c=[x.inicio,p.objeto&&/muestra|polo/.test(p.pose)?'libre':P[p.pose]?p.pose:'libre'];
 return c[1]==='senala'&&p.accion==='entra'?[[x.inicio,'libre'],[x.inicio+.6,'senala']]:[c]});
const CLAVES=Object.fromEntries(QUIENES.map(q=>[q,claves(q,q==='tio'?PT:PR)]));
// Queda en el piso desde «cae» hasta «se_levanta».
const CAIDO={};for(const q of QUIENES){let c=false;CAIDO[q]=T.map(x=>{const a=(de(x,q)||{}).accion,antes=c;if(a==='cae')c=true;if(a==='se_levanta')c=false;return antes})}

function agarre(quien,toma){const p=toma&&de(toma,quien);if(!p||!p.objeto)return null;
 const d=lado(toma,quien),otro=QUIENES.find(q=>q!==quien&&de(toma,q)&&lado(toma,q)>0),o=otro&&toma[otro];
 // Dos objetos en alto se taparían, y la mano que señala también llega ahí: el de la izquierda baja al pecho.
 const n=nombreDe(p.objeto),alto=p.pose==='muestra'&&!(d<0&&o&&(o.objeto&&o.pose==='muestra'||o.pose==='senala')),e=tamano(n,alto)/sitio(toma,quien).s;
 return{...sostener(n,d,alto,e),e,objeto:p.objeto}}
// [mano izquierda, mano derecha] de ese agarre; la que no agarra queda vacía.
const manosDe=(g,m)=>{if(!g)return[];const h=enMano(g.objeto,g,m,g.e,0).manos;return g.dos?h:m>0?[h[0]]:[,h[0]]};
const boca=(toma,quien,t)=>toma.voz===quien?(toma.envolvente[Math.floor((t-toma.voz_inicio)*M.fps)]||0):0;
const mundo=(p,x,y)=>{const a=rad(p.rot||0),dx=x*p.s,dy=y*p.s;return{x:p.x+dx*Math.cos(a)-dy*Math.sin(a),y:p.y+dx*Math.sin(a)+dy*Math.cos(a)}};

function personaje(quien,toma,i,t){
 const d=de(toma,quien);if(!d)return null;
 const u=t-toma.inicio,base=sitio(toma,quien),m=lado(toma,quien),previa=anterior(i);
 const p={...base,t,traje:quien,k:boca(toma,quien,t),mood:d.animo==='neutra'||!d.animo?(quien==='tio'?'renegon':'feliz'):d.animo,look:-m*.8,hr:0,rot:0};
 const a=d.accion;
 if(a==='entra'){const e=pr(u,0,.75);p.x+=m*560*(1-e);p.walk=e<1?1:0;p.dir=-m}
 if(a==='salta'){const e=cl(u/.6);p.y-=Math.sin(e*Math.PI)*150;p.air=e>0&&e<1?1:0;p.sq=u>.6&&u<.8?1-(u-.6)/.2:0}
 if(a==='baila'){p.x+=Math.sin(u*7)*18;p.hr=Math.sin(u*7)*9;p.sq=Math.abs(Math.sin(u*7))*.35}
 const piso=a==='cae'?pr(u,.25,.6):a==='se_levanta'&&CAIDO[quien][i]?1-pr(u,0,.5):CAIDO[quien][i]?1:0;
 if(piso){p.rot=-m*84*piso;p.x+=m*170*piso;p.y+=50*piso}
 p.A=pose(quien==='tio'?PT:PR,t,CLAVES[quien]);if(quien!=='tio'&&m>0)p.A=[p.A[2],p.A[3],p.A[0],p.A[1]];
 p.senala=d.pose==='senala'&&!(a==='entra'&&u<.6);
 // Quien recién sale en cámara ya trae su objeto en la mano. Si lo cambia, primero desaparece el viejo.
 const ya=agarre(quien,toma),era=previa&&agarre(quien,previa),sigue=previa&&de(previa,quien);
 const cambia=ya&&era&&nombreDe(era.objeto)!==nombreDe(ya.objeto),ini=cambia?.12:0,e=sigue?pr(u,ini,ini+.25):1;
 if(ya||era&&e<1){const mismo=ya&&era&&!cambia,g=!ya||cambia&&u<ini?era:ya;
  p.agarre={...g,crece:!sigue||mismo?1:g===ya?Math.max(.01,back(cl((u-ini)/.3))):Math.max(.01,1-(ya?u/ini:e))};
  if(mismo)for(const c of['x','y','e','borde'])p.agarre[c]=mix(era[c],ya[c],e);
  p.sostiene=enMano(g.objeto,p.agarre,m,p.agarre.e,Math.sin(t*2.6)*2.5).svg;
  const A=manosDe(era,m),Z=manosDe(ya,m);
  [p.izquierda,p.derecha]=[0,1].map(i=>{const a=A[i],z=Z[i];
   if(a&&z)return{...(g===ya?z:a),x:mix(a.x,z.x,e),y:mix(a.y,z.y,e),codo:mix(a.codo,z.codo,e),peso:1};
   // La mano que suelta se abre y baja.
   return z?{...z,peso:e}:a&&e<1?{...a,mano:ya?'':a.mano,lleva:!ya&&a.lleva,peso:1-e}:undefined})}
 return p}

function dibujar(quien,p){if(!p)return'';
 const cuerpo=quien==='tio'?tio(p):p.rot?`<g transform="rotate(${p.rot} ${p.x} ${p.y})">${rosa(p)}</g>`:rosa(p);
 return cuerpo}

const estrella=(x,y,r,o)=>`<path d="M${x} ${y-r}Q${x} ${y} ${x+r} ${y}Q${x} ${y} ${x} ${y+r}Q${x} ${y} ${x-r} ${y}Q${x} ${y} ${x} ${y-r}Z" fill="#fff" ${st(4)} opacity="${o}"/>`;
const chispas=(c,t,n,radio)=>Array.from({length:n},(_,i)=>{const a=i*2.4+t*.7,f=(Math.sin(t*6+i*1.9)+1)/2;return estrella(c.x+Math.cos(a)*radio,c.y+Math.sin(a)*radio,12+f*24,.35+f*.65)}).join('');

function plano(toma,ps){
 const obj=q=>{const p=ps[q];return p&&p.agarre?mundo(p,p.agarre.x,p.agarre.y):null},n=toma.plano||'general';
 const q=n.replace('objeto_','');
 if(n!==q&&obj(q))return{...obj(q),z:1.5};
 if(ps[q])return{x:ps[q].x+(lado(toma,q)>0?-40:60),y:930,z:Object.values(ps).filter(Boolean).length>1?1.08:1.28}; // con dos, más cerca cortaría a uno
 return{x:540,y:960,z:1}}

function taller(i,t){
 const x=T[i],u=t-x.inicio,ps=Object.fromEntries(QUIENES.map(q=>[q,personaje(q,x,i,t)])),lugar=x.lugar||'taller',maq=x.maquina||(lugar==='taller'?'remalladora':'ninguna');
 RELOJ=t;let g=LUGARES[lugar](t);
 // Sin Rosa en la historia, el taller es del Tío.
 if(lugar==='taller'&&!T.some(o=>o.rosa))g=g.replace('TEXTIL ROSA','EL TÍO TEXTIL');
 // En la calle y la galería solo hay mesa si algo va encima.
 const corre=x.mesa&&maq!=='ninguna'?-57:0; // la máquina le hace sitio a lo que va en la mesa
 if(maq!=='ninguna'||x.mesa||lugar==='taller'||lugar==='cliente')g+=maquina(maq,MAQ.x,MAQ.y,t,!!x.maquina_mala,corre);
 if(x.mesa)g+=corre?objeto(x.mesa,MAQ.x+125,MAQ.y-292-52,.46):objeto(x.mesa,MAQ.x,MAQ.y-292-104,.88);
 for(const q of[...QUIENES].reverse())g+=alVolante(x,q)&&ps[q]?enTaxi(dibujar(q,ps[q]),t):dibujar(q,ps[q]);
 if(lugar==='lluvia')g+=agua(t);
 // Bochorno: a cada uno le caen gotas de sudor junto a la frente.
 if(x.efecto==='calor')for(const q of QUIENES)if(ps[q]&&!ps[q].rot)g+=[-1,1,-1].map((m,i)=>{const e=(t*.8+i/3)%1,p=mundo(ps[q],m*(150+i*8),-790+e*150);return`<path d="M${p.x} ${p.y-24}Q${p.x+20} ${p.y+6} ${p.x} ${p.y+14}Q${p.x-20} ${p.y+6} ${p.x} ${p.y-24}Z" fill="#8FD3F4" ${st(4)} opacity="${Math.min(1,3*(1-e))}"/>`}).join('');
 const foco=QUIENES.map(q=>ps[q]&&ps[q].agarre?mundo(ps[q],ps[q].agarre.x,ps[q].agarre.y):null).find(Boolean)||{x:MAQ.x,y:MAQ.y-380};
 if((x.efecto==='brillo'||x.efecto==='magia')&&u<1.8)g+=chispas(foco,t,x.efecto==='magia'?10:6,165);
 // Cámara: primero se lee el gancho; después se acerca.
 const fin=plano(x,ps),previa=i&&T[i-1].escena==='taller'?T[i-1].plano||'general':'general',corte=previa!==(x.plano||'general')||i&&(T[i-1].lugar||'taller')!==lugar;
 const e=i===0?pr(t,GANCHO,GANCHO+.4):corte?pr(u,0,.3):1,z=mix(1,fin.z,e),cx=mix(540,fin.x,e),cy=mix(960,fin.y,e);
 const golpe=/clac|golpe/.test(x.efecto||'')&&u>.1&&u<.5?Math.sin(u*70)*9:0;
 // El encuadre nunca muestra más allá del taller dibujado.
 const dx=540-Math.max(540/z,Math.min(1080-540/z,cx))*z,dy=960-cy*z+(z>1?-40:0);
 $('arte').innerHTML=`<g transform="translate(${dx+golpe} ${dy}) scale(${z})">${g}</g>`;
 const v=i===0?1-pr(t,GANCHO-.2,GANCHO+.1):0;$('gancho').style.cssText=`white-space:nowrap;opacity:${v};transform:scale(${.9+.1*back(cl(t/.3+.35))})`;
 $('velo').style.opacity=x.efecto==='tristeza'?.3*pr(u,0,.4)*(1-pr(u,1.2,1.7)):0;
 const s=$('clac'),dice={clac:'¡CLAC!',golpe:'¡POM!'}[x.efecto]||(QUIENES.some(q=>(x[q]||{}).accion==='cae')&&u>.5?'¡POM!':''),r=u-(x.efecto?.1:.55);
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

// El puente une la historia con la web; después la misma tarjeta cambia esa frase por el eslogan.
function cierre(i,t){const u=t-T[i].inicio,une=i<T.length-1,sigue=i>0&&T[i-1].escena==='cierre';$('pregunta').textContent=EP.pregunta_final||'';
 $('puente').hidden=!une;for(const id of['eslogan','web','pregunta'])$(id).hidden=une;if(une)$('puente').textContent=T[i].texto;
 $('cierre-tio').innerHTML=tio({x:540,y:1775,s:.66,t,k:boca(T[i],'tio',t),mood:'feliz',look:0,hr:0,rot:0,A:pose(PT,t,[[0,'cadera']])});
 [['marca-final',.1],['puente',.2],['eslogan',sigue?0:.3],['web',sigue?.3:.75],['pregunta',sigue?.7:1.2]].forEach(([id,a])=>{const e=sigue&&id==='marca-final'?1:cl((u-a)/.35);$(id).style.cssText=`opacity:${ez(e*2)};transform:scale(${.7+.3*back(e)})`})}

// ===== Guía: cada paso abre la pantalla real de la web (web.js), baja hasta el botón y lo toca. Solo el chat de WhatsApp es dibujado.
const G=T.find(x=>x.pasos),EQUIPO=G&&G.celular.equipo||'celular',PC=EQUIPO==='pc',VISTA=document.querySelector('.guia-vista'),DEDO=document.querySelector('.guia-dedo');
// Lo que trae la captura: se intercambia por lo del episodio en todo lo escrito.
const BASE={prenda:'Polos',zona:'Gamarra',cantidad:'800 prendas',oficio:'Remalladora'};
function traducir(doc,d){
 const m=new Map(),pon=(a,b)=>{if(a!==b){m.set(a,b);m.set(b,a)}};
 for(const k in BASE)if(d[k]){pon(BASE[k],d[k]);if(k!=='zona')pon(BASE[k].toLowerCase(),d[k].toLowerCase())}
 if(!m.size)return;
 const r=new RegExp(`(?<!\\p{L})(${[...m.keys()].map(x=>x.replace(/[.*+?^${}()|[\]\\\/]/g,'\\$&')).join('|')})(?!\\p{L})`,'gu'),otro=x=>x.replace(r,y=>m.get(y));
 const w=doc.createTreeWalker(doc.body,4);while(w.nextNode()){const n=w.currentNode,x=otro(n.data);if(x!==n.data)n.data=x}
 doc.querySelectorAll('input[value]').forEach(n=>{if(!/checkbox|radio/.test(n.type))n.setAttribute('value',otro(n.value))})}
const HOJAS=(G?G.pasos:[]).map(p=>{
 const h=document.createElement('div');h.className='guia-hoja';VISTA.insertBefore(h,DEDO);
 if(p.pantalla==='chat'){h.innerHTML='<div class="guia-web"></div>';return{h,w:h.firstElementChild}}
 const z=WEB.pantallas[`${EQUIPO}/${p.pantalla}`];if(!z)throw Error(`Falta la pantalla «${EQUIPO}/${p.pantalla}» en web.js: corre capturar_web.py.`);
 const f=document.createElement('iframe');h.append(f);
 f.srcdoc=`<!doctype html><html ${z.raiz}><head><meta charset="utf-8"><style>${WEB.estilos[z.css]}</style><style>*,::before,::after{animation:none!important;transition:none!important}html{scroll-behavior:auto!important;scrollbar-width:none}.toca-ya{outline:5px solid #F0B24A!important;outline-offset:3px}</style></head>${z.cuerpo}</html>`;
 return{h,f}});
if(G)$('guia').className=`escena escena-guia guia-${{tio:'tio',grande:'grande',lista:'lista-pasos'}[G.celular.estilo||'tio']} equipo-${EQUIPO}`;
// Mide una vez dónde queda el botón y cuánto hay que bajar para verlo.
async function alistar({f}){
 if(!f)return;
 if(!f.contentDocument||!f.contentDocument.querySelector('[data-toca]'))await new Promise(r=>f.onload=r);
 const v=f.contentWindow,doc=f.contentDocument,o=doc.querySelector('[data-toca]'),[ancho]=WEB.equipos[EQUIPO];
 f.style.width=ancho+'px';f.style.height=VISTA.clientHeight*ancho/VISTA.clientWidth+'px';
 traducir(doc,G.celular.datos);await doc.fonts.ready;await Promise.all([...doc.images].map(x=>x.decode().catch(()=>0)));
 let caja=o.parentElement;while(caja&&!(/auto|scroll/.test(v.getComputedStyle(caja).overflowY)&&caja.scrollHeight>caja.clientHeight+4&&caja!==doc.body))caja=caja.parentElement;
 const rueda=caja||doc.scrollingElement,medio=()=>{const r=o.getBoundingClientRect();return r.top+r.height/2},antes=medio(),alto=caja?caja.getBoundingClientRect().top*2+caja.clientHeight:v.innerHeight;
 rueda.scrollTop=Math.max(0,antes-alto*.52);if(Math.abs(medio()-antes)<1)rueda.scrollTop=0; // está fijo en la pantalla
 const r=o.getBoundingClientRect();f.meta={o,rueda,baja:rueda.scrollTop,x:r.left+r.width*(!PC&&r.width>ancho*.4?.8:.5),y:r.top+r.height/2};rueda.scrollTop=0}

const suma=(n,hasta)=>{let x=0,y=0,q=n;while(q&&q!==hasta){x+=q.offsetLeft;y+=q.offsetTop;q=q.offsetParent}return{x:x+n.offsetWidth/2,y:y+n.offsetHeight/2}};
function chat({w},d,u){
 const toque=1.15,e=VISTA.clientWidth/(PC?760:320),f=[pr(u,toque+.12,toque+.37),u>toque+.75?1:0,pr(u,toque+1.35,toque+1.6)];
 w.innerHTML=PC?`<aside class="c-lista"><h3>Chats</h3><p class="c-uno"><em>${esc(d.contacto[0])}</em><b>${esc(d.contacto)}</b></p></aside><div class="c-chat">${chatWsp(d,f)}</div>`:chatWsp(d,f);
 w.style.height=VISTA.clientHeight/e+'px';w.style.transform=`scale(${e})`;
 const c=suma(w.querySelector('[data-toca]'),w);
 return{x:c.x*e,y:c.y*e,toque}}
function pagina({f},u,dura){
 const m=f.meta,toque=Math.max(.9,dura-.42),e=VISTA.clientWidth/f.offsetWidth,k=pr(u,.3,.3+Math.min(.8,dura*.35));
 m.rueda.scrollTop=m.baja*k;
 // En computadora la imagen se acerca al botón: entera no se leería en un teléfono.
 const Z=PC?1.75:1,z=1+(Z-1)*k,W=VISTA.clientWidth,H=VISTA.clientHeight,lleva=(c,L)=>Z>1?Math.max(L*(1-Z),Math.min(0,L/2-c*e*Z))*k:0,tx=lleva(m.x,W),ty=lleva(m.y,H);
 f.style.transform=`translate(${tx}px,${ty}px) scale(${e*z})`;
 m.o.classList.toggle('toca-ya',u>toque-.45);
 return{x:tx+m.x*e*z,y:ty+m.y*e*z,toque}}

function guia(i,t){
 const x=T[i],estilo=x.celular.estilo||'tio';
 let k=x.pasos.findIndex((p,j)=>!x.pasos[j+1]||t<x.pasos[j+1].inicio);
 const p=x.pasos[k],ini=k?p.inicio:x.inicio,fin=x.pasos[k+1]?x.pasos[k+1].inicio:x.fin,u=t-ini,entra=k?pr(u,0,.26):1;
 const c=HOJAS[k].f?pagina(HOJAS[k],u,fin-ini):chat(HOJAS[k],x.celular.datos,u),fijo=!HOJAS[k].f;
 HOJAS.forEach(({h},j)=>{h.style.cssText=j===k?`z-index:2;transform:translateX(${(1-entra)*100}%)`:j===k-1&&entra<1?`z-index:1;transform:translateX(${-entra*30}%)`:'visibility:hidden'});
 const ver=pr(u,c.toque-.6,c.toque-.3)*(fijo?1-pr(u,c.toque+.1,c.toque+.3):1),aprieta=pr(u,c.toque-.12,c.toque)*(1-pr(u,c.toque+.08,c.toque+.2)),va=pr(u,c.toque-1,c.toque-.2);
 DEDO.style.cssText=PC?`left:${c.x+(1-va)*(VISTA.clientWidth*.6-c.x)}px;top:${c.y+(1-va)*(VISTA.clientHeight*.8-c.y)}px;transform:scale(${1-.18*aprieta})`
  :`opacity:${ver*entra};left:${c.x}px;top:${c.y+(1-ver)*60}px;transform:scale(${1.15-.35*aprieta})`;
 $('guia-numero').textContent=k+1;document.querySelector('.guia-barra span').textContent=fijo?'web.whatsapp.com':'www.chambatex.pe';$('guia-titulo').innerHTML=`<small>Paso ${k+1} de ${x.pasos.length}</small>${esc(p.titulo)}`;
 $('guia-numero').style.transform=`scale(${.6+.4*back(cl(u/.3))})`;
 $('guia-fondo').innerHTML=estilo==='lista'?LUGARES[(anterior(i)||{}).lugar||'taller'](t):'';
 $('guia-lista').innerHTML=estilo==='lista'?x.pasos.map((q,j)=>`<p class="${j===k?'activo':j<k?'hecho':''}"><b>${j<k?'✓':j+1}</b>${esc(q.titulo)}</p>`).join(''):'';
 // El Tío mira la pantalla y señala la altura del botón; con la computadora, que ocupa todo el ancho, la señala desde abajo.
 const B0=PC?{x:300,y:1690,s:.62}:{x:196,y:1490,s:.8},hy=((PC?1190:Math.max(960,Math.min(1330,352+17+c.y)))-B0.y)/B0.s;
 $('guia-tio').innerHTML=estilo==='tio'?tio({...B0,t,k:boca(x,'tio',t),mood:p.pantalla==='chat'?'heroe':'feliz',look:.9,hr:0,rot:0,A:pose(PT,t,[[0,'cadera']]),derecha:{x:((PC?520:368)-B0.x)/B0.s,y:hy,peso:1,giro:-80,codo:1-2*pr(hy,-560,-420)}}):''}

const ESCENAS={taller,celular,guia,cierre};
window.renderizar=t=>{
 t=Math.max(0,Math.min(M.fin-1/M.fps,t));
 let i=T.findIndex(x=>t<x.fin);if(i<0)i=T.length-1;
 const x=T[i],previa=T[i-1],e=previa&&previa.vista!==x.vista?pr(t-x.inicio,0,PASO):1;
 for(const n in ESCENAS)$(n).hidden=n!==x.vista&&!(e<1&&n===previa.vista);
 if(e<1){$(previa.vista).style.zIndex=1;$(previa.vista).style.clipPath='none';ESCENAS[previa.vista](i-1,previa.fin-1/M.fps)}
 $(x.vista).style.zIndex=2;$(x.vista).style.clipPath=e<1?`circle(${e*115}% at 50% 50%)`:'none';ESCENAS[x.vista](i,t);
 const s=(x.escena==='cierre'?[]:x.subtitulos).find(z=>t>=z.inicio&&t<z.fin),c=$('subtitulos');
 c.className='subtitulos '+(x.voz||'')+(x.pasos&&PC?' abajo':'');c.innerHTML='';if(s){const h=document.createElement('span');h.textContent=s.texto;c.append(h)}};

$('serie').textContent=`Tío ChambaTex · Episodio ${EP.numero}`;
EP.gancho.forEach((l,i)=>{if(i)$('gancho').append(document.createElement('br'));const h=document.createElement(i?'span':'b');h.style.fontWeight='inherit';h.textContent=l;$('gancho').append(h)});
// Cada línea del gancho entra en una sola fila; así nunca tapa el cartel del taller.
const ajustar=()=>{const g=$('gancho');g.style.whiteSpace='nowrap';g.style.width='max-content';const w=g.offsetWidth;if(w>960)document.documentElement.style.setProperty('--gancho',`${Math.floor(118*960/w)}px`);g.style.width=''};
Promise.all([...['400 16px Phosphor','400 16px Phosphor-Fill','700 16px "Instrument Sans"','800 16px "Bricolage Grotesque"'].map(f=>document.fonts.load(f,'a\ue2c2')),document.fonts.ready,...[...document.images].map(x=>x.decode()),...HOJAS.map(alistar)]).then(()=>{ajustar();window.renderizar(0);window.listo=true});

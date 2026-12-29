// Objetos del catálogo. Cada uno se dibuja centrado en 0,0 y cabe en ±130; quien lo usa lo mueve y escala.
// Usa los trazos de personajes.js (st, limb, logo, K, B, A).
const ROJO='#E5484D',VERDE='#2E9E83',PIEL_CARTON='#D9A566';
const costura=(d,c=ROJO,w=6)=>`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-dasharray="11 8" stroke-linecap="round"/>`;
const texto=(x,y,t,n,c=K,max=0)=>{const s=String(t).replace(/[&<>"]/g,a=>`&#${a.charCodeAt(0)};`);
 return`<text x="${x}" y="${y}" font-size="${n}" font-weight="900" text-anchor="middle" fill="${c}" font-family="Arial Black,Segoe UI,sans-serif"${max&&s.length*n*.66>max?` textLength="${max}" lengthAdjust="spacingAndGlyphs"`:''}>${s}</text>`};

const CUERPO='M-66-98L-70-10V112H70V-10L66-98L34-108Q0-70-34-108Z';
// El color de la prenda es uno por episodio: «color_prenda» o, si falta, el que toque por número.
const COLORES={blanco:'#fff',celeste:'#9CCDF2',amarillo:'#F9D978',verde:'#8FD3B6',morado:'#C3ABE8',naranja:'#F7B27E'};
let PRENDA=COLORES.blanco;
const pintar=(color,numero=0)=>{PRENDA=COLORES[color]||Object.values(COLORES)[numero%6]};
const HILO='#7C86A8';
// Manga desde el hombro (m=-1 izquierda, 1 derecha); «largo» baja el puño.
const manga=(m,largo=0)=>`<path d="M${m*66}-98L${m*(128+largo*.12)} ${-44+largo}L${m*(96+largo*.02)} ${2+largo}L${m*68}-20Z" fill="${PRENDA}" ${st(8)}/>`+costura(`M${m*(119+largo*.12)} ${-34+largo}L${m*(92+largo*.02)} ${-5+largo}`,HILO,4);
const cuerpo=(d=CUERPO)=>`<path d="${d}" fill="${PRENDA}" ${st(8)}/>`;
const cuello=`<path d="M-34-108Q0-70 34-108L44-104Q0-50-44-104Z" fill="#DDE3F2" ${st(6)}/>`;
const bajo=costura('M-62 98H62',HILO,4);
const entero=()=>manga(-1)+manga(1)+cuerpo()+cuello+bajo;

const lomoLujo=(camaras)=>`<rect x="-62" y="-118" width="124" height="236" rx="27" fill="#C76F3A" ${st(8)}/><rect x="-50" y="-106" width="100" height="92" rx="24" fill="#DB8A55" ${st(5)}/>${camaras}`;
const lente=(x,y)=>`<circle cx="${x}" cy="${y}" r="19" fill="#20243F" ${st(5)}/><circle cx="${x}" cy="${y}" r="9" fill="#4C62C9"/><circle cx="${x-6}" cy="${y-7}" r="4" fill="#fff"/>`;
const boton=(x,y,r,c,g=0)=>`<g transform="translate(${x} ${y}) rotate(${g})"><circle r="${r}" fill="${c}" ${st(5)}/><circle r="${r*.68}" fill="none" stroke="${K}" stroke-width="2.5" opacity=".45"/>${[[-1,-1],[1,-1],[-1,1],[1,1]].map(([a,b])=>`<circle cx="${a*r*.27}" cy="${b*r*.27}" r="${r*.13}" fill="${K}"/>`).join('')}</g>`;

const OBJETOS={
 polo:entero,
 // La manga derecha NO está en su hombro: sale del cuello, con la costura roja a la vista.
 polo_manga_cuello:()=>manga(-1)+cuerpo()
  +`<path d="M66-98Q84-58 68-20Q50-56 66-98Z" fill="${K}"/><path d="M72-86l15-9M77-62l18-1M74-38l16 9" ${st(4)}/>`+bajo
  +`<path d="M-46-100Q0-52 46-100L62-196Q34-226-8-214Z" fill="${PRENDA}" ${st(8)}/><path d="M-8-214Q30-228 62-196Q34-176-8-214Z" fill="#C9D0E6" ${st(6)}/>`
  +costura('M-46-100Q0-52 46-100',ROJO,10)+`<path d="M46-100q28 8 20 34t22 30M-46-100q-20 12-12 30" fill="none" stroke="${ROJO}" stroke-width="5" stroke-linecap="round"/>`,
 polo_descosido:()=>entero()
  +`<path d="M71 0L36 26L70 50L40 74L71 96Z" fill="${K}"/><path d="M40 26q34 6 60-10M42 74q40 4 58 26M60 50q26 8 48 2" fill="none" stroke="${ROJO}" stroke-width="5" stroke-linecap="round"/>`,
 polo_mangas_disparejas:()=>manga(-1)+manga(1,120)+cuerpo()+cuello+bajo,
 // El cuello quedó del tamaño de una moneda: no entra ninguna cabeza.
 polo_cuello_chico:()=>manga(-1)+manga(1)+cuerpo('M-66-98L-70-10V112H70V-10L66-98Q0-116-66-98Z')+bajo
  +`<ellipse cy="-90" rx="15" ry="9" fill="${K}" ${st(5)}/>`+costura('M-26-90A26 18 0 1 0 26-90A26 18 0 1 0-26-90',ROJO,5),
 polo_chueco:()=>manga(-1)+manga(1)+cuerpo('M-66-98L-70-10V34L-34 58L0 74L36 112L78 134V-10L66-98L34-108Q0-70-34-108Z')+cuello+costura('M-62 24L-30 45L4 61L40 98L70 116',ROJO,5),
 polo_hueco:()=>entero()+`<path d="M-30-16L-6-34L10-14L36-22L30 8L42 34L12 32L-8 50L-18 26L-42 18Z" fill="${K}" ${st(5)}/><path d="M-42 18l-14 12M42 34l12 14M36-22l14-10" fill="none" stroke="${ROJO}" stroke-width="5" stroke-linecap="round"/>`,
 polo_manchado:()=>entero()+`<path d="M-34 4Q-46-32-10-30Q8-52 30-26Q58-18 42 10Q50 42 18 38Q-2 60-18 36Q-46 36-34 4Z" fill="#4A3B2E"/><circle cx="-46" cy="58" r="8" fill="#4A3B2E"/><circle cx="50" cy="64" r="11" fill="#4A3B2E"/><path d="M-14-8q10-12 24-8" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" opacity=".5"/>`,
 pantalon:()=>`<path d="M-62-118H62L74 118H16L0-30L-16 118H-74Z" fill="#3E63A8" ${st(8)}/><path d="M-64-90H64" ${st(6)}/><circle cy="-104" r="7" fill="${A}" ${st(3)}/>`+costura('M-52-84Q-46-50-20-46M52-84Q46-50 20-46M-66 100H-22M66 100H22',A,4),
 pantalon_disparejo:()=>`<path d="M-62-118H62L68 34H9L0-30L-16 118H-74Z" fill="#3E63A8" ${st(8)}/><path d="M-64-90H64" ${st(6)}/><circle cy="-104" r="7" fill="${A}" ${st(3)}/>`+costura('M-52-84Q-46-50-20-46M52-84Q46-50 20-46M-66 100H-22',A,4)+costura('M14 18H62',ROJO,6)+`<path d="M20 36q-4 14 6 22M44 36q8 10 0 26" fill="none" stroke="${ROJO}" stroke-width="5" stroke-linecap="round"/>`,
 tela:()=>`<path d="M-108-46H86V54H-108Z" fill="${VERDE}" ${st(8)}/><path d="M-30 54V112Q8 92 40 112T86 104V54Z" fill="#46BFA0" ${st(8)}/><ellipse cx="86" cy="4" rx="25" ry="50" fill="#46BFA0" ${st(8)}/><ellipse cx="86" cy="4" rx="9" ry="19" fill="#A8713F" ${st(5)}/>`,
 hilo:()=>`<path d="M-34-96H34L68 78H-68Z" fill="${ROJO}" ${st(8)}/><path d="M-39-66L42-50M-46-32L49-14M-53 4L56 22M-60 40L63 58" stroke="#B93238" stroke-width="7"/><path d="M-22-96L-14-118H14L22-96ZM-80 78H80V104H-80Z" fill="#FFF3DC" ${st(7)}/><path d="M66 60q44 6 32 40t24 18" fill="none" stroke="${ROJO}" stroke-width="6" stroke-linecap="round"/>`,
 tijera:()=>`<path d="M-16 14L56-116Q70-60 14 28Z" fill="#DDE3EA" ${st(7)}/><path d="M16 14L-56-116Q-70-60-14 28Z" fill="#fff" ${st(7)}/><circle cx="-40" cy="74" r="31" fill="none" stroke="${K}" stroke-width="33"/><circle cx="-40" cy="74" r="31" fill="none" stroke="${ROJO}" stroke-width="17"/><circle cx="40" cy="74" r="31" fill="none" stroke="${K}" stroke-width="33"/><circle cx="40" cy="74" r="31" fill="none" stroke="${ROJO}" stroke-width="17"/><circle cy="18" r="8" fill="${K}"/>`,
 cinta:()=>`<path d="M20 42H122V88H20Z" fill="${A}" ${st(7)}/><circle cx="-20" r="86" fill="${A}" ${st(8)}/><circle cx="-20" r="54" fill="#FFF3DC" ${st(6)}/>${texto(-20,16,'cm',40)}<path d="M36 46v18M56 46v28M76 46v18M96 46v28" ${st(5)}/>`,
 botones:()=>boton(-56,34,46,ROJO,20)+boton(50,44,50,A,-15)+boton(0,-38,52,'#4C8FD6',40),
 caja_pedido:()=>`<path d="M-122-60L0-100L122-60L0-22Z" fill="#E9C08A" ${st(8)}/><path d="M-122-60H122V104H-122Z" fill="${PIEL_CARTON}" ${st(8)}/><path d="M-24-60H24V-14H-24Z" fill="#F6E3B8" ${st(5)}/>${texto(0,58,'PEDIDO',44)}`,
 celular:()=>phone(0,0,0,0,1.4),
 celular_viejo:()=>`<path d="M34-96V-128" ${st(16)}/><rect x="-54" y="-104" width="108" height="222" rx="24" fill="#56627F" ${st(8)}/><rect x="-38" y="-84" width="76" height="66" rx="7" fill="#B9D69A" ${st(5)}/>${texto(0,-40,'1 BIP',24)}`
  +[0,1,2,3].map(f=>[0,1,2].map(c=>`<rect x="${-38+c*28}" y="${2+f*27}" width="20" height="17" rx="6" fill="#E9EDF7" ${st(3)}/>`).join('')).join(''),
 iphone:()=>lomoLujo(lente(-24,-82)+lente(24,-82)+lente(-24,-38)+`<circle cx="24" cy="-38" r="8" fill="#FFF3DC"/>`)+`<path d="M-40 92Q-52 40-44 8" fill="none" stroke="#F0B68E" stroke-width="8" stroke-linecap="round"/>`,
 // Cartón corrugado, cinta adhesiva y botones de camisa en lugar de cámaras.
 iphone_carton:()=>`<path d="M-60-116L58-120L64 114L-20 120L-64 112Z" fill="${PIEL_CARTON}" ${st(8)}/><path d="M-46-20V92M-18-12V100M12-12V102M40-16V98" stroke="#B98445" stroke-width="5"/><path d="M-46-100H46V-12H-46Z" fill="#E9C08A" ${st(5)}/>`
  +boton(-22,-78,19,ROJO,10)+boton(24,-76,19,'#4C8FD6',30)+boton(-20,-34,19,A,-20)+`<path d="M4 34L78 12L84 38L10 60Z" fill="#FFF6DC" opacity=".92" ${st(4)}/>`,
 billetera_vacia:()=>`<path d="M-124-22L0 6L124-22V92L0 112L-124 92Z" fill="#8A4B2E" ${st(8)}/><path d="M-110-8L0 18L110-8V20L0 44L-110 20Z" fill="#4E2718"/><path d="M0 6V112" ${st(6)}/>`+costura('M-108 78L-14 96M108 78L14 96',A,4)
  +`<g transform="translate(26 -72)"><path d="M0 0Q-50-46-56-6Q-50 24 0 6Q50 24 56-6Q50-46 0 0Z" fill="#D9D2BF" ${st(5)}/><path d="M0-10V18" ${st(9)}/><path d="M0-12l-10-16M0-12l10-16" ${st(4)}/></g><path d="M8-34q-26 6-16 28" fill="none" ${st(4)} stroke-dasharray="4 10"/>`,
 monedas:()=>[[-46,40],[48,46],[2,-38]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="52" fill="#D9DEE6" ${st(7)}/><circle cx="${x}" cy="${y}" r="38" fill="${A}" ${st(4)}/>${texto(x,y+12,'S/1',30)}`).join(''),
 cuenta:t=>`<path d="M-88-120H88V108L58 90L29 108L0 90L-29 108L-58 90L-88 108Z" fill="#fff" ${st(8)}/>${texto(0,-74,'CUENTA',34)}<path d="M-60-46H60M-60-20H30" stroke="#A9B2CC" stroke-width="9" stroke-linecap="round"/>${texto(0,50,t||'S/',46,ROJO,148)}`,
 calendario:t=>`<rect x="-102" y="-96" width="204" height="204" rx="16" fill="#fff" ${st(8)}/><path d="M-102-80Q-102-96-86-96H86Q102-96 102-80V-42H-102Z" fill="${ROJO}" ${st(8)}/><path d="M-52-118V-78M52-118V-78" ${st(13)}/>${texto(0,56,t||'HOY',62,K,168)}`,
};

// POR DÓNDE SE AGARRA. «una»: punto para una mano (x hacia el cuerpo; al otro lado se voltea solo).
// «dos»: media distancia y altura para dos manos. «siempre_dos»: pesa, no se levanta con una.
// «espejo»: el dibujo también se voltea, para que la mano no tape la falla. Todo objeto nuevo lleva su línea.
const PRENDA_AGARRE={una:[-60,-88],dos:[60,-88],espejo:1};
const AGARRES={
 ...Object.fromEntries(Object.keys(OBJETOS).filter(n=>/^(polo|pantalon)/.test(n)).map(n=>[n,PRENDA_AGARRE])),
 tela:{una:[0,52],dos:[74,50],siempre_dos:1},hilo:{una:[0,62]},tijera:{una:[0,76]},cinta:{una:[-20,74]},botones:{una:[0,88]},
 caja_pedido:{una:[0,100],dos:[112,88],siempre_dos:1},celular:{una:[-52,58]},celular_viejo:{una:[-50,72]},iphone:{una:[-56,58]},iphone_carton:{una:[-58,62]},
 billetera_vacia:{una:[-70,86]},monedas:{una:[0,84]},cuenta:{una:[-84,4]},calendario:{una:[-92,92]}};
// Dónde va la mano, en medidas del personaje (hombros en ±84,-548; el brazo alcanza 262).
const TAMANO={alto:.95,pecho:.85};
const MANO={alto:[212,-655],pecho:[92,-392]};
// lado: -1 = está a la izquierda y usa su mano derecha; 1 = al revés. e = tamaño del objeto.
function sostener(nombre,lado,enAlto,e){
 const a=AGARRES[nombre],dos=a.siempre_dos||a.dos&&!enAlto;
 if(dos)return{x:0,y:a.dos[1]<0?-400:-430,dos:true};
 const[hx,hy]=MANO[enAlto?'alto':'pecho'];
 return{x:-lado*(hx-a.una[0]*e),y:hy-a.una[1]*e,dos:false}}
// Dibujo y manos con el centro del objeto en x,y (medidas del personaje).
function enMano(o,g,lado,e,giro){
 const n=nombreDe(o),a=AGARRES[n],f=a.espejo&&lado>0?-1:1;
 const manos=g.dos?[-1,1].map(m=>({x:g.x+m*a.dos[0]*e,y:g.y+a.dos[1]*e})):[{x:g.x-lado*a.una[0]*e,y:g.y+a.una[1]*e}];
 const p=g.dos?g:manos[0],s=Math.max(.01,e*(g.crece??1));
 return{manos,svg:`<g transform="rotate(${g.dos?giro*.4:giro} ${p.x} ${p.y}) translate(${g.x} ${g.y}) scale(${s*f} ${s})">${OBJETOS[n](o.texto)}</g>`}}

// Un personaje con algo en la mano, para el catálogo y el panel. En el video lo arma motor.js.
function personaCon(q,o,lado,enAlto,x,y,s=.82){
 const e=TAMANO[enAlto?'alto':'pecho']/s,g=sostener(nombreDe(o),lado,enAlto,e),{manos,svg}=enMano(o,g,lado,e,0),u=manos.map(h=>({...h,peso:1})),tioEs=q==='tio';
 const p={x,y,s,t:1,traje:q,mood:'feliz',look:-lado*.8,A:(tioEs?PT:PR).libre,sostiene:svg};
 if(g.dos)[p.izquierda,p.derecha]=u;else p[lado>0?'izquierda':'derecha']=u[0];
 return tioEs?tio(p):rosa(p)}

const nombreDe=o=>typeof o==='string'?o:o&&o.nombre;
function objeto(o,x,y,s=1,r=0){
 const n=nombreDe(o);if(!n)return'';
 if(!OBJETOS[n])throw Error(`Objeto desconocido: ${n}`);
 return`<g transform="translate(${x} ${y}) rotate(${r}) scale(${s})">${OBJETOS[n](o.texto)}</g>`;
}

// Máquinas sobre la mesa. x,y = punto del piso al centro de la mesa.
const mesa=(x,y)=>`<path d="M${x-150} ${y-262}L${x-162} ${y}M${x+150} ${y-262}L${x+162} ${y}" ${st(16)}/><path d="M${x-185} ${y-292}H${x+185}V${y-262}H${x-185}Z" fill="#A8713F" ${st()}/>`;
function remalladora(x,y,mueve,t){
 const j=mueve?Math.sin(t*90)*6:0,conos=[ROJO,A,VERDE,'#7B61C9'];
 return mesa(x,y)+`<g transform="translate(${x+j} ${y-292})"><path d="M-120-196H76" ${st(9)}/><path d="M66 0V-210" ${st(9)}/>`
  +conos.map((c,i)=>`<path d="M${-112+i*46}-150L${-104+i*46}-188H${-88+i*46}L${-80+i*46}-150Z" fill="${c}" ${st(5)}/><path d="M${-96+i*46}-196L${-70+i*14}-96" stroke="${c}" stroke-width="4" fill="none"/>`).join('')
  +`<path d="M-118 0V-38H-60V-112Q-60-132-40-132H92Q112-132 112-112V0Z" fill="#fff" ${st()}/><path d="M-60-38H20V0" fill="none" ${st(6)}/><path d="M-84-38V-92H-60" fill="none" ${st(8)}/><circle cx="84" cy="-66" r="25" fill="${B}" ${st(7)}/><path d="M-32-104H42" stroke="${B}" stroke-width="12" stroke-linecap="round"/></g>`;
}
const humo=(x,y,t)=>[0,1,2].map(i=>{const p=(t*.6+i/3)%1;return`<circle cx="${x+Math.sin(p*7+i)*22}" cy="${y-p*190}" r="${16+p*34}" fill="#6B6F80" opacity="${(1-p)*.6}"/>`}).join('');
function maquina(tipo,x,y,t,mala){
 const g=tipo==='remalladora'?remalladora(x,y,!mala,t):tipo==='recta'?machine(x,y,0,t):mesa(x,y);
 return g+(mala&&tipo!=='ninguna'?humo(x-10,y-440,t):'');
}

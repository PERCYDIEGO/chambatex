const B='#2E3D8F',A='#F0B34A',S='#C98A5E',SD='#A96C45',K='#161B3A',H='#2A2220',o=9;
const cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),ez=x=>{x=cl(x);return x*x*(3-2*x)},pr=(t,a,b)=>ez((t-a)/(b-a)),mix=(a,b,p)=>a+(b-a)*p;
const st=(w=o)=>`stroke="${K}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"`;
const limb=(d,w,c)=>`<g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="${d}" stroke="${K}" stroke-width="${w+2*o}"/><path d="${d}" stroke="${c}" stroke-width="${w}"/></g>`;
const logo=(x,y,r)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${B}"/><g transform="translate(${x-r*1.02} ${y-r*1.02}) scale(${r/16*1.02})"><path d="M22.5 9.6A9 9 0 1 0 22.5 22.4" fill="none" stroke="#fff" stroke-width="4.6" stroke-linecap="round"/><path d="M22.5 9.6A9 9 0 1 0 22.5 22.4" fill="none" stroke="${B}" stroke-dasharray="1.5 1.7" stroke-linecap="round"/><path d="M20 23.6 27 16.6" stroke="${A}" stroke-width="2.6" stroke-linecap="round"/><circle cx="26" cy="17.6" r="1" fill="${B}"/></g>`;
const blink=(t,s)=>((t+s)%3.1)<.12;
function eyes(mood,t,look,lid,s){let g='';for(const m of[-1,1]){const x=m*39,ry=mood=='susto'?28:mood=='feliz'?24:21;
 if(blink(t,s)){g+=`<path d="M${x-25}-8Q${x} 4 ${x+25}-8" fill="none" ${st(7)}/>`}else{
 g+=`<ellipse cx="${x}" cy="-10" rx="25" ry="${ry}" fill="#fff" ${st(4)}/><circle cx="${x+look*9}" cy="-7" r="${mood=='susto'?7:10}" fill="${K}"/><circle cx="${x+look*9+3}" cy="-11" r="3" fill="#fff"/>`;
 if(lid&&mood!='susto')g+=`<path d="M${x-27}-10A27 23 0 0 1 ${x+27}-10Q${x}-19 ${x-27}-10Z" fill="${SD}" ${st(3)}/>`}
 const[a,b]={renegon:[-34,-50],susto:[-60,-46],heroe:[-42,-56],feliz:[-46,-56],triste:[-62,-40]}[mood];
 g+=`<path d="M${m*14} ${a}Q${m*40} ${b-12} ${m*68} ${b+8}" fill="none" stroke="${H}" stroke-width="${lid?13:9}" stroke-linecap="round"/>`}return g}
function mouth(mood,k,y){if(k>.12){const h=8+k*24,w=22+k*8;return`<ellipse cx="0" cy="${y}" rx="${w}" ry="${h}" fill="#5B1F24" ${st(4)}/><path d="M${-w*.7} ${y-h*.62}Q0 ${y-h*.95} ${w*.7} ${y-h*.62}L${w*.62} ${y-h*.3}H${-w*.62}Z" fill="#fff"/>`}
 const c=mood=='heroe'||mood=='feliz'?16:mood=='susto'?-4:-14;return`<path d="M-25 ${y}Q0 ${y+c} 25 ${y}" fill="none" ${st(7)}/>`}
function headT(t,mood,k,look,vib){let g='';for(const m of[-1,1]){const w=vib?Math.sin(t*75+m)*17:Math.sin(t*3+m)*4;g+=limb(`M${m*48}-140Q${m*62}-215 ${m*112+w}-262`,11,B)+`<circle cx="${m*114+w}" cy="-266" r="${vib?25:21}" fill="${vib?'#FFD98A':A}" ${st(8)}/>`;
  if(vib)g+=`<path d="M${m*114+w-46}-296l-20-16M${m*114+w}-312v-26M${m*114+w+46}-296l20-16" ${st(7)} fill="none"/>`}
 g+=`<path d="M0-172C88-172 132-105 128-14C126 80 84 172 0 178C-84 172-126 80-128-14C-132-105-88-172 0-172Z" fill="${B}" ${st()}/>`;
 for(const m of[-1,1])g+=`<ellipse cx="${m*97}" cy="22" rx="20" ry="31" fill="${S}" ${st()}/>`;
 g+=`<path d="M0-118C66-118 98-72 96-6C95 40 80 74 64 104C48 138 26 154 0 154C-26 154-48 138-64 104C-80 74-95 40-96-6C-98-72-66-118 0-118Z" fill="${S}" ${st()}/><path d="M-68 62Q-54 86-58 108M68 62Q54 86 58 108" fill="none" stroke="${SD}" stroke-width="7" stroke-linecap="round"/><path d="M-88-56C-76-112-34-124 0-124C36-124 76-112 88-56C74-76 66-82 56-86L50-58L30-90L14-62L-4-92L-24-60L-36-90L-56-60L-60-84C-72-78-80-70-88-56Z" fill="${H}"/>`;
 for(const m of[-1,1])g+=`<path d="M${m*39-21} 22Q${m*39} 35 ${m*39+21} 20" fill="none" stroke="${SD}" stroke-width="6" stroke-linecap="round"/>`;
 g+=eyes(mood,t,look,1,0)+`<path d="M-7-6C-10 20-27 34-20 47C-12 58 12 58 20 47C27 34 10 20 7-6" fill="${S}" ${st(5)}/>`+mouth(mood,k,112);
 return g+`<g transform="translate(0 ${-k*5})"><path d="M0 60C-18 54-44 62-56 86C-60 95-62 102-68 106C-46 110-22 100 0 82C22 100 46 110 68 106C62 102 60 95 56 86C44 62 18 54 0 60Z" fill="${H}" ${st(3)}/></g>`}
const tape=d=>`<g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="${d}" stroke="${K}" stroke-width="30"/><path d="${d}" stroke="#FFF6DC" stroke-width="22"/><path d="${d}" stroke="${K}" stroke-width="12" stroke-dasharray="3 13"/></g>`;
const phone=(x,y,r,ring,s=1)=>`<g transform="translate(${x} ${y}) rotate(${r}) scale(${s})"><rect x="-44" y="-80" width="88" height="160" rx="15" fill="${K}"/><rect x="-36" y="-68" width="72" height="136" rx="7" fill="${ring?'#1F8A5B':'#fff'}"/>${ring?`<circle cy="-24" r="21" fill="#fff"/><text y="-13" font-size="32" font-weight="800" text-anchor="middle" fill="#1F8A5B">E</text><text y="24" font-size="15" font-weight="700" text-anchor="middle" fill="#fff">Esperanza</text><circle cx="-17" cy="47" r="11" fill="#E5484D"/><circle cx="17" cy="47" r="11" fill="#8BE28B"/>`:logo(0,-24,25)+`<rect x="-24" y="16" width="48" height="8" rx="4" fill="#B9C0DD"/><rect x="-24" y="34" width="48" height="18" rx="9" fill="${A}"/>`}</g>`;
function polo(x,y,s,r){return`<g transform="translate(${x} ${y}) rotate(${r}) scale(${s})"><path d="M-60-80L-110-40L-80 0L-62-14V100H62V-14L70-60Q40-150-6-96Q20-60 60-80L24-92H-24Z" fill="#fff" ${st(8)}/><path d="M60-78Q44-128 2-100" fill="none" stroke="#E5484D" stroke-width="7" stroke-dasharray="12 9"/><path d="M-6-96Q-30-150-70-130T-90-170" fill="none" stroke="#E5484D" stroke-width="5"/></g>`}
const trapos=(x,y)=>`<path d="M${x-140} ${y-225}q20-70 70-40t70-14t60 10t70 44Z" fill="#E5484D" ${st()}/><path d="M${x-20} ${y-225}q30-60 80-30t70 30Z" fill="#2E9E83" ${st()}/>`;
const A_=A;
// ===== esqueleto: huesos de largo fijo; angulos en grados desde "abajo", positivo = hacia afuera del cuerpo
const rad=a=>a*Math.PI/180;
function bone(sx,sy,m,a1,a2,L1,L2){const ex=sx+m*Math.sin(rad(a1))*L1,ey=sy+Math.cos(rad(a1))*L1;return{ex,ey,hx:ex+m*Math.sin(rad(a2))*L2,hy:ey+Math.cos(rad(a2))*L2,r:-m*a2}}
const brazo=(sx,sy,b,w,c)=>limb(`M${sx} ${sy}L${b.ex} ${b.ey}L${b.hx} ${b.hy}`,w,c);
const mano=(b,m,c,cuff)=>`<g transform="translate(${b.hx} ${b.hy}) rotate(${b.r}) scale(${m} 1)"><rect x="-31" y="-16" width="62" height="22" rx="8" fill="${cuff}" ${st(7)}/><path d="M-24 6H24Q33 28 25 46Q0 60-25 46Q-33 28-24 6Z" fill="${c}" ${st(7)}/><path d="M-24 14Q-46 16-42 36Q-36 46-25 36" fill="${c}" ${st(7)}/><path d="M-9 34V49M8 34V49" ${st(4)}/></g>`;
// Puño cerrado: va DELANTE del objeto, con los dedos por encima.
const puno=(b,m,c,cuff)=>`<g transform="translate(${b.hx} ${b.hy}) rotate(${b.r}) scale(${m} 1)"><rect x="-29" y="-44" width="58" height="22" rx="8" fill="${cuff}" ${st(7)}/><path d="M-22-26H22Q36-18 34 6Q34 30 14 32H-16Q-34 30-34 6Q-36-18-22-26Z" fill="${c}" ${st(7)}/><path d="M-13 8V30M3 8V31M18 8V29" fill="none" ${st(4)}/><path d="M-32-6Q-14-16 6-6Q14 2 4 8Q-14 6-30 8" fill="${c}" ${st(5)}/></g>`;
// Al pellizcar, la palma va DETRÁS del objeto y el pulgar DELANTE: así se ve que lo tiene cogido.
const enMuneca=(b,m,d)=>`<g transform="translate(${b.hx} ${b.hy}) rotate(${b.r}) scale(${m} 1)">${d}</g>`;
const palma=(b,m,c,cuff)=>enMuneca(b,m,`<rect x="-29" y="-44" width="58" height="22" rx="8" fill="${cuff}" ${st(7)}/><path d="M-22-26H22Q34-14 32 10L26 44Q20 56 10 48Q2 60-8 50Q-20 56-24 42L-30 8Q-34-14-22-26Z" fill="${c}" ${st(7)}/>`);
const pulgar=(b,m,c)=>enMuneca(b,m,`<path d="M10-24Q-26-24-48-4Q-62 10-54 22Q-44 32-32 18Q-20 6 10 14" fill="${c}" ${st(6)}/>`);
const indice=(b,m,c,cuff)=>enMuneca(b,m,`<rect x="-31" y="-16" width="62" height="22" rx="8" fill="${cuff}" ${st(7)}/><path d="M-24 6H24Q34 22 26 42Q14 50 2 44V88Q-10 100-22 88V42Q-32 26-24 6Z" fill="${c}" ${st(7)}/><path d="M2 44V32M14 45V33" fill="none" ${st(4)}/><path d="M-24 14Q-44 20-36 38Q-26 44-20 32" fill="${c}" ${st(6)}/>`);
// h = objetivo de esa mano (objetos.js, enMano): «puno» cierra encima, «pinza» abraza el objeto, sin nada queda abierta.
const manoAtras=(b,h,m,c,cuff)=>h&&h.mano==='pinza'?palma(b,h.vuelta?-m:m,c,cuff):'';
const manoDelante=(b,h,m,c,cuff)=>h&&h.mano==='pinza'?pulgar(b,h.vuelta?-m:m,c):(h&&h.mano==='puno'?puno:mano)(b,m,c,cuff);
// El hombro queda detrás del cuerpo; si la mano está abajo, solo el antebrazo pasa por delante.
const antebrazo=(sx,sy,b,w,c)=>b.hy<sy?'':limb(`M${b.ex} ${b.ey}L${b.hx} ${b.hy}`,w,c)+`<path d="M${mix(sx,b.ex,.75)} ${mix(sy,b.ey,.75)}L${b.ex} ${b.ey}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round"/>`;
// Con una mano, el objeto va pegado a donde la mano está de verdad.
const pegado=(svg,izq,der,l,r)=>{const o=izq&&izq.lleva?izq:der&&der.lleva?der:null,b=o===izq?l:r;return o?`<g transform="translate(${b.hx-o.x} ${b.hy-o.y})">${svg}</g>`:svg};
const bota=(x,y,r,m,c1,c2)=>`<g transform="translate(${x} ${y}) rotate(${r}) scale(${m} 1)"><path d="M-33-30H30C36-8 88-6 90 24V34H-33Z" fill="${c1}" ${st(8)}/><path d="M-33 24H90V36H-33Z" fill="${c2}" ${st(5)}/></g>`;
function piernas(t,walk,dir,w,c,c1,c2,hip,air){let g='';for(const m of[-1,1]){const f=walk?Math.sin(t*15+(m>0?Math.PI:0)):0,a1=walk?f*17*dir:air?m*14:m*3,a2=walk?a1-dir*Math.max(0,Math.cos(t*15+(m>0?Math.PI:0)))*34:air?m*-22:m*1.5;
 const k=bone(m*hip,-238,1,a1,a2,98,98),s=walk?dir:m;g+=limb(`M${m*hip}-238L${k.ex} ${k.ey}L${k.hx} ${k.hy}`,w,c)+bota(k.hx,k.hy+6,walk?-a2*.5:0,s,c1,c2)}return g}
const sombra=(w,o)=>`<ellipse cy="2" rx="${w}" ry="17" fill="#5B3518" opacity="${o}"/>`;
// poses [hombro izq, codo izq, hombro der, codo der]
const PT={cadera:[42,-44,42,-44],libre:[14,6,14,6],triunfo:[138,160,138,160],caido:[14,8,118,150],saluda:[42,-44,112,176],coser:[52,98,-38,-86],verg:[14,6,95,205],cel:[42,-44,72,168],muestra:[104,150,14,6],fiesta:[132,170,72,168],cierre:[42,-44,80,170],corre:[24,34,24,34]};
const PR={panico:[112,236,112,236],ruego:[42,-44,120,172],cadera:[42,-44,42,-44],libre:[14,6,14,6],polo:[34,197,34,197],viva:[138,168,138,168],asombro:[112,236,14,6]};
const back=p=>{const c=1.5;p=cl(p)-1;return p*p*((c+1)*p+c)+1};
function pose(P,t,keys,dur=.34){let i=0;while(i+1<keys.length&&t>=keys[i+1][0])i++;const a=P[keys[i][1]];if(!i)return a;const u=back((t-keys[i][0])/dur),b=P[keys[i-1][1]];return a.map((v,j)=>b[j]+(v-b[j])*u)}
function brazoHasta(sx,sy,lado,a1,a2,objetivo){
 const base=bone(sx,sy,lado,a1,a2,136,126);
 if(!objetivo||objetivo.peso<=0)return base;
 const dx=objetivo.x-sx,dy=objetivo.y-sy;
 const largo=Math.max(.01,Math.hypot(dx,dy)),d=cl(largo,10.1,261.9),ux=dx/largo,uy=dy/largo;
 const natural=Math.sign((base.hx-sx)*(base.ey-sy)-(base.hy-sy)*(base.ex-sx))||lado;
 // «codo»: 1 con la mano en alto, -1 al pecho. Siempre hacia afuera y sin depender de la pose.
 const signo=objetivo.codo===undefined?natural:objetivo.codo*lado;
 const proyeccion=(136**2-126**2+d*d)/(2*d),alto=Math.sqrt(136**2-proyeccion**2)*signo;
 const ex=sx+ux*proyeccion-uy*alto,ey=sy+uy*proyeccion+ux*alto,hx=sx+d*ux,hy=sy+d*uy;
 const giro=-Math.atan2(hx-ex,hy-ey)*180/Math.PI,r=objetivo.giro===undefined?giro:objetivo.giro;
 if(objetivo.peso>=1)return{ex,ey,hx,hy,r};
 // Al tomar o soltar se mezclan los ángulos, no la posición: si la mano cruzara el hombro, el codo daría la vuelta de golpe.
 const vuelta=(a,min)=>((a-min)%360+360)%360+min,g=(x,y)=>Math.atan2(lado*x,y)*180/Math.PI;
 const h=vuelta(g(ex-sx,ey-sy),-90),dobla=vuelta(g(hx-ex,hy-ey)-h,-180),b1=mix(a1,h,objetivo.peso),b2=b1+mix(vuelta(a2-a1,-180),dobla,objetivo.peso);
 const b=bone(sx,sy,lado,b1,b2,136,126);
 return{...b,r:mix(b.r,b.r+vuelta(r-giro,-180),objetivo.peso)};
}
function celularEnMano(muñeca,giro){
 const x=muñeca.hx-5,y=muñeca.hy-7;
 return `<g transform="translate(${x} ${y}) rotate(${giro})">
 <path d="M7-19Q26-28 34-9L37 23Q29 36 9 33L-1 15Z" fill="${S}" ${st(6)}/>
 ${phone(0,0,0,0,.62)}
 <path d="M29-11Q17-21 12-12Q9-6 17 2L27 8M31 16Q21 11 15 17Q13 22 25 28" fill="${S}" ${st(5)}/>
 </g>`;
}
function tio(p){const{x,y,s=.8,rot=0,t,mood='renegon',k=0,look=.5,vib=0,A,hold=0,walk=0,dir=-1,hr=0,air=0,sq=0,front=0,izquierda,derecha,sostiene='',senala=0,celular='funda',giroCelular=5}=p,br=Math.sin(t*3.2)*3-(walk?Math.abs(Math.sin(t*15))*9:0),sw=Math.sin(t*2.3)*1.6+k*3;
 let g=`<g transform="translate(${x} ${y})">${rot||air?'':sombra(120*s*1.1,.28)}<g transform="rotate(${rot}) scale(${s*(1+sq*.12)} ${s*(1-sq*.14)})">`+piernas(t,walk,dir,58,B,A_,B,46,air);
 const l=brazoHasta(-92,-548,-1,A[0]+sw,A[1]+sw,izquierda),r=brazoHasta(92,-548,1,A[2]+(hold?0:sw),A[3]+(hold?0:sw),derecha);
 g+=`<g transform="translate(0 ${br})">`+brazo(-92,-548,l,48,B)+(front?'':brazo(92,-548,r,48,B));
 g+=`<path d="M-62-600Q0-622 62-600Q122-590 122-540L84-322H-84L-122-540Q-122-590-62-600Z" fill="${B}" ${st()}/><path d="M-87-340H87L104-206H14L0-252L-14-206H-104Z" fill="${A_}" ${st()}/>`;
 g+=`<g transform="translate(0 -465) scale(.95)"><path d="M0 82C-34 56-82 26-82-22C-82-62-30-76 0-42C30-76 82-62 82-22C82 26 34 56 0 82Z" fill="${A_}" ${st()}/>${logo(0,-8,47)}</g>`+tape('M-72-596Q-92-494-86-390')+tape('M72-596Q92-532 86-430')+`<g transform="translate(46 -556)"><circle r="17" fill="#D91E2A"/><circle r="11" fill="#fff"/><circle r="5.5" fill="#D91E2A"/></g>`;
 g+=`<g transform="translate(0 ${-782-k*5}) rotate(${hr+Math.sin(t*2.1)*1.5+(rot?0:k*2)}) scale(1.05)">${headT(t,mood,k,look,vib)}</g>`;
 if(celular==='funda')g+=phone(108,-408,-8,0,.62);
 g+=`<path d="M85-382H135V-320Q112-305 88-320Z" fill="#28316a" ${st(6)}/><path d="M91-369H129" fill="none" stroke="${A_}" stroke-width="4" stroke-dasharray="6 5"/>`;
 if(sostiene&&izquierda)g+=antebrazo(-92,-548,l,48,B);if(front)g+=brazo(92,-548,r,48,B);else if(sostiene&&derecha)g+=antebrazo(92,-548,r,48,B);
 g+=manoAtras(l,izquierda,-1,S,A_)+manoAtras(r,derecha,1,S,A_)+pegado(sostiene,izquierda,derecha,l,r)+(senala?indice(l,-1,S,A_):manoDelante(l,izquierda,-1,S,A_));
 g+=celular==='mano'?celularEnMano(r,giroCelular):manoDelante(r,derecha,1,S,A_);
 return g+'</g></g></g>'}
// Mismo esqueleto para todos los que no son el Tío. Cada traje es un dato:
// atras = pelo de atrás y orejas; frente = flequillo; torso = sobre la ropa; cabeza(look) = bajo los ojos; cara = sobre los ojos.
const MONIO=()=>`<circle cy="-170" r="56" fill="${H}" ${st()}/><path d="M0-152C100-152 128-70 118 30C112 92 96 110 82 118H-82C-96 110-112 92-118 30C-128-70-100-152 0-152Z" fill="${H}" ${st()}/>`,LARGO=pelo=>`<path d="M0-152C104-152 136-66 130 50C128 130 122 176 104 196H-104C-122 176-128 130-130 50C-136-66-104-152 0-152Z" fill="${pelo}" ${st()}/>`,CORTO=(pelo,sk)=>`<path d="M0-130C78-130 108-70 104 6H-104C-108-70-78-130 0-130Z" fill="${pelo}" ${st()}/><circle cx="-94" cy="22" r="20" fill="${sk}" ${st(7)}/><circle cx="94" cy="22" r="20" fill="${sk}" ${st(7)}/>`;
const FLEQUILLO=pelo=>`<path d="M-94-10C-92-90-50-122 10-122C70-120 92-70 94-10C76-50 50-76 10-86C-30-76-74-54-94-10Z" fill="${pelo}"/>`;
const CALVA=pelo=>`<path d="M-94 6C-104-44-92-82-70-94Q-80-50-94 6ZM94 6C104-44 92-82 70-94Q80-50 94 6Z" fill="${pelo}" ${st(6)}/><path d="M-24-88Q4-98 30-86" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" opacity=".45"/>`;
const PEINADO=pelo=>`<path d="M-94-10C-96-92-52-128 6-128C72-126 96-72 94-10C86-46 72-70 52-78C10-70-40-74-66-88C-78-66-88-44-94-10Z" fill="${pelo}" ${st(5)}/><path d="M-58-92Q0-84 58-92" fill="none" stroke="#fff" stroke-width="5" opacity=".28"/>`;
const PUNTAS=pelo=>`<path d="M-96-6L-112-66L-84-62L-98-128L-54-104L-46-164L-8-118L20-172L38-114L84-140L80-84L112-84L95-6Q74-64 40-60L26-84L6-56L-14-86L-34-56Q-74-62-96-6Z" fill="${pelo}" ${st(7)}/>`;
const GORRA=(look,c1,c2)=>`<path d="M-100-40C-104-122-62-158 0-158C62-158 104-122 100-40Q0-74-100-40Z" fill="${c1}" ${st()}/><path d="M${look>0?-20:20}-62Q${look>0?90:-90}-84 ${look>0?152:-152}-34Q${look>0?70:-70}-44 ${look>0?-20:20}-36Z" fill="${c2}" ${st(7)}/>`;
const BIGOTE=pelo=>`<path d="M-40 66Q-20 46 0 58Q20 46 40 66Q20 70 0 66Q-20 70-40 66Z" fill="${pelo}"/>`,MOSTACHO=pelo=>`<path d="M0 50C-22 38-52 46-66 78Q-34 84 0 68Q34 84 66 78C52 46 22 38 0 50Z" fill="${pelo}" ${st(5)}/>`;
const BARBA=pelo=>`<path d="M-90 16Q-84 142 0 142Q84 142 90 16Q74 62 44 60Q0 42-44 60Q-74 62-90 16Z" fill="${pelo}" ${st(5)}/>`;
const ANTEOJOS=c=>`<g fill="none" stroke="${c}" stroke-width="7"><circle cx="-40" cy="-8" r="35"/><circle cx="40" cy="-8" r="35"/><path d="M-5-10Q0-16 5-10M-75-10L-94-16M75-10L94-16"/></g>`;
const CUELLO=c=>`<path d="M-46-606L0-548L-34-520L-66-592ZM46-606L0-548L34-520L66-592Z" fill="${c}" ${st(6)}/>`;
const PANZA=c=>`<path d="M-98-430Q-142-330-100-236H100Q142-330 98-430Z" fill="${c}"/><path d="M-98-430Q-142-330-100-236H100Q142-330 98-430" fill="none" ${st()}/>`;
const MANDIL=(c,b)=>`<path d="M-60-500H60L84-190H-84Z" fill="${c}" ${st(7)}/><path d="M-60-500L-46-600M60-500L46-600" ${st(8)}/><path d="M-46-370H46V-296Q0-274-46-296Z" fill="${b}" ${st(5)}/>`;
const CONO=(x,y,c)=>`<path d="M${x-9} ${y-58}H${x+9}L${x+22} ${y}H${x-22}Z" fill="${c}" ${st(5)}/><path d="M${x-14} ${y-32}H${x+14}M${x-18} ${y-16}H${x+18}" ${st(3)}/>`;
const ALA=(c,cinta)=>`<path d="M-70-64Q-64-162 0-150Q64-162 70-64Z" fill="${c}" ${st()}/><path d="M-70-90Q0-70 70-90V-62Q0-42-70-62Z" fill="${cinta}" ${st(5)}/><path d="M-136-46Q0-84 136-46Q100-22 0-46Q-100-22-136-46Z" fill="${c}" ${st(8)}/>`;
const TRAJES={rosa:{piel:'#D39A70',ropa:'#D9534A',pantalon:'#3B4A5A',zapato:'#7A3B2E',pelo:H,mujer:1,atras:MONIO,torso:`<path d="M-62-500H62L84-190H-84Z" fill="#FFF3DC" ${st(7)}/><path d="M-62-500L-46-600M62-500L46-600" ${st(8)}/><path d="M-40-370H40V-310Q0-284-40-310Z" fill="none" stroke="${A_}" stroke-width="6" stroke-dasharray="12 8"/>`},
 cliente:{piel:'#E3B088',ropa:'#23806B',pantalon:'#2B2F4A',zapato:'#B8324A',pelo:'#6B3A22',mujer:1,atras:LARGO,torso:`<path d="M-34-602L0-470L34-602Z" fill="#fff" ${st(6)}/><path d="M-34-602L-62-520L-8-440V-240M34-602L62-520L8-440" fill="none" ${st(6)}/><path d="M-72-590L92-300" stroke="#7A4A2B" stroke-width="15"/><path d="M52-318H146V-218Q100-200 52-218Z" fill="#B9774A" ${st(7)}/><path d="M52-288H146" ${st(5)}/>`,cabeza:()=>`<path d="M-74-112Q-40-150-6-118Q34-150 72-112Q66-76 36-82Q10-84 4-104H-6Q-14-82-40-82Q-70-78-74-112Z" fill="#20264D" ${st(6)}/>`},
 maquinista:{piel:'#B97F55',ropa:'#F3F0E6',pantalon:'#4A6FA5',zapato:'#33384D',pelo:'#1D1A22',torso:`<path d="M-40-604Q0-556 40-604" fill="#B97F55" ${st(6)}/><path d="M18-500H72V-436Q45-420 18-436Z" fill="none" ${st(5)}/>`+tape('M-62-598Q-84-494-78-390')+tape('M62-598Q80-532 76-430'),cabeza:look=>GORRA(look,A_,'#D9902B')+logo(0,-112,30),cara:BIGOTE},
 // Don Lucho: chaleco con todas las herramientas.
 todista:{piel:'#BE8560',ropa:'#E9E2CF',pantalon:'#5A4636',zapato:'#3A2A22',pelo:'#C9CBD3',frente:CALVA,
  torso:PANZA('#E9E2CF')+`<path d="M-58-598Q-112-588-112-540L-98-236H-44L-18-470ZM58-598Q112-588 112-540L98-236H44L18-470Z" fill="#7A5233" ${st(7)}/><path d="M50-470V-400M66-478V-400M82-466V-400" stroke="#DDE3EA" stroke-width="8"/><path d="M50-470V-446M66-478V-450M82-466V-444" stroke="#E5484D" stroke-width="12"/><path d="M36-412H98V-346H38ZM-98-330H-44V-268H-94Z" fill="#96683F" ${st(6)}/>`+tape('M-52-598Q-66-500-60-420')+CUELLO('#fff'),
  cabeza:()=>`<path d="M-62-84H-10V-54Q-36-42-62-54ZM10-84H62V-54Q36-42 10-54ZM-10-74H10" fill="#CFE6F2" ${st(6)}/>`,cara:MOSTACHO},
 // Junior: 18 años, gorra al revés y tijera de corte.
 habilitador:{piel:'#D8A077',ropa:'#F07F3C',pantalon:'#3A62A8',zapato:'#F3F0E6',pelo:'#2A1D1A',frente:PUNTAS,
  torso:`<path d="M-44-604Q0-552 44-604" fill="#D8A077" ${st(6)}/><path d="M-106-470H106L104-420H-104Z" fill="#fff" ${st(5)}/><path d="M-38-602Q-44-500 0-452Q44-500 38-602" fill="none" stroke="#2E3D8F" stroke-width="9"/><path d="M-14-412L22-318M14-412L-22-318" stroke="#DDE3EA" stroke-width="14"/><path d="M-14-412L22-318M14-412L-22-318" ${st(3)}/><circle cx="-17" cy="-432" r="19" fill="none" stroke="#E5484D" stroke-width="12"/><circle cx="17" cy="-432" r="19" fill="none" stroke="#E5484D" stroke-width="12"/>`,
  cabeza:()=>`<path d="M-94-46Q0-104 94-46L92-24Q0-78-92-24Z" fill="#2E9E83" ${st(6)}/>`},
 // Don Roque: panza, cadena de oro y la billetera bien amarrada.
 ronoso:{piel:'#D39A70',ropa:'#7B4FA0',pantalon:'#D8CBB0',zapato:'#5B3518',pelo:'#2A2220',
  frente:pelo=>CALVA(pelo)+`<path d="M-88-70Q-10-142 86-72M-88-58Q-6-122 82-62M-84-84Q-10-156 74-88" fill="none" stroke="${pelo}" stroke-width="7" stroke-linecap="round"/>`,
  torso:PANZA('#7B4FA0')+`<path d="M-40-604L0-500L40-604Z" fill="#D39A70" ${st(6)}/><path d="M-44-600Q0-470 44-600" fill="none" stroke="${K}" stroke-width="17"/><path d="M-44-600Q0-470 44-600" fill="none" stroke="#F2C230" stroke-width="10"/><circle cy="-520" r="19" fill="#F2C230" ${st(5)}/>`+CUELLO('#9268B8')+`<path d="M-56-368H56V-288H-56Z" fill="#8A5A36" ${st(7)}/><path d="M-56-328H56M0-368V-288" stroke="#E9DDBE" stroke-width="9"/><circle cy="-328" r="13" fill="#E9DDBE" ${st(4)}/>`,cara:BIGOTE},
 // Sebastián: saco, pañuelo y lupa para revisar costuras.
 vip:{piel:'#E0AE88',ropa:'#26305E',pantalon:'#26305E',zapato:'#6B3A22',pelo:'#33251F',frente:PEINADO,
  torso:`<path d="M-44-604L0-430L44-604Z" fill="#fff" ${st(6)}/><path d="M-44-604L-74-520L-4-420V-240M44-604L74-520L4-420" fill="#33407A" ${st(6)}/><path d="M-12-572H12L8-548L18-470L0-448L-18-470L-8-548Z" fill="${A_}" ${st(5)}/><path d="M44-452L56-484L68-464L82-486L90-452Z" fill="#fff" ${st(5)}/><circle cx="-60" cy="-344" r="24" fill="#CFE6F2" ${st(8)}/><path d="M-60-318V-262" ${st(13)}/><circle cy="-360" r="7" fill="${A_}"/><circle cy="-310" r="7" fill="${A_}"/>`,
  cara:pelo=>BARBA(pelo)+ANTEOJOS('#8A5A20')},
 // Richi: vincha, conos de remalladora y cronómetro.
 remallador:{piel:'#A9714B',ropa:'#1F8AA5',pantalon:'#2B2F4A',zapato:'#E5484D',pelo:'#17151C',frente:PUNTAS,
  torso:`<path d="M-44-604Q0-540 44-604" fill="#A9714B" ${st(6)}/><path d="M-34-598Q-30-520 0-486Q30-520 34-598" fill="none" stroke="#E5484D" stroke-width="8"/><circle cy="-458" r="30" fill="#fff" ${st(7)}/><path d="M0-458V-476M0-458L12-450" ${st(5)}/><path d="M-100-300H100V-262H-100Z" fill="#7A4A2B" ${st(6)}/>`+CONO(-64,-268,'#E5484D')+CONO(-20,-268,'#fff')+CONO(24,-268,A_)+CONO(68,-268,'#8BE28B'),
  cabeza:()=>`<path d="M-96-40Q0-92 96-40L94-12Q0-64-94-12Z" fill="#E5484D" ${st(6)}/><path d="M92-30L136-52L126-20L140 6L92-10Z" fill="#E5484D" ${st(6)}/>`},
 // Toño: mandil gris, regla, lápiz en la oreja.
 rectista:{piel:'#C98F66',ropa:'#F3F0E6',pantalon:'#33384D',zapato:'#1D1A22',pelo:'#4A4A55',frente:PEINADO,
  torso:CUELLO('#fff')+MANDIL('#66758C','#526077')+`<path d="M18-440H40V-300H18Z" fill="#F2D27A" ${st(5)}/><path d="M18-420H29M18-400H29M18-380H29" ${st(3)}/><path d="M-34-474H34" stroke="#fff" stroke-width="5" stroke-dasharray="9 7"/>`,
  cabeza:()=>`<path d="M76-36L142-72" stroke="${K}" stroke-width="20" stroke-linecap="round"/><path d="M76-36L134-67" stroke="${A_}" stroke-width="11" stroke-linecap="round"/>`,cara:()=>ANTEOJOS(K)},
 // Nando: overol, sombrero y reloj de pecho.
 jornalero:{piel:'#B27A52',ropa:'#D9B23C',pantalon:'#3F67A0',zapato:'#6B4A30',pelo:'#2A2220',
  torso:`<path d="M-40-604Q0-556 40-604" fill="#B27A52" ${st(6)}/><path d="M-66-480H66L100-340V-226H-100V-340Z" fill="#3F67A0" ${st(7)}/><path d="M-58-478L-66-596M58-478L66-596" stroke="${K}" stroke-width="28"/><path d="M-58-478L-66-596M58-478L66-596" stroke="#3F67A0" stroke-width="16"/><circle cx="-56" cy="-462" r="9" fill="${A_}" ${st(4)}/><circle cx="56" cy="-462" r="9" fill="${A_}" ${st(4)}/><path d="M-44-420H44V-346H-44Z" fill="#345789" ${st(5)}/><circle cy="-384" r="25" fill="#fff" ${st(6)}/><path d="M0-384V-400M0-384H11" ${st(5)}/>`,
  cabeza:()=>ALA('#E8DDBF','#3F67A0'),cara:BIGOTE},
 // Charo: pañuelo, mandil y su cuaderno de horas.
 jornalera:{piel:'#C68A60',ropa:'#C2477F',pantalon:'#3B4A5A',zapato:'#4A3F66',pelo:'#241A1C',mujer:1,atras:LARGO,
  torso:MANDIL('#CFE3DA','#A9CBBE')+`<path d="M-34-428H36V-322H-34Z" fill="#fff" ${st(6)}/><path d="M-34-428H-18V-322H-34Z" fill="#E5484D" ${st(5)}/><path d="M-8-404H26M-8-384H26M-8-364H16" ${st(4)}/><path d="M52-436L44-330" stroke="${K}" stroke-width="15"/><path d="M52-436L44-338" stroke="${A_}" stroke-width="8"/>`,
  cabeza:()=>`<path d="M-104-34C-106-124-62-162 0-162C62-162 106-124 104-34Q0-104-104-34Z" fill="#2E9E83" ${st()}/><g fill="#fff"><circle cx="-56" cy="-104" r="8"/><circle cx="-8" cy="-128" r="8"/><circle cx="44" cy="-112" r="8"/><circle cx="78" cy="-76" r="7"/></g>`},
 // Renzo: audífonos, capucha y mechón en la cara. Ya se quiere ir.
 aburrido:{piel:'#D8A077',ropa:'#8D93AD',pantalon:'#2B2F4A',zapato:'#F3F0E6',pelo:'#3A2620',
  atras:(pelo,sk)=>`<path d="M-104-20Q-150 90-92 126Q0 168 92 126Q150 90 104-20Z" fill="#767C98" ${st()}/>`+CORTO(pelo,sk),
  frente:pelo=>`<path d="M-98 26C-112-70-60-134 14-128C78-124 104-66 98 4C84-30 74-50 60-62C40-40-8-14-44-14Q-34-34-28-44C-60-28-84 0-98 26Z" fill="${pelo}" ${st(6)}/>`,
  torso:`<path d="M-62-600Q0-512 62-600L74-566Q0-470-74-566Z" fill="#767C98" ${st(6)}/><path d="M-22-528V-440M22-528V-452" stroke="#fff" stroke-width="8" stroke-linecap="round"/><path d="M-62-372H62L80-282H-80Z" fill="#767C98" ${st(7)}/><path d="M-80-592L-90-330M80-592L90-330" stroke="${K}" stroke-width="28"/><path d="M-80-592L-90-330M80-592L90-330" stroke="#F07F3C" stroke-width="16"/>`,
  cabeza:()=>`<path d="M-104 0C-118-190 118-190 104 0" fill="none" stroke="${K}" stroke-width="32"/><path d="M-104 0C-118-190 118-190 104 0" fill="none" stroke="#E5484D" stroke-width="16"/><rect x="-128" y="-22" width="38" height="76" rx="18" fill="#E5484D" ${st(7)}/><rect x="90" y="-22" width="38" height="76" rx="18" fill="#E5484D" ${st(7)}/>`},
 // Wilmer: corte cuadrado, silbato, chaleco y tablero de producción.
 encargado:{piel:'#B97F55',ropa:'#fff',pantalon:'#3B4A5A',zapato:'#1D1A22',pelo:'#17151C',
  frente:pelo=>`<path d="M-97 4L-102-92Q-100-138-58-140Q0-148 58-140Q100-138 102-92L97 4L82-58Q60-84 0-80Q-60-84-82-58Z" fill="${pelo}" ${st(6)}/>`,
  torso:`<path d="M-58-598Q-112-588-112-540L-98-236H-26V-500ZM58-598Q112-588 112-540L98-236H26V-500Z" fill="#E5672E" ${st(7)}/><path d="M-106-400H-26M26-400H106" stroke="#FFE27A" stroke-width="18"/>`+CUELLO('#fff')+`<path d="M-40-590Q-30-520-6-496M40-590Q30-520 6-496" fill="none" stroke="#2E9E83" stroke-width="8"/><circle cy="-478" r="18" fill="#DDE3EA" ${st(6)}/><path d="M0-496H30V-482H12" fill="#DDE3EA" ${st(5)}/><rect x="-48" y="-428" width="96" height="124" rx="8" fill="#A8713F" ${st(7)}/><rect x="-36" y="-412" width="72" height="96" fill="#fff" ${st(4)}/><path d="M-24-332V-350M-6-332V-366M12-332V-384" stroke="#2E9E83" stroke-width="12"/><rect x="-18" y="-438" width="36" height="18" rx="5" fill="#DDE3EA" ${st(5)}/>`,
  cara:()=>`<path d="M-26 118Q0 104 26 118Q20 142 0 142Q-20 142-26 118Z" fill="#17151C"/>`},
 // Óscar: boina, chaleco, curva y escuadra. Sus piezas calzan.
 patronista:{piel:'#D9A27A',ropa:'#F3F0E6',pantalon:'#3A2F4A',zapato:'#5B3518',pelo:'#A9ACB8',frente:CALVA,
  torso:`<path d="M-58-598Q-112-588-112-540L-98-236H98L112-540Q112-588 58-598L0-450Z" fill="#4A3B63" ${st(7)}/>`+CUELLO('#fff')+tape('M-62-598Q-84-494-70-404')+tape('M62-598Q80-532 70-440')+`<path d="M-50-276V-398L52-276Z" fill="#F2D27A" ${st(7)}/><path d="M-30-296V-346L12-296Z" fill="#4A3B63" ${st(4)}/><path d="M-50-300H-40M-50-322H-40M-50-344H-40M-50-366H-40" ${st(4)}/>`,
  cabeza:()=>`<path d="M-104-62C-150-132-70-176 10-168C96-164 150-118 104-62Q0-96-104-62Z" fill="#4A3B63" ${st()}/><path d="M6-168L14-190" ${st(12)}/><path d="M-104-62Q0-96 104-62L100-42Q0-76-100-42Z" fill="#35294A" ${st(6)}/>`,
  cara:pelo=>MOSTACHO(pelo)+`<path d="M-16 116H16L0 146Z" fill="${pelo}" ${st(5)}/>`},
 // Bruno: rulos, curitas y un molde pegado con cinta.
 practicante:{piel:'#C98A5E',ropa:'#E5484D',pantalon:'#3A62A8',zapato:'#F0B34A',pelo:'#2A1810',
  atras:(pelo,sk)=>`<g fill="${pelo}" ${st()}>${[[-96,-46],[-88,-106],[-44,-146],[12,-158],[64,-136],[98,-88],[102,-30]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="42"/>`).join('')}</g>`+CORTO(pelo,sk),
  frente:pelo=>`<g fill="${pelo}">${[[-74,-74],[-36,-98],[8,-102],[50,-92],[80,-62]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="31"/>`).join('')}</g>`,
  torso:`<path d="M-44-604Q0-552 44-604" fill="#C98A5E" ${st(6)}/><g transform="rotate(-11 0 -400)"><path d="M-70-474L-24-492Q-4-452 26-486L80-452L58-404L44-300L-10-318L-54-290L-46-396L-86-420Z" fill="#E8D3A6" ${st(7)}/><path d="M-30-448L-34-330M30-440L26-330" fill="none" stroke="#E5484D" stroke-width="6" stroke-dasharray="12 9"/><path d="M-20-414H40V-388H-20ZM-70-356L-16-372L-10-348L-64-330Z" fill="#CFE6F2" ${st(4)}/></g>`,
  cara:()=>`<g transform="translate(62 46) rotate(-28)"><rect x="-27" y="-10" width="54" height="20" rx="10" fill="#F3C98B" ${st(4)}/><path d="M-8-10V10M8-10V10" ${st(3)}/></g><g transform="translate(-52 -68) rotate(20)"><rect x="-25" y="-9" width="50" height="18" rx="9" fill="#F3C98B" ${st(4)}/></g>`},
 // Lalo: camisa floreada, lentes a la frente, auricular y canguro.
 tercerizador:{piel:'#CF9468',ropa:'#1F9FB0',pantalon:'#F3F0E6',zapato:'#7A4A2B',pelo:'#201A1C',
  frente:pelo=>`<path d="M-98 4C-108-84-66-146 0-146C66-146 108-84 98 4Q92-54 66-84Q0-106-66-84Q-92-54-98 4Z" fill="${pelo}" ${st(6)}/><path d="M-40-128Q-44-106-46-94M0-134V-102M40-128Q44-106 46-94" stroke="#fff" stroke-width="4" opacity=".35"/>`,
  torso:`<path d="M-40-604L0-484L40-604Z" fill="#CF9468" ${st(6)}/><path d="M0-484V-300" ${st(5)}/>${[[-66,-500,'#FFD98A'],[64,-470,'#F27A9B'],[-48,-404,'#F27A9B'],[50,-376,'#FFD98A']].map(([x,y,c])=>`<g fill="${c}">${[0,72,144,216,288].map(a=>`<circle cx="${x+15*Math.sin(rad(a))}" cy="${y-15*Math.cos(rad(a))}" r="11"/>`).join('')}</g><circle cx="${x}" cy="${y}" r="8" fill="#fff"/>`).join('')}`+CUELLO('#38B6C6')+`<path d="M-102-312H102V-286H-102Z" fill="${K}"/><path d="M-62-324H62Q76-250 0-246Q-76-250-62-324Z" fill="#7B4FA0" ${st(7)}/><path d="M-40-300H40" stroke="#FFE27A" stroke-width="7"/>`,
  cabeza:()=>`<path d="M-80-104H-8V-84Q-14-56-44-56Q-76-56-80-104ZM80-104H8V-84Q14-56 44-56Q76-56 80-104Z" fill="#33407A" ${st(7)}/><path d="M-8-98H8" ${st(7)}/><path d="M-64-94L-46-70M24-94L42-70" stroke="#fff" stroke-width="6" opacity=".5"/><path d="M94 14Q92 70 50 76" fill="none" ${st(7)}/><rect x="80" y="2" width="30" height="42" rx="12" fill="${K}"/><circle cx="48" cy="76" r="8" fill="${K}"/>`},
 // Gonzalo: rapado, corbata, fotocheck y tablero con check y equis.
 auditor:{piel:'#D6A27C',ropa:'#CBD8EC',pantalon:'#4A4F63',zapato:'#1D1A22',pelo:'#5A4636',
  atras:(pelo,sk)=>CORTO(sk,sk),frente:()=>`<path d="M-30-90Q0-102 32-88" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round" opacity=".5"/>`,
  torso:CUELLO('#fff')+`<path d="M-13-572H13L8-546L22-420L0-392L-22-420L-8-546Z" fill="#B3262E" ${st(6)}/><path d="M-60-600Q-66-520-64-494" fill="none" stroke="#2E9E83" stroke-width="9"/><rect x="-92" y="-496" width="56" height="70" rx="6" fill="#fff" ${st(6)}/><circle cx="-64" cy="-470" r="12" fill="#D6A27C"/><path d="M-82-440H-46" ${st(5)}/><g transform="rotate(5 20 -330)"><rect x="-40" y="-404" width="122" height="142" rx="8" fill="#33407A" ${st(7)}/><rect x="-28" y="-386" width="98" height="112" fill="#fff" ${st(4)}/><rect x="-2" y="-416" width="46" height="22" rx="6" fill="#DDE3EA" ${st(5)}/><path d="M-18-358L-10-348L4-368M-18-324L-10-314L4-334" fill="none" stroke="#1F8A5B" stroke-width="7"/><path d="M-17-302L1-286M1-302L-17-286" stroke="#E5484D" stroke-width="7"/><path d="M18-356H58M18-322H58M18-294H58" ${st(5)}/></g>`,
  cara:()=>`<path d="M-78-34H-8V16H-78ZM78-34H8V16H78ZM-8-14H8M-78-20L-94-24M78-20L94-24" fill="none" stroke="#1D1A22" stroke-width="9" stroke-linejoin="round"/>`},
 // Chela: visera verde, mandil de cuero y su cortadora.
 corte:{piel:'#A9714B',ropa:'#5E7F4E',pantalon:'#3B3A42',zapato:'#5B3518',pelo:'#8E8F9C',mujer:1,
  atras:(pelo,sk)=>`<path d="M-84-20Q-146 20-132 104Q-92 128-70 90ZM84-20Q146 20 132 104Q92 128 70 90Z" fill="${pelo}" ${st()}/>`+CORTO(pelo,sk),
  torso:MANDIL('#8A5A36','#774A2A')+`<path d="M-44-300H52V-280H-44Z" fill="#DDE3EA" ${st(6)}/><path d="M-6-300V-424H12V-300Z" fill="#fff" ${st(5)}/><rect x="-30" y="-484" width="66" height="66" rx="14" fill="#2E3D8F" ${st(7)}/><path d="M36-466Q74-462 66-414" fill="none" stroke="${K}" stroke-width="22"/><path d="M36-466Q74-462 66-414" fill="none" stroke="#E5484D" stroke-width="10"/>`,
  cabeza:()=>`<path d="M-100-56Q0-104 100-56L98-32Q0-80-98-32Z" fill="#1F6B45" ${st(6)}/><path d="M-96-50Q0-100 96-50Q136-22 124 0Q0-62-124 0Q-136-22-96-50Z" fill="#5BD08F" opacity=".82" ${st(6)}/>`},
 // Yuli: cola alta, vincha con lazo y la plancha.
 planchadora:{piel:'#DDAA82',ropa:'#FFD25E',pantalon:'#3A62A8',zapato:'#fff',pelo:'#5A2E1C',mujer:1,
  atras:(pelo,sk)=>`<path d="M20-140C70-230 176-196 160-80C154-24 178 6 192 24C130 34 100-10 102-70Q86-116 20-118Z" fill="${pelo}" ${st()}/>`+CORTO(pelo,sk),
  torso:MANDIL('#EE7FA6','#D9628C')+`<path d="M-62-300H66Q62-372-8-372H-34Q-60-352-62-300Z" fill="#fff" ${st(7)}/><path d="M-66-300H70V-282H-66Z" fill="#9FB0C8" ${st(6)}/><path d="M-32-372Q-30-416 10-412Q44-408 38-366" fill="none" stroke="${K}" stroke-width="24"/><path d="M-32-372Q-30-416 10-412Q44-408 38-366" fill="none" stroke="#2E9E83" stroke-width="11"/><path d="M-40-436q-14-16 0-32t0-32M0-436q-14-16 0-32t0-32M40-436q-14-16 0-32t0-32" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round"/>`,
  cabeza:()=>`<path d="M-98-40Q0-118 98-40L94-20Q0-92-94-20Z" fill="#fff" ${st(6)}/><path d="M50-92L30-138L70-116L104-140L90-86Z" fill="#EE7FA6" ${st(6)}/>`},
 // Meche: dos moños, lentes rojos y botones por todos lados.
 ojalera:{piel:'#B97F55',ropa:'#3F67A0',pantalon:'#2B2F4A',zapato:'#E5484D',pelo:'#17151C',mujer:1,
  atras:(pelo,sk)=>`<circle cx="-82" cy="-138" r="46" fill="${pelo}" ${st()}/><circle cx="82" cy="-138" r="46" fill="${pelo}" ${st()}/><path d="M-112-116L-60-100M112-116L60-100" stroke="${A_}" stroke-width="13"/>`+CORTO(pelo,sk),
  frente:pelo=>`<path d="M-94-10C-92-90-50-122 0-122C50-122 92-90 94-10Q76-74 0-104Q-76-74-94-10Z" fill="${pelo}"/>`,
  torso:MANDIL('#FFF3DC','#F3DFB6')+[[-26,-446,24,'#E5484D'],[34,-424,19,'#2E9E83'],[-32,-324,22,'#7B61C9'],[28,-318,26,'#F0B34A']].map(([x,y,r,c])=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" ${st(6)}/><circle cx="${x}" cy="${y}" r="${r*.66}" fill="none" ${st(2)}/>${[[-1,-1],[1,-1],[-1,1],[1,1]].map(([a,b])=>`<circle cx="${x+a*r*.24}" cy="${y+b*r*.24}" r="3.4" fill="${K}"/>`).join('')}`).join(''),
  cara:()=>ANTEOJOS('#E5484D')},
 // Nelly: trenzas, blusa bordada y su bastidor.
 bordadora:{piel:'#C68A60',ropa:'#FFF3DC',pantalon:'#8E2F4E',zapato:'#5B3518',pelo:'#2A1810',mujer:1,
  atras:(pelo,sk)=>[-1,1].map(m=>`<g fill="${pelo}" ${st(8)}>${[90,138,184,226].map((y,i)=>`<ellipse cx="${m*(106+i*5)}" cy="${y}" rx="${30-i*3}" ry="30"/>`).join('')}</g><path d="M${m*96} 252H${m*146}" stroke="#E5484D" stroke-width="16"/>`).join('')+CORTO(pelo,sk)+`<path d="M-104 0Q-124 70-92 96L-80 0ZM104 0Q124 70 92 96L80 0Z" fill="${pelo}" ${st(6)}/>`,
  frente:pelo=>`<path d="M-96 6C-98-90-50-124 0-124C50-124 98-90 96 6Q74-70 0-108Q-74-70-96 6Z" fill="${pelo}" ${st(5)}/>`,
  torso:`<path d="M-54-600Q0-540 54-600L74-574Q0-500-74-574Z" fill="#8E2F4E" ${st(6)}/><path d="M-60-566Q0-508 60-566" fill="none" stroke="#FFD25E" stroke-width="7" stroke-dasharray="3 14" stroke-linecap="round"/><circle cy="-386" r="78" fill="#fff" ${st(20)}/><circle cy="-386" r="78" fill="none" stroke="#D9A566" stroke-width="11"/><path d="M0-374Q8-346-4-326M0-346Q26-362 34-346Q18-332 0-346" fill="#2E9E83" stroke="#2E9E83" stroke-width="6"/><g fill="#E5484D">${[0,72,144,216,288].map(a=>`<circle cx="${22*Math.sin(rad(a))}" cy="${-402-22*Math.cos(rad(a))}" r="15"/>`).join('')}</g><circle cy="-402" r="12" fill="#FFD25E"/><path d="M46-352L84-306" stroke="${K}" stroke-width="7"/>`},
 // Jhoana: pelo turquesa corto, overol manchado y rasqueta.
 estampadora:{piel:'#E0AE88',ropa:'#2A2C38',pantalon:'#fff',zapato:'#F27A9B',pelo:'#22B8B0',mujer:1,
  atras:pelo=>`<path d="M0-150C104-150 140-70 132 30L138 100L84 112H-84L-138 100L-132 30C-140-70-104-150 0-150Z" fill="${pelo}" ${st()}/>`,
  frente:pelo=>`<path d="M-96 0C-104-92-56-128 6-128C72-126 104-80 96 0L74-46L50-28L30-60L-2-34L-30-62L-58-28L-76-46Z" fill="${pelo}" ${st(6)}/>`,
  torso:`<path d="M-44-604Q0-552 44-604" fill="#E0AE88" ${st(6)}/><path d="M-66-490H66L100-340V-226H-100V-340Z" fill="#fff" ${st(7)}/><path d="M-58-488L-66-596M58-488L66-596" stroke="${K}" stroke-width="28"/><path d="M-58-488L-66-596M58-488L66-596" stroke="#fff" stroke-width="16"/><path d="M-78-300q-10-34 22-32t20 30t-22 24t-20-22ZM44-452q26-10 30 14t-24 20t-6-34Z" fill="#F27A9B"/><path d="M52-292q-4-26 22-22t10 30t-32-8ZM-56-456q22-8 24 12t-22 14t-2-26Z" fill="#2E9EE0"/><path d="M-52-408H52V-376H-52Z" fill="#D9A566" ${st(7)}/><path d="M-46-376H46L38-342H-38Z" fill="#7B61C9" ${st(6)}/><path d="M-38-342Q-34-306-24-336Q-10-290 2-336Q20-316 38-342Z" fill="#F0B34A" ${st(5)}/>`,
  cara:()=>`<circle cx="68" cy="72" r="9" fill="#F27A9B"/><circle cx="50" cy="60" r="5" fill="#2E9EE0"/>`},
 // Norma: pañuelo a lunares, mandil de jebe y burbujas.
 lavandera:{piel:'#B27A52',ropa:'#6FA8DC',pantalon:'#3B4A5A',zapato:'#F2C230',pelo:'#6B6470',mujer:1,
  torso:MANDIL('#F2C230','#D9A81E')+`<g fill="#fff" ${st(5)}><circle cx="-26" cy="-446" r="22"/><circle cx="18" cy="-460" r="14"/><circle cx="34" cy="-420" r="24"/><circle cx="-6" cy="-402" r="13"/></g><path d="M-34-454q4-8 12-8M26-428q4-8 12-8" fill="none" stroke="#6FA8DC" stroke-width="5"/><path d="M-60-316H60L46-226H-46Z" fill="#2E9EE0" ${st(7)}/><path d="M-54-316q14-34 36-12t34-6t36 18Z" fill="#fff" ${st(6)}/>`,
  cabeza:()=>`<path d="M-26-140Q-84-210-30-204Q0-198 2-152Q14-206 52-196Q78-184 28-138Z" fill="#E5484D" ${st(7)}/><path d="M-102-30C-106-120-60-156 0-156C60-156 106-120 102-30Q60-84 0-92Q-60-84-102-30Z" fill="#E5484D" ${st()}/><g fill="#fff"><circle cx="-66" cy="-92" r="8"/><circle cx="-34" cy="-122" r="8"/><circle cx="8" cy="-116" r="8"/><circle cx="46" cy="-126" r="8"/><circle cx="72" cy="-88" r="8"/></g>`},
 // Tito: gorro tejido, bigotón, overol con grasa, llave y un tornillo que sobra.
 mecanico:{piel:'#BE8560',ropa:'#2F5D8A',pantalon:'#2F5D8A',zapato:'#1D1A22',pelo:'#D9DBE2',
  torso:`<path d="M0-560V-240" ${st(6)}/>`+CUELLO('#274E75')+`<path d="M22-486H86V-412H22Z" fill="#274E75" ${st(6)}/><circle cx="54" cy="-450" r="17" fill="#F0B34A" ${st(5)}/><circle cx="54" cy="-450" r="6" fill="${K}"/><path d="M-84-306q-6-30 26-28t26 28t-26 22t-26-22ZM40-332q24-6 26 14t-26 14Z" fill="#1B2438" opacity=".75"/><g transform="rotate(24 -30 -420)"><path d="M-42-454V-320H-18V-454Q4-468-2-498L-20-478H-40L-58-498Q-64-468-42-454Z" fill="#DDE3EA" ${st(7)}/><circle cx="-30" cy="-336" r="6" fill="${K}"/></g>`,
  cabeza:()=>`<circle cy="-176" r="27" fill="#fff" ${st(7)}/><path d="M-102-50C-108-130-62-164 0-164C62-164 108-130 102-50Q0-84-102-50Z" fill="#C2473D" ${st()}/><path d="M-82-116L-60-96L-38-120L-14-100L10-122L34-100L58-120L84-98" fill="none" stroke="#FFE27A" stroke-width="9"/><path d="M-106-62Q0-98 106-62V-30Q0-66-106-30Z" fill="#8E2F2A" ${st(7)}/>`,cara:MOSTACHO},
 // Taxista: gorra plana, chaleco a cuadros y fotocheck de taxi.
 taxista:{piel:'#C8956F',ropa:'#FFF3DC',pantalon:'#514538',zapato:'#3B2A24',pelo:'#423533',
  torso:`<path d="M-58-598Q-112-588-112-540L-98-236H98L112-540Q112-588 58-598L0-460Z" fill="#34323A" ${st(7)}/>`+CUELLO('#FFF3DC')+
   `<path d="M0-460V-240" fill="none" ${st(5)}/><rect x="-96" y="-388" width="192" height="32" fill="#FFD25E"/><g fill="#17151C">${[-96,-64,-32,0,32,64].map(x=>`<path d="M${x}-388h16v16h-16ZM${x+16}-372h16v16h-16Z"/>`).join('')}</g>`+
   `<rect x="15" y="-497" width="82" height="64" rx="7" fill="#fff" ${st(5)}/><rect x="47" y="-505" width="18" height="12" rx="3" fill="#A9ACB8" ${st(4)}/><text x="56" y="-469" font-family="sans-serif" font-size="26" font-weight="900" text-anchor="middle" fill="${K}">TAXI</text><circle cx="34" cy="-452" r="8" fill="#C8956F"/><path d="M49-455h30M49-446h23" ${st(3)}/>`,
  cabeza:()=>`<path d="M-103-63Q-112-106-77-128Q-32-158 40-145Q94-136 105-92L108-68Q28-85-103-63Z" fill="#584F45" ${st()}/><path d="M-48-138Q18-144 67-99" fill="none" stroke="#8D7C67" stroke-width="5" stroke-linecap="round"/><path d="M-104-65Q0-101 110-77Q130-72 123-58Q116-50 100-52Q-9-78-104-48Z" fill="#342F2C" ${st(6)}/>`,
  cara:()=>`<path d="M-83-15L-81 17M83-15L81 17" fill="none" stroke="#78665E" stroke-width="8" stroke-linecap="round"/><path d="M-70 40Q-66 55-54 61M70 40Q66 55 54 61M-15 110Q0 116 15 110" fill="none" stroke="#9C6048" stroke-width="5" stroke-linecap="round"/>`},
 // Carmen: permanente grande, aretes y rollos al hombro.
 telera:{piel:'#D39A70',ropa:'#8A3FA0',pantalon:'#33284A',zapato:'#C9A227',pelo:'#7A2E22',mujer:1,
  atras:pelo=>`<g fill="${pelo}" ${st()}>${[[-108,84],[-134,28],[-128,-38],[-98,-98],[-46,-138],[14,-150],[70,-128],[114,-82],[134,-20],[132,40],[106,90]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="46"/>`).join('')}</g><path d="M0-140C90-140 122-60 112 60H-112C-122-60-90-140 0-140Z" fill="${pelo}"/>`,
  frente:pelo=>`<g fill="${pelo}">${[[-72,-72],[-34,-98],[10,-104],[52,-92],[82,-62]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="29"/>`).join('')}</g>`,
  torso:`<path d="M-50-602Q0-500 50-602" fill="#D39A70" ${st(6)}/><g fill="#fff" ${st(3)}>${[-34,-20,0,20,34].map((x,i)=>`<circle cx="${x}" cy="${[-560,-542,-534,-542,-560][i]}" r="9"/>`).join('')}</g>${[['#E5484D',-84],['#2E9E83',-28],['#F0B34A',28]].map(([c,x],i)=>`<path d="M${x} ${-446+i%2*16}H${x+54}V-262H${x}Z" fill="${c}" ${st(7)}/><ellipse cx="${x+27}" cy="${-446+i%2*16}" rx="27" ry="12" fill="#fff" ${st(6)}/><ellipse cx="${x+27}" cy="${-446+i%2*16}" rx="9" ry="4" fill="#A8713F"/>`).join('')}<path d="M-98-300H98V-268H-98Z" fill="#5E2A70" ${st(6)}/>`,
  cara:()=>[-1,1].map(m=>`<circle cx="${m*102}" cy="76" r="20" fill="none" stroke="${K}" stroke-width="15"/><circle cx="${m*102}" cy="76" r="20" fill="none" stroke="#F2C230" stroke-width="7"/>`).join('')},
 // Luana: melena negra recta con mechón rosado, un solo hombro y su croquis.
 disenadora:{piel:'#EBC09C',ropa:'#F3F0E6',pantalon:'#17151C',zapato:'#E5336F',pelo:'#17151C',mujer:1,
  atras:pelo=>`<path d="M0-150C100-150 128-80 126 0V168H60V60H-60V168H-126V0C-128-80-100-150 0-150Z" fill="${pelo}" ${st()}/><path d="M88-10H124V164H88Z" fill="#F0488A" ${st(5)}/>`,
  frente:pelo=>`<path d="M-96 14C-104-84-60-128 0-128C60-128 104-84 96 14L88-50Q0-68-88-50Z" fill="${pelo}" ${st(5)}/>`,
  torso:`<path d="M-62-600Q0-618 60-598L112-540L-108-452L-112-540Q-112-588-62-600Z" fill="#E5336F" ${st(7)}/><path d="M-108-452L112-540" stroke="#FFD25E" stroke-width="9"/><g transform="rotate(-6 0 -350)"><rect x="-58" y="-430" width="120" height="156" rx="6" fill="#fff" ${st(7)}/><path d="M-46-430V-442M-24-430V-442M-2-430V-442M20-430V-442M42-430V-442" ${st(6)}/><circle cx="2" cy="-398" r="10" ${st(4)} fill="none"/><path d="M-12-384H16L10-350L40-290H-36L-6-350Z" fill="#F0488A" ${st(5)}/></g>`,
  cara:()=>`<path d="M-82-44L-66-30Q-10-32-10-6Q-14 28-42 28Q-74 26-74-10ZM82-44L66-30Q10-32 10-6Q14 28 42 28Q74 26 74-10Z" fill="none" stroke="#E5336F" stroke-width="8" stroke-linejoin="round"/><path d="M-10-8H10" stroke="#E5336F" stroke-width="8"/>`},
 // Gladys: visera, cola, megáfono y polos en gancho.
 jaladora:{piel:'#C08258',ropa:'#FF7A3D',pantalon:'#3A62A8',zapato:'#fff',pelo:'#C98B3A',mujer:1,
  atras:(pelo,sk)=>`<path d="M-30-120C-90-210-190-150-164-50C-156 0-176 40-186 60C-130 60-104 10-104-50Z" fill="${pelo}" ${st()}/>`+CORTO(pelo,sk),
  torso:`<path d="M-44-604Q0-552 44-604" fill="#C08258" ${st(6)}/><path d="M-108-500L108-450V-410L-106-462Z" fill="#fff" ${st(5)}/><g transform="translate(-4 -372) rotate(-10)"><path d="M-30-26L62-66V66L-30 26Z" fill="#fff" ${st(8)}/><rect x="-60" y="-26" width="34" height="52" rx="10" fill="#E5484D" ${st(7)}/><path d="M62-66V66" stroke="#E5484D" stroke-width="13" stroke-linecap="round"/><path d="M-20 30L-12 66H10L4 38" fill="#E5484D" ${st(6)}/></g><path d="M-100-276H100V-250H-100Z" fill="#33407A" ${st(5)}/>`,
  cabeza:look=>`<path d="M-100-60Q0-108 100-60L98-30Q0-76-98-30Z" fill="#F0488A" ${st(7)}/><path d="M${look>0?-60:60}-70Q${look>0?100:-100}-104 ${look>0?160:-160}-44Q${look>0?70:-70}-50 ${look>0?-50:50}-42Z" fill="#FFD25E" ${st(7)}/>`}};
function rosa(p){const{x,y,s=.74,t,mood='susto',k=0,look=.5,A,hold='',hr=0,izquierda,derecha,sostiene='',walk=0,dir=1,traje='rosa'}=p,{piel:sk,ropa:c,pantalon,zapato,pelo,mujer,atras=CORTO,frente=FLEQUILLO,torso='',cabeza=()=>'',cara=()=>''}=TRAJES[traje],br=Math.sin(t*4+1)*3,sw=Math.sin(t*2.7)*1.6+k*3;let g=`<g transform="translate(${x} ${y}) scale(${s})">${sombra(125,.28)}`+piernas(t,walk,dir,60,pantalon,zapato,'#4E2419',44,0);
 const l=brazoHasta(-84,-548,-1,A[0]+sw,A[1]+sw,izquierda),r=brazoHasta(84,-548,1,A[2]+sw,A[3]+sw,derecha);
 g+=`<g transform="translate(0 ${br})">`+brazo(-84,-548,l,46,c)+brazo(84,-548,r,46,c)+`<path d="M-58-598Q0-620 58-598Q112-588 112-540L98-236H-98L-112-540Q-112-588-58-598Z" fill="${c}" ${st()}/>`+torso;
 if(izquierda)g+=antebrazo(-84,-548,l,46,c);if(derecha)g+=antebrazo(84,-548,r,46,c);
 if(hold=='polo')g+=polo(0,-470,1.2,Math.sin(t*9)*3);
 g+=`<g transform="translate(0 ${-752-k*5}) rotate(${hr+Math.sin(t*2.6)*2+k*2})">`+atras(pelo,sk)+`<path d="M0-112C70-112 94-62 92 0C90 80 50 138 0 138C-50 138-90 80-92 0C-94-62-70-112 0-112Z" fill="${sk}" ${st()}/>`+frente(pelo);
 g+=cabeza(look);
 if(mujer)for(const m of[-1,1])g+=`<circle cx="${m*100}" cy="58" r="12" fill="${A_}" ${st(5)}/><ellipse cx="${m*60}" cy="48" rx="17" ry="10" fill="#E07A5F" opacity=".55"/>`;
 if(mood=='susto')g+=`<path d="M84-60q22 34 0 44q-22-10 0-44Z" fill="#8FD3F4" ${st(4)}/>`;
 return g+eyes(mood,t,look,0,1.3)+`<path d="M-4 10Q-16 38 4 40" fill="none" ${st(5)}/>`+cara(pelo)+mouth(mood,k,86)+'</g>'+manoAtras(l,izquierda,-1,sk,c)+manoAtras(r,derecha,1,sk,c)+pegado(sostiene,izquierda,derecha,l,r)+manoDelante(l,izquierda,-1,sk,c)+manoDelante(r,derecha,1,sk,c)+'</g></g>'}
function machine(x,y,sh,t,dx=0){const j=sh?Math.sin(t*90)*7:0;return`<g><path d="M${x-150} ${y-262}L${x-162} ${y}M${x+150} ${y-262}L${x+162} ${y}" ${st(16)}/><path d="M${x-185} ${y-292}H${x+185}V${y-262}H${x-185}Z" fill="#A8713F" ${st()}/><g transform="translate(${x+j+dx} ${y-292})"><path d="M-128 0V-34H128V0Z" fill="#DDE3EA" ${st()}/><path d="M50-34V-150H-100V-80H-62V-104H0V-34Z" fill="#fff" ${st()}/><circle cx="66" cy="-104" r="27" fill="${B}" ${st()}/><path d="M-81-80V-36" ${st(6)}/><rect x="-60" y="-196" width="30" height="42" fill="#E5484D" ${st(6)}/><rect x="-14" y="-196" width="30" height="42" fill="${A_}" ${st(6)}/></g></g>`}
function fondo(){let g=`<rect x="-600" y="-600" width="2400" height="3100" fill="#F7DDAA"/><rect x="-600" y="1330" width="2400" height="1300" fill="#C98F58"/><path d="M-600 1330H1800" ${st(10)}/>`;for(let i=0;i<7;i++)g+=`<path d="M${i*260-300} 1335L${i*420-780} 2500" stroke="#B27B48" stroke-width="6"/>`;
 g+=`<rect x="80" y="560" width="350" height="290" fill="#9FD3E8" ${st(12)}/>`;[[86,690,80,'#E9A27B'],[166,640,90,'#F3C98B'],[256,710,74,'#D98B6A'],[330,620,94,'#EBB98A']].forEach(([x,y,w,c])=>{g+=`<path d="M${x} ${y}H${x+w}V844H${x}Z" fill="${c}"/>`;for(let a=0;a<3;a++)for(let b=0;b<2;b++)g+=`<rect x="${x+12+b*(w/2-4)}" y="${y+20+a*40}" width="18" height="22" fill="#fff" opacity=".65"/>`});
 g+=`<path d="M255 560V850" ${st(9)}/><rect x="300" y="352" width="480" height="104" rx="14" fill="${B}" ${st(8)}/><text x="540" y="424" text-anchor="middle" font-size="60" font-weight="900" fill="#fff">TEXTIL ROSA</text>`;
 ['#E5484D','#2E9E83',A_,'#7B61C9','#fff'].forEach((c,i)=>{g+=`<rect x="${600+i*78}" y="${600+i%2*20}" width="58" height="${212-i%2*20}" rx="10" fill="${c}" ${st(7)}/>`});
 return g+`<path d="M570 812H1010V836H570Z" fill="#A8713F" ${st(8)}/>`}
const caja=(x,y,txt)=>`<path d="M${x-150} ${y-230}H${x+150}L${x+134} ${y}H${x-134}Z" fill="#D9A566" ${st()}/>${txt?`<text x="${x}" y="${y-95}" text-anchor="middle" font-size="42" font-weight="900" fill="${K}">RETAZOS</text>`:''}`;

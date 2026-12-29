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
 const dx=mix(base.hx,objetivo.x,objetivo.peso)-sx,dy=mix(base.hy,objetivo.y,objetivo.peso)-sy;
 const largo=Math.max(.01,Math.hypot(dx,dy)),d=cl(largo,10.1,261.9),ux=dx/largo,uy=dy/largo;
 const signo=Math.sign((base.hx-sx)*(base.ey-sy)-(base.hy-sy)*(base.ex-sx))||lado;
 const proyeccion=(136**2-126**2+d*d)/(2*d),alto=Math.sqrt(136**2-proyeccion**2)*signo;
 const ex=sx+ux*proyeccion-uy*alto,ey=sy+uy*proyeccion+ux*alto,hx=sx+d*ux,hy=sy+d*uy;
 const giro=-Math.atan2(hx-ex,hy-ey)*180/Math.PI;
 return {ex,ey,hx,hy,r:objetivo.giro===undefined?giro:mix(giro,objetivo.giro,objetivo.peso)};
}
function celularEnMano(muñeca,giro){
 const x=muñeca.hx-5,y=muñeca.hy-7;
 return `<g transform="translate(${x} ${y}) rotate(${giro})">
 <path d="M7-19Q26-28 34-9L37 23Q29 36 9 33L-1 15Z" fill="${S}" ${st(6)}/>
 ${phone(0,0,0,0,.62)}
 <path d="M29-11Q17-21 12-12Q9-6 17 2L27 8M31 16Q21 11 15 17Q13 22 25 28" fill="${S}" ${st(5)}/>
 </g>`;
}
function tio(p){const{x,y,s=.8,rot=0,t,mood='renegon',k=0,look=.5,vib=0,A,hold=0,walk=0,dir=-1,hr=0,air=0,sq=0,front=0,izquierda,derecha,celular='funda',giroCelular=5}=p,br=Math.sin(t*3.2)*3-(walk?Math.abs(Math.sin(t*15))*9:0),sw=Math.sin(t*2.3)*1.6+k*3;
 let g=`<g transform="translate(${x} ${y})">${rot||air?'':sombra(120*s*1.1,.28)}<g transform="rotate(${rot}) scale(${s*(1+sq*.12)} ${s*(1-sq*.14)})">`+piernas(t,walk,dir,58,B,A_,B,46,air);
 const l=brazoHasta(-92,-548,-1,A[0]+sw,A[1]+sw,izquierda),r=brazoHasta(92,-548,1,A[2]+(hold?0:sw),A[3]+(hold?0:sw),derecha);
 g+=`<g transform="translate(0 ${br})">`+brazo(-92,-548,l,48,B)+(front?'':brazo(92,-548,r,48,B));
 g+=`<path d="M-62-600Q0-622 62-600Q122-590 122-540L84-322H-84L-122-540Q-122-590-62-600Z" fill="${B}" ${st()}/><path d="M-87-340H87L104-206H14L0-252L-14-206H-104Z" fill="${A_}" ${st()}/>`;
 g+=`<g transform="translate(0 -465) scale(.95)"><path d="M0 82C-34 56-82 26-82-22C-82-62-30-76 0-42C30-76 82-62 82-22C82 26 34 56 0 82Z" fill="${A_}" ${st()}/>${logo(0,-8,47)}</g>`+tape('M-72-596Q-92-494-86-390')+tape('M72-596Q92-532 86-430')+`<g transform="translate(46 -556)"><circle r="17" fill="#D91E2A"/><circle r="11" fill="#fff"/><circle r="5.5" fill="#D91E2A"/></g>`;
 g+=`<g transform="translate(0 ${-782-k*5}) rotate(${hr+Math.sin(t*2.1)*1.5+(rot?0:k*2)}) scale(1.05)">${headT(t,mood,k,look,vib)}</g>`;
 if(celular==='funda')g+=phone(108,-408,-8,0,.62);
 g+=`<path d="M85-382H135V-320Q112-305 88-320Z" fill="#28316a" ${st(6)}/><path d="M91-369H129" fill="none" stroke="${A_}" stroke-width="4" stroke-dasharray="6 5"/>`;
 if(front)g+=brazo(92,-548,r,48,B);
 g+=mano(l,-1,S,A_);
 g+=celular==='mano'?celularEnMano(r,giroCelular):mano(r,1,S,A_);
 return g+'</g></g></g>'}
// Mismo esqueleto para todos los que no son el Tío; cambia el traje.
const TRAJES={rosa:{piel:'#D39A70',ropa:'#D9534A',pantalon:'#3B4A5A',zapato:'#7A3B2E',pelo:H},
 cliente:{piel:'#E3B088',ropa:'#23806B',pantalon:'#2B2F4A',zapato:'#B8324A',pelo:'#6B3A22'},
 maquinista:{piel:'#B97F55',ropa:'#F3F0E6',pantalon:'#4A6FA5',zapato:'#33384D',pelo:'#1D1A22'}};
function rosa(p){const{x,y,s=.74,t,mood='susto',k=0,look=.5,A,hold='',hr=0,izquierda,derecha,walk=0,dir=1,traje='rosa'}=p,{piel:sk,ropa:c,pantalon,zapato,pelo}=TRAJES[traje],esRosa=traje==='rosa',br=Math.sin(t*4+1)*3,sw=Math.sin(t*2.7)*1.6+k*3;let g=`<g transform="translate(${x} ${y}) scale(${s})">${sombra(125,.28)}`+piernas(t,walk,dir,60,pantalon,zapato,'#4E2419',44,0);
 const l=brazoHasta(-84,-548,-1,A[0]+sw,A[1]+sw,izquierda),r=brazoHasta(84,-548,1,A[2]+sw,A[3]+sw,derecha);
 g+=`<g transform="translate(0 ${br})">`+brazo(-84,-548,l,46,c)+brazo(84,-548,r,46,c)+`<path d="M-58-598Q0-620 58-598Q112-588 112-540L98-236H-98L-112-540Q-112-588-58-598Z" fill="${c}" ${st()}/>`+(traje==='cliente'?`<path d="M-34-602L0-470L34-602Z" fill="#fff" ${st(6)}/><path d="M-34-602L-62-520L-8-440V-240M34-602L62-520L8-440" fill="none" ${st(6)}/><path d="M-72-590L92-300" stroke="#7A4A2B" stroke-width="15"/><path d="M52-318H146V-218Q100-200 52-218Z" fill="#B9774A" ${st(7)}/><path d="M52-288H146" ${st(5)}/>`:traje==='maquinista'?`<path d="M-40-604Q0-556 40-604" fill="#B97F55" ${st(6)}/><path d="M18-500H72V-436Q45-420 18-436Z" fill="none" ${st(5)}/>`+tape('M-62-598Q-84-494-78-390')+tape('M62-598Q80-532 76-430'):`<path d="M-62-500H62L84-190H-84Z" fill="#FFF3DC" ${st(7)}/><path d="M-62-500L-46-600M62-500L46-600" ${st(8)}/><path d="M-40-370H40V-310Q0-284-40-310Z" fill="none" stroke="${A_}" stroke-width="6" stroke-dasharray="12 8"/>`);
 if(hold=='polo')g+=polo(0,-470,1.2,Math.sin(t*9)*3);
 g+=`<g transform="translate(0 ${-752-k*5}) rotate(${hr+Math.sin(t*2.6)*2+k*2})">`+(esRosa?`<circle cy="-170" r="56" fill="${H}" ${st()}/><path d="M0-152C100-152 128-70 118 30C112 92 96 110 82 118H-82C-96 110-112 92-118 30C-128-70-100-152 0-152Z" fill="${H}" ${st()}/>`:traje==='cliente'?`<path d="M0-152C104-152 136-66 130 50C128 130 122 176 104 196H-104C-122 176-128 130-130 50C-136-66-104-152 0-152Z" fill="${pelo}" ${st()}/>`:`<path d="M0-130C78-130 108-70 104 6H-104C-108-70-78-130 0-130Z" fill="${pelo}" ${st()}/><circle cx="-94" cy="22" r="20" fill="${sk}" ${st(7)}/><circle cx="94" cy="22" r="20" fill="${sk}" ${st(7)}/>`)+`<path d="M0-112C70-112 94-62 92 0C90 80 50 138 0 138C-50 138-90 80-92 0C-94-62-70-112 0-112Z" fill="${sk}" ${st()}/><path d="M-94-10C-92-90-50-122 10-122C70-120 92-70 94-10C76-50 50-76 10-86C-30-76-74-54-94-10Z" fill="${pelo}"/>`;
 // Lentes sobre el pelo para la clienta; gorra para el maquinista.
 if(traje==='cliente')g+=`<path d="M-74-112Q-40-150-6-118Q34-150 72-112Q66-76 36-82Q10-84 4-104H-6Q-14-82-40-82Q-70-78-74-112Z" fill="#20264D" ${st(6)}/>`;
 if(traje==='maquinista')g+=`<path d="M-100-40C-104-122-62-158 0-158C62-158 104-122 100-40Q0-74-100-40Z" fill="${A_}" ${st()}/><path d="M${look>0?-20:20}-62Q${look>0?90:-90}-84 ${look>0?152:-152}-34Q${look>0?70:-70}-44 ${look>0?-20:20}-36Z" fill="#D9902B" ${st(7)}/>`+logo(0,-112,30);
 if(traje!=='maquinista')for(const m of[-1,1])g+=`<circle cx="${m*100}" cy="58" r="12" fill="${A_}" ${st(5)}/><ellipse cx="${m*60}" cy="48" rx="17" ry="10" fill="#E07A5F" opacity=".55"/>`;
 if(mood=='susto')g+=`<path d="M84-60q22 34 0 44q-22-10 0-44Z" fill="#8FD3F4" ${st(4)}/>`;
 return g+eyes(mood,t,look,0,1.3)+`<path d="M-4 10Q-16 38 4 40" fill="none" ${st(5)}/>`+(traje==='maquinista'?`<path d="M-40 66Q-20 46 0 58Q20 46 40 66Q20 70 0 66Q-20 70-40 66Z" fill="${pelo}"/>`:'')+mouth(mood,k,86)+'</g>'+mano(l,-1,sk,c)+mano(r,1,sk,c)+'</g></g>'}
function machine(x,y,sh,t){const j=sh?Math.sin(t*90)*7:0;return`<g><path d="M${x-150} ${y-262}L${x-162} ${y}M${x+150} ${y-262}L${x+162} ${y}" ${st(16)}/><path d="M${x-185} ${y-292}H${x+185}V${y-262}H${x-185}Z" fill="#A8713F" ${st()}/><g transform="translate(${x+j} ${y-292})"><path d="M-128 0V-34H128V0Z" fill="#DDE3EA" ${st()}/><path d="M50-34V-150H-100V-80H-62V-104H0V-34Z" fill="#fff" ${st()}/><circle cx="66" cy="-104" r="27" fill="${B}" ${st()}/><path d="M-81-80V-36" ${st(6)}/><rect x="-60" y="-196" width="30" height="42" fill="#E5484D" ${st(6)}/><rect x="-14" y="-196" width="30" height="42" fill="${A_}" ${st(6)}/></g></g>`}
function fondo(){let g=`<rect x="-600" y="-600" width="2400" height="3100" fill="#F7DDAA"/><rect x="-600" y="1330" width="2400" height="1300" fill="#C98F58"/><path d="M-600 1330H1800" ${st(10)}/>`;for(let i=0;i<7;i++)g+=`<path d="M${i*260-300} 1335L${i*420-780} 2500" stroke="#B27B48" stroke-width="6"/>`;
 g+=`<rect x="80" y="560" width="350" height="290" fill="#9FD3E8" ${st(12)}/>`;[[86,690,80,'#E9A27B'],[166,640,90,'#F3C98B'],[256,710,74,'#D98B6A'],[330,620,94,'#EBB98A']].forEach(([x,y,w,c])=>{g+=`<path d="M${x} ${y}H${x+w}V844H${x}Z" fill="${c}"/>`;for(let a=0;a<3;a++)for(let b=0;b<2;b++)g+=`<rect x="${x+12+b*(w/2-4)}" y="${y+20+a*40}" width="18" height="22" fill="#fff" opacity=".65"/>`});
 g+=`<path d="M255 560V850" ${st(9)}/><rect x="300" y="352" width="480" height="104" rx="14" fill="${B}" ${st(8)}/><text x="540" y="424" text-anchor="middle" font-size="60" font-weight="900" fill="#fff">TEXTIL ROSA</text>`;
 ['#E5484D','#2E9E83',A_,'#7B61C9','#fff'].forEach((c,i)=>{g+=`<rect x="${600+i*78}" y="${600+i%2*20}" width="58" height="${212-i%2*20}" rx="10" fill="${c}" ${st(7)}/>`});
 return g+`<path d="M570 812H1010V836H570Z" fill="#A8713F" ${st(8)}/>`}
const caja=(x,y,txt)=>`<path d="M${x-150} ${y-230}H${x+150}L${x+134} ${y}H${x-134}Z" fill="#D9A566" ${st()}/>${txt?`<text x="${x}" y="${y-95}" text-anchor="middle" font-size="42" font-weight="900" fill="${K}">RETAZOS</text>`:''}`;

// Escenarios. El piso está en y=1330 y el gancho ocupa hasta y=440: arriba va siempre despejado.
const letrero=(x,y,w,h,c,s,n,f='#fff')=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="12" fill="${c}" ${st(8)}/>${texto(x+w/2,y+h/2+n*.36,s,n,f,w-28)}`;
const toldo=(x,y,w,c,n=6)=>{const p=w/n;let g='';for(let i=0;i<n;i++)g+=`<path d="M${x+i*p} ${y}H${x+(i+1)*p}V${y+66}Q${x+(i+.5)*p} ${y+100} ${x+i*p} ${y+66}Z" fill="${i%2?'#fff':c}" ${st(6)}/>`;return g};
const rollo=(x,y,h,c)=>`<rect x="${x}" y="${y-h}" width="54" height="${h}" rx="10" fill="${c}" ${st(7)}/><ellipse cx="${x+27}" cy="${y-h+4}" rx="26" ry="12" fill="#fff" ${st(5)}/><circle cx="${x+27}" cy="${y-h+4}" r="5" fill="${K}"/>`;
const gente=(x,y,s,c)=>`<g transform="translate(${x} ${y}) scale(${s})" opacity=".6"><path d="M-48 0V-190Q-48-250 0-250Q48-250 48-190V0Z" fill="${c}"/><circle cy="-300" r="42" fill="${c}"/></g>`;
const percha=(x,y,c)=>`<path d="M${x} ${y}V${y+20}L${x-46} ${y+46}M${x} ${y+20}L${x+46} ${y+46}" fill="none" ${st(6)}/><path d="M${x-40} ${y+40}L${x-76} ${y+82}L${x-52} ${y+104}L${x-42} ${y+94}V${y+186}H${x+42}V${y+94}L${x+52} ${y+104}L${x+76} ${y+82}L${x+40} ${y+40}Q${x} ${y+64} ${x-40} ${y+40}Z" fill="${c}" ${st(7)}/>`;

function gamarra(t){
 let g=`<rect x="-600" y="-600" width="2400" height="2000" fill="#BFE4F2"/><circle cx="985" cy="105" r="62" fill="#FFE08A"/>`;
 // Tres galerías seguidas, con sus ventanas y carteles inventados.
 [[-10,590,356,'#F2B78C','GALERÍA EL HILO','#9D2529'],[346,560,388,'#F7DDAA','TELAS Y MÁS',B],[734,605,356,'#E99A86','BOTONES','#237A64']].forEach(([x,y,w,c,s,f])=>{
  g+=`<rect x="${x}" y="${y}" width="${w}" height="${1340-y}" fill="${c}" ${st(9)}/>`;
  for(let i=0;i<4;i++)g+=`<rect x="${x+28+i*(w-40)/4}" y="${y+130}" width="${(w-40)/4-18}" height="96" fill="#8CC4DB" ${st(6)}/>`;
  g+=letrero(x+24,y+24,w-48,82,f,s,44)});
 [[-40,'#D9534A'],[380,B],[780,'#2E9E83']].forEach(([x,c])=>g+=`<rect x="${x}" y="930" width="330" height="410" fill="#5A4636" ${st(8)}/>`+toldo(x-14,880,358,c));
 g+=percha(40,985,'#F0B24A')+percha(150,985,'#fff')+percha(245,985,'#7B61C9');
 g+=`<rect x="-600" y="1330" width="2400" height="1300" fill="#CFC6B6"/><path d="M-600 1330H1800" ${st(10)}/>`;
 for(let i=0;i<6;i++)g+=`<path d="M${i*250-150} 1335L${i*420-560} 2500" stroke="#B5AA97" stroke-width="6"/>`;
 g+=`<path d="M-600 1560H1800" stroke="#B5AA97" stroke-width="6"/>`;
 const v=(t*42)%1500;g+=gente(1240-v,1345,.8,'#6E7391')+gente(v-160,1350,.88,'#8A6A5C');
 ['#E5484D','#F0B24A','#2E9E83','#7B61C9','#F3EDE0'].forEach((c,i)=>g+=rollo(405+i*58,1345,250-i%2*36,c));
 // Banderines entre galerías
 g+=`<path d="M-20 462Q540 590 1100 462" fill="none" ${st(4)}/>`;for(let i=1;i<14;i++){const k=i/14,x=-20+1120*k,y=462+256*k*(1-k);g+=`<path d="M${x-22} ${y}H${x+22}L${x} ${y+42+Math.sin(t*4+i)*4}Z" fill="${['#E5484D','#fff'][i%2]}" ${st(4)}/>`}
 return g}

// La misma calle con cielo cerrado. El agua va aparte, delante de los personajes: motor.js la pinta al final.
const gotas=(t,n,o)=>Array.from({length:n},(_,i)=>{const x=(i*197)%1400-100,y=(i*331+t*1500)%1900-100;return`<path d="M${x} ${y}l-14 62" stroke="#EAF6FF" stroke-width="6" stroke-linecap="round" opacity="${o}"/>`}).join('');
function lluvia(t){return gamarra(t).replace('#BFE4F2','#8C9BAC').replace('fill="#FFE08A"','fill="#A9B5C2"')+`<rect x="-600" y="-600" width="2400" height="3200" fill="#2B3A55" opacity=".22"/>`+gotas(t,46,.65)}
function agua(t){const ola=(y,a)=>{let d=`M-600 ${y}`;for(let x=-600;x<1800;x+=120)d+=`q30 ${-a} 60 0t60 0`;return d+'V2700H-600Z'};
 return`<g transform="translate(${Math.sin(t*1.4)*30} 0)"><path d="${ola(1405,14)}" fill="#A98C68" opacity=".82"/><path d="${ola(1405,14).split('V')[0]}" fill="none" stroke="#fff" stroke-width="8" opacity=".75"/>`
  +[0,1,2,3].map(i=>`<path d="M${i*310-40+Math.sin(t*2+i)*24} ${1470+i%2*56}q55-16 110 0" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" opacity=".55"/>`).join('')+'</g>'+gotas(t+.5,16,.5)}

function galeria(t){
 let g=`<rect x="-600" y="-600" width="2400" height="2000" fill="#F3E7D3"/>`;
 for(let i=0;i<3;i++)g+=`<path d="M${60+i*370} 462H${300+i*370}" stroke="#fff" stroke-width="22" stroke-linecap="round"/><path d="M${60+i*370} 476H${300+i*370}" ${st(4)}/>`;
 [[-60,'#7B61C9','STAND 114'],[390,B,'STAND 115'],[840,'#C8553D','STAND 116']].forEach(([x,c,s],k)=>{
  g+=`<rect x="${x}" y="540" width="420" height="800" fill="#fff" ${st(9)}/><rect x="${x+16}" y="640" width="388" height="690" fill="#EAD9BE"/>`+letrero(x+10,520,400,92,c,s,50);
  g+=`<path d="M${x+30} 690H${x+390}" ${st(10)}/>`;
  ['#F0B24A','#E5484D','#2E9E83'].forEach((q,i)=>g+=percha(x+90+i*120,692,['#F0B24A','#E5484D','#2E9E83','#4C8FD6','#fff'][(i+k*2)%5]));
  g+=`<path d="M${x+30} 950H${x+390}V976H${x+30}Z" fill="#A8713F" ${st(7)}/>`;
  for(let i=0;i<5;i++)g+=`<rect x="${x+44+i*68}" y="${904-i%2*18}" width="56" height="${46+i%2*18}" rx="6" fill="${['#8FB6E8','#F0B24A','#fff','#E08A7A','#9CCFB5'][(i+k)%5]}" ${st(5)}/>`;
  g+=`<path d="M${x+10} 1130H${x+410}V1335H${x+10}Z" fill="${c}" ${st(8)}/><path d="M${x} 1106H${x+420}V1134H${x}Z" fill="#fff" ${st(8)}/>`});
 g+=`<rect x="-600" y="1330" width="2400" height="1300" fill="#E4DCCB"/><path d="M-600 1330H1800" ${st(10)}/>`;
 for(let i=0;i<8;i++)g+=`<path d="M${i*230-260} 1335L${i*430-960} 2500" stroke="#CBBFA8" stroke-width="6"/>`;
 [1420,1560].forEach(y=>g+=`<path d="M-600 ${y}H1800" stroke="#CBBFA8" stroke-width="6"/>`);
 return g}

function cliente(){
 let g=`<rect x="-600" y="-600" width="2400" height="2000" fill="#F6D9D0"/><rect x="-600" y="1040" width="2400" height="300" fill="#EBC3B8"/><path d="M-600 1040H1800" ${st(6)}/>`;
 g+=letrero(280,470,520,112,'#fff','VALERIA MODA',52,K);
 // Perchero a la izquierda y cuaderno de ideas a la derecha
 g+=`<path d="M40 690H400M58 690V1330M382 690V1330M20 1330H96M344 1330H420" fill="none" ${st(13)}/>`;
 ['#2E9E83','#F0B24A','#fff'].forEach((c,i)=>g+=percha(112+i*108,692,c));
 g+=`<rect x="640" y="650" width="380" height="290" rx="8" fill="#D8A36B" ${st(9)}/>`;
 [[664,676,'#fff'],[790,690,'#CFE3F7'],[908,674,'#FFF3DC'],[676,806,'#F9D5D0'],[800,820,'#fff'],[914,800,'#D5EBDD']].forEach(([x,y,c],i)=>g+=`<rect x="${x}" y="${y}" width="92" height="104" fill="${c}" ${st(4)}/><circle cx="${x+46}" cy="${y+8}" r="7" fill="#E5484D"/><path d="M${x+20} ${y+40+i%2*8}H${x+72}M${x+20} ${y+62}H${x+60}" stroke="#8A8FA6" stroke-width="6" stroke-linecap="round"/>`);
 g+=`<rect x="-600" y="1330" width="2400" height="1300" fill="#B98A64"/><path d="M-600 1330H1800" ${st(10)}/>`;
 for(let i=0;i<7;i++)g+=`<path d="M${i*260-300} 1335L${i*420-780} 2500" stroke="#A37550" stroke-width="6"/>`;
 return g}

const TALLER=fondo().replace('y="352"','y="444"').replace('y="424"','y="516"');
// El taxi mira a la izquierda: así se ve el lado del chofer. Él va sentado en su ventana (chofer) y quien paga, afuera a la derecha.
const VENTANA='M92 1052L190 808H548V1052Z',CHOFER={x:285,y:1392,s:.66},vibraTaxi=t=>Math.sin(t*22)*2;
function taxi(t){
 const rueda=x=>`<circle cx="${x}" cy="1392" r="84" fill="${K}"/><circle cx="${x}" cy="1392" r="42" fill="#D5DAE2" ${st(7)}/>`;
 return gamarra(t)+`<ellipse cx="520" cy="1470" rx="620" ry="26" fill="#000" opacity=".2"/><g transform="translate(0 ${vibraTaxi(t)})">`
  +`<path d="M-30 1400V1120L48 1072L150 800Q164 766 205 766H880Q922 766 940 802L1036 1062L1110 1086V1400Z" fill="#FFC91F" ${st(11)}/>`
  +`<path d="${VENTANA}" fill="#46536F" ${st(8)}/><path d="M165 1052V905Q165 872 200 872H330Q365 872 365 905V1052Z" fill="#2F3950"/><path d="M590 808H868L958 1052H590Z" fill="#BFE4F2" ${st(8)}/>`
  +`<path d="M569 770V1390M100 1072V1290M100 1072H1036" fill="none" ${st(6)}/>`
  +Array.from({length:23},(_,i)=>`<rect x="${-24+i*50}" y="${1140+i%2*24}" width="50" height="24" fill="${K}"/>`).join('')
  +`<rect x="462" y="1090" width="76" height="20" rx="10" fill="${K}"/><rect x="612" y="1090" width="76" height="20" rx="10" fill="${K}"/>`
  +letrero(205,682,210,84,'#fff','TAXI',60,K)+texto(330,1300,'TAXI',84,K)+`</g>`+rueda(24)+rueda(930)}
// El chofer se recorta con su ventana, menos lo que saca por ella (celular, polo); el timón y el borde de la puerta quedan delante.
const enTaxi=(cuerpo,t)=>`<g transform="translate(0 ${vibraTaxi(t)})"><clipPath id="ventana-taxi"><path d="${VENTANA}M430 500H760V1056H430Z"/></clipPath><g clip-path="url(#ventana-taxi)">${cuerpo}<ellipse cx="140" cy="1040" rx="26" ry="78" fill="none" ${st(15)} transform="rotate(18 140 1040)"/></g><path d="M92 1052L190 808H430" fill="none" ${st(8)}/><path d="M84 1056H552" ${st(16)}/></g>`;
const LUGARES={taller:()=>TALLER,gamarra,galeria,cliente,lluvia,taxi};

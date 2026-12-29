// Versiones B y C del elenco nuevo; la A es la de motor/personajes.js. Para usar otra: Object.assign sobre TRAJES.
const GORRO=(c,c2)=>`<path d="M-100-44C-104-126-62-160 0-160C62-160 104-126 100-44Q0-78-100-44Z" fill="${c}" ${st()}/><path d="M-100-44Q0-78 100-44V-18Q0-54-100-18Z" fill="${c2}" ${st(6)}/>`;
const RULOS=pelo=>`<g fill="${pelo}" ${st()}>`+[[-96,-20],[-112,40],[96,-20],[112,40],[-70,-92],[70,-92],[-24,-132],[30,-132],[-100,96],[100,96]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="46"/>`).join('')+'</g>';
const ANTIPARRAS=`<path d="M-96-72H96" ${st(18)}/><rect x="-74" y="-104" width="64" height="48" rx="20" fill="#8BD8E8" ${st(8)}/><rect x="10" y="-104" width="64" height="48" rx="20" fill="#8BD8E8" ${st(8)}/>`;
const v=(q,x)=>({...TRAJES[q],...x});
const OPCIONES={
B:{ // caricatura fuerte: silueta y colores exagerados
 todista:v('todista',{ropa:'#C8443A',torso:PANZA('#C8443A')+`<path d="M-58-598L-70-240M58-598L70-240" stroke="${K}" stroke-width="30"/><path d="M-58-598L-70-240M58-598L70-240" stroke="${A}" stroke-width="18"/><path d="M-34-470L34-360M34-470L-34-360" stroke="#DDE3EA" stroke-width="22" stroke-linecap="round"/>`,cabeza:()=>`<path d="M-104-52Q-116-150 0-150Q124-150 116-52Q0-88-104-52Z" fill="#4A4A55" ${st()}/>`}),
 habilitador:v('habilitador',{ropa:'#F2C230',torso:`<path d="M-60-600Q0-520 60-600L44-556Q0-500-44-556Z" fill="#D9A21B" ${st(6)}/><path d="M-16-548V-470M16-548V-470" stroke="#fff" stroke-width="8"/><path d="M-70-380H70L88-270H-88Z" fill="#D9A21B" ${st(7)}/>`,atras:RULOS,cabeza:()=>`<path d="M-104 10C-120-150 120-150 104 10" fill="none" stroke="${K}" stroke-width="26"/><path d="M-104 10C-120-150 120-150 104 10" fill="none" stroke="#E5484D" stroke-width="13"/><circle cx="-104" cy="24" r="30" fill="#E5484D" ${st()}/><circle cx="104" cy="24" r="30" fill="#E5484D" ${st()}/>`}),
 ronoso:v('ronoso',{ropa:'#5C7A3A',torso:PANZA('#5C7A3A')+`<path d="M-90-520H90M-108-440H108M-112-360H112M-60-590V-240M0-540V-240M60-590V-240" stroke="#E3D9A0" stroke-width="7"/><path d="M-94-330V-400L-74-384L-58-408L-42-330ZM42-330L52-404L70-386L92-402V-330Z" fill="#8BE28B" ${st(5)}/><path d="M-100-330H-36V-264H-96ZM36-330H100V-264H40Z" fill="#46602B" ${st(6)}/>`,cabeza:()=>ALA('#8A5A36','#3A2A22'),frente:CALVA}),
 vip:v('vip',{ropa:'#1D1A22',torso:`<path d="M-54-612Q0-590 54-612L84-540L20-300L-24-310L-6-500L-84-540Z" fill="${A}" ${st(7)}/>`,cara:pelo=>BARBA(pelo)+`<circle cx="40" cy="-8" r="40" fill="none" stroke="#F2C230" stroke-width="10"/><path d="M78 6Q104 70 84 140" fill="none" stroke="#F2C230" stroke-width="6"/>`}),
 remallador:v('remallador',{ropa:'#E5484D',torso:`<path d="M-44-604Q0-540 44-604" fill="#A9714B" ${st(6)}/><text y="-370" text-anchor="middle" font-size="150" font-weight="900" fill="#fff" ${st(5)}>1</text>`+CONO(-76,-268,'#8BE28B')+CONO(76,-268,A),cabeza:()=>ANTIPARRAS}),
 rectista:v('rectista',{ropa:'#3B4A5A',torso:`<path d="M-92-560L96-300L74-284L-112-540Z" fill="#F2D27A" ${st(6)}/><path d="M-70-530l14-10M-50-502l14-10M-30-474l14-10M-10-446l14-10M10-418l14-10M30-390l14-10M50-362l14-10" ${st(4)}/><path d="M-46-600L0-572L46-600V-540L0-566L-46-540Z" fill="#E5484D" ${st(6)}/>`,cabeza:()=>'',cara:pelo=>ANTEOJOS(K)+MOSTACHO(pelo)}),
 jornalero:v('jornalero',{ropa:'#2E9E83',torso:PANZA('#2E9E83')+`<g fill="#FFE08A" ${st(4)}>`+[[-64,-520],[50,-540],[-10,-440],[70,-400],[-70,-370],[10,-310]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="21"/>`).join('')+'</g>',cabeza:()=>ALA('#F2D27A','#E5484D')}),
 jornalera:v('jornalera',{atras:RULOS,cabeza:()=>'',cara:()=>ANTEOJOS('#E5484D')})},
C:{ // uniforme ChambaTex: mandil azul para el taller; clientes de calle
 todista:v('todista',{torso:PANZA('#E9E2CF')+MANDIL(B,A),cabeza:()=>''}),
 habilitador:v('habilitador',{ropa:'#F3F0E6',torso:MANDIL(B,A),cabeza:look=>GORRA(look,B,'#22306f')}),
 ronoso:v('ronoso',{ropa:'#8D8F99',torso:PANZA('#8D8F99')+CUELLO('#fff')}),
 vip:v('vip',{cara:BARBA}),
 remallador:v('remallador',{ropa:'#F3F0E6',torso:MANDIL(B,A),cabeza:()=>GORRO(B,A)}),
 rectista:v('rectista',{torso:MANDIL(B,A),cabeza:()=>''}),
 jornalero:v('jornalero',{ropa:'#F3F0E6',torso:MANDIL(B,A),cabeza:()=>GORRO('#F3F0E6',B)}),
 jornalera:v('jornalera',{ropa:'#F3F0E6',torso:MANDIL(B,A)})}};

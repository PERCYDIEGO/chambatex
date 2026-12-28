const {motivos: M, pistas: V, fps: FPS} = MONTAJE;
const ver = id => document.getElementById(id);
const escena = ver('episodio');
const tl = gsap.timeline({paused: true});
escena.dataset.duration = M.fin;
ver('mezcla').dataset.duration = M.fin;
window.__timelines = {'tio-chambatex-ep2': tl};

tl.from('#gancho', {opacity: 0, y: 43, duration: .46, ease: 'back.out(1.3)'}, 1.64);
tl.from('#serie', {opacity: 0, x: -29, duration: .33, ease: 'power3.out'}, 3.05);
tl.from('#entrega', {opacity: 0, x: 28, scale: .91, duration: .41, ease: 'circ.out'}, 3.28);
tl.from('#firma', {opacity: 0, y: 19, duration: .45, ease: 'power2.out'}, 3.2);

tl.from('#busqueda', {clipPath: 'circle(0% at 82% 69%)', duration: .49, ease: 'power2.inOut'}, M.celular);
tl.from('#paso-celular', {opacity: 0, x: -43, duration: .36, ease: 'power3.out'}, M.celular + .20);
tl.from('#titulo-celular', {opacity: 0, y: 26, duration: .37, ease: 'sine.out'}, M.celular + .23);
tl.from('#telefono', {y: 55, scale: .94, duration: .52, ease: 'back.out(1.07)'}, M.celular + .14);
tl.from('#simulacion', {opacity: 0, y: 16, duration: .26, ease: 'circ.out'}, M.celular + .42);
tl.from('#ficha', {opacity: 0, y: 32, duration: .33, ease: 'power3.out'}, M.ficha);
tl.from('#chat', {x: 608, duration: .25, ease: 'power2.out'}, M.chat);
tl.from('#chat-envio', {opacity: 0, scale: .91, x: 19, duration: .24, ease: 'back.out(1.25)'}, M.envio);
tl.from('#chat-respuesta', {opacity: 0, y: 20, duration: .32, ease: 'power2.out'}, M.mensaje);

tl.from('#regreso', {clipPath: 'circle(0% at 53% 54%)', duration: .44, ease: 'power2.inOut'}, M.regreso);
tl.from('#respuesta-taller', {opacity: 0, y: -32, duration: .43, ease: 'back.out(1.22)'}, M.regreso + .19);
tl.from('#cierre', {clipPath: 'circle(0% at 50% 47%)', duration: .45, ease: 'power2.inOut'}, M.outro);
tl.from('#marca-final', {opacity: 0, scale: .82, duration: .42, ease: 'back.out(1.26)'}, M.outro + .19);
tl.from('#marca-nombre', {opacity: 0, y: -20, duration: .37, ease: 'circ.out'}, M.outro + .26);
tl.from('#eslogan', {opacity: 0, y: 32, duration: .42, ease: 'power3.out'}, M.outro + .40);
tl.from('#web', {opacity: 0, scale: .95, duration: .37, ease: 'sine.out'}, M.outro + .77);
tl.from('#pregunta', {opacity: 0, y: 20, duration: .31, ease: 'power2.out'}, M.outro + 1.27);
tl.from('#intriga', {clipPath: 'circle(0% at 63% 68%)', duration: .39, ease: 'power2.inOut'}, M.pista);
tl.from('#pregunta-foto', {opacity: 0, y: -27, duration: .36, ease: 'back.out(1.20)'}, M.pista + .39);
tl.from('#proximo', {opacity: 0, y: 19, duration: .24, ease: 'sine.out'}, M.pista + .65);

const fondoFijo = fondo().replace('y="352"', 'y="444"').replace('y="424"', 'y="516"');
const subtitulos = ver('subtitulos');
const textoSub = document.createElement('span');
subtitulos.append(textoSub);
ver('arte-ficha').innerHTML = machine(250, 303, 0, 0);

function voz(t, nombre) {
  for (const item of Object.values(V)) {
    if (item.voz !== nombre || t < item.inicio || t >= item.fin) continue;
    return item.envolvente[Math.floor((t - item.inicio) * FPS)] || 0;
  }
  return 0;
}

function encuadrar(arte, centroX, centroY, zoom) {
  return `<g transform="translate(540 960) scale(${zoom}) translate(${-centroX} ${-centroY})">${arte}</g>`;
}

function telas() {
  return `<g transform="translate(939 1394)">
  <path d="M-59 40V-94Q-59-125-20-125T19-94V40Z" fill="#28666c" ${st(7)}/>
  <ellipse cx="-20" cy="-96" rx="38" ry="21" fill="#72a8a1" ${st(7)}/>
  <ellipse cx="-20" cy="-96" rx="13" ry="7" fill="#1d5256" ${st(4)}/>
  <path d="M-6 55V-58Q-6-85 30-85T67-58V55Z" fill="#aa4c40" ${st(7)}/>
  <ellipse cx="30" cy="-58" rx="36" ry="20" fill="#df8763" ${st(7)}/>
  <ellipse cx="30" cy="-58" rx="12" ry="7" fill="#783632" ${st(4)}/>
  </g>`;
}

function foto(x, y, giro) {
  return `<g transform="translate(${x} ${y}) rotate(${giro})">
  <rect x="-79" y="-104" width="158" height="208" rx="13" fill="#fdf1d9" ${st(7)}/>
  <rect x="-66" y="-90" width="132" height="133" rx="6" fill="#a29b7e"/>
  <path d="M-64 40V-22l56-41 53 36v67Z" fill="#665b48"/>
  <path d="M-49 36V-10h42v46m17-2V-9h21v43" fill="none" stroke="#f4d49b" stroke-width="8"/>
  <circle cx="48" cy="-66" r="12" fill="#e8c67e"/>
  <path d="M-58 66H57M-49 82H14" stroke="#8a7055" stroke-width="8" stroke-linecap="round"/>
  </g>`;
}

function dibujoTaller(t, feliz=false, pista=false) {
  const kr = voz(t, 'rosa'), kt = voz(t, 'tio');
  const vuelo = cl((t-M.salto)/(M.aterrizaje-M.salto));
  const suave = pr(t, M.salto, M.aterrizaje);
  const salto = Math.sin(Math.PI * vuelo) * 149;
  const aterrizaje = Math.sin(Math.PI * cl((t-M.aterrizaje)/.23)) * .15;
  const tocar = pr(t, M.intento, M.intento+.62) * (1-pr(t, M.clac+.10, M.clac+.43));
  const motor = t < M.averia || (t > M.intento+.57 && t < M.clac);
  const rueda = motor ? Math.sin(t*90)*7 : 0;
  const manoFunda = pr(t, M.bolsillo, M.agarre);
  const sacar = pr(t, M.agarre, M.agarre+.59);
  const acercar = pr(t, M.intento-.12, M.intento+.50) * (1-pr(t, M.clac+.15, M.clac+.74));
  const xTio = mix(957, 814, suave) - acercar*27;
  const yTio = 1463 - salto;
  const sTio = .81;
  const respira = Math.sin(t*3.2)*3;
  const izquierda = {x: (643+rueda-xTio)/sTio, y:(1074-yTio)/sTio-respira, peso:tocar, giro:90};
  const derecha = t < M.bolsillo ? undefined : {
    x: mix(113, 185, sacar), y: mix(-401, -583, sacar), peso: manoFunda, giro:mix(2,-19,sacar),
  };
  const rosaP = feliz ? [[0,'ruego'],[V.respuesta.fin+.12,'viva']] : [
    [0,'libre'],[M.averia,'panico'],[2.40,'libre'],[4.13,'ruego'],[9.38,'cadera'],
    [M.intento,'asombro'],[M.clac+.46,'cadera'],[M.agarre+.46,'ruego'],
  ];
  const poseTio = feliz ? [[0,'libre'],[V.celebra.inicio+.18,'muestra']] : [
    [0,'libre'],[M.salto+.08,'triunfo'],[M.aterrizaje,'asombro'],[M.aterrizaje+.39,'cadera'],
    [M.intento-.18,'libre'],[M.clac+.43,'libre'],
  ];
  let g = fondoFijo;
  g += machine(545,1465,motor,t);
  g += polo(466, 1162, .38, -8);
  const manoTela={x:(414-239)/.83,y:(1152-1472)/.83-Math.sin(t*4+1)*3,
    peso:1-pr(t,M.averia,M.averia+.24),giro:-60};
  g += rosa({x:239,y:1472,s:.83,t,k:kr,look:t<M.salto?.83:1.18,mood:feliz?'feliz':t<M.averia?'neutra':'susto',
    A:pose(PR,t,rosaP,.42), derecha:manoTela});
  if (t>=M.salto-.23 || feliz || pista) {
    const poseA=pose({...PT,asombro:[108,161,108,161]},t,poseTio,.35);
    g += tio({x:xTio,y:yTio,s:sTio,t,k:kt,look:-1,mood:feliz?'feliz':t<M.clac?'heroe':'renegon',
      A:poseA, rot:salto*.023, air:salto>3, sq:aterrizaje, izquierda, derecha,
      celular:t>=M.agarre?'mano':'funda', giroCelular:mix(-8,7,sacar), front:1});
  }
  if (!feliz && t>M.salto-.35 && t<M.aterrizaje+.29) g += telas();
  if (pista) {
    const cae = cl((t-M.pista-.15)/.73);
    const golpe = Math.sin(Math.PI*cl((t-M.pista-.88)/.20))*15;
    g += foto(mix(741,652,cae), mix(1135,1500,cae*cae)-golpe, mix(-8,-25,cae));
  }
  const golpe = cl(1-Math.abs(t-M.clac-.09)/.21);
  if (golpe > 0) {
    g += `<g opacity="${golpe}" stroke="#9d2529" stroke-width="9" stroke-linecap="round">
      <path d="M618 1001l14-26m16 36 24-16m-14 40 28-1"/>
    </g>`;
  }
  const acerca = pista ? pr(t,M.pista+.38,M.pista+1.33)*.66 : golpe*.025;
  return encuadrar(g, 540+acerca*169, 960+acerca*477, 1+acerca);
}

function pintarSubtitulos(t) {
  for (const item of Object.values(V)) {
    if (t >= M.outro || t < item.inicio || t >= item.fin) continue;
    const grupo = item.subtitulos.find(p => t >= p.inicio-.012 && t < p.fin+.012);
    if (grupo) {
      subtitulos.className = `subtitulos ${item.voz}`;
      subtitulos.style.visibility = 'visible';
      textoSub.textContent = grupo.texto;
      return;
    }
  }
  subtitulos.style.visibility = 'hidden';
}

function pintarTelefono(t) {
  const consulta = ver('consulta');
  const texto = 'Recta industrial';
  const ingresado = cl(Math.floor((t-M.busqueda)*15),0,texto.length);
  consulta.textContent = t<M.busqueda ? 'Busca una máquina' : texto.slice(0,ingresado);
  ver('buscador').classList.toggle('en-foco', t>=M.foco && t<M.ficha+.12);
  const toque = ver('toque');
  const p = (t-(M.chat-.12))/.39;
  toque.style.opacity = p>=0&&p<1 ? (1-p)*.85 : 0;
  if (p>=0 && p<1) {
    const botón=ver('consultar').getBoundingClientRect();
    const pantalla=toque.parentElement.getBoundingClientRect();
    toque.style.left=`${botón.left+botón.width*.71-pantalla.left-40}px`;
    toque.style.top=`${botón.top+botón.height*.5-pantalla.top-40}px`;
    toque.style.transform=`scale(${.76+p*.56})`;
  }
}

window.renderizar = segundos => {
  const t = cl(segundos,0,M.fin-.001);
  tl.time(Math.min(t,tl.duration()));
  if (t < M.celular+.58) ver('arte-taller').innerHTML = dibujoTaller(t);
  if (t>=M.regreso-.06 && t<M.outro+.56) ver('arte-regreso').innerHTML = dibujoTaller(t,true);
  if (t>=M.pista-.06) ver('arte-intriga').innerHTML = dibujoTaller(t,true,true);
  pintarTelefono(t);
  pintarSubtitulos(t);
  const clac = ver('clac');
  const inicial = t>=M.averia&&t<M.averia+.58;
  const segundo = t>=M.clac&&t<M.clac+.69;
  clac.textContent = inicial||segundo ? '¡CLAC!' : '';
  const a = t-(inicial?M.averia:M.clac);
  clac.style.transform = `rotate(-9deg) scale(${inicial||segundo ? .37+.64*back(a/.21) : 1})`;
  escena.dataset.segundo = t.toFixed(3);
};
window.renderizar(0);

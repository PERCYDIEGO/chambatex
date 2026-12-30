import re, sys, pathlib, mimetypes
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
R=pathlib.Path(__file__).parent; OUT=R/'out'
P={'check':'<path d="M1.5 9l4 4L15 3.5"/><path d="M8.5 12.5l1 .5L19 3.5"/>','mic':'<rect x="7" y="2" width="6" height="10" rx="3"/><path d="M4 9.5a6 6 0 0012 0M10 15.5V18"/>','smile':'<circle cx="10" cy="10" r="7.5"/><path d="M6.8 12a4 4 0 006.4 0M7.4 8h.1M12.6 8h.1"/>','dots':'<path d="M10 4.5h.1M10 10h.1M10 15.5h.1" stroke-width="2.6"/>','search':'<circle cx="9" cy="9" r="5.5"/><path d="M13.2 13.2L17 17"/>','plus':'<path d="M10 4v12M4 10h12"/>','clip':'<path d="M15.5 9.5l-5.8 5.8a3.6 3.6 0 01-5-5l6.3-6.3a2.4 2.4 0 013.4 3.4l-6.2 6.2a1.2 1.2 0 01-1.7-1.7l5.3-5.3"/>','pin':'<path d="M12.5 2.5l5 5-3 .8-3 3-.6 3.7-6-6 3.700-.6 3-3zM7.500 12.500L3 17"/>','chat':'<path d="M3 16.500l1-3.200a7 7 0 112.800 2.600z"/>','users':'<circle cx="7.500" cy="7" r="3"/><path d="M2 16c.5-3 2.500-4.500 5.500-4.500S12.500 13 13 16M13 4.500a2.800 2.800 0 010 5.200M15 12c1.700.6 2.700 2 3 4"/>','deal':'<path d="M4 3h9l3 3v11H4zM7 8h6M7 11h6M7 14h3"/>','back':'<path d="M12 4l-6 6 6 6"/>','cam':'<path d="M2.500 6.500h3L7 4h6l1.500 2.500h3V16h-15z"/><circle cx="10" cy="11" r="3"/>','play':'<path d="M6 4l10 6-10 6z" fill="currentColor"/>','send':'<path d="M3 4l14 6-14 6 2-6zM5 10h6"/>','bell':'<path d="M5 14V9a5 5 0 0110 0v5l1.500 1.500h-13zM8.500 17.500h3"/>','cart':'<path d="M4 7h12l-1 10H5zM7 7a3 3 0 016 0"/>'}
def ic(n,s=20): return f'<svg class="i i-{n}" width="{s}" height="{s}" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{P[n]}</svg>'
def av(t,c,g=False): return f'<span class="wav" style="background:{c}">{ic("users",24) if g else t}</span>'
C=[('Rosa Demo','R','#8A3B6B','¿Me mandas foto de la muestra?','13:37',0,'Esperando respuesta','on'),('Gamarra al toque','','#22693F','Carla: Aviso · Busco maquinista','13:30',5,'',''),('Luis Demo','L','#0B6B78','Puedo empezar el lunes','12:10',2,'',''),('Bordados Demo','B','#8F4A1E','Audio · 0:14','Ayer',0,'Pidió cambios',''),('Carla Demo','C','#51459B','Listo, te separo el cupo','Ayer',0,'Trato cerrado',''),('Taller Norte Demo','T','#2E3D8F','Foto','Domingo',0,'Trato cerrado',''),('Tienda Demo','T','#6B5A12','Trato cerrado: 120 poleras','Sábado',0,'Trato cerrado','')]
def lista(v):
    r=''
    for n,(a,l,c,p,h,x,e,on) in enumerate(C):
        tic=f'<b class="tk {"leido" if n<5 else ""}">{ic("check",17)}</b>' if n in(4,5) else (ic('mic',15) if 'Audio' in p else '')
        et=f'<em class="et e{["","Esperando respuesta","Trato cerrado","","Pidió cambios"].index(e)}">{e}</em>' if e and (v==3 or n==0) else ''
        r+=f'<a class="fila {on}">{av(l,c,not l)}<span class="cu"><span class="l1"><strong>{a}</strong><time class="{"nv" if x else ""}">{h}</time></span><span class="l2"><span class="pv">{tic}{p}</span>{ic("pin",15) if n<2 else ""}{f"<i class=ct>{x}</i>" if x else ""}</span>{et}</span></a>'
    fil=['Todos','No leídos 7','Grupos'] if v<3 else ['Todos','Esperando 1','Cerrados 3']
    fh="".join('<b class="%s">%s</b>'%("on" if i==0 else "",t) for i,t in enumerate(fil))
    return f'<section class="lst"><header class="lh"><h1>Mensajes</h1><span><b class="mt">{ic("deal",18)}Mis tratos</b>{ic("dots",22)}</span></header><label class="bus">{ic("search",18)}Buscar un chat o mensaje</label><div class="fil">{fh}</div><div class="filas">{r}</div></section>'
def bur(t,h,yo=0,cl='',q='',re_='',au=''):
    return f'<div class="b {"yo" if yo else ""} {cl}">{au}{q}<span class="tx">{t}</span><span class="h">{h}{ic("check",16) if yo else ""}</span>{f"<span class=re>{re_}</span>" if re_ else ""}</div>'
WA='<svg class="i i-wa" width="22" height="22" fill="currentColor" '+(R/'ct/static/icons/whatsapp.svg').read_text(encoding='utf8').split('<svg',1)[1]
def barra(v): return f'<footer class="ba"><span class="cj">{ic("smile",23)}<span class="pho">Mensaje</span>{ic("clip",22)}{ic("cam",22)}</span><span class="mi">{ic("mic",23)}</span></footer>'
def chat(v):
    onda=''.join(f'<i style="height:{h}px"></i>' for h in [6,12,18,9,15,22,12,7,16,20,10,14,6,17,11,8,19,13,7,10])
    trato='<div class="tr"><b>Tu propuesta · 300 polos</b><em class="et e1">Esperando respuesta</em><strong>S/ 1,500.00</strong><small>S/ 5.00 c/u · entrega 15 ene</small><span class="wbtn">Ver propuesta</span></div>'
    paso='<div class="paso"><span><b>300 polos</b> · S/ 1,500.00</span><ol><li class="ok">✓ Pedido</li><li class="ok">✓ Cotizado</li><li>Trato cerrado</li></ol></div>' if v==3 else ''
    rap='<div class="rap"><b>Cotizar precio y fecha</b>'+('<b>Enviar fotos</b><b class="so">Pedir medidas</b>' if v==3 else '')+'</div>'
    m='<div class="dia">Hoy</div>'+bur('Hola, ¿haces polos de algodón 30/1?','13:02')+bur('Sí, Rosa. ¿Cuántas prendas necesitas?','13:04',1)+bur('300 polos, tallas S a XL, para el 15 de enero','13:12',re_='👍')+bur(trato,'13:20',1,'gr')+bur(f'<span class="au">{ic("play",22)}<span class="onda">{onda}</span><small>0:14</small></span>','13:31')+bur('¿Me mandas foto de la muestra?','13:37',q='<span class="q"><b>Tú</b>Propuesta · 300 polos</span>')
    return f'<section class="ch"><header class="ct0"><span class="atr">{ic("back",24)}</span>{av("R","#8A3B6B")}<span class="qu"><strong>Rosa Demo</strong><small>Cliente · en línea</small></span>{ic("search",22)}{WA}{ic("dots",22)}</header>{paso}<div class="ms">{m}</div>{rap}{barra(v)}</section>'
def grupo(v):
    a=lambda n,c,r:f'<span class="au0" style="--c:{c}">{n} <small>{r}</small></span>'
    m='<div class="dia">Hoy</div>'+bur('¿Alguien sabe dónde consigo rib en Gamarra?','13:20',au=a('Luis Demo','#0B6B78','Maquinista'))+bur('En la galería de telas del segundo piso hay por kilo.','13:24',au=a('Bordados Demo','#8F4A1E','Servicio'),re_='👍 4',q='<span class="q"><b>Luis Demo</b>¿Alguien sabe dónde consigo rib…</span>')+bur('Yo también compro ahí, buen precio.','13:26',1)+bur('<div class="tr"><b>Aviso · Busco maquinista</b><small>Recta y remalle · empieza el lunes</small><span class="wbtn">Ver aviso</span></div>','13:30',cl='gr',au=a('Carla Demo','#51459B','Taller'))
    return f'<section class="ch"><header class="ct0"><span class="atr">{ic("back",24)}</span>{av("","#22693F",True)}<span class="qu"><strong>Gamarra al toque</strong><small>Luis, Rosa, Carla, Bordados, tú</small></span>{ic("bell",22)}{ic("dots",22)}</header><div class="fijo">{ic("pin",16)}<span><b>Fijado:</b> pregunta, busca chamba o taller</span></div><div class="fil fg"><b class="on">Todo</b><b>Solo avisos</b></div><div class="ms">{m}</div><div class="rap"><b>Publicar aviso</b>{"<b>Busco personal</b>" if v==3 else ""}</div>{barra(v)}</section>'
ficha=f'<aside class="fi">{av("R","#8A3B6B")}<h2>Rosa Demo</h2><p>Cliente</p><div class="fa"><b>{ic("deal")}Cotizar</b><b>{ic("cam")}Fotos</b><b>{ic("search")}Buscar</b></div><h3>Trato actual</h3><dl><dt>Pedido</dt><dd>300 polos</dd><dt>Total</dt><dd>S/ 1,500.00</dd><dt>Entrega</dt><dd>15 de enero</dd></dl><h3>Estado</h3><em class="et e1">Esperando respuesta</em><h3>Nota privada</h3><p class="no">Quiere ver la muestra antes de aceptar.</p></aside>'
riel=f'<nav class="ri"><b class="on"><span>{ic("chat",24)}<i class="ct">7</i></span>Chats</b><b><span>{ic("users",24)}</span>Grupos</b><b><span>{ic("deal",24)}</span>Tratos</b></nav>'
tabs=f'<nav class="tabs"><b class="on"><span>{ic("chat",23)}<i class="ct">7</i></span>Chats</b><b><span>{ic("users",23)}</span>Grupos</b><b><span>{ic("deal",23)}</span>Tratos</b></nav>'
dood="url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='150' height='150' fill='none' stroke='%23000' stroke-opacity='.055' stroke-width='1.6' stroke-linecap='round'%3E%3Cpath d='M18 22l9-6c3 4 9 4 12 0l9 6-5 9-5-2v19H28V29l-5 2zM92 20l28 28M118 50l4 0 0-4M84 96h22M84 104h22M86 92v16M104 92v16M30 92l22 24M52 92l-22 24'/%3E%3Ccircle cx='28' cy='119' r='4'/%3E%3Ccircle cx='54' cy='119' r='4'/%3E%3Ccircle cx='128' cy='122' r='9'/%3E%3Cpath d='M125 120h.1M131 120h.1M125 125h.1M131 125h.1'/%3E%3C/svg%3E\")"
CSS='''
*{box-sizing:border-box}footer:not(.ba),.chat-aviso{display:none!important}
.wx{--h:var(--surface);--hf:var(--text);--mb:#EFEAE2;--yo:#D9FDD3;--yf:#111B21;--ac:#0F7A53;--acf:#fff;--sel:#F0F2F1;--as:#E2F4EC;--asf:#0B5A3D;--tk:#0B73B8;
font-family:var(--f-body);color:var(--text);background:var(--surface);display:grid;overflow:hidden;position:relative}
.wx .i{flex:none}.wx.esc{height:calc(900px - 66px);grid-template-columns:400px 1fr}.wx.mov{height:844px}
.lst,.ch{display:flex;flex-direction:column;min-width:0;min-height:0}.lst{border-right:1px solid var(--border);background:var(--surface)}
.lh{display:flex;justify-content:space-between;align-items:center;padding:14px 18px 8px}.lh h1{font:700 25px var(--f-head);margin:0}.lh span{display:flex;gap:20px}
.bus{margin:4px 14px 8px;height:44px;border-radius:22px;background:var(--surface-2);display:flex;align-items:center;gap:12px;padding:0 16px;color:var(--text-3);font-size:15.5px}
.fil{display:flex;gap:7px;padding:2px 14px 10px;white-space:nowrap;overflow:hidden}.fil b{font-weight:600;font-size:14px;padding:8px 13px;border:1px solid var(--border);border-radius:20px;color:var(--text-2)}.fil .on{background:var(--as);color:var(--asf);border-color:transparent}
.filas{flex:1;overflow:hidden}.fila{display:flex;gap:13px;padding:0 14px;align-items:center;color:inherit;text-decoration:none;height:74px}.esc .fila.on{background:var(--sel)}
.wav{width:50px;height:50px;border-radius:50%;color:#fff;display:grid;place-items:center;font:700 20px var(--f-head);flex:none}
.cu{flex:1;min-width:0;border-bottom:1px solid var(--border);height:100%;display:flex;flex-direction:column;justify-content:center;gap:3px}.l1,.l2{display:flex;gap:8px;align-items:center;justify-content:space-between}.l1 strong{font-size:16.5px;font-weight:600}.l1 time{font-size:12.5px;color:var(--text-3)}.l1 .nv{color:var(--ac);font-weight:700}
.l2{color:var(--text-2);font-size:14.5px}.pv{flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.pv .i{vertical-align:-3px;margin-right:4px}.leido,.yo .h .i{color:var(--tk)}
.ct{background:var(--ac);color:var(--acf);border-radius:12px;min-width:22px;height:22px;display:inline-grid;place-items:center;font:700 12.5px var(--f-body);padding:0 6px}
.ct0{display:flex;align-items:center;gap:13px;padding:8px 16px;background:var(--h);color:var(--hf);border-bottom:1px solid var(--border);min-height:62px}.ct0 .wav{width:42px;height:42px;font-size:17px}.qu{flex:1;min-width:0;line-height:1.25}.qu strong{display:block;font-size:16.5px}.qu small{font-size:13px;opacity:.85;display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.esc .atr{display:none}.mov .ct0{gap:10px;padding:8px 10px}
.ms{flex:1;min-height:0;background-color:var(--mb);background-image:DOOD;padding:14px 7%;display:flex;flex-direction:column;justify-content:flex-end;gap:7px;overflow:hidden}.mov .ms{padding:10px 12px}
.dia{align-self:center;background:var(--surface);border-radius:8px;padding:5px 12px;font-size:12.5px;color:var(--text-2);box-shadow:0 1px 1px #0002}
.b{position:relative;align-self:flex-start;max-width:78%;background:var(--surface);color:var(--text);border-radius:10px;border-top-left-radius:2px;padding:7px 10px;box-shadow:0 1px 1px #0002;font-size:15.5px;line-height:1.38}.esc .b{max-width:62%}.b.yo{align-self:flex-end;background:var(--yo);color:var(--yf);border-radius:10px;border-top-right-radius:2px}
.h{float:right;margin:7px 0 -3px 12px;font-size:11.5px;display:flex;gap:3px;align-items:center;opacity:.95;color:var(--text-2)}.re{position:absolute;bottom:-13px;left:10px;background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:1px 7px;font-size:12.5px}.b:has(.re){margin-bottom:12px}
.q{display:block;border-left:4px solid var(--ac);background:#0000000d;border-radius:6px;padding:5px 9px;margin-bottom:4px;font-size:13.5px;color:var(--text-2)}.q b{display:block;color:var(--ac)}
.au{display:flex;align-items:center;gap:10px}.au small{font-size:12px}.onda{display:flex;gap:2.5px;align-items:center}.onda>i{width:3px;border-radius:2px;background:var(--ac)}
.au0{display:block;font-weight:700;font-size:13.5px}.au0 small{color:var(--text-3);font-weight:400;margin-left:4px}
.gr{min-width:250px}.tr{display:grid;gap:2px}.tr strong{font:700 22px var(--f-head)}.tr small{font-size:13px}.wbtn{border-top:1px solid #0002;margin-top:7px;padding-top:9px;text-align:center;font-weight:700;color:var(--ac)}
.ba{display:flex!important;gap:8px;padding:8px 12px;align-items:center;background:var(--mb);border:0;margin:0}.cj{flex:1;display:flex;align-items:center;gap:14px;height:48px;border-radius:24px;background:var(--surface);padding:0 14px;color:var(--text-2)}.pho{flex:1;color:var(--text-3);font-size:16px}.mi{width:48px;height:48px;border-radius:50%;background:var(--ac);color:var(--acf);display:grid;place-items:center}
.fijo{display:flex;gap:9px;align-items:center;padding:9px 14px;font-size:13.5px;background:var(--surface);border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden}
.ri{background:var(--surface-2);display:flex;flex-direction:column;align-items:center;gap:12px;padding-top:14px;border-right:1px solid var(--border)}.ri b{width:46px;height:46px;display:grid;place-items:center;border-radius:50%;position:relative;color:var(--text-2)}.ri .on{background:var(--as);color:var(--asf)}.ri .ct{position:absolute;top:-4px;right:-5px}
.tabs{display:flex;border-top:1px solid var(--border);background:var(--surface);height:76px;padding-top:8px}.tabs b{flex:1;display:flex;flex-direction:column;align-items:center;gap:4px;font-size:13px}.tabs span{position:relative;padding:4px 18px;border-radius:16px}.tabs .on span{background:var(--as);color:var(--asf)}.tabs .ct{position:absolute;top:-5px;right:2px}
.fab{position:absolute;right:18px;bottom:94px;width:56px;height:56px;border-radius:17px;background:var(--ac);color:var(--acf);display:grid;place-items:center;box-shadow:0 4px 12px #0004}
.et{font-style:normal;font-size:12px;font-weight:700;border-radius:5px;padding:2px 8px;align-self:flex-start}.e0{background:#E7EAF6;color:#26336F}.e1{background:#FBF0D9;color:#7A4F00}.e2{background:#E3F1E8;color:#22693F}.e3{background:#EFECE4;color:#4F5565}.e4{background:#F3E3EF;color:#7A2F63}
.v1.esc{grid-template-columns:66px 400px 1fr}
.v2,.v3{--mb:#EFECE4;--yo:#DDE3FA;--yf:#1B1E29;--ac:var(--accent);--as:var(--accent-soft);--asf:var(--accent-soft-fg);--sel:var(--accent-soft)}
.v2{--h:var(--accent);--hf:#fff}.v2 .ct0{border-bottom:2px dashed var(--brand-2)}.v2 .ct{background:var(--brand-2);color:#1B1E29}
.v2 .l1 .nv{color:var(--accent)}
[data-theme=dark] .wx{--mb:#12151d;--yo:#26356f;--yf:#fff;--tk:#8FD0FF;--sel:var(--surface-2)}[data-theme=dark] .wx.v1{--yo:#144D37;--ac:#35B585;--acf:#06251a;--as:#123A2B;--asf:#9BE3C6}[data-theme=dark] .yo .h{color:#dfe5f5}[data-theme=dark] .v2{--h:#26356f}[data-theme=dark] .q{background:#ffffff14}
.v3 .fila{height:92px}.v3.esc{grid-template-columns:370px 1fr 290px}.v3 .mi{background:var(--accent)}
.paso{padding:9px 16px;background:var(--den-papel);color:var(--den-papel-fg);font-size:14px;border-bottom:1px solid var(--border)}.paso ol{list-style:none;display:flex;margin:7px 0 0;padding:0;gap:4px}.paso li{flex:1;border-top:4px solid #cdb98d;padding-top:4px;font-size:12px;white-space:nowrap}.paso .ok{border-color:#22693F;font-weight:700}.mov .paso li{font-size:10.5px}
.rap{display:flex;gap:7px;padding:8px 12px 0;background:var(--mb);overflow:hidden;white-space:nowrap}.rap b{border:1px solid var(--accent);color:var(--accent);background:var(--surface);border-radius:18px;font-size:13.5px;padding:8px 13px}.rap b:first-child{background:var(--brand-2);border-color:var(--brand-2);color:#1B1E29}
.fi{border-left:1px solid var(--border);padding:22px 20px;text-align:center;background:var(--surface)}.fi .wav{width:84px;height:84px;font-size:34px;margin:auto}.fi h2{font:700 21px var(--f-head);margin:10px 0 0}.fi p{margin:2px 0;color:var(--text-2)}.fa{display:flex;gap:8px;margin:16px 0}.fa b{flex:1;border:1px solid var(--border);border-radius:10px;padding:9px 0;font-size:12.5px;color:var(--accent);display:grid;justify-items:center;gap:4px}.fi h3{text-align:left;font-size:14px;margin:18px 0 7px}.fi dl{display:grid;grid-template-columns:auto 1fr;gap:7px;margin:0;font-size:14.5px;text-align:left}.fi dt{color:var(--text-2)}.fi dd{margin:0;text-align:right;font-weight:600}.fi .et{float:left}.fi h3:nth-of-type(3){clear:both;padding-top:16px}.fi .no{text-align:left;font-size:14px}
.mt{display:inline-flex;align-items:center;gap:7px;min-height:44px;padding:0 15px;border-radius:22px;background:var(--brand-2);color:#1B1E29;font-size:14px}.lh{padding-top:10px}.lh span{align-items:center;gap:12px}.v1 .mt{background:var(--as);color:var(--asf)}
.fil b,.rap b{min-height:44px;display:inline-flex;align-items:center;border-radius:22px}.fg{background:var(--surface);padding:8px 14px;border-bottom:1px solid var(--border)}.mov .so{display:none}
.fila{min-height:74px}.fila:has(.et){height:92px}.wav{border:0;box-shadow:none}.wbtn{min-height:44px;padding:0;display:grid;place-items:center}
.ct0>.i{width:44px;height:44px;padding:11px}.ct0{gap:8px!important}.ct0 .atr{width:32px;height:44px;display:grid;place-items:center}.mov .i-search{display:none}.mov .bus .i-search{display:block}.esc .ct0 .atr{display:none}
.cj{gap:0;padding:0 4px}.cj .i{width:44px;height:44px;padding:11px}
.au0{color:var(--c)}.tr .et{margin:3px 0}.paso li{border-top-color:#8f7a48;font-size:13px!important}
.v1.esc{grid-template-columns:78px 390px 1fr}.ri b{width:auto;height:auto;border-radius:0;font-size:12px;gap:3px;background:none!important}.ri span{position:relative;width:46px;height:40px;border-radius:20px;display:grid;place-items:center}.ri .on span{background:var(--as)}
.v2 .lh{background:var(--accent);color:#fff;border-bottom:2px dashed var(--brand-2);padding-bottom:10px;margin-bottom:10px}.v3 .ct0{border-bottom:2px dashed var(--brand-2)}
.v2 .gr:has(.et),.v3 .gr:has(.et){outline:1.5px dashed var(--brand-2);outline-offset:-5px;padding:12px 14px}
[data-theme=dark] .v2,[data-theme=dark] .v3{--acf:#1B1E29}[data-theme=dark] .v2 .lh{background:#26356f}[data-theme=dark] .ms{background-image:DOOW}[data-theme=dark] .b:not(.yo){background:#232838}
[data-theme=dark] .au0{color:color-mix(in srgb,var(--c) 40%,#fff)}[data-theme=dark] .paso .ok{border-color:#35B585}[data-theme=dark] .paso li{border-top-color:#7d735c}[data-theme=dark] .paso li.ok{border-top-color:#35B585}.paso li.ok{border-top-color:#22693F}
[data-theme=dark] .e1{background:#4a3710;color:#FBDFA6}[data-theme=dark] .e2{background:#173a27;color:#A9E5C1}[data-theme=dark] .e4{background:#4a2542;color:#F3C4E6}
'''.replace('DOOD',dood).replace('DOOW',dood.replace('%23000','%23fff'))
BASE=re.sub(r'>4</','>7</',(OUT/'base.html').read_text(encoding='utf8'))
def pag(cont,mov=False,nav=False,osc=False):
    base=re.sub(r'<html','<html data-theme="dark"',re.sub(r' data-theme="[^"]*"','',BASE,count=1),count=1) if osc else BASE
    h=re.sub(r'<main.*?</main>',lambda _:f'<style>{CSS}{"header.top{display:none!important}" if mov else ""}{"" if nav else "nav.bottom{display:none!important}"}</style><main style="padding:0;margin:0;max-width:none;width:100%">{cont}</main>',base,flags=re.S)
    return re.sub(r'<script.*?</script>','',h,flags=re.S)
def ruta(r):
    u=r.request.url
    if u=='http://maq/': return r.fulfill(body=ruta.h,content_type='text/html; charset=utf-8')
    f=R/'ct'/u.replace('http://maq/','').split('?')[0]
    return r.fulfill(body=f.read_bytes(),content_type=mimetypes.guess_type(f.name)[0] or 'font/woff2') if f.is_file() else r.abort()
T={1:'VERSIÓN 1 · Clásica (calcada a WhatsApp)',2:'VERSIÓN 2 · Denim (WhatsApp con colores ChambaTex)',3:'VERSIÓN 3 · Taller (con avance del trato)'}
with sync_playwright() as p:
    b=p.chromium.launch()
    for v in [int(x) for x in sys.argv[1:]]:
        L=lista(v); LM=L.replace(ic('plus',22),''); W=lambda c,m,e='':f'<div class="wx v{v} {m}" {e}>{c}</div>'
        esc=W((riel if v==1 else '')+L+chat(v)+(ficha if v==3 else ''),'esc')
        ls=LM
        ps=[('esc',1440,900,pag(esc)),('lista',390,844,pag(W(ls,'mov','style="height:770px"'),True,True)),('chat',390,844,pag(W(chat(v),'mov'),True)),('grupo',390,844,pag(W(grupo(v),'mov'),True))]
        ps+=[('osc_lista',390,844,pag(W(ls,'mov','style="height:770px"'),True,True,True)),('osc_grupo',390,844,pag(W(grupo(v),'mov'),True,False,True)),('osc_chat',390,844,pag(W(chat(v),'mov'),True,False,True)),('osc_esc',1440,900,pag(esc,osc=True))]
        for n,w,h,html in ps:
            x=b.new_context(viewport={'width':w,'height':h}); g=x.new_page(); ruta.h=html; g.route('**/*',ruta); g.goto('http://maq/'); g.wait_for_timeout(250)
            print(v,n,'desborde',g.evaluate('document.documentElement.scrollWidth>innerWidth'),'cabecera',g.evaluate('document.querySelector("header.top").offsetHeight'))
            g.screenshot(path=str(OUT/f'v{v}_{n}.png')); x.close()
        S=Image.new('RGB',(1500,1940),'#D9D5CB'); d=ImageDraw.Draw(S); f=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',40); f2=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',24)
        d.text((30,18),T[v],font=f,fill='#1B1E29'); S.paste(Image.open(OUT/f'v{v}_esc.png'),(30,84))
        for i,(n,t) in enumerate((('lista','Celular: lista'),('chat','Celular: chat'),('grupo','Celular: grupo'))):
            X=75+i*480; d.text((X,1000),t,font=f2,fill='#1B1E29'); S.paste(Image.open(OUT/f'v{v}_{n}.png'),(X,1044))
        d.text((30,1898),'NUEVO por construir: audios, reacciones, «en línea», buscador'+(', nota privada' if v==3 else '')+'.  Personas y montos de ejemplo.',font=f2,fill='#1B1E29'); S.save(OUT/f'version{v}.png')
    b.close()

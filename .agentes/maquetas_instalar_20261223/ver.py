import base64,sys,json
from playwright.sync_api import sync_playwright
B=lambda f:"data:image/png;base64,"+base64.b64encode(open(f,"rb").read()).decode()
def qr():
    sys.path.insert(0,"libs"); import segno
    M=[list(r) for r in segno.make("https://www.chambatex.pe/?instalar=1",error="m",micro=False).matrix]; n=len(M)
    d="".join(f"M{x} {y}h1v1h-1z" for y in range(n) for x in range(n) if M[y][x])
    return f'<svg class="qr" role="img" aria-label="Código QR de www.chambatex.pe" viewBox="-4 -4 {n+8} {n+8}" shape-rendering="crispEdges"><path fill="#fff" d="M-4-4h{n+8}v{n+8}h-{n+8}z"/><path fill="#1B1E29" d="{d}"/></svg>'
S=lambda d:f'<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{d}</svg>'
X=S('<path d="M6 6l12 12M18 6L6 18"/>'); OK=S('<path d="M5 12.5l4.5 4.5L19 7.5"/>')
BAJ=S('<path d="M12 4v11m-4.5-4.5L12 15l4.5-4.5M5 20h14"/>'); COMP=S('<path d="M12 15V3.5M8 7l4-3.5L16 7M7 11H5v9.5h14V11h-2"/>')
MAS=S('<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M12 8.5v7M8.5 12h7"/>'); CEL=S('<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M11 18.5h2"/>')
ICO='<img class="ico" src="/static/icons/icon-192.png" alt="" width="48" height="48">'
CER=f'<button type="button" class="cx" aria-label="Cerrar">{X}</button>'
INS=lambda c="btn-primary",t="Instalar":f'<button type="button" class="btn {c}">{t}</button>'
CSS="""
#card-instalar{display:none!important}
.v,.v *{box-sizing:border-box}.v{font-family:var(--f-body);color:var(--text)}
.v .ic{width:22px;height:22px;flex:none;display:block}.v .ico{width:48px;height:48px;border-radius:12px;flex:none}
.v b,.v h2{font-family:var(--f-head);font-weight:800;letter-spacing:-.01em}.v p,.v h2{margin:0}
.v .btn{min-height:48px;justify-content:center;white-space:nowrap}
.v .cx{width:44px;height:44px;flex:none;border:0;background:none;color:var(--text-2);display:grid;place-items:center;border-radius:50%;cursor:pointer;padding:0}
.v .cx:hover{background:var(--surface-2)}
.v .ambar{background:var(--brand-2);color:var(--brand-2-fg);border-color:transparent;box-shadow:none}
.v .qr{display:block;border-radius:10px;border:1px solid var(--border)}
.tel{border:7px solid #14172A;border-radius:34px;overflow:hidden;background:#14172A;box-shadow:0 18px 40px rgb(10 14 40/.35)}
.tel img{display:block;width:100%;border-radius:26px}
.v ul{list-style:none;margin:0;padding:0;display:grid;gap:10px}.v li{display:flex;gap:10px;align-items:center;font-size:16px}.v li .ic{color:var(--ok)}
/* 1 */
.v1{position:fixed;z-index:60;right:32px;bottom:32px;width:440px;display:flex;align-items:center;gap:12px;padding:12px 8px 12px 14px;background:var(--surface);border:1px solid var(--border);border-radius:18px;box-shadow:0 12px 32px rgb(20 20 30/.16)}
.v1 .t{flex:1;min-width:0;line-height:1.3}.v1 b{font-size:17px;display:block}.v1 .t span{font-size:14px;color:var(--text-2)}
@media(max-width:899px){.v1{left:12px;right:12px;width:auto;bottom:82px;gap:10px;padding:10px 4px 10px 12px}.v1 .ico{width:44px;height:44px}.v1 b{font-size:16px}.v1 .btn{padding-inline:16px}}
/* 2 */
.v2{background:#1E2A6B;color:#fff}.v2 .in{max-width:1240px;margin:0 auto;padding:8px 32px;display:flex;align-items:center;gap:14px}
.v2 .ico{width:40px;height:40px;border-radius:10px;border:1px solid rgb(255 255 255/.35)}.v2 .t{flex:1;min-width:0;font-size:16px;line-height:1.3}.v2 .t b{font-size:17px;margin-right:8px}.v2 .cx{color:#fff}.v2 .cx:hover{background:rgb(255 255 255/.14)}.v2 .btn{min-height:44px}
@media(max-width:899px){.v2 .in{padding:8px 4px 8px 12px;gap:10px}.v2 .t{font-size:14px}.v2 .t b{display:block;font-size:16px;margin:0}.v2 .btn{padding-inline:16px}}
/* 3 */
.v3{position:fixed;z-index:60;right:32px;bottom:32px;width:520px;background:var(--surface);border:1px solid var(--border);border-radius:22px;box-shadow:0 20px 50px rgb(20 20 30/.22);overflow:hidden;display:grid;grid-template-columns:184px 1fr}
.v3 .foto{background:#26337D;position:relative;overflow:hidden}.v3 .tel{position:absolute;left:24px;top:28px;width:168px}
.v3 .cu{padding:20px 20px 20px 22px;display:grid;gap:14px}.v3 .cab{display:flex;gap:12px;align-items:flex-start}.v3 h2{font-size:23px;line-height:1.15;flex:1;padding-top:6px}.v3 .cx{margin:-8px -10px 0 0}.v3 .btn{width:100%}
.velo{display:none}
@media(max-width:899px){.velo{display:block;position:fixed;inset:0;z-index:59;background:rgb(12 15 35/.55)}
.v3{left:0;right:0;bottom:0;width:auto;border-radius:24px 24px 0 0;border:0;display:block}.v3 .foto{height:190px}.v3 .tel{left:50%;top:24px;width:210px;transform:translateX(-50%)}.v3 .cu{padding:20px 20px 24px}.v3 h2{font-size:24px}}
/* 4 */
.v4{margin-top:56px;border-radius:26px;background:#26337D;color:#fff;position:relative;overflow:hidden;display:grid;grid-template-columns:1fr 270px;gap:48px;padding:48px 72px 0 56px;height:420px}
.v4::before{content:"";position:absolute;inset:10px;border:2px dashed rgb(240 179 74/.75);border-radius:18px;pointer-events:none}
.v4 h2{font-size:40px;line-height:1.08;color:#fff;max-width:14em}.v4 .tx{display:grid;gap:18px;align-content:start;position:relative}.v4 p{font-size:18px;color:rgb(255 255 255/.9);max-width:32em}
.v4 .ac{display:flex;gap:20px;align-items:center;margin-top:8px}.v4 .qr{width:148px;height:148px;border:0}.v4 .ac .q{display:flex;gap:14px;align-items:center;font-size:16px;line-height:1.35}.v4 .sep{width:1px;height:88px;background:rgb(255 255 255/.3)}
.v4 .tel{width:270px;align-self:start;position:relative}
@media(max-width:899px){.v4{grid-template-columns:1fr;padding:32px 26px 0;height:auto;gap:24px;margin-top:44px}.v4 h2{font-size:29px}.v4 p{font-size:16px}.v4 .q,.v4 .sep{display:none!important}.v4 .btn{width:100%}.v4 .ac{margin:0}.v4 .tel{width:220px;height:250px;margin:0 auto;border-bottom:0;border-radius:34px 34px 0 0}}
/* 5 */
.v5{position:fixed;z-index:70;width:420px;background:var(--surface);border:1px solid var(--border);border-radius:20px;box-shadow:0 20px 50px rgb(20 20 30/.22);padding:20px;display:grid;gap:16px}
.v5 .cab{display:flex;gap:12px;align-items:center}.v5 h2{font-size:21px;line-height:1.2;flex:1}.v5 .cx{margin:0 -8px 0 0}
.v5 .tabs{display:grid;grid-template-columns:1fr 1fr;background:var(--surface-2);border-radius:12px;padding:4px}.v5 .tabs button{border:0;background:none;min-height:44px;border-radius:9px;font-weight:700;color:var(--text-2)}.v5 .tabs [aria-selected=true]{background:var(--surface);color:var(--text);box-shadow:var(--shadow-sm)}
.v5 ol{list-style:none;margin:0;padding:0;display:grid}.v5 ol li{display:grid;grid-template-columns:44px 1fr;gap:14px;align-items:center;padding:12px 0;border-bottom:1px solid var(--border);line-height:1.35}.v5 ol li:last-child{border:0;padding-bottom:0}.v5 ol .n{width:44px;height:44px;border-radius:12px;background:var(--accent-soft);color:var(--accent);display:grid;place-items:center}
.v5 ol .n .ico{width:44px;height:44px}.v5 li b{font-family:var(--f-body)}
.v5 .q{display:flex;gap:16px;align-items:center;font-size:16px;line-height:1.4}.v5 .q .qr{width:132px;height:132px;flex:none}.v5 .o{border-top:1px solid var(--border);padding-top:16px;display:grid;gap:10px}
.v5 .s{font-size:14px;color:var(--text-2)}
@media(max-width:899px){.v5{left:0!important;right:0;top:auto!important;bottom:0;width:auto;border-radius:24px 24px 0 0;border:0;padding:20px 20px 28px}}

.v2 :focus-visible,.v4 :focus-visible{outline-color:#fff!important}
@media(min-width:1320px){.v2 .in{max-width:1256px;padding-inline:0}.v2 .cx{margin-right:-11px}}
.v3 .tel{left:24px;width:136px;border-width:5px;border-radius:24px}.v3 .tel img{border-radius:18px}.v3 .no{width:auto}.v3 .bs{display:grid;gap:8px;grid-template-columns:auto 1fr}
.v4{padding-left:40px}
.v5 .tabs [aria-selected=true]{background:var(--accent-soft);color:var(--text);box-shadow:inset 0 0 0 2px var(--accent)}
.v5 ol .n .ic{color:var(--accent)}
#chip5{width:44px;padding:0;justify-content:center}#chip5 .ic{width:22px;height:22px;flex:none}
.v5e{display:flex;align-items:center;gap:12px;width:100%;margin:14px 0 0;padding:10px 14px;min-height:60px;border:1px solid var(--border-strong);border-radius:16px;background:var(--surface);text-align:left;font-size:16px}.v5e .ico{width:40px;height:40px;border-radius:10px}.v5e span{flex:1}.v5e .ic{color:var(--accent)}
@media(max-width:899px){.v1 .ico{width:40px;height:40px}.v1,.v2 .in{gap:8px}.v1 b,.v2 .t b{font-size:15.5px;white-space:nowrap}.v1 .t span,.v2 .t{white-space:nowrap}.v1 .btn,.v2 .btn{padding-inline:14px}
.v3 .foto{height:136px}.v3 .tel{left:50%;width:210px;top:20px}.v3{box-shadow:0 -12px 40px rgb(20 20 30/.28)}.v4{padding-left:26px}}
"""
def html(n,m,tel,q):
    if n==1:return f'<aside class="v v1" aria-label="Instalar ChambaTex">{ICO}<div class="t"><b>Instala ChambaTex</b><span>{"Ábrela con un toque" if m else "Gratis. Ábrela con un toque."}</span></div>{INS()}{CER}</aside>'
    if n==2:return f'<aside class="v v2" aria-label="Instalar ChambaTex"><div class="in">{ICO}<div class="t"><b>Instala ChambaTex</b><span>{"Ábrela con un toque" if m else "Es gratis y la abres con un toque, desde su ícono."}</span></div>{INS("ambar")}{CER}</div></aside>'
    if n==3:return f'<aside class="v v3" aria-label="Instalar ChambaTex"><div class="foto"><div class="tel"><img src="{tel}" alt=""></div></div><div class="cu"><div class="cab"><h2>Ten ChambaTex a la mano</h2>{CER}</div><ul><li>{OK}Se abre desde su ícono</li><li>{OK}Avisos y pedidos al día</li><li>{OK}Es gratis</li></ul><div class="bs"><button type="button" class="btn no">Ahora no</button>{INS()}</div></div></aside>'
    if n==4:return f'<section class="v v4" aria-labelledby="v4t"><div class="tx"><h2 id="v4t">La chamba textil, en tu celular</h2><p>Instala ChambaTex gratis y entra directo desde su ícono. Avisos, talleres y pedidos a un toque.</p><div class="ac">{INS("ambar","Instalar en mi celular" if m else "Instalar en esta PC")}<span class="sep"></span><div class="q">{q}<span><b>¿La quieres en tu celular?</b><br>Escanea con la cámara y te<br>mostramos cómo instalarla.</span></div></div></div><div class="tel"><img src="{tel}" alt="ChambaTex abierta en un celular"></div></section>'
    if m:return f'<div class="velo"></div><div class="v v5" role="dialog" aria-modal="true" aria-label="Instalar ChambaTex"><div class="cab">{ICO}<h2>Instálala en 3 pasos</h2>{CER}</div><div class="tabs" role="tablist"><button role="tab" aria-selected="false">Android</button><button role="tab" aria-selected="true">iPhone</button></div><ol role="list"><li><span class="n">{COMP}</span><span>1. Toca <b>Compartir</b> en Safari</span></li><li><span class="n">{MAS}</span><span>2. Elige <b>Agregar a inicio</b></span></li><li><span class="n">{ICO}</span><span>3. Toca <b>Agregar</b> y ábrela desde su ícono</span></li></ol></div>'
    return f'<div class="v v5" role="dialog" aria-label="Instalar ChambaTex"><div class="cab">{ICO}<h2>Instala ChambaTex</h2>{CER}</div><div class="q">{q}<div><b>En tu celular</b><br>Escanea con la cámara y te mostramos cómo instalarla.</div></div><div class="o"><b>En esta computadora</b>{INS("btn-primary","Instalar en esta PC")}<span class="s">Gratis. Se abre desde su ícono.</span></div></div>'
JS="""([n,m,css,h,chip])=>{const s=document.createElement('style');s.textContent=css;document.head.append(s);
document.querySelectorAll('.velo,.v').forEach(e=>e.remove());const t=document.createElement('template');t.innerHTML=h;
if(n==2)document.querySelector('header.top').after(t.content);
else if(n==4){const x=document.querySelector('.den-banda');x.before(t.content);const y=document.querySelector('.v4').getBoundingClientRect().top+scrollY-(m?150:220);scrollTo(0,y)}
else document.body.append(t.content);
if(n==4)document.querySelector('.v4').style.background=getComputedStyle(document.querySelector('.den-hero')).background;
if(n==5&&!m){const a=document.querySelector('.top-actions');const b=document.createElement('button');b.className='btn';b.id='chip5';b.innerHTML=chip;b.title="Instalar ChambaTex";a.prepend(b);
 const r=b.getBoundingClientRect(),v=document.querySelector('.v5');v.style.top=(r.bottom+12)+'px';v.style.left=Math.min(r.left,innerWidth-452)+'px'}
}"""
if __name__=="__main__":
    import os
    solo=[int(a) for a in sys.argv[1:]] or [1,2,3,4,5]; q=qr()
    with sync_playwright() as p:
        b=p.chromium.launch()
        def pag(w,h,m,modo):
            c=b.new_context(viewport={"width":w,"height":h},is_mobile=m,has_touch=m,locale="es-PE",color_scheme=modo,service_workers="block",device_scale_factor=2 if m else 1)
            c.add_init_script("localStorage.setItem('chambatex-instalar-visto','1')"); g=c.new_page(); g.goto("https://chambatex.pe/",wait_until="load"); g.wait_for_timeout(2000); return g
        g=pag(390,844,True,os.environ["MODO"]); g.screenshot(path=f"tel_{os.environ['MODO']}.png"); g.close(); tel=B(f"tel_{os.environ['MODO']}.png")
        for modo in [os.environ["MODO"]]:
            for n in solo:
                for k,w,h,m in(("d",1440,900,False),("m",390,844,True)):
                    g=pag(w,h,m,modo); g.evaluate(JS,[n,m,CSS,html(n,m,tel,q),BAJ]); g.wait_for_timeout(700)
                    g.screenshot(path=f"v{n}_{k}{'_osc' if modo=='dark' else ''}.png")
                    print(n,k,modo,g.evaluate("""()=>{const v=document.querySelector('.v');return JSON.stringify({caja:v.getBoundingClientRect(),scrollX:document.documentElement.scrollWidth-innerWidth,navtapa:(()=>{const a=document.querySelector('.nav-cursos')?.getBoundingClientRect(),b=document.querySelector('.top-actions').getBoundingClientRect();return a&&a.width?Math.round(b.left-a.right):null})(),titLineas:(()=>{const b=v.querySelector('b,h2'),q=document.createRange();q.selectNodeContents(b);return new Set([...q.getClientRects()].map(x=>Math.round(x.top))).size})(),chicos:[...v.querySelectorAll('button')].map(e=>[Math.round(e.offsetWidth),Math.round(e.offsetHeight)]).filter(x=>x[0]<44||x[1]<44)})}"""))
                    if n==5 and m:
                        g.evaluate("""h=>{document.querySelectorAll('.velo,.v').forEach(e=>e.remove());const t=document.createElement('template');t.innerHTML=h;document.querySelector('.den-hero').after(t.content)}""",f'<button type="button" class="v v5e">{ICO}<span><b>Instalar ChambaTex</b></span>{BAJ}</button>')
                        g.wait_for_timeout(300); g.screenshot(path=f"v5_e{'_osc' if modo=='dark' else ''}.png")
                    g.context.close()
        b.close()

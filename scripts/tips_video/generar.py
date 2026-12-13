"""Genera los videos de tips de costura (vertical 1080×1920, 30 fps) para el cintillo de ChambaTex.

Uso (Python del sistema, que tiene edge_tts y playwright):
    py scripts/tips_video/generar.py                 # los 5
    py scripts/tips_video/generar.py tension-recta   # uno
Salida en datos/videos/tips/:
    tip_<slug>_1080.mp4  maestro (redes: Reels/TikTok)
    tip_<slug>.mp4       web 720×1280, liviano, faststart (el que va al cintillo)
    tip_<slug>.jpg       portada 720×1280
Cada escena dura lo que su voz (+ un respiro): nada de tiempo muerto ni voces cortadas."""
import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import audio_onboarding as audio  # noqa: E402  voz es-PE-AlexNeural, música propia y mezcla a -14 LUFS
from contenido import CIERRE, NOTA, TIPS  # noqa: E402
from dibujos import DIBUJOS  # noqa: E402

FPS, W, H = 30, 1080, 1920
SALIDA = RAIZ / "datos" / "videos" / "tips"
FUENTES = (RAIZ / "static" / "vendor" / "fuentes").as_uri()


def duraciones(escenas):
    salida = []
    for e in escenas:
        voz = audio.duracion_voz(e["voz"])
        extra = {"portada": 0.7, "paso": 0.9, "truco": 1.0, "cierre": 2.2}[e["tipo"]]
        salida.append(max(voz + 0.35 + extra, 3.0))
    return salida


def pagina(tip, escenas, durs, numero):
    pasos = [e for e in escenas if e["tipo"] == "paso"]
    bloques, t = [], 0.0
    k = 0
    for e, d in zip(escenas, durs):
        texto = html.escape(e["texto"]).replace("\n", "<br>")
        if e["tipo"] == "paso":
            k += 1
            chip = f'<span class="chip">Paso {k} de {len(pasos)}</span>'
        elif e["tipo"] == "truco":
            chip = '<span class="chip chip-truco">★ Truco</span>'
        elif e["tipo"] == "portada":
            chip = f'<span class="chip">Tip de costura #{numero}</span>'
        else:
            chip = ""
        dibujo = DIBUJOS[e["dibujo"]]()
        if e["tipo"] == "cierre":
            cuerpo = (f'<div class="cierre">{dibujo}<p class="cierre-t">Más tips de costura en</p><p class="cierre-url">www.chambatex.pe</p>'
                      f'<p class="lema">ChambaTex te conecta.<br><b>Tú cierras el trato.</b></p><p class="nota">{html.escape(NOTA)}</p></div>')
        elif e["tipo"] == "portada":
            cuerpo = f'{chip}<h1 class="tit">{texto}</h1><div class="lienzo">{dibujo}</div>'
        else:
            cuerpo = f'{chip}<div class="lienzo tarjeta">{dibujo}</div><p class="texto">{texto}</p>'
        bloques.append(f'<section class="esc esc-{e["tipo"]}" data-ini="{t:.3f}" data-dur="{d:.3f}">{cuerpo}</section>')
        t += d
    total = t
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:"Bricolage Grotesque";src:url("{FUENTES}/bricolage.woff2") format("woff2");font-weight:200 800}}
@font-face{{font-family:"Instrument Sans";src:url("{FUENTES}/instrument.woff2") format("woff2");font-weight:400 700}}
*{{box-sizing:border-box;margin:0}}
html,body{{width:{W}px;height:{H}px;overflow:hidden;background:#F6F4EF;font-family:"Instrument Sans",sans-serif;color:#1B1E29}}
body::before{{content:"";position:absolute;inset:0;background:radial-gradient(1200px 900px at 85% -10%,#E7EAF6 0,transparent 60%),radial-gradient(900px 700px at -10% 110%,#F3E6C4 0,transparent 55%)}}
.top{{position:absolute;top:90px;left:80px;right:80px;display:flex;align-items:center;gap:22px;z-index:5}}
.top svg{{width:84px;height:84px}}
.top b{{font-family:"Bricolage Grotesque";font-size:52px;font-weight:800;letter-spacing:-.01em}}
.esc{{position:absolute;inset:230px 70px 230px;display:flex;flex-direction:column;align-items:center;opacity:0}}
.chip{{display:inline-block;padding:16px 34px;border-radius:999px;background:#2E3D8F;color:#fff;font-weight:700;font-size:38px;margin:10px 0 34px}}
.chip-truco{{background:#E0A82E;color:#1B1E29}}
.tit{{font-family:"Bricolage Grotesque";font-weight:800;font-size:104px;line-height:1.02;letter-spacing:-.02em;text-align:center;margin:10px 0 30px}}
.lienzo{{width:940px;flex:1;display:flex;align-items:center;justify-content:center}}
.lienzo svg{{width:100%;height:auto;max-height:100%}}
.tarjeta{{background:#fff;border-radius:56px;box-shadow:0 30px 60px -30px rgba(27,30,41,.35),0 2px 0 rgba(27,30,41,.04);padding:40px;flex:0 0 900px}}
.texto{{font-family:"Bricolage Grotesque";font-weight:800;font-size:76px;line-height:1.08;letter-spacing:-.015em;text-align:center;margin-top:56px}}
.esc-truco .tarjeta{{background:#FFF8E6}}
.cierre{{display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;text-align:center}}
.cierre svg{{width:760px}}
.cierre-t{{font-size:52px;font-weight:600;margin-top:10px}}
.cierre-url{{font-family:"Bricolage Grotesque";font-size:96px;font-weight:800;color:#2E3D8F;letter-spacing:-.02em}}
.lema{{font-size:50px;margin-top:60px;line-height:1.25}}
.nota{{font-size:34px;color:#646979;margin-top:50px}}
.barra{{position:absolute;left:80px;right:80px;bottom:120px;height:12px;border-radius:6px;background:#E2DED3;z-index:5}}
.barra i{{display:block;height:100%;border-radius:6px;background:#2E3D8F;width:0}}
</style></head><body>
<div class="top"><svg viewBox="0 0 32 32"><rect width="32" height="32" rx="9" fill="#2E3D8F"/><path d="M22.5 9.6A9 9 0 1 0 22.5 22.4" fill="none" stroke="#fff" stroke-width="4.6" stroke-linecap="round"/><path d="M20 23.6 27 16.6" stroke="#E0A82E" stroke-width="2.6" stroke-linecap="round"/></svg><b>ChambaTex</b></div>
{''.join(bloques)}
<div class="barra"><i></i></div>
<script>
const TOTAL={total:.3f};
const cl=(x)=>Math.max(0,Math.min(1,x));
const outCubic=(x)=>1-Math.pow(1-x,3);
const outBack=(x)=>{{const c=1.70158,c3=c+1;return 1+c3*Math.pow(x-1,3)+c*Math.pow(x-1,2);}};
document.querySelectorAll(".dr").forEach(p=>{{p.style.strokeDasharray="1 1";}});
function render(t){{
  document.querySelector(".barra i").style.width=(cl(t/TOTAL)*100)+"%";
  document.querySelectorAll(".esc").forEach(s=>{{
    const ini=+s.dataset.ini, dur=+s.dataset.dur, fin=ini+dur;
    if(t<ini-0.01||t>fin+0.3){{s.style.opacity=0;return;}}
    const entra=cl((t-ini)/0.4), sale=cl((t-(fin-0.05))/0.3);
    s.style.opacity=Math.min(outCubic(entra),1-sale);
    s.style.transform=`translateX(${{(1-outCubic(entra))*80-sale*60}}px)`;
    const f=(t-ini)/dur;
    const lienzo=s.querySelector(".lienzo"); if(lienzo) lienzo.style.transform=`scale(${{1+0.025*cl(f)}})`;
    s.querySelectorAll(".tit,.texto,.chip,.cierre p").forEach((el,i)=>{{
      const k=cl((t-ini-0.12-i*0.12)/0.45); el.style.opacity=outCubic(k); el.style.transform=`translateY(${{(1-outCubic(k))*40}}px)`;}});
    s.querySelectorAll(".ap").forEach(el=>{{
      const k=cl((t-ini-(+el.dataset.at)*dur)/0.4); el.style.opacity=k>0?1:0; el.style.transform=`scale(${{outBack(k)}})`;}});
    s.querySelectorAll(".fd").forEach(el=>{{el.style.opacity=outCubic(cl((t-ini-(+el.dataset.at)*dur)/0.45));}});
    s.querySelectorAll(".dr").forEach(el=>{{
      const d=(+el.dataset.d||0.3)*dur, k=cl((t-ini-(+el.dataset.at)*dur)/d);
      el.style.strokeDashoffset=1-outCubic(k); el.style.opacity=k>0?1:0;}});
    s.querySelectorAll(".brocha").forEach(el=>{{
      const k=cl((t-ini-(+el.dataset.at)*dur)/(0.5*dur)); el.style.opacity=cl(k*6);
      el.style.transform=`translate(${{Math.sin(k*Math.PI*3)*180}}px,${{k>0?60:0}}px) rotate(${{Math.sin(k*Math.PI*3)*-12}}deg)`;}});
    s.querySelectorAll(".pel").forEach((el,i)=>{{
      const k=cl((t-ini-(+el.dataset.at)*dur-i*0.12)/0.6); el.style.opacity=1-k; el.style.transform=`translateY(${{-k*60}}px)`;
      el.style.transformOrigin="center";el.style.transformBox="fill-box";}});
  }});
}}
render(0);
</script></body></html>""", total


def generar(tip, numero):
    escenas = tip["escenas"] + [CIERRE]
    durs = duraciones(escenas)
    doc, total = pagina(tip, escenas, durs, numero)
    SALIDA.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="tip_"))
    html_p = tmp / "tip.html"
    html_p.write_text(doc, encoding="utf-8")
    mudo = tmp / "mudo.mp4"
    n = int(round(total * FPS))
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", str(mudo)],
                          stdin=subprocess.PIPE)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H})
        pg.goto(html_p.as_uri())
        pg.evaluate("document.fonts.ready")
        for i in range(n):
            pg.evaluate(f"render({i / FPS:.4f})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=95))
        b.close()
    ff.stdin.close()
    ff.wait()
    # voz al empezar cada escena; efectos suaves (no es un comercial: poco ruido)
    voces, efectos, t = [], [], 0.0
    for e, d in zip(escenas, durs):
        voces.append((t + 0.35, e["voz"]))
        if t > 0:
            efectos.append((t, "whoosh"))
        if e["tipo"] == "truco":
            efectos.append((t + 0.3, "ding"))
        t += d
    maestro = SALIDA / f"tip_{tip['slug']}_1080.mp4"
    audio.mezclar(mudo, maestro, voces, efectos, total, tmp)
    web = SALIDA / f"tip_{tip['slug']}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(maestro), "-vf", "scale=720:1280:flags=lanczos",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-profile:v", "high", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "112k", "-movflags", "+faststart", str(web)], check=True)
    portada_t = durs[0] - 0.4
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{portada_t:.2f}", "-i", str(maestro), "-frames:v", "1",
                    "-vf", "scale=720:1280:flags=lanczos", "-q:v", "3", str(SALIDA / f"tip_{tip['slug']}.jpg")], check=True)
    info = {"slug": tip["slug"], "titulo": tip["titulo"], "maquina": tip["maquina"], "segundos": round(total),
            "kb_web": web.stat().st_size // 1024}
    (SALIDA / f"tip_{tip['slug']}.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    print(info, flush=True)
    return info


if __name__ == "__main__":
    pedidos = sys.argv[1:]
    for i, tip in enumerate(TIPS, 1):
        if not pedidos or tip["slug"] in pedidos:
            generar(tip, i)

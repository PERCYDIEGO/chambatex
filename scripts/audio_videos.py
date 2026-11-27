"""Voz en off para los videos de onboarding (Percy 26-11-2026: «¿le puedo poner audio?»).
    python scripts\\audio_videos.py [taller|cliente|maquinista ...] [--voz es-PE-CamilaNeural]
Lee datos/videos/_tmp/<perfil>.json (tiempos de cada subtítulo que dejó videos_onboarding.py), genera la voz de
cada paso con edge-tts (voz peruana) y la monta sobre datos/videos/chambatex_<perfil>.mp4 en el mismo momento
que su subtítulo. Salida: datos/videos/chambatex_<perfil>_voz.mp4 (el original queda igual)."""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

import edge_tts

R = Path(__file__).resolve().parents[1]
V = R / "datos" / "videos"
TMP = V / "_tmp" / "voz"
INTRO, OUTRO = 3.0, 4.0  # duración de la portada y el cierre (videos_onboarding.py)

# Lo que se dice (más natural que el subtítulo). Uno por subtítulo, en el mismo orden.
GUION = {
    "taller": {
        "intro": "¿Tienes un taller? Mira cómo conseguir clientes.",
        "pasos": [
            "Entra a chamba tex punto vercel punto app y sigue la guía.",
            "Arriba está el botón Entrar. Ahí creas tu cuenta, gratis.",
            "Solo necesitas tu celular y una contraseña.",
            "Elige: tengo un taller, y escribe el nombre de tu taller.",
            "Listo, tu ficha ya está creada. Agrega tu zona y una foto para salir en las búsquedas.",
            "Aquí ves pedidos reales: prenda, cantidad y zona.",
            "Completa tu ficha y escríbeles. Un pedido por semana es gratis.",
        ],
        "outro": "Crea tu cuenta gratis, hoy mismo.",
    },
    "cliente": {
        "intro": "¿Buscas taller para tu ropa? Mira cómo.",
        "pasos": [
            "Entra a chamba tex punto vercel punto app y sigue la guía.",
            "Arriba está el botón Entrar. Ahí creas tu cuenta, gratis.",
            "Solo necesitas tu celular y una contraseña.",
            "Elige: busco taller para mi ropa.",
            "Confirma tu celular una sola vez, por WhatsApp.",
            "Ya confirmado, publica tu pedido gratis: qué prenda, cuántas y dónde.",
            "¡Listo! Los talleres ven tu pedido y te escriben.",
            "O busca tú mismo: talleres reales, con su zona y sus fotos.",
            "Entra a la ficha y escríbele por WhatsApp, al toque.",
        ],
        "outro": "Publica tu pedido gratis, hoy mismo.",
    },
    "maquinista": {
        "intro": "¿Eres maquinista? Mira cómo conseguir chamba.",
        "pasos": [
            "Entra a chamba tex punto vercel punto app y sigue la guía.",
            "Arriba está el botón Entrar. Ahí creas tu cuenta, gratis.",
            "Solo necesitas tu celular y una contraseña.",
            "Elige: soy maquinista, muestrista u otro oficio, y pon tu nombre.",
            "Estos talleres están buscando personal ahora mismo.",
            "Mira qué buscan, en qué zona, y postula por WhatsApp.",
            "Completa tu perfil con tu oficio y tu zona, y los talleres te encuentran.",
        ],
        "outro": "Crea tu cuenta gratis, hoy mismo.",
    },
}


def ff(*args, salida=False):
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])


def duracion(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                                capture_output=True, text=True).stdout)


async def hablar(texto, archivo, voz):
    await edge_tts.Communicate(texto, voz, rate="+4%").save(str(archivo))


def armar(perfil, voz):
    subs = json.loads((V / "_tmp" / f"{perfil}.json").read_text(encoding="utf-8"))
    guion = GUION[perfil]
    assert len(guion["pasos"]) == len(subs), f"{perfil}: {len(subs)} subtítulos y {len(guion['pasos'])} frases"
    video = V / f"chambatex_{perfil}.mp4"
    total = duracion(video)
    cuerpo_ini = INTRO
    # en el cuerpo el primer subtítulo aparece 0.3 s después del corte (ver armar() en videos_onboarding.py)
    base = subs[0][0] - 0.3
    tramos = [("intro", guion["intro"], 0.25, INTRO - 0.2)]
    for i, ((a, b, _), frase) in enumerate(zip(subs, guion["pasos"])):
        tramos.append((f"p{i}", frase, cuerpo_ini + (a - base) + 0.25, b - a - 0.3))
    tramos.append(("outro", guion["outro"], total - OUTRO + 0.3, OUTRO - 0.4))

    TMP.mkdir(parents=True, exist_ok=True)
    entradas, filtros = [], []
    for k, (nombre, frase, inicio, hueco) in enumerate(tramos):
        mp3 = TMP / f"{perfil}_{nombre}.mp3"
        asyncio.run(hablar(frase, mp3, voz))
        wav = mp3.with_suffix(".wav")  # sin el silencio que edge-tts deja al inicio y al final
        ff("-i", str(mp3), "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
           "silenceremove=start_periods=1:start_threshold=-45dB,areverse", str(wav))
        mp3 = wav
        d = duracion(mp3)
        tempo = 1.0
        if d > hueco:  # si no entra, se acelera un poco (máx. 1.25) y se avisa
            tempo = min(1.25, d / max(hueco, 0.5))
        aviso = "  <- no entra, se aceleró" if tempo > 1 else ""
        print(f"  {nombre}: {d:.1f} s en hueco de {hueco:.1f} s (tempo {tempo:.2f}){aviso}")
        entradas += ["-i", str(mp3)]
        filtros.append(f"[{k + 1}:a]atempo={tempo:.3f},adelay={int(inicio * 1000)}|{int(inicio * 1000)},"
                       f"aresample=44100[a{k}]")
    n = len(tramos)
    mezcla = "".join(f"[a{k}]" for k in range(n))
    filtro = ";".join(filtros) + f";{mezcla}amix=inputs={n}:normalize=0,volume=1.4,alimiter=limit=0.89:level=false,apad[voz]"
    salida = V / f"chambatex_{perfil}_voz.mp4"
    ff("-i", str(video), *entradas, "-filter_complex", filtro, "-map", "0:v", "-map", "[voz]",
       "-t", f"{total:.2f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", str(salida))
    print(perfil, "->", salida)
    return salida


if __name__ == "__main__":
    args = sys.argv[1:]
    voz = "es-PE-CamilaNeural"
    if "--voz" in args:
        i = args.index("--voz")
        voz = args[i + 1]
        del args[i:i + 2]
    for perfil in args or list(GUION):
        armar(perfil, voz)

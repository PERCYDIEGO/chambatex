"""Claude 01-12-2026 (Percy «corrige todo»): aplica recortar_captura (directorio/fotos_anuncio.py) a las fotos de
anuncios YA publicadas en el almacén de producción (Supabase, bucket media/anuncios/). Misma ruta: las fichas no cambian.
Antes de subir guarda el original en datos/respaldo_fotos_<fecha>/. Uso:
  .venv/Scripts/python.exe scripts/recortar_capturas_publicadas.py            (simulación: solo cuenta)
  .venv/Scripts/python.exe scripts/recortar_capturas_publicadas.py --aplicar  (sube las recortadas)"""
import io, json, sys, urllib.request
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from PIL import Image  # noqa: E402
from directorio.fotos_anuncio import recortar_captura  # noqa: E402

env = dict(l.split("=", 1) for l in (RAIZ / ".env.nube").read_text(encoding="utf-8").splitlines() if "=" in l and not l.startswith("#"))
URL, KEY = env["PROD_SUPABASE_URL"].strip().rstrip("/"), env["PROD_SUPABASE_SERVICE_KEY"].strip()
H = {"Authorization": f"Bearer {KEY}", "apikey": KEY}
aplicar = "--aplicar" in sys.argv
respaldo = RAIZ / "datos" / f"respaldo_fotos_{date.today():%Y%m%d}"


def pedir(url, datos=None, metodo="GET", extra=None):
    req = urllib.request.Request(url, data=datos, method=metodo, headers={**H, **(extra or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def listar():
    nombres, offset = [], 0
    while True:
        cuerpo = json.dumps({"prefix": "anuncios/", "limit": 1000, "offset": offset}).encode()
        lote = json.loads(pedir(f"{URL}/storage/v1/object/list/media", cuerpo, "POST", {"Content-Type": "application/json"}))
        nombres += [x["name"] for x in lote if x.get("id")]
        if len(lote) < 1000:
            return nombres
        offset += 1000


nombres = listar()
print(f"{len(nombres)} fotos en media/anuncios/")
cambian = 0
for n in nombres:
    ruta = f"anuncios/{n}"
    try:
        crudo = pedir(f"{URL}/storage/v1/object/public/media/{ruta}")
        im = Image.open(io.BytesIO(crudo)).convert("RGB")
    except Exception as e:  # noqa: BLE001
        print("  no se pudo leer", ruta, e)
        continue
    nueva = recortar_captura(im)
    if nueva.size == im.size:
        continue
    cambian += 1
    print(f"  {ruta}: {im.size} -> {nueva.size}")
    if aplicar:
        respaldo.mkdir(parents=True, exist_ok=True)
        (respaldo / n).write_bytes(crudo)
        buf = io.BytesIO()
        nueva.save(buf, "WEBP", quality=72, method=4)
        pedir(f"{URL}/storage/v1/object/media/{ruta}", buf.getvalue(), "PUT",
              {"Content-Type": "image/webp", "x-upsert": "true", "cache-control": "max-age=60"})
print(f"{'Recortadas' if aplicar else 'Se recortarían'}: {cambian}" + (f" (originales en {respaldo})" if aplicar else ""))

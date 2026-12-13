"""Manda UN mensaje de WhatsApp (los leads que armó el bot de Telegram) a un número (Percy 08-12-2026).

Usa la sesión de WhatsApp Web de Hipertex (hipertex-avisos/perfiles/whatsapp_web) igual que la cola de envíos:
pide a la escucha que suelte el perfil (wa_pausa.json), envía, toma captura y lo devuelve. Se corre con el Python
de hipertex-publicar (tiene Playwright):

    python enviar_leads_whatsapp.py trabajo.json

trabajo.json: {"tel": "9XXXXXXXX", "texto": "..."}  →  se le agrega {"resultado": "enviado|fallo|...", "detalle", "captura"}
"""
import json
import os
import sys
import time
from pathlib import Path

AVISOS = Path(r"D:\proyectos\hipertex\hipertex-avisos")


def main(ruta: str) -> int:
    trabajo_ruta = Path(ruta).resolve()
    trabajo = json.loads(trabajo_ruta.read_text(encoding="utf-8"))

    def terminar(resultado, detalle, captura=""):
        trabajo.update(resultado=resultado, detalle=detalle, captura=captura, fin=time.time())
        trabajo_ruta.write_text(json.dumps(trabajo, ensure_ascii=False, indent=1), encoding="utf-8")
        print(resultado, detalle, flush=True)
        return 0 if resultado == "enviado" else 1

    sys.path.insert(0, str(AVISOS))
    os.chdir(AVISOS)
    import whatsapp_envio as we
    from whatsapp_sesion import SesionWhatsApp, WhatsAppNoDisponible

    tel = "".join(c for c in str(trabajo.get("tel", "")) if c.isdigit())[-9:]
    if len(tel) != 9:
        return terminar("fallo", "número inválido")
    we.escribir(we.PAUSA, {"origen": "cola", "pid": os.getpid(), "desde": time.time()})
    sesion = None
    try:
        for _ in range(20):
            try:
                sesion = SesionWhatsApp(propio=True).abrir()
                break
            except WhatsAppNoDisponible as exc:
                print("ocupado:", exc, flush=True)
                time.sleep(30)
        if sesion is None:
            return terminar("fallo", "WhatsApp Web siguió ocupado 10 minutos")
        page = sesion.page
        page.goto(f"https://web.whatsapp.com/send?phone=51{tel}", wait_until="domcontentloaded")
        caja = we.esperar_chat(page, 90)
        if isinstance(caja, str):
            return terminar(caja, {"qr": "WhatsApp Web pide escanear el QR", "malo": "ese número no tiene WhatsApp",
                                   "alerta": "WhatsApp mostró una advertencia"}[caja])
        if caja is None:
            return terminar("fallo", "no cargó el chat")
        caja.click()
        for i, linea in enumerate(str(trabajo["texto"]).split("\n")):
            if i:
                page.keyboard.down("Shift"); page.keyboard.press("Enter"); page.keyboard.up("Shift")
            if linea:
                page.keyboard.insert_text(linea)
        page.wait_for_timeout(2500)  # que cargue la vista previa del primer enlace
        page.keyboard.press("Enter")
        visto = False
        for _ in range(30):
            page.wait_for_timeout(1000)
            if we.RE_ALERTA.search(page.locator("body").inner_text(timeout=3000)):
                return terminar("alerta", "WhatsApp mostró una advertencia después de enviar")
            if page.locator('span[data-icon="msg-check"], span[data-icon="msg-dblcheck"], '
                            'span[data-icon="msg-dblcheck-ack"]').count():
                visto = True
                break
        captura = trabajo_ruta.with_suffix(".png")
        try:
            page.screenshot(path=str(captura))
        except Exception:  # noqa: BLE001
            captura = ""
        return terminar("enviado", "enviado" if visto else "enviado (sin confirmar el check)", str(captura))
    except Exception as exc:  # noqa: BLE001
        return terminar("fallo", f"{type(exc).__name__}: {exc}"[:200])
    finally:
        if sesion:
            sesion.cerrar()
        if we.leer(we.PAUSA, {}).get("pid") == os.getpid():
            we.PAUSA.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))

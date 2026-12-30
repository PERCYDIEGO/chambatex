"""Facebook pide verificar la cuenta (checkpoint) o cerró la sesión: avisar a Percy por Telegram.

Percy (10-11-2026): a las 14:50 una tanda pedida desde Telegram cayó en
facebook.com/checkpoint/..., el publicador esperó en silencio y se cayó. Ahora:
  - al ver la verificación se manda captura + aviso a Telegram (con sonido),
  - la tanda se detiene ordenada (no sigue intentando los grupos que faltan),
  - cuando la sesión vuelve se avisa "resuelta".
El aviso se repite como mucho cada 60 min para no llenar Telegram si se relanza la tanda.
Nunca corta nada por error propio: cualquier falla de aviso se ignora.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import captura_telegram
import hx_json

RAIZ = Path(__file__).resolve().parent
ESTADO = RAIZ / "logs" / "fb_verificacion.json"
REPETIR_AVISO_MIN = 60


class ErrorVerificacion(Exception):
    """Facebook pide verificación o login: la tanda no puede seguir sin Percy."""


def tipo_bloqueo(url: str) -> str:
    """'verificacion', 'login' o '' según la URL actual de Facebook."""
    u = (url or "").lower()
    if "checkpoint" in u or "two_step_verification" in u or "/confirmemail" in u:
        return "verificacion"
    if "/login" in u or "login.php" in u:
        return "login"
    return ""


def _leer() -> dict:
    try:
        return hx_json.leer(ESTADO, {}) or {}
    except Exception:  # noqa: BLE001
        return {}


def _guardar(datos: dict) -> None:
    try:
        ESTADO.parent.mkdir(parents=True, exist_ok=True)
        hx_json.escribir(ESTADO, datos)
    except Exception:  # noqa: BLE001
        pass


def _claves(origen: str) -> tuple[str, ...]:
    """Claude 29-11-2026: cada proceso frena SOLO lo suyo. El 29-11 el publicador cayó en verificación mientras la
    escucha entraba bien con su sesión, y el descanso de 48 h frenaba también la lectura de grupos."""
    return {"publicar": ("facebook_descanso_hasta",), "buscar": ("facebook_busqueda_descanso_hasta",)}.get(
        origen, ("facebook_descanso_hasta", "facebook_busqueda_descanso_hasta"))


def _descanso_48h(origen: str = "publicar") -> None:
    """Percy 12-11-2026: si Facebook pide verificación, nada de Facebook (grupos ni Reels) por 48 h."""
    hasta = (datetime.now() + timedelta(hours=48)).isoformat(timespec="seconds")
    try:
        def cambio(d: dict) -> None:
            r = d.setdefault("ritmo", {})
            for clave in _claves(origen):
                r[clave] = max(hasta, str(r.get(clave) or ""))
        hx_json.actualizar(RAIZ / "config.json", cambio)
    except Exception as exc:  # noqa: BLE001
        print(f"  [aviso] no pude guardar el descanso de Facebook: {exc}")


def avisar(page, motivo: str, contexto: str = "", origen: str = "publicar") -> None:
    """Manda captura + texto a Telegram (máx. 1 vez por hora mientras siga pendiente)."""
    previo = _leer()
    ahora = datetime.now()
    try:
        ultimo = datetime.fromisoformat(previo.get("ultimo_aviso", "")) if previo.get("pendiente") else None
    except ValueError:
        ultimo = None
    if ultimo and ahora - ultimo < timedelta(minutes=REPETIR_AVISO_MIN):
        print("  (ya se avisó por Telegram hace menos de 1 h)")
        return
    # 17-11-2026: el 16-11 a las 23:28 Facebook mostró un instante la página de login (se resolvió sola en 9 s)
    # y eso frenó búsqueda y publicaciones 48 h. El descanso es solo para una verificación real (checkpoint).
    if motivo == "verificacion":
        _descanso_48h(origen)
    _guardar({"pendiente": True, "motivo": motivo,
              "desde": previo.get("desde") if previo.get("pendiente") else ahora.isoformat(timespec="seconds"),
              "ultimo_aviso": ahora.isoformat(timespec="seconds")})
    que = ("Facebook pide VERIFICAR que eres tú" if motivo == "verificacion"
           else "Facebook CERRÓ la sesión")
    texto = (f"⚠️ {que}\n"
             f"{contexto}\n"
             "Entra a la PC: la ventana de Facebook quedó abierta. Resuélvelo a mano "
             "(no lo hago yo para no arriesgar la cuenta).\n"
             + ("La tanda queda detenida y Facebook descansa 48 h (grupos y Reels).\n" if motivo == "verificacion"
                else "La tanda queda detenida hasta que la sesión vuelva.\n")
             + ("Para que la búsqueda vuelva antes: Central → Avisos → «Entrar a Facebook», resuélvelo y "
                "pulsa Enter en la ventana negra: el descanso de la búsqueda se quita solo.\n" if origen == "buscar" else "")
             + f"{ahora:%d/%m %H:%M}")
    ruta = captura_telegram.capturar(page, "facebook", f"verificacion_{motivo}") if page is not None else None
    ok = captura_telegram.enviar_foto(ruta, texto) if ruta else captura_telegram.enviar_texto(texto)
    print(f"  Aviso a Telegram: {'enviado' if ok else 'NO se pudo enviar'}")


def resuelta(origen: str = "publicar") -> None:
    """La sesión volvió: si había un aviso pendiente, avisar que ya está bien."""
    previo = _leer()
    if not previo.get("pendiente"):
        quitar_descanso(origen)
        return
    _guardar({"pendiente": False, "resuelta": datetime.now().isoformat(timespec="seconds"),
              "motivo": previo.get("motivo", "")})
    quitar_descanso(origen)
    captura_telegram.enviar_texto(f"✅ Facebook ya entró bien de nuevo. Sigo publicando.\n{datetime.now():%d/%m %H:%M}")


def quitar_descanso(origen: str = "") -> None:
    """Claude 29-11-2026 (Percy «corrige todo»): la sesión volvió bien → se quita el descanso de 48 h que puso la
    verificación (antes quedaba puesto hasta 2 días aunque ya estuviera resuelta y frenaba la búsqueda en grupos)."""
    try:
        def cambio(d: dict) -> None:
            r = d.setdefault("ritmo", {})
            for clave in _claves(origen):
                r[clave] = ""
        hx_json.actualizar(RAIZ / "config.json", cambio)
    except Exception as exc:  # noqa: BLE001
        print(f"  [aviso] no pude quitar el descanso de Facebook: {exc}")

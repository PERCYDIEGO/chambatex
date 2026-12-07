#!/usr/bin/env python
"""
Flujo previo al deploy de ChambaTex al 127.0.0.1:8100

1. Detiene el servidor local si existe
2. Inicia el servidor Django local
3. Toma screenshots de las páginas principales
4. Pide confirmación al usuario
5. Envía screenshots a Telegram
6. Si confirma: ejecuta deploy a producción

Uso:
    python scripts/deploy_preview.py [--auto]  # Sin preguntar (modo CI)
"""
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# Configuración
R = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8100"
PAGES = [
    "/",
    "/salud/",
    "/avisos/",
    "/cuenta/entrar/",
    "/avisos/planes/",
]
SCREENSHOTS_DIR = R / "capturas" / "deploy_preview"
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
OWNER_ID = os.environ.get("OWNER_ID", "775220441")

# Leer token del archivo .env si no está en entorno
if not TELEGRAM_TOKEN:
    env_path = R / "telegram_bot" / ".env"
    if env_path.exists():
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("TELEGRAM_TOKEN="):
                    TELEGRAM_TOKEN = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
                if line.startswith("OWNER_ID="):
                    OWNER_ID = line.split("=", 1)[1].strip().strip('"').strip("'")

PY = R / ".venv" / "Scripts" / "python.exe"
SERVER_LOCK = R / "deploy_preview_server.lock"
SERVER_LOG = R / "deploy_preview_server.log"


def log(texto):
    """Escribe en el log del servidor."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(SERVER_LOG, "a", encoding="utf-8") as f:
        f.write(f"{timestamp} {texto}\n")
    print(texto)


def detener_servidor():
    """Detiene el servidor local si existe."""
    if SERVER_LOCK.exists():
        try:
            with open(SERVER_LOCK, "r") as f:
                pid = int(f.read().strip())
            # Verificar que el proceso existe
            try:
                os.kill(pid, 0)  # No mata, solo verifica
                log(f"Deteniendo servidor local (PID: {pid})...")
                # Matar proceso Django y sus hijos
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    capture_output=True,
                    creationflags=0x08000000,  # CREATE_NO_WINDOW
                )
            except ProcessLookupError:
                log("Servidor ya no está corriendo")
        except (ValueError, FileNotFoundError):
            log("PID inválido, limpiando...")
        SERVER_LOCK.unlink(missing_ok=True)


def iniciar_servidor():
    """Inicia el servidor Django local."""
    log("Iniciando servidor Django local...")

    # Ejecutar migraciones si es necesario
    migrate_result = subprocess.run(
        [str(PY), "manage.py", "migrate", "--noinput"],
        cwd=R,
        capture_output=True,
        text=True,
        timeout=60
    )
    if migrate_result.returncode != 0:
        log(f"Error en migraciones: {migrate_result.stderr}")
        return None

    # Iniciar el servidor
    proc = subprocess.Popen(
        [str(PY), "manage.py", "runserver", "127.0.0.1:8100"],
        cwd=R,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=0x08000000,  # CREATE_NO_WINDOW
    )

    # Guardar PID
    with open(SERVER_LOCK, "w") as f:
        f.write(str(proc.pid))

    # Esperar a que arranque
    time.sleep(3)

    if proc.poll() is not None:
        log("ERROR: El servidor no arrancó")
        SERVER_LOCK.unlink(missing_ok=True)
        return None

    log(f"Servidor iniciado (PID: {proc.pid})")
    return proc


def capturar_pantallas():
    """Toma screenshots de las páginas principales usando Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        log("Playwright no está instalado")
        return []

    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    screenshots = []

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="es-PE")
        pg = ctx.new_page()

        for page in PAGES:
            url = BASE_URL + page
            try:
                pg.goto(url, wait_until="networkidle", timeout=10000)

                # Nombre del archivo basado en la ruta
                safe_name = page.strip("/").replace("/", "_") or "home"
                filename = f"{safe_name}_{datetime.now():%Y%m%d_%H%M%S}.png"
                filepath = SCREENSHOTS_DIR / filename

                pg.screenshot(path=str(filepath))
                screenshots.append(filepath)
                log(f"Captura: {page} -> {filename}")

            except Exception as e:
                log(f"Error capturando {page}: {e}")

        ctx.close()
        b.close()

    return screenshots


def enviar_a_telegram(imagenes):
    """Envía las imágenes al Telegram @Pc_percy_bot (OWNER_ID)."""
    if not TELEGRAM_TOKEN:
        log("⚠️ TELEGRAM_TOKEN no configurado, saltando envío a Telegram")
        return

    import urllib.request

    api = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/"

    # Mensaje de texto
    texto = "📸 Capturas preview deploy ChambaTex"
    datos = json.dumps({"chat_id": OWNER_ID, "text": texto}).encode("utf-8")
    req = urllib.request.Request(api + "sendMessage", data=datos,
                                  headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            log("Mensaje de texto enviado a Telegram")
    except Exception as e:
        log(f"Error enviando mensaje: {e}")
        return

    # Enviar imágenes
    for img_path in imagenes:
        try:
            with open(img_path, "rb") as f:
                data = f.read()

            boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
            body = (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="chat_id"\r\n\r\n'
                f"{OWNER_ID}\r\n"
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="photo"; filename="{img_path.name}"\r\n'
                f"Content-Type: image/png\r\n\r\n"
            ).encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode("utf-8")

            req = urllib.request.Request(
                api + "sendPhoto",
                data=body,
                headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                log(f"Imagen enviada: {img_path.name}")
        except Exception as e:
            log(f"Error enviando {img_path.name}: {e}")


def verificar_endpoint(endpoint):
    """Verifica que un endpoint devuelva 2xx."""
    import urllib.request
    try:
        url = BASE_URL + endpoint
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=10) as resp:
            code = resp.getcode()
            return 200 <= code < 300
    except Exception:
        return False


def verificar_todos_endpointos():
    """Verifica todos los endpoints clave."""
    resultados = {}
    for page in PAGES:
        ok = verificar_endpoint(page)
        resultados[page] = ok
        status = "✅" if ok else "❌"
        print(f"  {status} {page}")
    return all(resultados.values())


def ejecutar_tests():
    """Ejecuta los tests Django."""
    log("Ejecutando tests Django...")
    result = subprocess.run(
        [str(PY), "manage.py", "test", "tests", "--verbosity=1"],
        cwd=R,
        capture_output=True,
        text=True,
        timeout=300
    )
    return result.returncode == 0, result.stdout + result.stderr


def preguntar_confirmacion(mensajes):
    """Muestra mensajes y pregunta confirmación."""
    print("\n" + "=" * 60)
    for msg in mensajes:
        print(msg)
    print("=" * 60)

    respuesta = input("\n¿Continuar con el deploy a www.chambatex.pe? (s/N): ")
    return respuesta.lower() == "s"


def main():
    """Flujo principal del preview de deploy."""
    import argparse

    parser = argparse.ArgumentParser(description="Preview previo al deploy")
    parser.add_argument("--auto", action="store_true", help="Modo automático (sin preguntar)")
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("  CHAMBATEX - PREVIEW PRE-DEPLOY")
    print("=" * 60)

    servidor = None

    try:
        # Paso 1: Detener servidor anterior
        detener_servidor()

        # Paso 2: Iniciar servidor local
        servidor = iniciar_servidor()
        if servidor is None:
            log("ERROR: No se pudo iniciar el servidor")
            sys.exit(1)

        # Paso 3: Verificar endpoints
        print("\nVerificando endpoints locales:")
        if not verificar_todos_endpointos():
            log("ERROR: Algunos endpoints no responden correctamente")
            sys.exit(1)
        print("✅ Todos los endpoints responden correctamente")

        # Paso 4: Capturar screenshots
        print("\nCapturando screenshots...")
        screenshots = capturar_pantallas()
        print(f"✅ Capturadas {len(screenshots)} imágenes en {SCREENSHOTS_DIR}")

        # Paso 5: Ejecutar tests
        print("\nEjecutando tests Django...")
        tests_ok, tests_output = ejecutar_tests()
        if tests_ok:
            print("✅ Tests Django pasaron")
        else:
            print("❌ Tests Django fallaron")
            if not args.auto:
                print(tests_output[-2000:] if len(tests_output) > 2000 else tests_output)

        # Paso 6: Enviar a Telegram
        if screenshots:
            print("\nEnviando screenshot a Telegram...")
            enviar_a_telegram(screenshots)

        # Paso 7: Preguntar confirmación
        if args.auto:
            print("\n⚠️ Modo automático: continuando con deploy...")
            continuar = True
        else:
            mensajes = [
                "",
                "Pantallas del preview local listas:",
                f"  - {len(screenshots)} screenshots capturados",
                f"  - Carpeta: {SCREENSHOTS_DIR}",
                "",
                "Tests: " + ("PASS" if tests_ok else "FAIL"),
                "",
                "¿Listo para deploy a https://www.chambatex.pe?",
            ]
            continuar = preguntar_confirmacion(mensajes)

        if not continuar:
            log("Deploy cancelado por el usuario")
            print("❌ Deploy cancelado")
            sys.exit(0)

        # Paso 8: Ejecutar deploy a producción
        print("\n" + "=" * 60)
        print("  EJECUTANDO DEPLOY A PRODUCCIÓN")
        print("=" * 60)

        # Ejecutar DEPLOY_PRODUCCION.bat
        deploy_script = R / "DEPLOY_PRODUCCION.bat"
        if deploy_script.exists():
            result = subprocess.run(
                [str(deploy_script)],
                cwd=R,
                shell=True
            )
            if result.returncode == 0:
                print("\n🎉 DEPLOY A PRODUCCIÓN EXITOSO")
                print("URL: https://www.chambatex.pe")
            else:
                print("\n❌ ERROR en deploy a producción")
                sys.exit(1)
        else:
            log("DEPLOY_PRODUCCION.bat no encontrado")
            sys.exit(1)

    finally:
        # Limpiar: detener servidor
        if servidor and servidor.poll() is None:
            log("Deteniendo servidor local...")
            detener_servidor()


if __name__ == "__main__":
    main()
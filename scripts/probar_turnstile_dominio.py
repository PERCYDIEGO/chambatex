"""Claude 30-11-2026: ¿Cloudflare Turnstile ya autoriza chambatex.pe? Monta el widget dentro de chambatex.pe
(sin desplegar nada) y mira si muestra la casilla o el error. Uso: .venv/Scripts/python.exe scripts/probar_turnstile_dominio.py"""
import re, sys, urllib.request
from playwright.sync_api import sync_playwright
html = urllib.request.urlopen("https://chambatex.vercel.app/cuenta/entrar/", timeout=20).read().decode()
key = re.search(r'data-sitekey="([^"]+)"', html).group(1)
dominios = sys.argv[1:] or ["chambatex.pe", "www.chambatex.pe", "chambatex.vercel.app"]
with sync_playwright() as p:
    b = p.chromium.launch(headless=False, args=["--window-position=-2000,0"])
    for d in dominios:
        pg = b.new_page(); fallos = []
        pg.on("response", lambda r: fallos.append(r.status) if "challenge-platform" in r.url and r.status == 400 else None)
        pg.goto(f"https://{d}/salud/", wait_until="load")
        pg.evaluate("""k=>{document.body.innerHTML='<div class="cf-turnstile" data-sitekey="'+k+'"></div>';
          const s=document.createElement('script');s.src='https://challenges.cloudflare.com/turnstile/v0/api.js';document.body.appendChild(s)}""", key)
        pg.wait_for_timeout(12000)
        print(d, "NO autorizado (error 400)" if fallos else "autorizado OK")
        pg.close()
    b.close()

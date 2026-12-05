# QuiÃ©n estÃ¡ trabajando AHORA en este proyecto
# Una lÃ­nea por agente: AAAA-MM-DD HH:MM | agente | tarea | archivos o carpetas
# AgrÃ©gala al empezar y bÃ³rrala al terminar. Regla: D:\proyectos\COORDINACION_AGENTES.md


2026-11-24 22:13 | opencode | servidor local :8100 abierto para que Percy revise (--noreload); acceso de staff/operaciÃ³n a su cuenta en local y producciÃ³n | proceso :8100, BD local y Supabase prod, .agentes\en_curso.md, .agentes\bitacora.md
2026-11-26 18:00 | opencode | Percy pidió buscar y corregir vulnerabilidades; CSRF GET en contactar + endurecer validación adjuntos chat | directorio/contacto.py, chat/forms.py, templates contacto/pedidos, .agentes/*
2026-11-26 10:33 | opencode | Percy: «manda ahorita para verlo». Envío INMEDIATO y manual, fuera del plan, a 1 grupo (`CONO NORTE`) con el texto nuevo que dice que la web centraliza información de Facebook, WhatsApp y TikTok. Es salida explícita de la pausa de 3 h que él pidió; cancelo `ChambaTexClientes1225` para no duplicar. NO envío a los otros 7 hasta que Percy valide la captura | publicidad\campanas\chambatex-usuarios-clientes.json, hipertex-publicar\estado_whatsapp.json, logs\capturas, tareas programadas, .agentes\ | *.bak.20261126ahora

2026-11-26 10:26 | opencode | council UX/UI onboarding bienvenida (desktop+mobile), revisar obligatoriedad, deploy | cuentas/views.py, cuentas/forms.py, templates/cuentas/bienvenida.html, static/css/chambatex.css, static/js/chambatex.js, tests/test_onboarding.py, .agentes/*
2026-11-26 10:30 | opencode | Percy: «deploya». Despliego HEAD 7d656c1 (seguridad CSRF) + QR/onboarding ya aprobados y logs de Telegram; excluyo `publicidad/` y no toco la sesión activa de bienvenida de las 10:26 | copia Temp\opencode\chambatex_deploy_seguridad_20261126, Vercel prod, .agentes/* | *.bak.20261126deployseguridad
2026-11-26 16:29 | opencode | Percy: «corrige todo y deploya». Council: 1 ficha por cuenta, etiquetas de avisos, textos de pago/prueba/planes y cupo de pedidos; deploy Vercel. No toco la línea de seguridad de las 18:00 ni `publicidad/` | cuentas\forms.py, cuentas\views.py, avisos\models.py, avisos\views.py, avisos\servicios.py, directorio\models.py, templates\avisos\*, templates\cuentas\bienvenida.html, docs\PLAN_EMBUDO.md, tests, .agentes\* | *.bak.20261126corrige

2026-11-26 21:53 | opencode | Percy: «simulemos, yo escaneo el QR y quiero ver qué sigue». Preparo simulación en esquema dev de Supabase: copio número/titular de Yape de prod a dev, creo usuario de prueba con clave, levanto servidor en 0.0.0.0:8100 (192.168.1.100) para que Percy lo abra desde su celular. Dos rondas de council de pagos aplicadas y verificadas (QR 320px móvil, pasos numerados, copy sin jerga, SLA honesto, a11y de errores/radios). Reinicié SOLO mi :8100 (PID 171216) con pooler 6543 porque el de sesión 5432 agotó 15 clientes. Sigo esperando la captura real de Percy para aprobar el Pago id 1 y verificar la suscripción. NO toco prod, bots, tareas ni :8000 | BD Supabase dev, proceso :8100, .agentes\\* | *.bak.20261126simuloyape, *.bak.20261126consejopagos, *.bak.20261126counciluxui





2026-11-26 23:49 | opencode | Túnel cloudflared abierto en `https://candles-children-charge-give.trycloudflare.com` para que Percy abra el Pago 1 desde Telegram. Link mágico dev-only (`sitio\views.py:45`, `config\urls.py:38`) verificado 2/2 + 300/300 y ya incluido en el deploy integral `dpl_5Ja8AubARP9c5azUQCkpN4AQWU5G`; en prod da 404. Envié captura real del Pago 1 como foto y un link nuevo al último mensaje de Telegram. NO toqué BD de negocio, bots, tareas ni :8000 | proceso :8100, túnel cloudflared, .agentes\* | *.bak.20261126reabretunnel, *.bak.20261126magiclink, *.bak.20261127deploytotal









2026-11-27 17:45 | claude | Percy «okey todo eso»: Mi nombre (cuenta), URL de ficha nueva al renombrar con redirección, alertas S/5 para maquinistas, plan del taller (destacado en mural, ver postulantes, avisar coincidentes), invitación al taller importado. Migraciones + council + deploy | cuentas/*, directorio/{models,views,forms}.py, avisos/*, templates (base, ficha, mi_ficha, avisos/*, cuentas/*), static, tests, migraciones nuevas

2026-11-28 08:52 | claude | Percy «sigue»: relanzo forzar_fb para los 7 grupos restantes de chambatex-video-leads (captura de «Tu contenido» al bot de ChambaTex) | hipertex-publicar estado.json, logs, perfil FB publicar

2026-11-29 17:33 | opencode | Percy «corrige todo y deploya»: corregir hallazgos council + e2e y desplegar a Vercel prod. No toco publicidad/, :8100 ni :8101 | templates/base.html, templates/guia/inicio.html, templates/directorio/*, templates/avisos/*, static/css/chambatex.css, guia/views.py, directorio/busqueda.py, sitio/context.py, tests/e2e_*.py, .agentes/*, Vercel prod | *.bak.20261129opencodecorregir






2026-12-01 15:00 | claude | Portada: atajo «Busco servicio» → «Busco personal» (/maquinistas/), servicios pasan a «También en» | templates/guia/inicio.html, guia/views.py, static/js/chambatex.js
2026-12-01 16:45 | opencode | Percy: «/lanzar → Publicar ahora y nada». Diagnóstico: el bot lanzaba el script con `shutil.which("python")` (puede ser el alias de Microsoft Store, no arranca) y sin captura de salida. Fix: usar el python del venv (PY) absoluto, redirigir stdout/stderr a publicidad/logs/lanzar_bot_*.log y confirmar por Telegram con fallback si el editar falla. Reinicio del bot pendiente | telegram_bot/bot.py | *.bak.20261201lanzarfix

2026-12-03 20:36 | Claude | Opinión personalizada de usuarios registrados (app nueva opiniones) | opiniones/*, templates/opiniones/*, +1 línea en config/settings.py, config/urls.py, templates/base.html
2026-12-04 10:15 | claude | Deploy integral: avisos multi-adjunto, directorio novedades/ayudantes, sitio visitas/embudo, opiniones app, publicidad pesos/horas-pico, onboarding videos, tests + push a GitHub + deploy Vercel prod | todos los archivos modificados (133 archivos), migraciones nuevas, .agentes/*
2026-12-04 11:55 | claude | Percy: "deploya todo" - verificación post-deploy d738ffb (ya en Vercel prod) y próximos pasos council | .agentes/*, verificación producción
2026-12-04 12:00 | claude | Implementar 18 hallazgos council (5 bloqueante, 7 importante, 6 menor): navegación unificada, multi-aviso lote, filtro prenda+confiabilidad, a11y, tokens, mi_ficha por rol, valoración 10/10 | templates/base.html, avisos/*, directorio/*, opiniones/*, static/css/chambatex.css, static/js/chambatex.js
2026-12-04 17:30 | claude | Implementar hallazgos council: navegación unificada (base.html top/bottom), multi-aviso lote (avisos/nuevo), filtro prenda+confiabilidad (directorio/views.py + templates), a11y focus-visible/aria/targets, tokens consistentes | templates/base.html, avisos/nuevo.html, avisos/views.py, directorio/views.py, directorio/explorar.html, static/css/chambatex.css, static/js/chambatex.js, opiniones/templates/*
2026-12-04 18:00 | claude | Implementando 5 hallazgos BLOQUEANTES: 1) Navegación unificada top/bottom, 2) Multi-aviso lote flow, 3) Filtro prenda + badges confiabilidad, 4) Accesibilidad focus-visible/aria/targets, 5) Tokens consistentes | templates/base.html, avisos/nuevo.html, avisos/views.py, directorio/views.py, directorio/explorar.html, static/css/chambatex.css
2026-12-04 19:45 | claude | Implementando multi-aviso "lote" flow en avisos/nuevo.html y avisos/views.py: checklist de prendas, lote_id, display de cuota | avisos/nuevo.html, avisos/views.py, avisos/forms.py
2026-12-04 20:00 | claude | Agregando campo lote_id al modelo Aviso, actualizando _nuevo_lote para usar lote_id y mostrar cuota tras creación | avisos/models.py, avisos/views.py, avisos/servicios.py


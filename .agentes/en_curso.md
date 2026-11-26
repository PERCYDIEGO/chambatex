# QuiÃ©n estÃ¡ trabajando AHORA en este proyecto
# Una lÃ­nea por agente: AAAA-MM-DD HH:MM | agente | tarea | archivos o carpetas
# AgrÃ©gala al empezar y bÃ³rrala al terminar. Regla: D:\proyectos\COORDINACION_AGENTES.md


2026-11-24 22:13 | opencode | servidor local :8100 abierto para que Percy revise (--noreload); acceso de staff/operaciÃ³n a su cuenta en local y producciÃ³n | proceso :8100, BD local y Supabase prod, .agentes\en_curso.md, .agentes\bitacora.md
2026-11-26 18:00 | opencode | Percy pidió buscar y corregir vulnerabilidades; CSRF GET en contactar + endurecer validación adjuntos chat | directorio/contacto.py, chat/forms.py, templates contacto/pedidos, .agentes/*
2026-11-26 10:33 | opencode | Percy: «manda ahorita para verlo». Envío INMEDIATO y manual, fuera del plan, a 1 grupo (`CONO NORTE`) con el texto nuevo que dice que la web centraliza información de Facebook, WhatsApp y TikTok. Es salida explícita de la pausa de 3 h que él pidió; cancelo `ChambaTexClientes1225` para no duplicar. NO envío a los otros 7 hasta que Percy valide la captura | publicidad\campanas\chambatex-usuarios-clientes.json, hipertex-publicar\estado_whatsapp.json, logs\capturas, tareas programadas, .agentes\ | *.bak.20261126ahora

2026-11-26 10:26 | opencode | council UX/UI onboarding bienvenida (desktop+mobile), revisar obligatoriedad, deploy | cuentas/views.py, cuentas/forms.py, templates/cuentas/bienvenida.html, static/css/chambatex.css, static/js/chambatex.js, tests/test_onboarding.py, .agentes/*
2026-11-26 10:30 | opencode | Percy: «deploya». Despliego HEAD 7d656c1 (seguridad CSRF) + QR/onboarding ya aprobados y logs de Telegram; excluyo `publicidad/` y no toco la sesión activa de bienvenida de las 10:26 | copia Temp\opencode\chambatex_deploy_seguridad_20261126, Vercel prod, .agentes/* | *.bak.20261126deployseguridad
2026-11-26 14:24 | opencode | Percy: «deploya todo». Despliego el onboarding de cuenta → búsqueda desde copia limpia, sin `publicidad/` ni secretos; verifico rutas, health y bitácora | Temp\opencode\chambatex_deploy_onboarding_20261126, Vercel prod, .agentes\* | *.bak.20261126deployonboarding

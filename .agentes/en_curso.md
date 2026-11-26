# QuiÃ©n estÃ¡ trabajando AHORA en este proyecto
# Una lÃ­nea por agente: AAAA-MM-DD HH:MM | agente | tarea | archivos o carpetas
# AgrÃ©gala al empezar y bÃ³rrala al terminar. Regla: D:\proyectos\COORDINACION_AGENTES.md


2026-11-24 22:13 | opencode | servidor local :8100 abierto para que Percy revise (--noreload); acceso de staff/operaciÃ³n a su cuenta en local y producciÃ³n | proceso :8100, BD local y Supabase prod, .agentes\en_curso.md, .agentes\bitacora.md
2026-11-26 07:47 | opencode | deploy final: restaurar confianza desde 81ae6a1^, migrar Supabase prod/dev, commit/push y Vercel prod | BD Supabase prod/dev, Vercel prod, .agentes\{en_curso,bitacora}.md
2026-11-26 07:22 | opencode | Percy pidi? deploy protecci?n anti-cuentas falsas (Turnstile + rate limit + verificaci?n celular para acciones sensibles); implementar solo esto, sin tocar cambios ajenos | cuentas/*, sitio/limites.py, config/settings.py, avisos/views.py, chat/views.py, resenas/views.py/servicios.py, directorio/views.py, templates/cuentas/*, templates/base.html o includes, .agentes/* | en_curso.md.bak.20261126deploy, bitacora.md.bak.20261126deploy
2026-11-26 07:59 | opencode | Percy: «hazlo todo»: cargar 916165543 en Yape/Plin, poner TELEGRAM_* en Vercel, desplegar desde copia limpia y reiniciar la tarea del bot | BD SQLite local y Supabase prod, Vercel prod, tarea «ChambaTex - Telegram», .agentes/* | *.bak.20261126final

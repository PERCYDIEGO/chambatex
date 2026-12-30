# Quién está trabajando AHORA en este proyecto
# Una línea por agente: AAAA-MM-DD HH:MM | agente | tarea | archivos o carpetas que toca

2026-12-27 14:30 | claude | Verificar estado de publicación ChambaTex con monitor-scraping
- CORREGIDO: fb-001 tiene publica=True y rol=lee_publica en el monitor; 136 grupos listos
- SOLUCION: facebook_bot.py usa puerto_cdp = 9285 (cálculo hash: CDP_BASE 9222 + hash(fb-001)%500)
- CORREGIDO: grupos_facebook.json es {"grupos": [...]}, armar_plan_fb() retorna items directamente
- CREADO: abrir_sesion_facebook.py - script para abrir Chrome con perfil ChambaTexFacebook
- Monitor SC recién reiniciado: estado_sesion=None (pendiente de sincronizar)
- Ningún Chrome abierto - monitor debe abrir sesiones automáticamente
| facebook_bot.py, lanzar_publicidad.py, grupos_facebook.json, abrir_sesion_facebook.py


2026-12-28 16:28 | Codex | Montaje del episodio 2 de Tío ChambaTex | datos/videos/tio_chambatex/ep2_fuente, tio_chambatex_ep2.mp4, _entregas/tio-chambatex-ep2 | paso: preparar voces y composición



# TAREA ACTUAL (reanudada):
# 2026-12-28 HHH | claude | Implementar iconos por prenda y captura original en clientes de ChambaTex | pendiente de confirmación de Percy

2026-12-29 09:25 | Codex | Control de aprobación de episodios Tío ChambaTex | .claude/worktrees/tio-framework/publicidad/tio_chambatex/tio.py | paso: corregir el número activo y bloquear trabajos adelantados



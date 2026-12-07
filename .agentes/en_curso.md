2026-12-07 12:15 | claude | VERIFICANDO: Cambios CSS de mural pendientes de commit. Error 500 previo ya corregido. Necesario hacer commit y deploy para que el fix del mural se vea en producción. | static/css/chambatex.css

2026-12-07 12:20 | claude | PROBLEMA LOCAL: Procesos colgados en puerto 8100 impeden ver los cambios CSS. Los cambios están en el archivo pero no se aplican hasta que se reinicie el servidor. Necesario detener procesos antiguos y reiniciar. | localhost:8100

2026-12-07 12:25 | claude | SERVIDOR REINICIADO (sin auto-reloader). Verificarando que CSS se sirve correctamente con hash de versión actualizado. | localhost:8100 | en_curso.md | en_curso.md

2026-12-07 06:15 | opencode | Percy: commit del CSS del mural y deploy oficial a produccion (home daba 500 y CSS sin el cambio). Respaldo .bak.20261207deploy antes de editar | static/css/chambatex.css, .agentes/, capturas/20261207-mural-*
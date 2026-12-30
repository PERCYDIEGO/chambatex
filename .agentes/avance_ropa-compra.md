# avance: compra de máquinas + ropa por mayor (OK de Percy 22-12-2026, incluye deploy y reinicio; NO push)
Copia: .claude/worktrees/ropa-compra, rama ropa-compra desde 0e60309 (producción). NO partir de main.
- [x] ChambaTex: traer a9371ea, categoría «Ropa por mayor» (Codex, tarea ropa-t1)
- [x] Monitor: ropa_mayorista.py + filtros.py (solo si el filtro actual no asigna tipo) + etiquetas y pruebas
- [x] Suite, capturas 1440/390, council, Telegram
- [x] Commit, migrar y desplegar con verificar_predeploy.ps1 desde la copia
- [x] Llevar a la carpeta principal: buzon_consumidor.py, importar_avisos_leads.py, models.py, migración
- [x] DESPUÉS: tipos en registro_cuentas.json, resetear recibos `tipo_sin_regla_en_destino`, reiniciar panel/lectores/buscador
- [x] Bitácoras, memoria segmentos-leads, borrar avance_leads_reglas.md y este archivo
OJO: usa la migración avisos 0028; la rama texto-pedidos también la tenía prevista: esa debe pasar a 0029.

HECHO 23:18: 12 recibos repuestos; 5 publicados, 7 descartados por texto insuficiente.

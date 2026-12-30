# avance: texto del cliente en los pedidos (Percy dio OK, incluye deploy; NO push)
Copia: .claude/worktrees/texto-pedidos, rama texto-pedidos desde 0e60309 (producción). NO partir de main.
HECHO: avisos/texto_pedido.py (sin commit), probado con 215 pedidos reales: 174 con texto, 41 vacíos.
CODEX BLOQUEADO (ronda 1, no tocó nada): pidió aclarar quién hace capturas y Telegram. Relanzar texto-t1 con --continuar diciendo «capturas, Telegram, council y bitácora los hace Claude; tú solo código y pruebas». Hará: campo, migración 0028, importador, plantillas, privacidad, pruebas.
FALTA:
1. `CT despues --tarea texto-t1`, revisar, pruebas (+ tests.test_actualizacion_leads), `CT cerrar`.
2. scripts/exportar_leads.py (solo existe en la carpeta principal, sin git): `texto` en `_pedidos_clientes()` = post de `_partes_publicacion` si encontrado_en=publicacion; texto antes de «[Texto de la imagen]» si mensaje; "" si no. Sumarlo a la tupla de fusión y corregir el docstring.
3. Capturas ANTES (prod: usar https://chambatex.pe, www redirige 308) y DESPUÉS 1440/390/oscuro, council, Telegram.
4. Commit, volver a mirar deploys.log, migrar y desplegar con verificar_predeploy.ps1 desde la copia. Las .agentes/snap y .bak de la copia pueden ensuciar el árbol.
5. DESPUÉS de migrar Supabase: llevar modelo, migración, importador y texto_pedido.py a la carpeta principal (la carga corre con esos archivos). Una vuelta completa en vigilar.log y ver el lead 2394927764676506.
6. Bitácora, borrar línea de en_curso, memoria chambatex-leads-clientes.
PENDIENTE aparte: sitio/buzon_consumidor.py crea pedidos sin texto (lo edita otra sesión).

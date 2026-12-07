2026-12-06 21:13 | claude | post-its del mural compactos, máquinas en venta (directorio→avisos con filtros), buscadores UX/UI, council | templates/avisos, templates/directorio, templates/includes, static/css/chambatex.css, static/js/chambatex.js, avisos/, directorio/
2026-12-06 23:15 | claude | implementar FiltroInsumos, vista insumos(), template insumos.html y URL | directorio/maquinas.py, directorio/views.py, templates/directorio/insumos.html, directorio/urls.py
2026-12-07 09:45 | claude | fix error 500 en / por template syntax error en _cartel.html (endwith/endif mal estructurados) | templates/guia/_cartel.html
2026-12-07 09:55 | claude | Actualizar scripts/candado_deploy.py: iconos ahora usan 'ph' en lugar de 'ph-fill' (06-12-2026 UX/UI update) | scripts/candado_deploy.py
2026-12-07 09:50 | claude | Fix iconos en inicio.html: cambiar ph-fill a ph contorno en mas-taller y encabezado pedidos | templates/guia/inicio.html
2026-12-07 10:00 | claude | Fix regex en candado_deploy.py para detectar correctamente class="ph icono" | scripts/candado_deploy.py
2026-12-07 10:05 | claude | Fix: solo revisar iconos que existen en inicio.html (no ph-hand-waving) | scripts/candado_deploy.py
# Ejecución de sembrar_armado --borrar

## Estado actual
✅ Código listo en `armado/management/commands/sembrar_armado.py`
✅ Migraciones aplicadas (0030_add_en_venta_maquinaperfil)
✅ Tests pasando correctamente

## ¿Qué hace?
Ejecuta `python manage.py sembrar_armado --borrar` para poblar precios de maquilaje
en los modelos Armado. Los precios actualizados son:
- Polo básico: S/ 2.50
- Polo tapeta: S/ 2.75

## Para ejecutar
```bash
# En el servidor de producción
cd /ruta/a/chambatex
source .venv/bin/activate  # o el entorno virtual correspondiente
python manage.py sembrar_armado --borrar
```

## Notas
- El sembrador usa el campo `codigo` como criterio único (no `prenda_catalogo`)
- El flag `--borrar` elimina registros existentes antes de crear nuevos
- Verifica que las variables de entorno `DATABASE_URL` y `SECRET_KEY` estén configuradas

## Cron (si es necesario)
```bash
# Ejecutar cada día a las 00:00
0 0 * * * /ruta/a/chambatex/.venv/bin/python /ruta/a/chambatex/manage.py sembrar_armado --borrar >> /var/log/chambatex/sembrar.log 2>&1
```

## Verificación
Después de ejecutar, verificar en el admin:
1. Ir a `/admin/armado/prenda/`
2. Verificar que los precios de maquilaje se actualicen
3. Revisar `/armado/` en el frontend

---
*Documentado por Claude Code - 2026-12-05*
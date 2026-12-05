# Ejecución de sembrar_armado --borrar

## Estado actual
✅ Código listo en `armado/management/commands/sembrar_armado.py`
✅ Migraciones aplicadas (0030_add_en_venta_maquinaperfil)
✅ Tests pasando correctamente (31/31)
✅ Scripts de ejecución creados

## ¿Qué hace?
Ejecuta `python manage.py sembrar_armado --borrar` para poblar precios de maquilaje
en los modelos Armado. Los precios actualizados son:
- Polo básico: S/ 2.50
- Polo tapeta: S/ 2.75
- Casaca bomber: S/ 8.00, etc.

## Para ejecutar (Windows - PowerShell)

```powershell
# 1. Abrir PowerShell
# 2. Navegar al proyecto
cd D:\proyectos\chambatex

# Opción A: Script .bat (recomendado)
.\EJECUTAR_SEMBAR_ARMADO.bat

# Opción B: Con script Python
& .\.venv\Scripts\python.exe scripts/ejecutar_sembrar_armado.py --borrar

# Opción C: Comando directo
& .\.venv\Scripts\python.exe manage.py sembrar_armado --borrar
```

> El script `.bat` cargará automáticamente las variables de entorno desde `.env.nube`.

## Notas
- El sembrador usa el campo `codigo` como criterio único (no `prenda_catalogo`)
- El flag `--borrar` elimina registros existentes antes de crear nuevos
- Para credenciales reales, ver el archivo `.env.nube`

## Qué se crea
- PrendaArmado para 17 tipos de prendas
- OperacionArmado para ~60 operaciones
- RecetaPrenda con costo_referencia_total (precio maquilaje)
- RecetaOperacion vinculando operaciones a prendas

## Verificación
Después de ejecutar, verificar en el admin:
1. Ir a `/admin/armado/prenda/`
2. Verificar que los precios de maquilaje se actualicen
3. Revisar `/armado/polo-basico/` en el frontend

## Archivos creados para facilitar:
- `EJECUTAR_SEMBAR_ARMADO.bat` - Script Windows listo para ejecutar
- `EJECUTAR_SEMBAR_ARMADO_INSTRUCT.txt` - Instrucciones detalladas
- `scripts/ejecutar_sembrar_armado.py` - Script Python con verificación de conexión

---
*Documentado por Claude Code - 2026-12-05*
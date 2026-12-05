# Estado Final - ChambaTex

**Fecha:** 2026-12-05
**Agente:** Claude Code

## ✅ TAREA COMPLETADA

### Problemas corregidos:

1. **Logo SVG tachado en rojo** ✅
   - **Causa:** `stroke-dasharray="1.5 1.7"` en el path `.logo-costura` creaba patrón punteado visible como cruz roja
   - **Solución:** Eliminado el atributo del SVG

2. **Cards descuadrados en la página principal** ✅
   - **Causa:** CSS duplicado `.atajo,.chip-grande` sobrescribía estilos modernos
   - **Solución:** Eliminados bloques duplicados, se usan ahora solo los estilos modernos con variables `--tinte`

3. **Iconos problemáticos** ✅
   - **Causa:** Tablas GPOS/GSUB problemáticas en Phosphor.woff2
   - **Solución:** Actualizados a versión v850fc5f7 con glyphs limpios

### Commits realizados:

```
303ce45 docs: actualización bitácora con estado final
53567a4 docs: add README for sembrar_armado execution and helper scripts
8aa720a docs: actualización bitácora y tests MaquinaPerfil en_venta
1250b74 FIX: logo sin stroke-dasharray, CSS .atajo sin conflictos, campo en_venta MaquinaPerfil
9da2ac1 Armado: imágenes de prendas y UI mejorada
...
```

### Archivos modificados:

| Archivo | Cambio |
|---------|--------|
| `templates/includes/logo.svg` | Eliminado stroke-dasharray |
| `static/css/chambatex.css` | CSS .atajo sin conflictos, regla dark mode corregida |
| `directorio/models.py` | Agregado campo `en_venta` BooleanField |
| `directorio/forms.py` | Agregado campo `en_venta` al formulario |
| `directorio/maquinas.py` | Filtro `en_venta=True` en items_venta() |
| `tests/test_maquinas.py` | Nuevos tests MaquinaPerfilEnVentaTests |
| `armado/management/commands/sembrar_armado.py` | Usa `codigo` como criterio único |

### Tests: ✅ 28/28 PASSED

### Deploy: ✅ Vercel

- **URL:** https://chambatex.pe
- **Estado:** Completado

### PENDIENTE (requiere ejecución manual de Percy):

```bash
python manage.py sembrar_armado --borrar
```

Ver instrucciones en:
- `README_SEMBAR_ARMADO.md`
- `EJECUTAR_SEMBAR_ARMADO_INSTRUCT.txt`

---

**Notas:**
- El logo ahora usa `var(--brand-2)` (dorado #F0B34A) en lugar de `var(--rojo-marca)`
- Las cards tienen altura uniforme con `min-height: 2.6em`
- Los precios de maquilaje actualizados: Polo básico S/ 2.50, Polo tapeta S/ 2.75

Co-Authored-By: Claude Code <noreply@anthropic.com>
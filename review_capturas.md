# Review visual - ChambaTex atajos portada

## Cambios realizados
1. **CSS .atajo**: Cards de atajos uniformizadas con grid/flex
2. **Logo**: Usa `var(--brand-2)` = #F0B34A (ámbar)  
3. **Iconos**: Usan clases `ph` correctamente (no `ph-fill`)
4. **Media query desktop**: 4 columnas a partir de 1000px
5. **Mobile**: min-height ajustado a 80px en < 560px

## Archivos modificados
- static/css/chambatex.css (backup: chambatex.css.bak.20261205d)
- templates/guia/inicio.html (sin cambios, solo verificación)

## Capturas necesarias
- Desktop 1440px: https://127.0.0.1:8100/
- Mobile 390px: viewport 390x844
- Dark mode: prefers-color-scheme: dark

## Estado actual de pruebas
- Tests Django: 519/520 (1 error pywebpush no crítico)
- Deploy Vercel: pendiente cache invalidation
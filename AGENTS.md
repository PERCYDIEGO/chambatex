# ChambaTex: guía para agentes

Responde en español. Contexto del proyecto: `CLAUDE.md` y `README.md`. No es Hipertex.

## Coordinación entre agentes (OBLIGATORIO)
Claude y Hermes trabajan en este proyecto. Antes de editar, sigue `D:\proyectos\COORDINACION_AGENTES.md`:
1. Lee `.agentes\en_curso.md` y el final de `.agentes\bitacora.md`. Si otro agente está con los mismos archivos
   (menos de 3 h), no los toques: pregunta a Percy.
2. Anota tu línea en `en_curso.md`, deja respaldo `.bak.AAAAMMDD` antes de editar y no reviertas ni reinicies
   lo que hizo o lanzó otro agente.
3. Al terminar, escribe en `bitacora.md` qué cambiaste y borra tu línea de `en_curso.md`.

## Regla oficial de verificación visual (OBLIGATORIA)
Ningún cambio de la web se considera terminado hasta tener captura de pantalla que demuestre que quedó corregido.
1. Tomar como mínimo una captura móvil (`390×844`) y una de escritorio (`1440×900`).
2. Guardarlas en `capturas/AAAAMMDD-descripcion-movil.png` y `capturas/AAAAMMDD-descripcion-desktop.png`.
3. Entregar las capturas (o su ruta exacta) en la respuesta final, junto con una frase de qué se ve corregido.
4. Si no hay captura, el cambio no está terminado y no se despliega.

## Deploy a producción: push NO es deploy (OBLIGATORIO)
- `git push` a main **no publica nada**: el proyecto Vercel no tiene Git conectado. La única vía es
  `DEPLOY_PRODUCCION.bat` o `scripts\verificar_predeploy.ps1 -Desplegar`.
- Antes de desplegar, commit de todo lo que va: el script sube exactamente HEAD (`git archive`) y el candado
  rechaza el árbol sucio.
- No está desplegado hasta verificarlo en la web real: `/` → 200 y el HTML/CSS de producción contiene el cambio,
  y en `.agentes\deploys.log` hay una línea nueva con su `dpl_...`.
- Nunca anotes "deploy" en la bitácora por un push; anota el ID/URL que imprime el script.
- Si local no muestra un cambio no es "hash cacheado" ni el servidor: con `DEBUG=true` se recalcula por request.
  Si falta en producción, simplemente no se desplegó.

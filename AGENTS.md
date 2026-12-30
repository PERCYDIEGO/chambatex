# ChambaTex: guía para agentes

Responde en español. Contexto del proyecto: `CLAUDE.md` y `README.md`. No es Hipertex.

## Facebook: cuenta y página (OBLIGATORIO)
- La página ChambaTex (`https://www.facebook.com/profile.php?id=100075436767104`) se administra desde la cuenta
  personal **percy.licaresascona**, la misma del perfil
  `D:\proyectos\hipertex\hipertex-avisos\perfiles\facebook_hipertex` (verificado 13-12-2026).
- Para publicar o responder como ChambaTex, usar **Cambiar** a la página ChambaTex; no publicar como el perfil
  personal ni crear otra cuenta.
- La cuenta también administra otros activos; no asumir que todo lo que aparece en el perfil es ChambaTex. Si hay
  que usar otra sesión, confirmar con Percy.
- **Configurado 25-12-2026 (regla de Percy: «que sea de la página, no de mi perfil»):** el `actor` de página
  vive en `D:\proyectos\monitor-scraping\datos\registro_cuentas.json` (`fb-001`, `tipo: pagina_facebook`); nunca
  hardcodear el ID. `ejecutar_publicidad.py` y `lanzar_publicidad.py` propagan `HIPERTEX_FB_ACTOR_ID` /
  `HIPERTEX_FB_ACTOR_NOMBRE`, `hipertex-publicar\facebook_bot.py` intenta «Cambiar» y exige cookie `i_user` igual
  al actor antes de publicar (si no, aborta sin escribir), y `hipertex-avisos\leer_chambatex.py` resuelve `PAGINA`
  del registro y la exige al abrir la sesión de comentarios/respuestas. Publicar o responder como perfil personal
  está prohibido.

## Coordinación entre agentes (OBLIGATORIO)
Claude, Hermes y OpenCode trabajan en este proyecto. Antes de editar, sigue `D:\proyectos\COORDINACION_AGENTES.md`:
1. Lee `.agentes\en_curso.md` y el final de `.agentes\bitacora.md`. Si otro agente está con los mismos archivos
   (menos de 3 h), no los toques: pregunta a Percy.
2. Anota tu línea en `en_curso.md`, deja respaldo `.bak.AAAAMMDD` antes de editar y no reviertas ni reinicies
   lo que hizo o lanzó otro agente.
3. Al terminar, escribe en `bitacora.md` qué cambiaste y borra tu línea de `en_curso.md`.

## Regla oficial de verificación visual (OBLIGATORIA)
Ningún cambio de la web se considera terminado hasta tener captura de pantalla que demuestre que quedó corregido.
1. Tomar **ANTES** y **DESPUÉS** de la vista donde se hizo el cambio, siempre móvil (`390×844`) y
   escritorio (`1440×900`). Aplica a todo cambio web visible, también texto, CSS y espaciados.
2. Guardarlas en `capturas/AAAAMMDD-descripcion-{antes,despues}-{movil,desktop}.png`.
3. Marcar el cambio en la captura DESPUÉS con un recuadro rojo y la etiqueta `CAMBIO` (varios: `CAMBIO 1`,
   `CAMBIO 2`…). Añade flecha, subrayado o zoom si ayuda a ubicarlo.
4. Enviar `ANTES` y `DESPUÉS` marcado a **@Pc_percy_bot**, más una **lámina comparativa** y **zoom** si el cambio
   es pequeño o hay varios, con
   `python D:\proyectos\herramientas\enviar_telegram.py --texto "..." --antes ... --despues ... --marca x,y,ancho,alto --comparar --zoom`
   (repite `--marca`). El script lee el token de `C:\claude-telegram\config.json`; no lo imprimas.
5. Entregar las capturas (o su ruta exacta) en la respuesta final, junto con una frase de qué se ve corregido.
6. Sin captura (y sin envío a Telegram) el cambio no está terminado y no se despliega.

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

## Actualización de leads: lo que NO se debe hacer (OBLIGATORIO, caída del 11 al 13-12-2026)
La tarea «ChambaTex - actualizar leads» corre `scripts\vigilar_actualizacion.ps1` → `sincronizar_hipertex.ps1` →
importadores, **con los archivos de esta carpeta tal como están, aunque no tengan commit**: lo que guardas aquí entra en
la siguiente vuelta, sin deploy de por medio.
1. **NO cambies la conexión a una sola dirección** ni la escribas a mano en esos dos scripts. `db.<ref>.supabase.co` es
   solo IPv6. La conexión sale de `scripts\conexion_nube.ps1`: primero el pooler, la directa solo de respaldo.
2. **NO guardes un `.ps1` con tildes sin BOM.** Windows PowerShell 5.1 lo lee como ANSI: salen «ActualizaciÃ³n» y
   `verificar_predeploy.ps1` dejó de ejecutarse. «Reparar mojibake» no es quitar el BOM.
3. **NO hagas reemplazos masivos de caracteres** en el código: uno cambió `Ñ¿` por `ѿ` dentro de una regla de
   `importar_hipertex.py`. Revisa el `git diff` línea por línea.
4. **NO consultes la base aviso por aviso** en un importador: en la nube son ~0.1 s cada consulta y hay miles. Lee todo
   de una vez (`avisos_guardados`) y escribe solo lo que cambió.
5. **NO amplíes días ni cantidades sin medir** cuánto dura la carga. Pasar a 30 días la llevó de ~13 a 36-47 min, y a los
   45 se corta. Si pasa de 20 min, arregla la lentitud; no subas el límite.
6. **NO edites `importar_hipertex.py` por gusto**: cualquier cambio, hasta un espacio, obliga a revisar todas las fichas.
7. **NO borres `datos\sincronizar.lock` ni mates la carga** si está corriendo. El candado de una carga cortada se libera solo.
8. **NO digas «ya quedó» porque el log dice OK.** Espera una vuelta completa y mira `datos\vigilar.log` (hora y minutos) y
   el estado en el admin o en Telegram.
9. **NO despliegues con `-IncluirSinCommit`** sin OK de Percy, ni toques `git config`, ni pises un archivo con una versión
   vieja: `1405cd6` borró así CSS que ya estaba en la web. Antes del commit, revisa en el diff lo que se ELIMINA.

Antes de terminar un cambio aquí: `manage.py test tests.test_actualizacion_leads` (vigila los puntos 1, 2 y 4).

## Bot de Telegram: nunca se queda stopeado (OBLIGATORIO, regla de Percy 25-12-2026)
El bot `@Chambatex_percy_bot` se recupera solo; **no lo dejes detenido** ni lo revives a mano salvo prueba explícita.
1. `bot.py` reintenta `getMe`/`getUpdates` sin salir (backoff tope 30 s) y escribe `telegram_bot\latido.json` (`ok`/`sin_red`, utc, pid). `abrir_telegram()` usa IPv4 para `api.telegram.org` (IPv6 falla y añade ~11 s por llamada).
2. La tarea «ChambaTex - Telegram» se instala con `telegram_bot\instalar_inicio.ps1` (`-StartWhenAvailable -DontStopOnIdleEnd -RestartCount 999`, disparo cada 5 min) y «ChambaTex - vigilar bot Telegram» corre `scripts\vigilar_bot_telegram.ps1` cada 5 min: habilita la tarea si está deshabilitada y reinicia el bot si el latido pasa de 180 s. Un latido `sin_red` fresco NO se reinicia (bot vivo reintentando red).
3. **Un servicio = un proceso:** para reiniciar usa `telegram_bot\reiniciar_bot.bat` (cierra solo el PID del puerto 47831); nunca hagas `taskkill` masivo de `python.exe` ni toques el monitor (:8095) ni `C:\claude-telegram\bot.py`.
4. Verificación: `manage.py test tests.test_bot_autorecuperacion` y latido fresco en `telegram_bot\latido.json`. Detalle en la memoria `bot-chambatex-auto-recuperacion.md`.

# Videos del Tío ChambaTex

**Panel:** doble clic en `ABRIR_PANEL_TIO.bat` (o `python tio.py panel`) y se abre http://127.0.0.1:8097. Secciones: Crear, Receta viral,
Prompt, Videos, Publicar y Personajes. Solo publica el botón «Publicar en…» (Facebook en grupos y en la página como reel e historia, WhatsApp y TikTok, con las cuentas y los topes del monitor); «Probar sin publicar» solo simula.

De un tema a un video, por comandos, desde esta carpeta:

```
python tio.py todo "la tendencia de hoy"   # guion + voces + una imagen por toma
python tio.py video 3                      # graba el MP4 cuando las muestras gusten
```

Paso a paso: `nuevo "<tema>"` · `revisar 3` · `voces 3 [--rehacer id,id]` · `muestras 3` · `video 3 [--reemplazar]`.
El tema se investiga solo; con `--contexto notas.txt` le das tus datos. Lee siempre el guion antes de grabar:
el chiste y la verdad de lo que promete ChambaTex los decide una persona.

| Qué | Dónde |
|---|---|
| Guion de cada episodio (se edita a mano) | `episodios/epNN-…/episodio.json`; formato en `ESQUEMA.md` |
| Voces ya pagadas del episodio | `episodios/epNN-…/voces/` (van al repo) |
| Video, mezcla y muestras | `episodios/epNN-…/salida/` (no van al repo; se rehacen) |
| Qué se puede dibujar y qué palabras lo exigen | `catalogo.json` + `motor/objetos.js` |
| Qué cumbia va con qué tema | `musica.json` (los MP3 están en `D:\proyectos\recursos\musica\cumbia_peruana`) |
| Episodios 1 y 2, voces aprobadas | `historico/`, `voces_aprobadas/`: no se borran |

**Regla de oro: lo que se dice, se ve.** Si una frase dice «la manga con el cuello», `revisar` no deja seguir con un
polo cualquiera. Para un objeto nuevo: dibújalo en `motor/objetos.js`, agrégalo con sus `palabras` en `catalogo.json`
y míralo en `motor/catalogo.html`.

**Guía con pantallas reales, siempre.** En celular o en computadora (`--equipo celular|pc`), cada episodio enseña los pasos reales de www.chambatex.pe según el público (`--publico
clientes|chamba|taller|personal`). Los pasos están en `guias.json` y las pantallas, copiadas de la web real, en `motor/web.js`: si la web cambia,
se renuevan con `python -X utf8 capturar_web.py` y se miran antes de usarlas. Nada de pantallas inventadas ni datos de personas reales. La voz de cada guía se graba una vez y se guarda en `voces_guias/`. Solo el episodio 3 va sin guía (`sin_guia`).

**Opciones por comando:** `--lugares gamarra,cliente --personajes tio,rosa,cliente --humor exagerado --estilo tio --equipo pc --largo larga --prompt "…"`.
Escenarios en `motor/lugares.js`; opciones válidas en `catalogo.json`.

**Tendencias:** se usa la situación, nunca a la persona real. Si está el Tío, el ridículo lo hace él.

**Receta viral** (sección del panel): los 8 pasos del video, qué logra cada uno y su texto, que se edita ahí y se guarda en `pasos_viral.json`;
«Volver al original» los repone desde `PASOS` en `guion.py`. En Videos, «Leer el guion por partes» muestra qué escena cumple cada paso.

**Prompt** (sección del panel): «Este episodio» muestra lo elegido y el pedido a la IA, que se puede reescribir solo para el próximo guion
(`--ajuste "…"` por comando); «Texto completo» es lo mismo que se envía (`guion.armar`). «Mis reglas» va en `consideraciones.txt`. Receta y reglas entran a todos los guiones
nuevos. Lo que el programa revisa siempre está en `REGLAS` (versión simple: `REGLAS_PANEL`).

**Cierre con sentido:** antes del cierre hay una toma `puente`: une el problema de la historia con lo que se hace en ChambaTex, sin
prometer resultados («¿Sin maquinista? Publica tu aviso en ChambaTex.»). `revisar` exige que nombre lo mismo que faltaba.

**Tema e idea:** el tema se escribe a mano o sale de «Traer tendencias de Perú» (titulares de Google; se usa la situación, nunca la persona). La idea se escribe
a mano o la propone la IA con «Inventar idea con IA». Los botones de calor, dengue, huaicos y lluvias salen de `temas_actuales` en `catalogo.json`.

**Objetos en la mano** (Personajes › Cómo agarran): cada objeto lleva en `motor/objetos.js` su línea en `AGARRES` (el punto por donde se coge). La mano va sola a ese punto y los
dedos quedan encima; `test_tio.py` lo mide con todos los personajes. Las prendas falladas llevan `"malogrado": true` en `catalogo.json` y no se
repiten las de los 3 episodios anteriores.

**Al azar:** en el panel, «Elegir al azar» marca público, 2 escenarios, de 2 a 3 personajes (el tope se cambia hasta 4), humor, música y guía. Si ya hay una idea, conserva el público. Se puede retocar o deshacer antes de generar.

**Personajes (28, por grupos):** en la sección Personajes, «Editar» cambia nombre, edad, quién es, cómo es y cómo habla. Lo editado va en `personajes.json`
(el original queda en `catalogo.json`) y vale para los guiones nuevos. El dibujo está en `TRAJES` (`motor/personajes.js`) y la voz en `voces.py`.
Personaje nuevo = su clave en esos tres archivos y en `grupos` de `catalogo.json`; `test_tio.py` avisa si falta alguno. Hasta 4 por episodio.

**Si Gemini no contesta en el guion real:** lo escribe la IA local de Hermes (puerto 8645). Las voces reales sí necesitan Gemini.

**Cupo de voces:** el plan gratis de Gemini da 10 al día y un episodio usa 6 a 8. Las voces listas no se repiten.
Una toma sin voz (`"voz": null` y `duracion`) no gasta cupo.

**Prueba y real:** en Crear se elige quién escribe el guion; en Videos hay un botón para cada video. *Prueba* es gratis: el guion lo escribe la IA de esta PC y las voces son de
Microsoft Edge (`VOCES_PRUEBA` en `voces.py`); el video queda como `salida/<episodio>-borrador.mp4`, con la marca BORRADOR, para
moldear la historia y no para publicar. *Real* es lo del episodio 1: Gemini escribe y pone las voces. Un guion de prueba también sirve
para el video real. Lo de prueba nunca pisa una voz ni un video final. A mano: `nuevo "<tema>" --modo prueba` · `producir 3 --prueba` · `producir 3`.
*Con Codex*, el guion lo escribe tu cuenta de ChatGPT (`--modo codex`), sin buscar tendencias. Codex solo escribe: el video después es de prueba o real, y las voces salen de los mismos sitios. Es la opción marcada en el panel: con la misma idea escribió mejores historias que la IA gratis (29-12-2026).

**Otro guion / Volver:** el guion actual se guarda en `anterior-NNN.json`; ninguna versión se pierde. Lo que el revisor
de guiones aún critica sale en la tarjeta como «Lo que aún se puede mejorar» (`avisos`).

Necesita FFmpeg, Playwright con Chromium, numpy, scipy, edge-tts y `GEMINI_API_KEY` en las variables de usuario.
Pruebas: `python -m unittest test_tio`.

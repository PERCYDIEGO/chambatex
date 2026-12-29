# Videos del Tío ChambaTex

**Panel:** doble clic en `ABRIR_PANEL_TIO.bat` (o `python tio.py panel`) y se abre http://127.0.0.1:8097. Ahí se elige tema,
prompt, a quién captar, escenarios, personajes, humor y estilo de guía, y se graban voces y video. No publica nada.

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

**Guía en el celular, siempre.** Cada episodio enseña los pasos reales de www.chambatex.pe según el público (`--publico
clientes|chamba|taller|personal`). Los pasos están en `guias.json` y las pantallas en `motor/pantallas.js`: si la web cambia,
se corrigen ahí. La voz de cada guía se graba una vez y se guarda en `voces_guias/`. Solo el episodio 3 va sin guía (`sin_guia`).

**Opciones por comando:** `--lugares gamarra,cliente --personajes tio,rosa,cliente --humor exagerado --estilo tio --prompt "…"`.
Escenarios en `motor/lugares.js`; opciones válidas en `catalogo.json`.

**Tendencias:** se usa la situación, nunca a la persona real. Si está el Tío, el ridículo lo hace él.

**Reglas del guion:** en el panel, «Ver reglas» (arriba a la derecha) lleva a la zona con «Tus consideraciones» (se guardan en
`consideraciones.txt` y entran a todos los guiones nuevos), lo que todo guion cumple (`REGLAS` y su versión simple `REGLAS_PANEL` en `guion.py`)
y cómo agarra cada personaje cada objeto.

**Objetos en la mano:** cada objeto lleva en `motor/objetos.js` su línea en `AGARRES` (el punto por donde se coge). La mano va sola a ese punto y los
dedos quedan encima; `test_tio.py` lo mide con todos los personajes. Las prendas falladas llevan `"malogrado": true` en `catalogo.json` y no se
repiten las de los 3 episodios anteriores.

**Al azar:** en el panel, «Elegir al azar» marca público, 2 escenarios, de 2 a 3 personajes (el tope se cambia hasta 4), humor, música y guía. Se puede retocar o deshacer antes de generar.

**Personajes (28, por grupos):** en el panel, «Editar» cambia nombre, edad, quién es, cómo es y cómo habla. Lo editado va en `personajes.json`
(el original queda en `catalogo.json`) y vale para los guiones nuevos. El dibujo está en `TRAJES` (`motor/personajes.js`) y la voz en `voces.py`.
Personaje nuevo = su clave en esos tres archivos y en `grupos` de `catalogo.json`; `test_tio.py` avisa si falta alguno. Hasta 4 por episodio.

**Si Gemini no contesta:** el guion lo escribe la IA local de Hermes (puerto 8645). Las voces finales sí necesitan Gemini.

**Cupo de voces:** el plan gratis de Gemini da 10 al día y un episodio usa 6 a 8. Las voces listas no se repiten.
Una toma sin voz (`"voz": null` y `duracion`) no gasta cupo.

**Voces de prueba:** si hoy no alcanza el cupo, el video sale igual con voces de Microsoft Edge (gratis, piden internet;
`VOCES_PRUEBA` en `voces.py`). Queda como `salida/<episodio>-borrador.mp4`, con la marca BORRADOR en la imagen: sirve para
moldear la historia, no para publicar. Nunca pisa una voz ni un video final. Con cupo, «Pasar a voces finales» (o
`producir 3`) graba las que faltan y borra el borrador. A mano: `producir 3 --prueba`.

**Otro guion / Volver:** el guion actual se guarda en `anterior-NNN.json`; ninguna versión se pierde. Lo que el revisor
de guiones aún critica sale en la tarjeta como «Lo que aún se puede mejorar» (`avisos`).

Necesita FFmpeg, Playwright con Chromium, numpy, scipy, edge-tts y `GEMINI_API_KEY` en las variables de usuario.
Pruebas: `python -m unittest test_tio`.

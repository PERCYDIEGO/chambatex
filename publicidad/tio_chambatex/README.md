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

**Tendencias:** se usa la situación, nunca a la persona real. El ridículo lo hace el Tío.

**Cupo de voces:** el plan gratis de Gemini da 10 al día y un episodio usa 7 u 8. Las voces listas no se repiten: si se
acaba, corre `voces` al día siguiente. Una toma sin voz (`"voz": null` y `duracion`) no gasta cupo.

Necesita FFmpeg, Playwright con Chromium, numpy, scipy y `GEMINI_API_KEY` en las variables de usuario.
Pruebas: `python -m unittest test_tio`.

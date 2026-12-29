# `episodio.json`: el guion que manda en todo

```json
{
 "numero": 3,
 "tema": "la tendencia del iPhone 18 Pro Max",
 "titulo": "El iPhone del Tío",
 "gancho": ["Tiene iPhone", "y no tiene chamba"],
 "musica": {"busca": "El Guapo", "motivo": "alguien que presume", "desde": 0},
 "pregunta_final": "¿Quién en tu taller es así?",
 "viral": {"frase": "copiada tal cual de una toma", "giro": "id de la toma justo antes de la guía", "por_que": "Por qué lo compartiría alguien del rubro."},
 "historia": {"quiere": "qué quiere el protagonista", "falla_por": "qué lo arruina", "por_eso": "en qué problema termina", "la_guia_resuelve": "cómo la guía ataca ese problema"},
 "descripcion": "Texto de la publicación. www.chambatex.pe #textil #gamarra #taller",
 "tomas": [
  {"id": "presume", "escena": "taller", "lugar": "taller", "voz": "tio", "texto": "Lo que se oye y se lee.",
   "estilo": "Orgulloso, a viva voz.", "subtitulos": ["Lo que se oye", "y se lee."],
   "maquina": "remalladora", "maquina_mala": false, "mesa": "hilo",
   "tio": {"pose": "muestra", "animo": "heroe", "objeto": "iphone", "accion": "entra"},
   "rosa": {"pose": "cadera", "animo": "renegon", "objeto": null},
   "plano": "objeto_tio", "efecto": "brillo", "pausa": 0.25},
  {"id": "busca", "escena": "celular", "voz": "tio", "texto": "…", "estilo": "…",
   "celular": {"titulo": "Pedidos para tu taller", "seccion": "Avisos", "busca": "polos",
     "ficha": {"objeto": "polo", "titulo": "Busco taller: 300 polos", "detalle": "Gamarra"},
     "chat": ["Hola, ¿sigue disponible?", "Sí, escríbeme al toque."]}},
  {"id": "puente", "escena": "cierre", "voz": "tio", "texto": "¿Taller sin pedidos? Busca clientes en ChambaTex."},
  {"id": "cierre", "escena": "cierre", "voz": "tio", "texto": "ChambaTex te conecta. Tú cierras el trato.",
   "archivo": "../../voces_aprobadas/B_t9.wav"}
 ]
}
```

- `voz`: `tio`, `rosa` o `null` (toma muda; entonces `duracion` en segundos es obligatoria).
- `tio: null` = todavía no está en escena. `objeto` puede ser texto (`"iphone"`) u objeto (`{"nombre":"cuenta","texto":"S/ 10.00"}`).
- `color_prenda` (opcional, arriba, junto a «tema»): blanco, celeste, amarillo, verde, morado o naranja. Pinta la prenda en todo el episodio; si falta, toca uno por número.
- `subtitulos` es opcional; si falta, se parte el `texto`. Unidos dicen lo mismo que `texto`. En `texto` se escribe
  «ChambaTex»; la voz recibe «Chamba, Tex» sola.
- `archivo` es opcional: usa una voz ya grabada (relativa a la carpeta del episodio) en vez de generar.
- Escena `celular`: `chat` son 0 o 2 mensajes. Las dos últimas son de escena `cierre`: el puente (une la historia con la web) y el eslogan. Los episodios viejos no tienen puente y siguen valiendo.
- `lugar`: `taller`, `gamarra`, `galeria`, `cliente`, `lluvia` (calle inundada) o `taxi` (calle con un taxi) (por defecto `taller`). También hablan y actúan los demás personajes de `catalogo.json`: las claves están en `personajes` de ese archivo.
- Guía: `{"id":"guia","escena":"celular","celular":{"guia":"clientes","estilo":"tio","datos":{"prenda":"Polos"}}}`. Es obligatoria;
  texto, voz y pasos salen de `guias.json`. `estilo`: `tio`, `grande` o `lista`. `equipo`: `celular` (por defecto) o `pc`. Las pantallas son las reales de la web: están en `motor/web.js` y se renuevan con `python -X utf8 capturar_web.py`. `prenda` y `oficio` deben existir en los filtros de la web (`prendas_web` y `oficios_web` de `catalogo.json`).
- `largo` (en el episodio): `larga` (80 a 110 palabras, unos 70 s) o `corta` (40 a 65, unos 45 s). `"sin_guia": true` en el episodio la quita.
- Valores permitidos: `catalogo.json`.

## `tiempos.js` (lo escribe `montaje.py`, lo lee `motor/motor.js`)
`const MONTAJE = {"fps":30,"fin":41.2,"episodio":{…episodio.json…},"tomas":[{"id","inicio","fin","voz_inicio","voz_fin","envolvente":[0..1 por cuadro desde voz_inicio],"subtitulos":[{"texto","inicio","fin"}]}]}`

Las tomas van seguidas: `inicio` de una es `fin` de la anterior. `voz_inicio = inicio + 0.12`.
Una toma dura al menos `voz_fin + pausa` (0.25 por defecto), 3.0 s la de celular (6.5 s si lleva chat) y `voz_fin + 2.2` la última toma.

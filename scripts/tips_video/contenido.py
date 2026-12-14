"""Los 5 primeros tips de costura en video (Percy 07-12-2026: «cintillo… que muestren tips de costura en videos»,
«videos que creas desde mi PC de mejor calidad»; eligió «5 tips de máquinas»).

Cada tip: slug, título, máquina (TipoMaquina.slug, para relacionarlo después) y escenas. Cada escena:
  texto  → lo que se lee en pantalla (corto)
  voz    → lo que dice la voz (puede explicar un poco más)
  dibujo → clave de dibujos.DIBUJOS
Consejos generales de taller; el cierre recuerda revisar el manual de cada máquina."""

TIPS = [
    {
        "slug": "tension-recta",
        "titulo": "Cómo regular la tensión de la recta",
        "maquina": "recta",
        "escenas": [
            {"tipo": "portada", "texto": "Cómo regular la tensión de la recta", "dibujo": "maquina",
             "voz": "Tip de costura: cómo regular la tensión de la recta."},
            {"tipo": "paso", "texto": "Cose en un retazo y mira la puntada por los dos lados", "dibujo": "puntada_lados",
             "voz": "Primero, cose en un retazo de la misma tela y mira la puntada por arriba y por abajo."},
            {"tipo": "paso", "texto": "¿Bucles por debajo?\nAprieta el hilo de arriba (+)", "dibujo": "puntada_floja",
             "voz": "Si salen bucles por debajo, el hilo de arriba está flojo. Gira la perilla de tensión hacia el más, de a poco."},
            {"tipo": "paso", "texto": "¿El hilo de abajo se asoma arriba?\nAfloja el de arriba (−)", "dibujo": "puntada_apretada",
             "voz": "Si el hilo de la bobina se asoma por arriba, el de arriba está muy apretado. Afloja la perilla hacia el menos."},
            {"tipo": "paso", "texto": "Lista: el cruce queda dentro de la tela", "dibujo": "puntada_ok",
             "voz": "La tensión está bien cuando el cruce de los dos hilos queda escondido dentro de la tela."},
            {"tipo": "truco", "texto": "Mueve la perilla de a poco y vuelve a probar", "dibujo": "perilla",
             "voz": "Truco: cambia un poco a la vez y vuelve a probar. Casi nunca hace falta tocar la tensión de la bobina."},
        ],
    },
    {
        "slug": "hilos-remalladora",
        "titulo": "Cambia los hilos de la remalladora sin enhebrar todo",
        "maquina": "remalladora",
        "escenas": [
            {"tipo": "portada", "texto": "Cambia los hilos de la remalladora sin enhebrar todo", "dibujo": "conos",
             "voz": "Tip de costura: cambia los hilos de la remalladora de cuatro hilos sin volver a enhebrar todo."},
            {"tipo": "paso", "texto": "Corta los hilos viejos cerca de los conos", "dibujo": "cortar",
             "voz": "Corta los hilos viejos cerca de los conos, sin sacarlos de la máquina."},
            {"tipo": "paso", "texto": "Amarra cada hilo nuevo al viejo", "dibujo": "nudo",
             "voz": "Amarra cada hilo nuevo al viejo con un nudo pequeño y firme."},
            {"tipo": "paso", "texto": "Tensiones en cero y jala despacio", "dibujo": "tension_cero",
             "voz": "Pon las perillas de tensión en cero, levanta el prensatelas y jala los hilos despacio hasta que pasen los nudos."},
            {"tipo": "paso", "texto": "En las agujas, corta el nudo y enhebra a mano", "dibujo": "ojo_aguja",
             "voz": "En las agujas el nudo no pasa por el ojo: córtalo antes y enhébralas a mano."},
            {"tipo": "truco", "texto": "Desde cero: primero las áncoras, al final las agujas", "dibujo": "orden",
             "voz": "Y si tienes que enhebrar desde cero, empieza por las áncoras y deja las agujas para el final."},
        ],
    },
    {
        "slug": "aguja-segun-tela",
        "titulo": "Qué aguja usar según la tela",
        "maquina": "recta",
        "escenas": [
            {"tipo": "portada", "texto": "Qué aguja usar según la tela", "dibujo": "aguja",
             "voz": "Tip de costura: qué aguja usar según la tela."},
            {"tipo": "paso", "texto": "Tejido de punto (polos): punta bola", "dibujo": "punta_bola",
             "voz": "Para tejido de punto, como el algodón de los polos, usa aguja de punta bola: separa las fibras sin romperlas."},
            {"tipo": "paso", "texto": "Tela plana (drill, popelina): punta normal", "dibujo": "punta_normal",
             "voz": "Para tela plana, como el drill o la popelina, usa punta normal: entra limpio y deja la puntada recta."},
            {"tipo": "paso", "texto": "Más gruesa la tela, más gruesa la aguja", "dibujo": "tabla_agujas",
             "voz": "El número cambia con el grosor: once para telas delgadas, catorce para drill, y dieciséis o dieciocho para jean."},
            {"tipo": "paso", "texto": "Cámbiala apenas la puntada falle", "dibujo": "aguja_gastada",
             "voz": "Cámbiala cuando la puntada empiece a fallar o la tela se jale. Una aguja gastada daña la prenda."},
            {"tipo": "truco", "texto": "Lleva la aguja vieja a la tienda", "dibujo": "caja_agujas",
             "voz": "Truco: la caja dice el sistema de tu máquina y el número. Lleva la aguja vieja a la tienda para no equivocarte."},
        ],
    },
    {
        "slug": "puntada-salta",
        "titulo": "¿La puntada salta? Revisa estas 4 cosas",
        "maquina": "recta",
        "escenas": [
            {"tipo": "portada", "texto": "¿La puntada salta? Revisa estas 4 cosas", "dibujo": "salta",
             "voz": "Tip de costura: si la puntada salta, revisa estas cuatro cosas."},
            {"tipo": "paso", "texto": "La aguja, metida hasta el fondo", "dibujo": "aguja_fondo",
             "voz": "Primero, la aguja: tiene que estar metida hasta el fondo y bien ajustada."},
            {"tipo": "paso", "texto": "La ranura larga, del lado por donde entra el hilo", "dibujo": "ranura",
             "voz": "La ranura larga de la aguja va del lado por donde entra el hilo. Si está girada, la puntada salta."},
            {"tipo": "paso", "texto": "¿Doblada o sin punta? Cámbiala", "dibujo": "aguja_doblada",
             "voz": "Si la aguja está doblada o sin punta, cámbiala. Es lo más barato y lo que más falla."},
            {"tipo": "paso", "texto": "Enhebra de nuevo con el prensatelas arriba", "dibujo": "prensatelas",
             "voz": "Vuelve a enhebrar con el prensatelas levantado, para que el hilo entre bien en los discos de tensión."},
            {"tipo": "truco", "texto": "¿Tela elástica? Aguja punta bola", "dibujo": "punta_bola",
             "voz": "Truco: si salta en telas elásticas, cambia a una aguja de punta bola."},
        ],
    },
    {
        "slug": "limpieza-aceite",
        "titulo": "Limpieza y aceite: que tu máquina dure más",
        "maquina": "recta",
        "escenas": [
            {"tipo": "portada", "texto": "Limpieza y aceite: que tu máquina dure más", "dibujo": "aceitera",
             "voz": "Tip de costura: limpieza y aceite para que tu máquina dure más."},
            {"tipo": "paso", "texto": "Apágala y desenchúfala", "dibujo": "enchufe",
             "voz": "Antes de limpiar, apaga y desenchufa la máquina."},
            {"tipo": "paso", "texto": "Saca la pelusa con brocha, sin soplar", "dibujo": "brocha",
             "voz": "Saca la placa y limpia con una brocha la pelusa de los dientes y de la bobina. No soples: la pelusa se mete más adentro."},
            {"tipo": "paso", "texto": "Industrial: aceite entre las dos marcas", "dibujo": "nivel",
             "voz": "En las máquinas industriales, revisa en la ventanita que el aceite esté entre las dos marcas."},
            {"tipo": "paso", "texto": "Solo aceite para máquina de coser", "dibujo": "aceites",
             "voz": "Usa solo aceite para máquinas de coser: es transparente y no mancha. El aceite de carro la malogra."},
            {"tipo": "truco", "texto": "Después de aceitar, cose en un retazo", "dibujo": "retazo",
             "voz": "Truco: después de aceitar, cose unos minutos en un retazo para que el aceite sobrante no manche la prenda."},
        ],
    },
]

CIERRE = {"tipo": "cierre", "texto": "Más tips en www.chambatex.pe", "dibujo": "logo",
          "voz": "Más tips de costura en chambatex.pe. Chamba Tex te conecta. ¡Tú cierras el trato!"}
NOTA = "Cada máquina es distinta: revisa su manual."

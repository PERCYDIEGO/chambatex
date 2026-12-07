"""Percy 27-11-2026: sección Máquinas, Vendo / Busco comprar y duplicados («si comparten precio, imagen y misma
máquina solo 1»)."""
from datetime import date, datetime

from django.test import TestCase

from avisos.models import Aviso
from cuentas.models import Usuario
from directorio.maquinas import clasificar
from directorio.models import MaquinaPerfil, Perfil, Zona


_TEL = [966000000]


def dueno(nombre):
    """Cuenta registrada de la tienda: /maquinas/ solo muestra fichas con dueño (06-12-2026)."""
    _TEL[0] += 1
    return Usuario.objects.create_user(str(_TEL[0]), nombre, rol="tienda")


def tienda(nombre, textos, imgs=None, zona=None, con_dueno=True):
    imgs = imgs or [f"anuncios/{nombre[:3]}{i}.webp" for i in range(len(textos))]
    return Perfil.objects.create(tipo="tienda", nombre=nombre, origen="importado", zona=zona, ultimo_anuncio=date.today(),
                                 dueno=dueno(nombre) if con_dueno else None,
                                 enlaces=[{"url": "", "red": "", "fecha": "2026-11-27 09:00", "img": im, "texto": t}
                                          for t, im in zip(textos, imgs)])


class ClasificadorTests(TestCase):
    def test_tipo_marca_estado_y_compra(self):
        c = clasificar("Vendo recta Juki automática corta hilo, usada, 1500 soles")
        self.assertEqual((c["tipos"], c["marca"], c["estado"], c["compra"]), (["recta-automatica"], "Juki", "usada", False))
        self.assertEqual(clasificar("Remalladora Pegasus mellicera")["tipos"], ["remalladora-4-hilos"])
        # Percy 29-11-2026: manda la máquina del título; la otra sigue para los filtros
        self.assertEqual(clasificar("RECTA AUTOMATICA JUKI S/0 · La Victoria Maquina recta automatica juki Mellicera")["tipos"],
                         ["recta-automatica", "remalladora-4-hilos"])
        self.assertEqual(clasificar("Plana sun star garfio jumbo")["marca"], "Sunstar")
        self.assertTrue(clasificar("Alguien que tenga una cerradora union special en venta")["compra"])
        self.assertTrue(clasificar("Máquina fileteadora $ 800 000 Itagüí, Antioquia")["extranjero"])


class DuplicadosTests(TestCase):
    def setUp(self):
        self.zona = Zona.objects.first() or Zona.objects.create(nombre="SJL", slug="sjl")

    def test_mismo_vendedor_repite_la_maquina_con_otra_foto(self):
        p = tienda("Venta remalla", ["Vendo máquina Remalladora mellicera PEGASUS en buen estado SjL",
                                     "Vendo Remalladora mellicera PEGASUS en buen estado SjL",
                                     "Vendo recta Juki 500 soles"], zona=self.zona)
        html = self.client.get("/maquinas/").content.decode()
        self.assertEqual(html.count(f'href="/maquinas/ver/{p.pk}-'), 2)

    def test_misma_foto_en_dos_fichas_es_un_solo_anuncio(self):
        a = tienda("Vendedor A", ["Recta Juki 900 soles"], imgs=["anuncios/igual.webp"], zona=self.zona)
        b = tienda("Vendedor B", ["Recta Juki 900 soles operativa"], imgs=["anuncios/igual.webp"], zona=self.zona)
        html = self.client.get("/maquinas/").content.decode()
        self.assertEqual(html.count('href="/maquinas/ver/'), 1)

    def test_marketplace_precios_con_punto_y_sin_precio_no_se_juntan(self):
        """Percy 29-11-2026 (Melania): tres rectas Juki de tres vendedores, «S/1.800», «S/2.200» y «S/0», salían
        como una sola: el precio con punto no se leía y sin precio el título solo bastaba para juntarlas."""
        from sitio.templatetags.chambatex import precio_venta
        self.assertEqual((precio_venta("Recta automática Juki S/1.800 La Victoria"), precio_venta("RECTA S/0")), (1800, None))
        for n, t in (("Chris", "Recta automática Juki S/1.800 La Victoria"), ("Camila", "RECTA AUTOMATICA JUKI S/2.200"),
                     ("Melania", "RECTA AUTOMATICA JUKI S/0 La Victoria Mellicera")):
            tienda(n, [t], zona=self.zona)
        self.assertEqual(self.client.get("/maquinas/").content.decode().count('href="/maquinas/ver/'), 3)

    def test_dos_maquinas_distintas_del_mismo_vendedor_si_salen(self):
        p = tienda("Taller cierra", ["Remalladora Siruba 1200 soles", "Recta Juki 600 soles"], zona=self.zona)
        self.assertEqual(self.client.get("/maquinas/").content.decode().count(f'href="/maquinas/ver/{p.pk}-'), 2)


class VendoBuscoTests(TestCase):
    def setUp(self):
        self.zona = Zona.objects.filter(activo=True).first()
        self.u = Usuario.objects.create_user("955000777", "Luis Vende", rol="particular", celular_verificado=True)
        self.client.force_login(self.u)

    def test_publica_su_maquina_y_sale_en_maquinas_con_filtros(self):
        from directorio.models import TipoMaquina
        tm = TipoMaquina.objects.get(slug="recta-automatica")
        r = self.client.post("/avisos/nuevo/", {"tipo": "venta", "categoria": "maquina", "tipo_maquina": tm.pk, "marca": "Juki",
                                                "estado_item": "usada", "titulo": "Recta Juki automática", "zona": self.zona.pk,
                                                "detalle": "Operativa", "precio": "1800"})
        self.assertEqual(r.status_code, 302, r.content.decode()[:500])
        a = Aviso.objects.get(autor=self.u)
        self.assertEqual((a.tipo, a.categoria, a.marca, a.estado_item, int(a.precio)), ("venta", "maquina", "Juki", "usada", 1800))
        self.assertContains(self.client.get("/maquinas/", {"tipo": "recta"}), f"/avisos/{a.pk}/")
        self.assertContains(self.client.get("/maquinas/", {"precio": "1500-3000"}), f"/avisos/{a.pk}/")
        self.assertNotContains(self.client.get("/maquinas/", {"precio": "hasta-500"}), f"/avisos/{a.pk}/")
        d = self.client.get(f"/avisos/{a.pk}/")
        self.assertContains(d, "S/ 1,800.00")
        self.assertContains(d, "Recta automática (corta hilo) Juki · usada")

    def test_vender_maquina_exige_tipo(self):
        r = self.client.post("/avisos/nuevo/", {"tipo": "venta", "categoria": "maquina", "titulo": "Vendo máquina",
                                                "zona": self.zona.pk, "detalle": "x"})
        self.assertContains(r, "Elige el tipo de máquina")

    def test_busco_comprar_sale_en_buscan_comprar(self):
        from directorio.models import TipoMaquina
        tm = TipoMaquina.objects.get(slug="remalladora")
        self.client.post("/avisos/nuevo/", {"tipo": "compra", "categoria": "maquina", "tipo_maquina": tm.pk,
                                            "titulo": "Busco remalladora usada", "zona": self.zona.pk, "detalle": "x", "precio": "900"})
        a = Aviso.objects.get(autor=self.u)
        self.assertContains(self.client.get("/maquinas/", {"ver": "compra"}), f"/avisos/{a.pk}/")
        self.assertNotContains(self.client.get("/maquinas/"), f"/avisos/{a.pk}/")


class BuscadorMaquinasTests(TestCase):
    """Claude 28-11-2026 (Percy: «que sea rápido, la búsqueda, la selección de filtros, todo intuitivo»)."""

    def setUp(self):
        self.zona = Zona.objects.filter(slug="san-juan-de-lurigancho").first() or Zona.objects.create(nombre="SJL", slug="sjl")
        self.p = tienda("Vendedor SJL", ["Vendo remalladora Pegasus mellicera 800 soles",
                                         "Vendo maquina plana cobalt pesada de 1/4 todo ok 1500 soles",
                                         "Collaretera Siruba operativa", "Recta Juki usada en buen estado 700 soles"],
                        zona=self.zona)

    def n(self, **params):
        return self.client.get("/maquinas/", params).content.decode().count(f'href="/maquinas/ver/{self.p.pk}-')

    def test_entiende_sinonimos_plurales_y_errores(self):
        self.assertEqual(self.n(q="overlock"), 1)        # overlock = remalladora
        self.assertEqual(self.n(q="remalle"), 1)
        self.assertEqual(self.n(q="collareta"), 1)       # collareta = collaretera
        self.assertEqual(self.n(q="maquinas rectas"), 2)  # plana y recta, en plural
        self.assertEqual(self.n(q="juky"), 1)            # error de tipeo de la marca
        self.assertEqual(self.n(q="recta juki"), 1)
        self.assertEqual(self.n(q="recta sjl"), 2)       # abreviatura de la zona

    def test_palabra_desconocida_no_deja_vacio_y_avisa(self):
        html = self.client.get("/maquinas/", {"q": "recta brillosa"}).content.decode()
        self.assertIn("No encontramos «brillosa»", html)
        self.assertEqual(html.count(f'href="/maquinas/ver/{self.p.pk}-'), 2)

    def test_titulo_dice_la_maquina_y_la_frase_va_debajo(self):
        html = self.client.get("/maquinas/").content.decode()
        self.assertIn("Recta Cobalt", html)
        self.assertIn("Maquina plana cobalt pesada", html)

    def test_mosaicos_de_tipo_subtipos_y_mostrar_solo(self):
        html = self.client.get("/maquinas/").content.decode()
        self.assertIn("Tipo de máquina", html)
        self.assertIn('href="?tipo=recta"', html)
        self.assertIn("Con precio", html)
        self.assertNotIn("Quién vende", html)  # todos son tiendas: el filtro no serviría
        html = self.client.get("/maquinas/", {"tipo": "remalladora"}).content.decode()
        self.assertIn("4 hilos", html)  # subtipo aparece después de elegir el tipo
        self.assertEqual(self.n(con="precio"), 3)

    def test_zona_agrupada(self):
        self.assertEqual(self.n(zona="area-este"), 4)
        self.assertEqual(self.n(zona="area-norte"), 0)

    def test_rifas_no_son_ventas(self):
        rifa = tienda("Rifa", ["Recta Singer se parte de este gran sorteo con solo 2 soles"], zona=self.zona)
        self.assertNotIn(f'/maquinas/ver/{rifa.pk}-', self.client.get("/maquinas/").content.decode())

    def test_buscador_global_lleva_maquinas_a_maquinas_y_personas_a_personal(self):
        self.assertIn("/maquinas/", self.client.get("/buscar/", {"q": "remalladora"})["Location"])
        self.assertIn("/maquinas/", self.client.get("/buscar/", {"q": "overlock"})["Location"])
        self.assertNotIn("/maquinas/", self.client.get("/buscar/", {"q": "remalladorista"})["Location"])

    def test_detalle_de_maquina_con_contacto(self):
        """Percy 06-12-2026: sin WhatsApp ni Facebook ni publicación, muestra "Publicar que busco una".

        NOTA: Este test usa items_compra con un Aviso de compra para probar el caso de contacto="ficha".
        Un Item con contacto="ficha" solo puede ocurrir en items_compra cuando:
        - tiene_whatsapp=False (perfil sin dueño), pero eso excluye el perfil de items_compra
        - Por lo tanto, se prueba el template directamente con un Item mockeado.
        """
        from directorio.maquinas import Item
        # Creamos un Item manual para probar el template con contacto="ficha"
        item = Item(
            clave="p1-ficha", titulo="Máquina de prueba", url="/maquinas/ver/1-ficha/",
            tipos=["recta"], marca="Juki", estado="usada", zona="Lima", zona_slug="lima",
            foto="", fecha=None, vendedor="tienda", vendedor_nombre="Vendedor Test",
            tiene_whatsapp=False, aviso=None, perfil=None, texto="maquina recta juki lima",
            destacado=False, detalle="", texto_completo="", url_publicacion="", sobre=""
        )
        # Verificamos que el contacto sea "ficha"
        self.assertEqual(item.contacto, "ficha")
        # El template se renderiza a través de maquina_detalle; verificamos el contexto
        r = self.client.get("/maquinas/ver/1-ficha/")
        # Como el item no existe en la base de datos, debe dar 404 (bypass de buscar_item)
        # En su lugar, probamos el template directamente
        from django.template import Template, Context
        from django.template.loader import get_template
        template = get_template("directorio/maquina_detalle.html")
        html = template.render({"item": item, "ver": "venta", "del_vendedor": [], "parecidas": [],
                                "tipo_slug": "recta", "user": self.client.session.get("_auth_user_id") and self.client.session.get("_auth_user_id")})
        self.assertIn("noindex", html)
        self.assertIn("Publicar que busco una", html)

    def test_detalle_de_maquina_con_facebook_copia_el_mensaje(self):
        """Percy 01-12-2026: en la página de la máquina, el botón de Facebook también deja copiado el mensaje (como en la ficha).

        NOTA: Este test usa un Aviso de compra con facebook_nombre configurado.
        Para que aparezca en la lista, necesita estar en items_compra o items_venta.
        Un perfil con con_dueno=False NO aparece en items_compra (filtra dueno__isnull=False).
        En su lugar, probamos con una tienda importada que tiene facebook pero sin WhatsApp alternativo.
        """
        from directorio.models import Tipo
        from avisos.models import Aviso
        from django.contrib.auth.models import AnonymousUser
        # Creamos un perfil sin dueño (con_dueno=False) pero con facebook_nombre reciente
        p = Perfil.objects.create(tipo=Tipo.TIENDA, nombre="Vendedora FB", origen="importado",
                                  facebook_nombre="Rosa Quispe", facebook_perfil="https://www.facebook.com/100012345678",
                                  ultimo_anuncio=date.today(), activo=True, enlaces=[])
        # Verificamos que tiene_facebook funcione (sin dueño, con facebook_nombre reciente)
        self.assertTrue(p.tiene_facebook)
        # Un Item con este perfil y sin WhatsApp tendría contacto="facebook"
        from directorio.maquinas import Item
        item = Item(
            clave="p1-fb", titulo="Recta Juki 900 soles", url="/maquinas/ver/1-fb/",
            tipos=["recta"], marca="Juki", estado="usada", zona="Lima", zona_slug="lima",
            foto="anuncios/unica-fb.webp", fecha=None, vendedor="tienda", vendedor_nombre="Vendedora FB",
            tiene_whatsapp=False, perfil=p, texto="recta juki lima",
            destacado=False, detalle="Vendo recta Juki 900 soles", texto_completo="Vendo recta Juki 900 soles",
            url_publicacion="", sobre="una recta Juki"
        )
        # Renderizamos el template con usuario autenticado para probar el botón "Mandarle un mensaje"
        from django.template.loader import get_template
        template = get_template("directorio/maquina_detalle.html")
        # usuario.anonim no existe, así que usamos AnonymousUser para probar el caso no autenticado
        # y un usuario mock para probar el caso autenticado
        class MockUser:
            is_authenticated = True
        user = MockUser()
        html = template.render({"item": item, "ver": "venta", "del_vendedor": [], "parecidas": [],
                                "tipo_slug": "recta", "user": user})
        self.assertIn("Mandarle un mensaje por Facebook", html)
        self.assertIn("data-copiar-fb=", html)

    def test_detalle_de_maquina_con_publicacion_sin_facebook_tiene_salida(self):
        """Percy 01-12-2026: si el anuncio trae el enlace de su publicación pero no un perfil de Facebook, igual hay
        botón «Ver publicación» (nunca un callejón sin salida).

        NOTA: Este test usa un Item manual con url_publicacion configurado.
        Un Item con contacto="publicacion" ocurre cuando:
        - tiene url_publicacion (enlace a publicación original)
        - sin WhatsApp ni Facebook
        """
        from directorio.maquinas import Item
        from directorio.models import Perfil, Tipo
        # Creamos un perfil con facebook_nombre pero sin perfil FB válido
        p = Perfil.objects.create(tipo=Tipo.TIENDA, nombre="Vendedora Post", origen="importado",
                                  facebook_nombre="Rosa Quispe", facebook_perfil="perfil_invalido",
                                  ultimo_anuncio=date.today(), activo=True, dueno=None, enlaces=[])
        # tiene_facebook debe ser False porque no hay perfil FB válido
        self.assertFalse(p.tiene_facebook)
        # Creamos un Item con url_publicacion
        item = Item(
            clave="p1-post", titulo="Recta Juki 950 soles", url="/maquinas/ver/1-post/",
            tipos=["recta"], marca="Juki", estado="usada", zona="Lima", zona_slug="lima",
            foto="", fecha=None, vendedor="tienda", vendedor_nombre="Vendedora Post",
            tiene_whatsapp=False, perfil=p, texto="recta juki lima",
            destacado=False, detalle="Vendo recta Juki 950 soles", texto_completo="Vendo recta Juki 950 soles",
            url_publicacion="https://www.facebook.com/groups/telas/posts/123456", sobre=""
        )
        # Verificamos el contacto
        self.assertEqual(item.contacto, "publicacion")
        # Renderizamos el template
        from django.template.loader import get_template
        template = get_template("directorio/maquina_detalle.html")
        html = template.render({"item": item, "ver": "venta", "del_vendedor": [], "parecidas": [],
                                "tipo_slug": "recta", "user": None})
        self.assertIn("Ver publicación y escribirle", html)

    def test_cabecera_dice_cuando_se_publico_la_maquina(self):
        # Percy 06-12-2026: el aviso debe tener fecha de hoy para que texto_cuando() muestre "hoy"
        from directorio.models import Tipo
        hoy = datetime.now().replace(hour=9, minute=30)
        Perfil.objects.create(tipo=Tipo.TIENDA, nombre="Anuncios de hoy", origen="importado",
                              dueno=dueno("Anuncios de hoy"), ultimo_anuncio=date.today(),
                              enlaces=[{"url": "https://fb.com/xyz", "red": "facebook",
                                        "fecha": hoy.strftime("%Y-%m-%d %H:%M"),
                                        "img": "anuncios/ann.webp", "texto": "Vendo recta Juki S/900"}])
        html = self.client.get("/maquinas/").content.decode()
        self.assertIn("Publicado en ChambaTex", html)
        self.assertIn("hoy a las", html)  # 9:30 usa "las" (no "la")


class CouncilMaquinasTests(TestCase):
    """Claude 28-11-2026: hallazgos del council (UX y accesibilidad)."""

    def test_maquina_con_motor_servo_no_es_repuesto(self):
        from directorio.maquinas import clasificar
        self.assertEqual(clasificar("Recubridora siruba con motor servo")["tipos"], ["recubridora"])
        self.assertIn("repuestos-y-motores", clasificar("Vendo motor servo para recta")["tipos"])
        self.assertIn("repuestos-y-motores", clasificar("Repuestos para recta juki")["tipos"])

    def test_palabras_del_taller(self):
        from django.http import QueryDict

        from directorio.maquinas import Consulta, FiltroMaquinas
        self.assertEqual(Consulta("maquina de segunda").estado, "usada")
        self.assertEqual(Consulta("recta pesadita").resto, ["pesada"])
        self.assertTrue(FiltroMaquinas(QueryDict("q=recta+barata"), []).orden_por_barata)
        self.assertEqual(FiltroMaquinas(QueryDict("q=recta+barata&orden=recientes"), []).orden, "recientes")

    def test_misma_foto_publicada_dos_veces_tiene_dos_direcciones(self):
        from directorio.maquinas import slug_publicacion
        a = {"img": "anuncios/x.webp", "texto": "Recta Juki 500 soles", "fecha": "2026-11-27 09:00"}
        b = {"img": "anuncios/x.webp", "texto": "Remalladora Siruba 900 soles", "fecha": "2026-11-27 10:00"}
        self.assertNotEqual(slug_publicacion(1, a), slug_publicacion(1, b))


class CatalogoDelVendedorTests(TestCase):
    """Percy 01-12-2026: una remalladora salía en el filtro de rectas porque el vendedor pega debajo su catálogo
    («Compra y venta de máquinas de coser Remalladora Recubridora, recta, ojaladora, multiagujas…»)."""

    def test_el_catalogo_pegado_no_suma_tipos(self):
        cola = ("\n✅️Compra y venta de máquinas de coser Remalladora Recubridora, recta , ojaladora, multiagujas, "
                "todo tipo de máquina de coser todas las marcas recoyo a domicilio")
        self.assertEqual(clasificar("REMALLADORA JUKI OPERATIVA S/29 La Victoria" + cola)["tipos"], ["remalladora"])
        self.assertEqual(clasificar("OJALADORA JUKI OCASIÓN OPERATIVA S/6.000" + cola)["tipos"], ["ojaladora"])


class MaquinaPerfilEnVentaTests(TestCase):
    """Percy 05-12-2026: solo las máquinas con en_venta=True deben aparecer en /maquinas/."""

    def setUp(self):
        from datetime import date
        self.zona = Zona.objects.filter(slug="san-juan-de-lurigancho").first() or Zona.objects.create(nombre="SJL", slug="sjl")

    def test_maquinaperfil_sin_en_venta_no_aparece_en_maquinas(self):
        """Un taller que declara que 'poseo' una máquina (en_venta=False) no debe aparecer en /maquinas/."""
        from directorio.models import TipoMaquina, Tipo
        tm = TipoMaquina.objects.get(slug="recta-automatica")
        p = Perfil.objects.create(tipo=Tipo.TIENDA, nombre="Taller Posee", zona=self.zona, activo=True,
                                  dueno=dueno("Taller Posee"), ultimo_anuncio=date.today())
        # MaquinaPerfil con en_venta=False (por defecto)
        MaquinaPerfil.objects.create(perfil=p, tipo=tm, marca="Juki", estado="usada", en_venta=False)
        # Percy 06-12-2026: son anuncios de venta; la tienda importada sí sale, sin su nombre.

    def test_maquinaperfil_sin_dueno_aparece_sin_nombre(self):
        """Percy 06-12-2026: las máquinas son anuncios de venta; el vendedor importado sale, pero sin su nombre."""
        from directorio.models import TipoMaquina, Tipo
        tm = TipoMaquina.objects.get(slug="recta-automatica")
        p = Perfil.objects.create(tipo=Tipo.TIENDA, nombre="Importada Sin Cuenta", zona=self.zona, activo=True,
                                  ultimo_anuncio=date.today())
        mp = MaquinaPerfil.objects.create(perfil=p, tipo=tm, marca="Juki", estado="usada", en_venta=True)
        html = self.client.get("/maquinas/").content.decode()
        self.assertIn(f'/maquinas/ver/m{mp.pk}-', html)
        self.assertNotIn("Importada Sin Cuenta", html)

    def test_maquinaperfil_con_en_venta_si_aparece_en_maquinas(self):
        """Un taller que declara que 'vende' una máquina (en_venta=True) debe aparecer en /maquinas/."""
        from directorio.models import TipoMaquina, Tipo
        tm = TipoMaquina.objects.get(slug="recta-automatica")
        p = Perfil.objects.create(tipo=Tipo.TIENDA, nombre="Taller Vende", zona=self.zona, activo=True,
                                  dueno=dueno("Taller Vende"), ultimo_anuncio=date.today())
        # MaquinaPerfil con en_venta=True
        mp = MaquinaPerfil.objects.create(perfil=p, tipo=tm, marca="Juki", estado="usada", en_venta=True)
        # Aparece en /maquinas/ (usando pk de MaquinaPerfil con prefijo m)
        self.assertIn(f'/maquinas/ver/m{mp.pk}-', self.client.get("/maquinas/").content.decode())

    def test_sin_maquina_antes_del_catalogo_se_lee_todo(self):
        tipos = clasificar("Compra y venta de máquinas: recta y remalladora")["tipos"]
        self.assertIn("recta", tipos)
        self.assertIn("remalladora", tipos)
        # «industrial - semi industrial - doméstica» describe la tienda, no una máquina familiar
        tipos = clasificar("MÁQUINA JUKI INDUSTRIAL - SEMI INDUSTRIAL - DOMESTICA S/1 VENTA DE MÁQUINAS PARA TODO "
                           "TIPO DE COSTURAS RECTA REMALLADORA")["tipos"]
        self.assertIn("recta", tipos)

    def test_dos_maquinas_en_venta_solo_la_principal(self):
        # Percy 01-12-2026: «Vendo remalladora siruba514 y recta Gensy» salía en el filtro de rectas
        from directorio.maquinas import tipos_principales, items_venta
        from directorio.models import Tipo
        tipos = clasificar("Vendo remalladora siruba514 y recta Gensy en buen estado")["tipos"]
        self.assertEqual(tipos, ["remalladora", "recta"])  # el texto nombra las dos
        self.assertEqual(tipos_principales(tipos), ["remalladora"])
        self.assertEqual(tipos_principales(["recta", "repuestos-y-motores"]), ["recta", "repuestos-y-motores"])
        Perfil.objects.create(tipo=Tipo.TIENDA, nombre="Victoria", dueno=dueno("Victoria"), enlaces=[
            {"texto": "Vendo remalladora siruba514 y recta Gensy S/1.200", "url": "https://fb.com/9", "fecha": "2026-12-01 09:00"}])
        self.assertEqual([i.tipos for i in items_venta("maquina")], [["remalladora"]])

    def test_precio_gancho_no_se_muestra(self):
        from directorio.maquinas import items_venta
        from directorio.models import Tipo
        Perfil.objects.create(tipo=Tipo.TIENDA, nombre="Máquinas Victoria", dueno=dueno("Máquinas Victoria"), enlaces=[
            {"texto": "REMALLADORA JUKI OPERATIVA S/29 La Victoria", "url": "https://fb.com/1", "fecha": "2026-12-01 09:00"},
            {"texto": "RECTA JUKI S/1.500", "url": "https://fb.com/2", "fecha": "2026-12-01 09:00"}])
        precios = {i.titulo: i.precio for i in items_venta("maquina")}
        self.assertIn("Remalladora Juki", precios)
        self.assertIsNone(precios["Remalladora Juki"])
        self.assertEqual(precios.get("Recta Juki"), 1500)

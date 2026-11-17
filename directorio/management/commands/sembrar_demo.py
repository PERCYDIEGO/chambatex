"""Datos de ejemplo para probar la web: maquinistas, proveedores, reseñas, avisos y comunidad.

    manage.py sembrar_demo            crea los ejemplos
    manage.py sembrar_demo --borrar   borra TODO lo de ejemplo (antes de lanzar)

Los usuarios de ejemplo usan celulares 900 000 0xx y las fichas quedan con origen «demo».
"""
import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from avisos.models import Aviso
from comunidad.models import Post, Respuesta
from cuentas.models import Usuario
from directorio.models import Especialidad, MaquinaPerfil, Perfil, Prenda, Rubro, Servicio, TipoMaquina, Zona
from guia.models import Articulo, PrecioReferencia
from resenas import servicios as resenas_srv
from resenas.models import Resena

PREFIJO = "9000000"
NOMBRES = ["Rosa Mamani", "Juan Quispe", "Maribel Huamán", "Carlos Ramos", "Yolanda Cruz", "Wilmer Vargas", "Liz Torres",
           "Edwin Cárdenas", "Nelly Salazar", "Jhon Paredes", "Gladys Chávez", "Pedro Gutiérrez", "Karina Soto",
           "Elmer Flores", "Flor Llanos", "Richard Medina", "Sonia Ccori", "Abel Ticona", "Milagros Rojas", "Hugo Pari"]
TALLERES = ["Confecciones Santa Rosa", "Taller Mayra", "Creaciones Lucero", "Confecciones J&M", "Denim Los Olivos",
            "Modas Brisa", "Taller El Buen Hilo", "Confecciones Milagros"]
PROVEEDORES = [("Bordados Imperial", "bordado"), ("Estampados Arcoíris", "estampado"), ("Ojal y Botón Don Pepe", "ojal-y-boton"),
               ("Moldes Patricia", "patronaje-y-moldes"), ("Técnico Rolando", "tecnico-de-maquinas"), ("Lavandería Azul", "lavanderia-y-tenido")]
TIENDAS = [("Máquinas El Progreso", ["maquinas-de-coser", "repuestos-y-accesorios"]), ("Textiles San Pedro", ["telas"]),
           ("Hilos y Avíos Rosita", ["hilos", "avios"]), ("Etiquetas Express", ["etiquetas-y-marquillas", "bolsas-y-empaques"])]
# Precios de EJEMPLO para ver la página: se marcan «Dato de ejemplo» y se borran con --borrar. Los reales se cargan en el panel.
PRECIOS = [("confeccion", "Polo cuello redondo (jersey)", "polos", "por prenda", "2.40", "3.20", "solo mano de obra, 300 a más"),
           ("confeccion", "Polo cuello camisero (piqué)", "polos", "por prenda", "4.00", "5.50", "solo mano de obra"),
           ("confeccion", "Polera con capucha", "poleras-y-hoodies", "por prenda", "5.00", "7.00", "solo mano de obra"),
           ("confeccion", "Jean clásico 5 bolsillos", "jeans", "por prenda", "6.00", "9.00", "sin lavado"),
           ("confeccion", "Buzo deportivo (casaca y pantalón)", "buzos", "por conjunto", "9.00", "13.00", "solo mano de obra"),
           ("servicio", "Bordado de logo pequeño", None, "por bordado", "1.00", "2.00", "desde 12 unidades"),
           ("servicio", "Estampado serigrafía 1 color", None, "por impresión", "0.80", "1.50", "desde 50 unidades"),
           ("servicio", "Ojal y botón (camisa)", None, "por prenda", "0.40", "0.80", ""),
           ("servicio", "Corte por prenda", None, "por prenda", "0.20", "0.50", "con molde del cliente"),
           ("mano_obra", "Rectista", None, "por día", "60.00", "80.00", "jornal"),
           ("mano_obra", "Remalladora (polos)", None, "por prenda", "0.25", "0.40", "destajo"),
           ("mano_obra", "Ayudante de costura", None, "por día", "45.00", "55.00", "jornal"),
           ("insumo", "Tela jersey 30/1 algodón", None, "por kilo", "28.00", "36.00", "por rollo"),
           ("insumo", "Hilo poliéster (cono)", None, "por cono", "4.00", "7.00", "")]
FERIAS = [("Feria de proveedores textiles (ejemplo)", 20, 22, "Lima", "Máquinas, telas e insumos con ofertas para talleres."),
          ("Rueda de negocios talleres y marcas (ejemplo)", 45, 45, "La Victoria", "Marcas que buscan talleres de confección conversan con talleres registrados.")]
FRASES = {
    "taller": ["Pagan cada sábado sin falta, el ambiente es tranquilo y hay trabajo seguido.",
               "Les mandé 300 polos y los entregaron en la fecha, con buen acabado en los cuellos.",
               "Buen trato y máquinas en buen estado. A fin de mes a veces baja el trabajo.",
               "La encargada explica bien las operaciones. Recomendado para remalladoras."],
    "maquinista": ["Muy prolija, no hay que repetirle nada y siempre llega puntual.",
                   "Rápido en recta: sacó 400 prendas en dos días sin fallas.",
                   "Responsable, avisa si va a faltar. La volvería a llamar sin dudar.",
                   "Buen trabajo, aunque le falta práctica en tela de punto."],
    "proveedor": ["El bordado salió igual a la muestra y a un precio justo.",
                  "Entregaron un día tarde, pero el trabajo quedó muy bien hecho.",
                  "Me arregló la remalladora el mismo día. Sabe mucho de máquinas.",
                  "Moldes exactos, me ahorraron bastante tela en el corte."],
    "tienda": ["Buenos precios y la máquina llegó bien calibrada.", "Tienen stock de casi todos los colores de hilo.",
               "Me explicaron cómo usar la máquina y dan garantía.", "La tela salió igual a la muestra, sin manchas."],
}


class Command(BaseCommand):
    help = "Crea (o borra con --borrar) datos de ejemplo"

    def add_arguments(self, parser):
        parser.add_argument("--borrar", action="store_true")

    @transaction.atomic
    def handle(self, *args, **o):
        if o["borrar"]:
            n_perfiles = Perfil.objects.filter(origen=Perfil.Origen.DEMO).delete()[0]
            PrecioReferencia.objects.filter(origen="demo").delete()
            Articulo.objects.filter(origen="demo").delete()
            n_usuarios = Usuario.objects.filter(celular__startswith=PREFIJO).delete()[0]
            self.stdout.write(self.style.SUCCESS(f"Borrados {n_perfiles} registros de fichas y {n_usuarios} de usuarios de ejemplo"))
            return
        rnd = random.Random(7)
        zonas, prendas = list(Zona.objects.exclude(slug="fuera-de-lima")[:12]), list(Prenda.objects.all()[:12])
        esp, maq = list(Especialidad.objects.all()), list(TipoMaquina.objects.all()[:8])
        usuarios = []
        for i, n in enumerate(NOMBRES):
            u, _ = Usuario.objects.get_or_create(celular=f"{PREFIJO}{i:02d}", defaults={"nombre": n, "celular_verificado": True})
            usuarios.append(u)

        def perfil(tipo, nombre, dueno, **extra):
            p, _ = Perfil.objects.get_or_create(origen=Perfil.Origen.DEMO, origen_ref=f"demo:{tipo}:{nombre}", defaults=dict(
                tipo=tipo, nombre=nombre, dueno=dueno, zona=rnd.choice(zonas), verificado=True,
                anios_experiencia=rnd.randint(2, 20), **extra))
            p.prendas.set(rnd.sample(prendas, rnd.randint(1, 3)))
            return p

        fichas = []
        for i, n in enumerate(TALLERES):
            p = perfil("taller", n, usuarios[i], capacidad_semana=rnd.randint(3, 40) * 100, pedido_minimo=rnd.choice([50, 100, 200]),
                       descripcion=f"Taller familiar con {rnd.randint(6, 25)} máquinas. Trabajamos a destajo y por pedido, con tela del cliente o propia.")
            for m in rnd.sample(maq, 4):
                MaquinaPerfil.objects.get_or_create(perfil=p, tipo=m, defaults={"cantidad": rnd.randint(1, 8)})
            p.busca_personal.set(rnd.sample(esp[:6], rnd.randint(0, 2)))
            fichas.append(p)
        for i in range(8):
            e = rnd.choice(esp[:9])
            u = usuarios[8 + i]
            u.rol = "maquinista"
            u.save(update_fields=["rol"])
            fichas.append(perfil("maquinista", u.nombre.split()[0] + " " + u.nombre.split()[1][0] + ".", u, especialidad=e,
                                 modalidad=rnd.choice(["Destajo", "Jornal", "Destajo o jornal"]),
                                 tarifa=rnd.choice(["S/ 70.00 jornal", "S/ 0.35 por prenda", "S/ 0.50 por prenda"]),
                                 disponibilidad=rnd.choice(["ya", "ya", "pronto", "ocupado"]),
                                 descripcion=f"{e.nombre} con años de experiencia. Busco taller serio con pago puntual."))
        for i, (n, s) in enumerate(PROVEEDORES):
            p = perfil("proveedor", n, usuarios[16 + i % 4], entrega=rnd.choice(["24 horas", "2 a 3 días"]), pedido_minimo=rnd.choice([12, 24, 50]),
                       descripcion="Atendemos a talleres y marcas. Pedidos pequeños y grandes, con muestra antes de producir.")
            p.servicios.set(Servicio.objects.filter(slug=s))
            fichas.append(p)

        for i, (n, rubros) in enumerate(TIENDAS):
            u = usuarios[12 + i]
            p = perfil("tienda", n, u, entrega=rnd.choice(["Envío en Lima", "Recojo en tienda", "Envío a provincias"]),
                       descripcion="Atendemos a talleres y emprendedores, por mayor y menor. Boleta y factura.")
            p.prendas.clear()
            p.rubros.set(Rubro.objects.filter(slug__in=rubros))
            fichas.append(p)

        for i, (cat, concepto, prenda, unidad, desde, hasta, cond) in enumerate(PRECIOS):
            PrecioReferencia.objects.get_or_create(origen="demo", concepto=concepto, defaults=dict(
                categoria=cat, prenda=Prenda.objects.filter(slug=prenda).first() if prenda else None, unidad=unidad,
                desde=Decimal(desde), hasta=Decimal(hasta), condicion=cond, orden=i))
        hoy = timezone.localdate()
        for titulo, ini, fin, lugar, resumen in FERIAS:
            Articulo.objects.get_or_create(origen="demo", titulo=titulo, defaults=dict(
                categoria="feria", resumen=resumen, cuerpo=resumen + " Dato de ejemplo para ver cómo se ven las ferias en la web.",
                fecha_evento=hoy + timedelta(days=ini), fecha_fin=hoy + timedelta(days=fin), lugar=lugar))

        for p in fichas:
            relaciones = Resena.RELACIONES[p.tipo]
            autores = [u for u in rnd.sample(usuarios, 6) if u.id != p.dueno_id][: rnd.randint(0, 4)]
            for j, a in enumerate(autores):
                base = rnd.choice([5, 5, 4, 4, 3])
                puntos = [max(1, min(5, base + rnd.choice([-1, 0, 0, 1]))) for _ in range(4)]
                r, _ = resenas_srv.guardar(p, a, rnd.choice(relaciones), puntos, FRASES[p.tipo][j % 4])
                Resena.objects.filter(pk=r.pk).update(creado=timezone.now() - timedelta(days=rnd.randint(3, 120)))
            resenas_srv.recalcular(p.pk)

        datos_avisos = [
            (fichas[0], "personal", "Se necesita remalladora y rectista para polos", "Trabajo a destajo, pago cada sábado. Producción constante hasta diciembre.", "S/ 0.30 a S/ 0.40 por prenda"),
            (fichas[9], "trabajo", "Rectista con 8 años de experiencia busca taller", "Jean y drill. Puedo empezar el lunes. Zona SJL o Gamarra.", "Jornal o destajo"),
            (fichas[16], "servicio", "Bordado computarizado desde 12 unidades", "Logos en polos, gorras y casacas. Muestra en 24 horas.", "Desde S/ 1.20 por bordado"),
            (fichas[3], "personal", "Ayudante de costura (habilitado y corte de hilos)", "Sin experiencia, se enseña. Horario de 8 a 6.", "S/ 50.00 jornal"),
            (fichas[12], "trabajo", "Recubierto y tapetera, disponible inmediato", "Ropa deportiva y bebé. Tengo mi propia recubridora.", "Destajo"),
        ]
        for p, tipo, titulo, detalle, pago in datos_avisos:
            Aviso.objects.get_or_create(autor=p.dueno, titulo=titulo, defaults=dict(perfil=p, tipo=tipo, detalle=detalle, pago=pago, zona=p.zona,
                                                                                   vence=timezone.now() + timedelta(days=15)))
        post, creado = Post.objects.get_or_create(autor=usuarios[6], titulo="¿Cuánto cobran por confeccionar polo jersey 30/1, cuello redondo?",
                                                  defaults=dict(tipo="cotizacion", cuerpo="Pedido de 300 unidades, tela del cliente. Solo confección.",
                                                                prenda=Prenda.objects.filter(slug="polos").first(), cantidad=300, anonimo=True))
        if creado:
            for u, t, precio in [(usuarios[0], "Entre S/ 2.50 y S/ 3.00 según si lleva tapete.", "2.80"), (usuarios[1], "Nosotros cobramos S/ 2.40.", "2.40"),
                                 (usuarios[2], "Con tapete y etiqueta, S/ 3.20.", "3.20"), (usuarios[4], "S/ 2.60 por prenda.", "2.60")]:
                Respuesta.objects.create(post=post, autor=u, texto=t, precio_unitario=Decimal(precio))
            post.num_respuestas, post.votos = 4, 24
            post.save()
        for autor, tipo, titulo, cuerpo in [
            (usuarios[10], "pregunta", "¿Remalladora de 4 hilos o de 5 para empezar un taller pequeño?", "Voy a hacer polos y leggings. Tengo para una sola máquina."),
            (usuarios[7], "recomendacion", "Busco quien haga ojal y botón para camisas en Gamarra", "Son 200 camisas para el viernes."),
            (usuarios[11], "alerta", "Cuidado con pedidos que piden adelantar la tela por transferencia", "Me pidieron comprar la tela y luego no aparecieron.")]:
            Post.objects.get_or_create(autor=autor, titulo=titulo, defaults={"tipo": tipo, "cuerpo": cuerpo, "votos": rnd.randint(5, 30)})
        self.stdout.write(self.style.SUCCESS(f"Listo: {len(fichas)} fichas de ejemplo con reseñas, avisos y comunidad"))

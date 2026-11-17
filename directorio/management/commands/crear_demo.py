"""Crea perfiles de demostración (talleres, maquinistas, proveedores, tiendas)
con reseñas y puntajes, para que puedas ver la ficha + reseñas + estrellas de un
tirón. Se puede ejecutar varias veces: no duplica perfiles ni reseñas existentes.

Corre:
    .venv/Scripts/python.exe manage.py crear_demo
"""
import random

from django.core.management.base import BaseCommand
from django.db import transaction

from cuentas.models import Usuario

from directorio.models import (
    Especialidad, MaquinaPerfil, Perfil, Prenda, Rubro, Servicio, Tipo, TipoMaquina, Zona,
)
from resenas.models import Resena
from resenas.servicios import recalcular

ZONAS = ["Gamarra", "Miraflores", "Cercado", "San Isidro", "Ate", "Lince"]
SP = [
    "Remache de borrador",
    "Recta y doblez",
    "Costura de principios",
    "Costura de acabados",
    "Empotamiento de chaqueta",
    "Laminado y planchado",
    "Marradura de botones e hebillas",
]
MAQ = [
    ("Cintas de costura", "Singer 4411"),
    ("Sastres industriales", "Juki MC-450"),
    ("Sopladores de tierra", "Schauenburg"),
    ("Planchas de calor", "Sunkey"),
    ("Soldadoras de punto C", "Torpado"),
    ("Imprenta digital", "Epson"),

]
PROV = [
    ("Telas de algodón", "Bobinas de hilo"),
    ("Cintas y hebillas", "Seguros y aguadores"),
    ("Tela microfibra", "Fibras técnicas"),
    ("Botones, cremalleras y altura", "Insumos de costura"),
    ("Tela de acrilica y poliéster", "Acabados especiales"),

]
TIE = [
    ("Máquina de costura", "Ropa de trabajo"),
    ("Señalética y pantallas", "Telas bordadas"),
    ("Tela de terciopelo", "Imprenta y gráfica"),
]
REVISA = [
    ("Excelente atención", "Muy puntual, cumple los plazos.", [5, 5, 5, 5], 5.0),
    ("Buen trabajo", "Técnica, cumple el plazo", [4, 5, 5, 4], 4.5),
    ("Aceptable, paciencia", "Buena calidad pero se atrasó un poco", [4, 4, 4, 3], 3.75),
    ("Muy buena", "Rapida, responsable y puntual", [5, 5, 5, 5], 5.0),
    ("Acabado bueno", "Calidad y trato muy bueno", [4, 5, 5, 4], 4.5),
    ("Aceptable", "Perfecto, cumple lo ofrecido, atención cordial", [4, 4, 5, 4], 4.25),
    ("Vaya", "Calidad por devolver", [4, 4, 4, 2], 3.5),
]


def rand():
    random.seed(7)
    return random


class Command(BaseCommand):
    help = "Crea perfiles de demostración con reseñas y puntajes"

    @transaction.atomic
    def handle(self, *args, **options):
        def or_crear(nombre, sinonimos=None):
            o, _ = TipoMaquina.objects.get_or_create(nombre=nombre, sinonimos=sinonimos, defaults={"activo": True, "sinonimos": ""})
            return o

        for zona in ZONAS:
            Zona.objects.get_or_create(nombre=zona, defaults={"activo": True, "sinonimos": ""})
        for p in ["Camisa", "Pantalón", "Vestido", "Abrigo", "Falda", "Bufanda", "Calcetines", "Pijama"]:
            Prenda.objects.get_or_create(nombre=p, defaults={"activo": True, "sinonimos": ""})
        for s in ["Confección", "Cristaleria", "Imprenta", "Ribboneria"]:
            Servicio.objects.get_or_create(nombre=s, defaults={"activo": True, "sinonimos": ""})
        for s, _ in MAQ:
            or_crear(s)
        for r in ["Maquinista", "Sastrista", "Trama", "Remache", "Rectificado", "Armador", "Impresor"]:
            Especialidad.objects.get_or_create(nombre=r, defaults={"activo": True, "sinonimos": ""})
        for r in ["Telas", "Cintas", "Aguadores", "Botones", "Maniquíes", "Accesorios"]:
            Rubro.objects.get_or_create(nombre=r, defaults={"activo": True, "sinonimos": ""})

        demo, _ = Usuario.objects.get_or_create(
            celular="970009999", defaults={
                "nombre": "Demo centro", "rol": "taller", "celular_verificado": True,
            },
        )

        demo, _ = Usuario.objects.get_or_create(
            celular="970009999", defaults={
                "nombre": "Demo centro", "rol": "taller", "celular_verificado": True,
            },
        )

        created = 0
        # Un perfil demo por zona, con reseñas y puntajes (idempotente)
        for zona in ZONAS[:3]:
            p_zona = Zona.objects.filter(nombre=zona).first()
            if not p_zona:
                continue
            nombre = "Taller Remache " + zona
            t1, nuev = Perfil.objects.get_or_create(
                tipo="taller", nombre=nombre,
                defaults=dict(zona=p_zona,
                              descripcion="Taller de remache, recta y doblez. Atención personalizada.",
                              capacidad_semana=30, pedido_minimo=5,
                              anios_experiencia=6, verificado=True, origen="registro"),
            )
            if nuev or not t1.prendas.exists():
                t1.prendas.set(Prenda.objects.filter(nombre__in=["Camisa", "Pantalón", "Abrigo"]))
            if nuev or not t1.maquinas.exists():
                for m in ["Remache de borrador", "Recta y doblez", "Empotrador de chaqueta"]:
                    maq, _ = TipoMaquina.objects.get_or_create(nombre=m, defaults={"activo": True, "sinonimos": ""})
                    MaquinaPerfil.objects.get_or_create(perfil=t1, tipo=maq)
            if nuev or t1.num_resenas == 0:
                for rel, txt, pts, _ in REVISA[:2]:
                    Resena.objects.update_or_create(
                        perfil=t1, autor=demo, defaults=dict(relacion=rel, p1=pts[0], p2=pts[1],
                                                               p3=pts[2], p4=pts[3], texto=txt,
                                                               estado=Resena.Estado.PUBLICADA))
                recalcular(t1.pk)
            created += 1
        self.stdout.write(self.style.SUCCESS(f"Demo listo: {created} perfiles de demostración preparados."))

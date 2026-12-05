"""
Script para corregir datos del módulo Armado.
Ejecutar solo si faltan prendas o datos incorrectos.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from directorio.models import Prenda, TipoMaquina, Servicio
from armado.models import PrendaArmado, OperacionArmado, CostoOperacion, RecetaPrenda, RecetaOperacion


# Mapeo de códigos a descripciones correctas
PRENDAS_CORREGIR = [
    {'codigo': 'polo-basico', 'descripcion': 'Polo cuello redondo manga corta, algodón jersey'},
    {'codigo': 'polo-polo', 'descripcion': 'Polo tipo polo (cuello con tapeta y botones)'},
    {'codigo': 'casaca-bomber', 'descripcion': 'Casaca bomber con cierre, bolsillos, puños y pretina elástica'},
    {'codigo': 'pantalon-jogger', 'descripcion': 'Pantalón jogger con elástico, bolsillos, pretina'},
    {'codigo': 'jean-clasico', 'descripcion': 'Jean 5 bolsillos, bragueta, remaches, presillas'},
    {'codigo': 'camisa-casual', 'descripcion': 'Camisa manga larga, cuello camisero, tapeta, puños, canesú'},
    {'codigo': 'blusa-manga-corta', 'descripcion': 'Blusa manga corta, cuello redondo, pinzas, basta'},
    {'codigo': 'vestido-casual', 'descripcion': 'Vestido manga corta, cuello redondo, cierre invisible, forro'},
    {'codigo': 'polera-hoodie', 'descripcion': 'Buzo con capucha, bolsillo canguro, puños y pretina elástica'},
    {'codigo': 'buzo-cuello-redondo', 'descripcion': 'Buzo cuello redondo, manga larga, puños y pretina elástica'},
    {'codigo': 'short-bermuda', 'descripcion': 'Short/bermuda con bolsillos, bragueta o elástico, presillas'},
    {'codigo': 'leggings-deportivo', 'descripcion': 'Leggings lycra, pretina elástica, entrepierna, basta'},
    {'codigo': 'conjunto-bebe', 'descripcion': 'Conjunto bebé: body + pantalón, broches, elásticos'},
    {'codigo': 'uniforme-polo', 'descripcion': 'Polo uniforme con bordado logo, bolsillo, presillas'},
    {'codigo': 'chompa-punto', 'descripcion': 'Chompa tejida punto, cuello, mangas, basta'},
    {'codigo': 'gorra-bordada', 'descripcion': 'Gorra estructurada, bordado frontal, cierre ajustable'},
    {'codigo': 'conjunto-lenceria', 'descripcion': 'Conjunto lencería: elásticos, ribetes, forro, broches'},
]


class Command(BaseCommand):
    help = 'Corrige datos del módulo Armado (prendas y recetas)'

    def add_arguments(self, parser):
        parser.add_argument('--borrar', action='store_true', help='Borrar y recomenzar desde cero')

    def handle(self, *args, **options):
        # Verificar que existe la prenda "Polo (con tapeta)" en el catálogo
        polo_con_tapeta, _ = Prenda.objects.get_or_create(
            nombre='Polo (con tapeta)',
            defaults={'slug': 'polo-con-tapeta'}
        )

        self.stdout.write('Verificando prendas...')

        for item in PRENDAS_CORREGIR:
            codigo = item['codigo']
            descripcion = item['descripcion']

            # Determinar qué nombre de catálogo usar
            if codigo == 'polo-polo':
                nombre_catalogo = 'Polo (con tapeta)'
            else:
                # Buscar en el nombre del código
                nombre_catalogo = self._nombre_catalogo_desde_codigo(codigo).capitalize()

            catalogo = Prenda.objects.filter(nombre=nombre_catalogo).first()
            if not catalogo:
                self.stdout.write(f'  [ERROR] Catálogo no encontrado: {nombre_catalogo}')
                continue

            # Crear o actualizar PrendaArmado
            prenda, created = PrendaArmado.objects.get_or_create(
                codigo=codigo,
                defaults={
                    'prenda_catalogo': catalogo,
                    'icono': 't-shirt' if 'polo' in codigo or 'camisa' in codigo or 'blusa' in codigo or 'vestido' in codigo else 'pants' if 'pantalon' in codigo or 'jean' in codigo or 'short' in codigo else 'hoodie' if 'hoodie' in codigo or 'buzo' in codigo else 't-shirt' if 'ropa-deportiva' in codigo else 't-shirt' if 'conjunto-bebe' in codigo else 'coat-hanger' if 'uniforme' in codigo else 't-shirt' if 'chompa' in codigo else 'cap' if 'gorra' in codigo else 'dress' if 'lenceria' in codigo else 't-shirt',
                    'orden': PRENDAS_CORREGIR.index(item) + 1,
                    'descripcion': descripcion,
                    'activa': True,
                }
            )

            if created:
                self.stdout.write(f'  [Creado] {prenda.prenda_catalogo.nombre} ({codigo})')
            else:
                # Actualizar si falta algo
                changes = []
                if prenda.descripcion != descripcion:
                    prenda.descripcion = descripcion
                    changes.append('descripcion')
                if prenda.orden != PRENDAS_CORREGIR.index(item) + 1:
                    prenda.orden = PRENDAS_CORREGIR.index(item) + 1
                    changes.append('orden')
                if prenda.activa != True:
                    prenda.activa = True
                    changes.append('activa')

                if changes:
                    prenda.save()
                    self.stdout.write(f'  [Actualizado] {prenda.prenda_catalogo.nombre} ({codigo}) - {", ".join(changes)}')
                else:
                    self.stdout.write(f'  [OK] {prenda.prenda_catalogo.nombre} ({codigo})')

        self.stdout.write(self.style.SUCCESS('\n[OK] Verificación completada'))

    def _nombre_catalogo_desde_codigo(self, codigo):
        """Convierte un código en el nombre aproximado del catálogo"""
        mapeo = {
            'polo-basico': 'Polos',
            'polo-polo': 'Polo (con tapeta)',
            'casaca-bomber': 'Casacas',
            'pantalon-jogger': 'Pantalones',
            'jean-clasico': 'Jeans',
            'camisa-casual': 'Camisas',
            'blusa-manga-corta': 'Blusas',
            'vestido-casual': 'Vestidos',
            'polera-hoodie': 'Poleras y hoodies',
            'buzo-cuello-redondo': 'Buzos',
            'short-bermuda': 'Shorts',
            'leggings-deportivo': 'Ropa deportiva',
            'conjunto-bebe': 'Bebé y niños',
            'uniforme-polo': 'Uniformes',
            'chompa-punto': 'Chompas y tejido',
            'gorra-bordada': 'Gorras y accesorios',
            'conjunto-lenceria': 'Lencería',
        }
        return mapeo.get(codigo, codigo)
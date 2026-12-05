"""Vistas del módulo Armado de Prendas - ChambaTex."""

from django.shortcuts import render, get_object_or_404
from django.db.models import Prefetch, Sum, F, DecimalField
from django.db.models.functions import Coalesce
from django.views.decorators.cache import cache_page
from django.utils.decorators import method_decorator
from django.views import View

from .models import PrendaArmado, OperacionArmado, RecetaPrenda, RecetaOperacion, CostoOperacion


class ArmadoIndexView(View):
    """Lista todas las prendas con armado disponible."""

    def get(self, request):
        prendas = PrendaArmado.objects.filter(activa=True).select_related(
            'prenda_catalogo', 'receta'
        ).order_by('orden', 'prenda_catalogo__nombre')

        for prenda in prendas:
            receta = getattr(prenda, 'receta', None)
            if receta:
                prenda.total_ops = receta.total_operaciones
                # Usar costo_referencia_total precalculado (maquilaje) en lugar de sumar operaciones
                prenda.costo_total = float(receta.costo_referencia_total)
            else:
                prenda.total_ops = 0
                prenda.costo_total = 0

        return render(request, 'armado/index.html', {
            'prendas': prendas,
            'title': 'Armado de Prendas',
        })


class ArmadoDetalleView(View):
    """Detalle de armado de una prenda: operaciones en orden, costos, total."""

    def get(self, request, codigo):
        prenda = get_object_or_404(
            PrendaArmado.objects.select_related('prenda_catalogo'),
            codigo=codigo,
            activa=True
        )

        # Receta con operaciones ordenadas
        receta = getattr(prenda, 'receta', None)
        if not receta:
            return render(request, 'armado/detalle.html', {
                'prenda': prenda,
                'operaciones': [],
                'grupos': {},
                'subtotales_grupo': {},
                'costo_total': 0,
                'costo_maquilaje': 0,
                'total_ops': 0,
                'title': f'Armado: {prenda.prenda_catalogo.nombre}',
            })

        # Obtener operaciones de la receta con costos y detalles
        ops_receta = receta.recetaoperacion_set.select_related(
            'operacion__servicio_ref', 'operacion__maquina_requerida', 'operacion__costo'
        ).order_by('orden')

        operaciones = []
        costo_total_ops = 0

        for ro in ops_receta:
            op = ro.operacion
            costo = getattr(op, 'costo', None)
            valor = float(costo.valor) if costo else 0
            subtotal = valor * ro.veces
            costo_total_ops += subtotal

            operaciones.append({
                'orden': ro.orden,
                'nombre': op.nombre,
                'codigo': op.codigo,
                'grupo': op.get_grupo_display(),
                'icono': op.icono,
                'veces': ro.veces,
                'unidad': op.get_unidad_display(),
                'servicio': op.servicio_ref.nombre if op.servicio_ref else '',
                'maquina': op.maquina_requerida.nombre if op.maquina_requerida else '',
                'valor_unitario': valor,
                'subtotal': subtotal,
                'es_opcional': ro.es_opcional,
                'notas': ro.notas,
            })

        # Agrupar por grupo para mostrar en la UI
        grupos = {}
        subtotales_grupo = {}
        for op in operaciones:
            g = op['grupo']
            if g not in grupos:
                grupos[g] = []
                subtotales_grupo[g] = 0
            grupos[g].append(op)
            subtotales_grupo[g] += op['subtotal']

        # Costo de maquilaje (precalculado) - es el precio real que se cobra
        costo_maquilaje = float(receta.costo_referencia_total)

        return render(request, 'armado/detalle.html', {
            'prenda': prenda,
            'operaciones': operaciones,
            'grupos': grupos,
            'subtotales_grupo': subtotales_grupo,
            'costo_total': costo_total_ops,       # suma de operaciones (informativo)
            'costo_maquilaje': costo_maquilaje,   # precio real de maquilaje
            'total_ops': len(operaciones),
            'title': f'Armado: {prenda.prenda_catalogo.nombre}',
        })


class ArmadoCalculadoraView(View):
    """Calculadora de costos: el usuario ajusta precios/cantidades y ve el total."""

    def get(self, request, codigo):
        prenda = get_object_or_404(
            PrendaArmado.objects.select_related('prenda_catalogo'),
            codigo=codigo,
            activa=True
        )

        receta = getattr(prenda, 'receta', None)
        if not receta:
            return render(request, 'armado/calculadora.html', {
                'prenda': prenda,
                'operaciones': [],
                'grupos': {},
                'subtotales_grupo': {},
                'costo_total': 0,
                'costo_maquilaje': 0,
            })

        ops_receta = receta.recetaoperacion_set.select_related(
            'operacion__servicio_ref', 'operacion__maquina_requerida', 'operacion__costo'
        ).order_by('orden')

        operaciones = []
        costo_total_ops = 0
        subtotales_grupo = {}
        grupos = {}

        for ro in ops_receta:
            op = ro.operacion
            costo = getattr(op, 'costo', None)
            valor = float(costo.valor) if costo else 0
            subtotal = valor * ro.veces
            costo_total_ops += subtotal

            grupo = op.get_grupo_display()
            if grupo not in subtotales_grupo:
                subtotales_grupo[grupo] = 0
                grupos[grupo] = []
            subtotales_grupo[grupo] += subtotal

            op_data = {
                'id': op.id,
                'orden': ro.orden,
                'nombre': op.nombre,
                'codigo': op.codigo,
                'grupo': grupo,
                'icono': op.icono,
                'veces': ro.veces,
                'unidad': op.get_unidad_display(),
                'valor_unitario': valor,
                'subtotal': subtotal,
            }
            operaciones.append(op_data)
            grupos[grupo].append(op_data)

        # Precio de maquilaje (precalculado) - es el valor real que se cobra
        costo_maquilaje = float(receta.costo_referencia_total)

        return render(request, 'armado/calculadora.html', {
            'prenda': prenda,
            'operaciones': operaciones,
            'grupos': grupos,
            'subtotales_grupo': subtotales_grupo,
            'costo_total': costo_total_ops,       # suma de operaciones (informativo)
            'costo_maquilaje': costo_maquilaje,   # precio real de maquilaje
            'title': f'Calculadora: {prenda.prenda_catalogo.nombre}',
        })
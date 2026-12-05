"""Vistas del módulo Armado de Prendas - ChambaTex."""

from django.shortcuts import render, get_object_or_404
from django.db.models import Prefetch, Sum, F, DecimalField
from django.db.models.functions import Coalesce
from django.views.decorators.cache import cache_page
from django.utils.decorators import method_decorator
from django.views import View

from .models import PrendaArmado, OperacionArmado, RecetaPrenda, CostoOperacion


class ArmadoIndexView(View):
    """Lista todas las prendas con armado disponible."""

    def get(self, request):
        prendas = PrendaArmado.objects.filter(activa=True).select_related(
            'prenda_catalogo'
        ).prefetch_related(
            Prefetch(
                'receta__operaciones',
                queryset=OperacionArmado.objects.filter(activa=True).select_related(
                    'servicio_ref', 'maquina_requerida', 'costo'
                ).order_by('orden'),
                to_attr='ops_activas'
            )
        ).order_by('orden', 'prenda_catalogo__nombre')

        # Precalcular totales por prenda
        for prenda in prendas:
            ops = getattr(prenda.receta, 'ops_activas', [])
            prenda.total_ops = len(ops)
            prenda.costo_total = sum(
                float(op.costo.valor) * ro.veces
                for op in ops
                for ro in [next((r for r in prenda.receta.recetaoperacion_set.all() if r.operacion_id == op.id), None)]
                if ro
            )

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
                'costo_total': 0,
                'title': f'Armado: {prenda.prenda_catalogo.nombre}',
            })

        # Obtener operaciones de la receta con costos y detalles
        ops_receta = receta.recetaoperacion_set.select_related(
            'operacion__servicio_ref', 'operacion__maquina_requerida', 'operacion__costo'
        ).order_by('orden')

        operaciones = []
        costo_total = 0

        for ro in ops_receta:
            op = ro.operacion
            costo = getattr(op, 'costo', None)
            valor = float(costo.valor) if costo else 0
            subtotal = valor * ro.veces
            costo_total += subtotal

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

        return render(request, 'armado/detalle.html', {
            'prenda': prenda,
            'operaciones': operaciones,
            'grupos': grupos,
            'subtotales_grupo': subtotales_grupo,
            'costo_total': costo_total,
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
            })

        ops_receta = receta.recetaoperacion_set.select_related(
            'operacion__servicio_ref', 'operacion__maquina_requerida', 'operacion__costo'
        ).order_by('orden')

        operaciones = []
        costo_total = 0
        subtotales_grupo = {}
        grupos = {}

        for ro in ops_receta:
            op = ro.operacion
            costo = getattr(op, 'costo', None)
            valor = float(costo.valor) if costo else 0
            subtotal = valor * ro.veces
            costo_total += subtotal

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

        return render(request, 'armado/calculadora.html', {
            'prenda': prenda,
            'operaciones': operaciones,
            'grupos': grupos,
            'subtotales_grupo': subtotales_grupo,
            'costo_total': costo_total,
            'title': f'Calculadora: {prenda.prenda_catalogo.nombre}',
        })
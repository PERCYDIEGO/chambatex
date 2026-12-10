"""Vistas del módulo Armado de Prendas - ChambaTex."""

from django.shortcuts import render, get_object_or_404
from django.db.models import Prefetch, Sum, F, DecimalField
from django.db.models.functions import Coalesce
from django.views.decorators.cache import cache_page
from django.utils.decorators import method_decorator
from django.views import View
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.db import IntegrityError
from urllib.parse import quote

from avisos.views import RE_CELULAR, RE_CELULAR_CORTO

from sitio.limites import excede_usuario

from .dibujo import mini_prenda
from .consenso import consenso, texto_corto, COSE
from decimal import Decimal, InvalidOperation

from .models import (PrendaArmado, OperacionArmado, RecetaPrenda, RecetaOperacion, CostoOperacion,
                     ComentarioArmado, ReaccionArmado)


PEDIDO_REFERENCIA = 1000  # los precios del tarifario valen para pedidos de 1,000 prendas a más


def _cantidad(valor, defecto=PEDIDO_REFERENCIA):
    """Cantidad del estimador: acepta «2,500», «2.5e3», «-5», «abc»… y siempre devuelve 1..1,000,000 (igual que el JS)."""
    try:
        n = round(float(str(valor or '').replace(',', '').strip()))
    except (ValueError, OverflowError):
        return defecto
    return max(1, min(n, 1_000_000))


def _url_cotizar(codigo, cantidad):
    """Publicar pedido ya llenado con la prenda y la cantidad del estimador (avisos.nuevo lee armado= y cantidad=)."""
    return f"{reverse('avisos:nuevo')}?tipo=taller&armado={quote(codigo)}&cantidad={cantidad}"


class ArmadoIndexView(View):
    """Lista todas las prendas con armado disponible."""

    def get(self, request):
        prendas = PrendaArmado.objects.filter(activa=True).select_related(
            'prenda_catalogo', 'receta'
        ).order_by('orden', 'prenda_catalogo__nombre')

        prendas = list(prendas)
        # Claude 09-12-2026: una sola consulta da qué prendas tienen tarifario y las zonas para su mini dibujo
        zonas = {}
        for pid, zona in (RecetaOperacion.objects.filter(precio__isnull=False)
                          .values_list('receta__prenda_id', 'zona').distinct()):
            zonas.setdefault(pid, set()).add(zona)
        con_tarifa = set(zonas)
        for prenda in prendas:
            prenda.con_tarifa = prenda.id in con_tarifa
        prendas.sort(key=lambda x: (not x.con_tarifa, x.orden))
        for prenda in prendas:
            prenda.mini = mini_prenda(prenda.silueta, zonas[prenda.id]) if prenda.id in zonas else None
            receta = getattr(prenda, 'receta', None)
            if receta:
                prenda.total_ops = receta.total_operaciones
                # Usar costo_referencia_total precalculado (maquilaje) en lugar de sumar operaciones
                prenda.costo_total = float(receta.costo_referencia_total)
            else:
                prenda.total_ops = 0
                prenda.costo_total = 0

        con_precio = [p for p in prendas if p.con_tarifa]
        # Percy 09-12-2026: precio en rango (no un número exacto que sirva de techo para regatear) + qué dicen los talleres
        votos = consenso(con_precio)
        for p in con_precio:
            d = votos[p.id]
            p.rango, p.rango_fuente, p.sello, p.voto_txt = d["rango"], d["rango_fuente"], d["sello"], texto_corto(d)
        # Claude 09-12-2026: estimador «¿cuánto me cuesta mi pedido?» (prenda × cantidad). Se calcula aquí para que
        # funcione sin JavaScript (formulario GET); el JS de la plantilla lo actualiza al instante.
        elegibles = [p for p in con_precio if p.costo_total]
        est = None
        if elegibles:
            elegida = next((p for p in elegibles if p.codigo == request.GET.get('prenda')), elegibles[0])
            cantidad = _cantidad(request.GET.get('cantidad'))
            est = {'prenda': elegida, 'cantidad': cantidad, 'cantidad_txt': f"{cantidad:,}",
                   'total': round(elegida.costo_total * cantidad, 2), 'minimo': PEDIDO_REFERENCIA,
                   'total_min': round(elegida.rango[0] * cantidad, 2), 'total_max': round(elegida.rango[1] * cantidad, 2),
                   'cotizar': _url_cotizar(elegida.codigo, cantidad)}

        return render(request, 'armado/index.html', {
            'prendas': prendas,
            'con_precio': con_precio,
            # Percy 09-12-2026: las prendas sin precio («Por categoría») ya no se muestran en la portada
            'elegibles': elegibles,
            'est': est,
            'est_precios': {p.codigo: list(p.rango) for p in elegibles},
            'title': 'Armado de prendas',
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
                'title': f'Armado: {prenda.nombre_mostrar}',
            })

        # Obtener operaciones de la receta con costos y detalles
        ops_receta = receta.recetaoperacion_set.select_related(
            'operacion__servicio_ref', 'operacion__maquina_requerida', 'operacion__costo'
        ).order_by('orden')

        if any(ro.precio is not None for ro in ops_receta):
            return _detalle_tarifario(request, prenda, receta, ops_receta)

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

        # Lista plana de operaciones para vista simple (sin grupos)
        operaciones_simple = [{
            'orden': op['orden'],
            'nombre': op['nombre'],
            'precio': op['subtotal'],
        } for op in operaciones]

        return render(request, 'armado/detalle.html', {
            'prenda': prenda,
            'operaciones': operaciones,
            'operaciones_simple': operaciones_simple,
            'grupos': grupos,
            'subtotales_grupo': subtotales_grupo,
            'costo_total': costo_total_ops,       # suma de operaciones (informativo)
            'costo_maquilaje': costo_maquilaje,   # precio real de maquilaje
            'total_ops': len(operaciones),
            'title': f'Armado: {prenda.nombre_mostrar}',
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
            valor = float(ro.precio) if ro.precio is not None else (float(costo.valor) if costo else 0)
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
            'title': f'Calculadora: {prenda.nombre_mostrar}',
        })

# Percy/council 09-12-2026: «Muy barato / Muy caro» se entiende igual si vota quien cose o quien manda a coser
ETIQUETA_VOTO = {"justo": "Justo", "bajo": "Muy barato", "alto": "Muy caro"}
REACCIONES = [(t.value, ETIQUETA_VOTO[t.value], icono) for t, icono in
              ((ReaccionArmado.Tipo.JUSTO, "ph-check-circle"), (ReaccionArmado.Tipo.BAJO, "ph-arrow-down"),
               (ReaccionArmado.Tipo.ALTO, "ph-arrow-down tf-up"))]  # el set de iconos no trae flecha arriba


ROL_CORTO = {'taller': 'Taller', 'maquinista': 'Maquinista', 'proveedor': 'Servicio', 'tienda': 'Tienda',
             'marca': 'Marca', 'cliente': 'Cliente'}


def _detalle_tarifario(request, prenda, receta, ops_receta):
    """Ficha pública de tips de precio: dibujo numerado, operaciones en orden con máquina y precio de taller,
    reacciones (¿precio justo?) y comentarios. Solo se muestra el precio del taller (regla de Percy, 07-12-2026)."""
    operaciones = [{
        'n': i + 1, 'nombre': ro.operacion.nombre, 'maquina': ro.maquina, 'precio': float(ro.precio or 0),
        'veces': ro.veces, 'zona': ro.zona,
    } for i, ro in enumerate(ops_receta)]
    total = sum(o['precio'] * o['veces'] for o in operaciones)
    conteo = dict(prenda.reacciones.values_list('tipo').annotate(n=Count('id')).values_list('tipo', 'n'))
    mia = None
    if request.user.is_authenticated:
        mia = prenda.reacciones.filter(usuario=request.user).values_list('tipo', flat=True).first()
    reacciones = [{'tipo': t, 'label': lbl, 'icono': ic, 'n': conteo.get(t, 0), 'mia': mia == t} for t, lbl, ic in REACCIONES]
    prenda.costo_total = float(receta.costo_referencia_total)
    voto = consenso([prenda])[prenda.id]
    mi_precio = None
    cose = request.user.is_authenticated and getattr(request.user, 'rol', '') in COSE
    if cose and mia:
        mi_precio = prenda.reacciones.filter(usuario=request.user).values_list('precio_propio', flat=True).first()
    comentarios = (prenda.comentarios.filter(estado=ComentarioArmado.Estado.PUBLICADO)
                   .select_related('autor')[:50])
    comentarios = list(comentarios)
    for c in comentarios:                     # quién opina pesa: taller, marca, maquinista…
        c.rol_corto = ROL_CORTO.get(getattr(c.autor, 'rol', ''), '')
    # Tarifa por minuto de la receta (precio ÷ minutos estándar), para explicar el cálculo sin escribirla a mano
    minutos = sum(float(ro.minutos) * ro.veces for ro in ops_receta if ro.minutos is not None)
    tarifa_min = round(total / minutos, 2) if minutos and all(ro.minutos is not None for ro in ops_receta if ro.precio) else None
    es_real = receta.tipo_fuente == 'tarifario'
    url = request.build_absolute_uri(reverse('armado:detalle', args=[prenda.codigo]))
    texto_wa = (f"¿Cuánto se paga por armar {prenda.nombre_mostrar.lower()} en Lima? S/ {total:,.2f} por prenda, "
                f"{len(operaciones)} operaciones en orden. ¿Es justo? Opina aquí: {url}")
    otras = (PrendaArmado.objects.filter(activa=True, receta__recetaoperacion__precio__isnull=False)
             .exclude(pk=prenda.pk).distinct().order_by('orden')[:10])
    # Percy 09-12-2026: «no me puedo mover a la siguiente prenda»: anterior / siguiente en el mismo orden (da la vuelta)
    todas = list(PrendaArmado.objects.filter(activa=True, receta__recetaoperacion__precio__isnull=False)
                 .distinct().order_by('orden', 'pk'))
    anterior = siguiente = None
    if prenda in todas and len(todas) > 1:
        i = todas.index(prenda)
        anterior, siguiente = todas[i - 1], todas[(i + 1) % len(todas)]
    return render(request, 'armado/tarifario.html', {
        'prenda': prenda, 'receta': receta, 'operaciones': operaciones, 'total': total, 'total_mil': total * 1000,
        'dibujo': {'silueta': prenda.silueta or 'superior', 'prenda': prenda.nombre_mostrar, 'rango': list(voto['rango']),
                   'ops': [{'n': o['n'], 'nombre': o['nombre'], 'zona': o['zona'],
                            'precio': o['precio'], 'veces': o['veces'], 'maquina': o['maquina']}
                           for o in operaciones]},
        'reacciones': reacciones, 'total_reacciones': sum(conteo.values()),
        'err_precio': request.GET.get('err') == 'precio',
        'rango_mil': [round(x * 1000, 2) for x in voto['rango']],
        'voto': voto, 'voto_txt': texto_corto(voto), 'mia': mia, 'cose': cose, 'mi_precio': mi_precio,
        'comentarios': comentarios, 'otras': otras, 'max_comentario': 600,
        'anterior': anterior, 'siguiente': siguiente,
        'tarifa_min': tarifa_min, 'es_real': es_real, 'compartir_wa': 'https://wa.me/?text=' + quote(texto_wa),
        'url_talleres': reverse('directorio:explorar', args=['talleres']),
        'title': f'Armado: {prenda.nombre_mostrar}',
    })


def _volver(prenda, ancla):
    return redirect(reverse('armado:detalle', args=[prenda.codigo]) + ancla)


@login_required
@require_POST
def comentar(request, codigo):
    prenda = get_object_or_404(PrendaArmado, codigo=codigo, activa=True)
    texto = (request.POST.get('texto') or '').strip()
    if len(texto) < 3:
        messages.error(request, "Escribe tu comentario (mínimo 3 letras).")
        return _volver(prenda, '#comentar')
    if len(texto) > 600:
        messages.error(request, "Tu comentario pasa de 600 letras: acórtalo un poco.")
        return _volver(prenda, '#comentar')
    if RE_CELULAR.search(texto) or RE_CELULAR_CORTO.search(texto):   # el celular nunca va en el HTML (Ley 29733)
        messages.error(request, "No pongas números de celular en el comentario: quien quiera contactarte puede usar tu ficha.")
        return _volver(prenda, '#comentar')
    if excede_usuario(request.user, 'armado-comentario', 5, 3600):
        messages.error(request, "Ya comentaste varias veces en la última hora. Vuelve a intentarlo más tarde.")
        return _volver(prenda, '#comentar')
    ComentarioArmado.objects.create(prenda=prenda, autor=request.user, texto=texto)
    messages.success(request, "Comentario publicado. ¡Gracias por compartir tu precio!")
    return _volver(prenda, '#comentarios')


@login_required
@require_POST
def mi_precio(request, codigo):
    """«¿Cuánto cobras tú?»: solo quien cose y ya votó. Con 3+ precios, el rango de la prenda sale de estos."""
    prenda = get_object_or_404(PrendaArmado, codigo=codigo, activa=True)
    reaccion = ReaccionArmado.objects.filter(prenda=prenda, usuario=request.user).first()
    if not reaccion or getattr(request.user, 'rol', '') not in COSE:
        return _volver(prenda, '#reacciones')
    if excede_usuario(request.user, 'armado-precio', 20, 3600):
        messages.error(request, "Cambiaste tu precio muchas veces. Vuelve a intentarlo en un rato.")
        return _volver(prenda, '#reacciones')
    texto = (request.POST.get('precio') or '').replace(',', '.').replace('S/', '').strip()
    if not texto:
        reaccion.precio_propio = None
        reaccion.save(update_fields=['precio_propio'])
        messages.success(request, "Quitaste tu precio.")
        return _volver(prenda, '#reacciones')
    try:
        valor = Decimal(texto)
    except InvalidOperation:
        valor = None
    if valor is None or not (Decimal('0.10') <= valor <= Decimal('200')):
        return redirect(reverse('armado:detalle', args=[prenda.codigo]) + '?err=precio#tf-precio')  # error junto al campo
    reaccion.precio_propio = valor.quantize(Decimal('0.01'))
    reaccion.save(update_fields=['precio_propio'])
    messages.success(request, "Gracias: tu precio ayuda a que el rango sea real.")
    return _volver(prenda, '#reacciones')


@login_required
@require_POST
def reaccionar(request, codigo):
    prenda = get_object_or_404(PrendaArmado, codigo=codigo, activa=True)
    tipo = request.POST.get('tipo')
    if tipo not in ReaccionArmado.Tipo.values:
        return _volver(prenda, '#reacciones')
    if excede_usuario(request.user, 'armado-reaccion', 30, 3600):
        messages.error(request, "Cambiaste tu opinión muchas veces. Vuelve a intentarlo en un rato.")
        return _volver(prenda, '#reacciones')
    actual = ReaccionArmado.objects.filter(prenda=prenda, usuario=request.user).first()
    if actual and actual.tipo == tipo:
        actual.delete()                       # tocar la misma reacción la quita
        messages.success(request, "Quitaste tu reacción.")
    else:
        try:
            ReaccionArmado.objects.update_or_create(prenda=prenda, usuario=request.user, defaults={'tipo': tipo})
        except IntegrityError:                # dos toques a la vez: ya quedó guardada por el otro
            pass
        messages.success(request, f"Marcaste «{ETIQUETA_VOTO[tipo]}». Gracias por tu voto.")
    return _volver(prenda, '#reacciones')

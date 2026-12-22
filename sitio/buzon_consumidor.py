"""Adaptador de consumo configurado por destino, con acuses en la propia base receptora."""
import hashlib
import hmac
import json
import os
import re
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from avisos.models import REF_COMPRA, Aviso, PedidoBloqueo, PedidoVisto
from cuentas.models import hash_celular, normalizar_celular
from directorio.carga_manual import cargar, CargaError
from directorio.management.commands.importar_hipertex import ENLACE_OK, texto_anuncio, ref_privada
from directorio.models import Perfil, TipoMaquina, Zona
from sitio.models import RecepcionBuzon


class Descartar(ValueError):
    pass


def exportar_acuses(destino):
    """Proyección local de acuses de la BD remota, sin copiar datos personales."""
    if not os.environ.get("DATABASE_URL") or not destino.get("acuse_monitor"):
        return
    registro = Path(os.environ.get("MONITOR_REGISTRO") or
                    Path(settings.BASE_DIR).parent / "monitor-scraping" / "datos" / "registro_cuentas.json")
    ruta = Path(destino["acuse_monitor"])
    if not ruta.is_absolute():
        ruta = registro.parent.parent / ruta
    filas = RecepcionBuzon.objects.filter(destino=destino["id"]).values(
        "origen_id", "estado", "detalle", "tipo_objeto", "objeto_id")
    dato = {"destino": destino["id"], "actualizado": timezone.now().isoformat(), "acuses": list(filas)}
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(f".tmp.{os.getpid()}")
    temporal.write_text(json.dumps(dato, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)


def configuracion():
    archivo = Path(os.environ.get("MONITOR_REGISTRO") or
                   Path(settings.BASE_DIR).parent / "monitor-scraping" / "datos" / "registro_cuentas.json")
    registro = json.loads(archivo.read_text(encoding="utf-8-sig"))
    config = registro.get("config", {})
    destinos = config.get("entregas", {}).get("web", {}).get("consumidores", [])
    elegido = os.environ.get("MONITOR_CONSUMIDOR")
    candidatos = [d for d in destinos if d.get("id") == elegido] if elegido else [
        d for d in destinos if Path(d.get("raiz", "")).resolve() == Path(settings.BASE_DIR).resolve()]
    if len(candidatos) != 1:
        raise ImproperlyConfigured("Declara un consumidor web único para esta instalación en el registro del monitor")
    destino = candidatos[0]
    if not isinstance(destino.get("id"), str) or not destino.get("tipos"):
        raise ImproperlyConfigured("El consumidor debe declarar ID y reglas de tipos")
    if not destino.get("nichos") and not destino.get("todos_los_nichos"):
        raise ImproperlyConfigured("El consumidor debe declarar sus nichos o autorizar explícitamente todos")
    ruta = Path(os.environ.get("MONITOR_BUZON") or config.get("buzon", "datos/avisos_genericos.jsonl"))
    if not ruta.is_absolute():
        ruta = archivo.parent.parent / ruta
    return destino, ruta


def leer(ruta, nichos):
    salida = {}
    with Path(ruta).open(encoding="utf-8-sig") as f:
        for linea in f:
            if not linea.strip():
                continue
            try:
                dato = json.loads(linea)
            except ValueError:
                if not linea.endswith("\n"):
                    break  # última línea todavía en escritura; se recoge en la siguiente vuelta
                raise ValueError("Hay una línea inválida en el buzón; no se avanza silenciosamente") from None
            if isinstance(dato, dict) and dato.get("id") and (nichos is None or dato.get("nicho") in nichos):
                salida.setdefault(str(dato["id"]), dato)
    return list(salida.values())


def momento(dato):
    try:
        valor = timezone.datetime.fromisoformat(str(dato.get("fecha_publicacion") or dato.get("capturado") or "").replace("Z", "+00:00"))
        return timezone.make_aware(valor) if timezone.is_naive(valor) else valor
    except ValueError:
        raise Descartar("fecha_no_valida") from None


def telefono(dato):
    cel = normalizar_celular(dato.get("contacto") or "")
    return cel if len(cel) == 9 and cel.startswith("9") else ""


def importar_compra(dato, destino, regla, cuando, dias, url, zona):
    """Percy 22-12-2026: quien busca comprar máquinas va a Avisos sin ficha (no es una tienda) y se contacta por su
    publicación; por eso sin enlace no sirve."""
    from avisos.management.commands.importar_avisos_personal import RE_REVISAR
    from directorio import maquinas as M
    if not url:
        raise Descartar("compra_sin_enlace")
    crudo = dato.get("texto") or ""
    publico = texto_anuncio(crudo)
    if not publico:
        raise Descartar("texto_publicable_insuficiente")
    c = M.clasificar(crudo)
    if c["extranjero"]:
        raise Descartar("fuera_de_zona")
    ref = REF_COMPRA + hmac.new(settings.HUELLA_KEY.encode(), f"{destino['id']}:{dato['id']}".encode(),
                                hashlib.sha256).hexdigest()[:50]
    compras = Aviso.objects.filter(tipo=Aviso.Tipo.COMPRA, origen=Aviso.Origen.IMPORTADO, origen_ref__startswith=REF_COMPRA)
    # el mismo anuncio pegado en varios grupos es un solo aviso; si se ocultó, sigue oculto
    existente = compras.filter(Q(origen_ref=ref) | Q(enlace=url) | Q(detalle=publico[:1200]) & (
        Q(vence__gt=timezone.now()) | Q(estado=Aviso.Estado.OCULTO))).first()
    if existente:
        return "aviso", existente.pk
    tipos = [t for t in c["tipos"] if t != "repuestos-y-motores"]
    unico = TipoMaquina.objects.filter(slug=tipos[0]).first() if len(tipos) == 1 else None
    titulo = "Compra máquinas de coser"  # nombra varias o ninguna: no se elige una por él
    if unico:
        titulo = f"Busca comprar: {M.titulo_item(crudo, c, {unico.slug: unico.nombre})}"
    aviso = Aviso.objects.create(
        origen=Aviso.Origen.IMPORTADO, origen_ref=ref, tipo=Aviso.Tipo.COMPRA, titulo=titulo[:90], detalle=publico[:1200],
        zona=zona, enlace=url, categoria=regla.get("categoria", ""), tipo_maquina=unico,
        marca=c["marca"][:40] if unico else "", creado=cuando, vence=cuando + timedelta(days=dias),
        estado=Aviso.Estado.OCULTO if RE_REVISAR.search(crudo) else Aviso.Estado.ACTIVO)
    return "aviso", aviso.pk


def importar(dato, destino, contexto):
    regla = destino.get("tipos", {}).get(dato.get("tipo"))
    if not regla:
        raise Descartar("tipo_sin_regla_en_destino")
    if destino.get("excluir_fuera_zona", True) and dato.get("fuera_de_peru"):
        raise Descartar("fuera_de_zona")
    cuando = momento(dato)
    dias = int(regla.get("dias", 14))
    if cuando < timezone.now() - timedelta(days=dias) or cuando > timezone.now() + timedelta(hours=1):
        raise Descartar("fuera_de_vigencia")
    url = str(dato.get("url") or "").split("?")[0]
    url = url if ENLACE_OK.match(url) else ""
    zona = contexto["zonas"].get(str(dato.get("distrito") or "").casefold())
    cel = telefono(dato)
    if regla["clase"] == "pedido":
        prendas = [p.strip().lower() for p in str(dato.get("prendas") or "").split(",") if p.strip()][:4]
        if not prendas:
            raise Descartar("pedido_sin_prenda")
        if (dato.get("encontrado_en") not in ("publicacion", "mensaje") or cel in contexto["otro_tipo"]
                or len(contexto["pedidos_tel"].get(cel, ())) > 3
                or len(set(re.findall(r"9\d{8}", re.sub(r"[ .-]", "", dato.get("texto") or "")))) > 1):
            cel = ""
        cantidad = re.search(r"\d[\d.,]*", str(dato.get("cantidad") or ""))
        unidades = int(re.sub(r"\D", "", cantidad.group())) if cantidad else None
        if unidades and unidades >= 1_000_000:
            unidades = None
        bloqueado = bool(cel and PedidoBloqueo.huella_de(cel) in contexto["bloqueados"])
        datos = {"prendas": ", ".join(prendas)[:120], "cantidad": unidades, "zona": zona,
                 "publicado": cuando, "whatsapp": "" if bloqueado else cel, "enlace": url}
        if bloqueado:
            datos.update(oculto=True, enlace="", facebook="", foto="")
        obj, _ = PedidoVisto.objects.update_or_create(
            ref=ref_privada("pedido:" + (url or str(dato["id"]))), defaults=datos)
        return "pedido", obj.pk
    ficha, tipo = regla.get("ficha"), regla.get("aviso")
    if tipo == Aviso.Tipo.COMPRA and not ficha:
        return importar_compra(dato, destino, regla, cuando, dias, url, zona)
    if ficha not in ("taller", "proveedor", "maquinista", "tienda", "personal") or tipo not in dict(Aviso.Tipo.choices):
        raise Descartar("regla_de_tipo_invalida")
    if ficha == "maquinista":
        url = ""  # El enlace de una persona expone su nombre; misma regla que carga_manual.
    if cel:
        previo = Perfil.objects.filter(tipo="taller" if ficha == "personal" else ficha,
                                       celular_huella=hash_celular(cel)).first()
        if previo and (previo.reclamado or not previo.activo or previo.oculto_por):
            raise Descartar("perfil_protegido_o_moderado")
    publico = texto_anuncio(dato.get("texto") or "", persona=ficha == "maquinista")
    if not publico:
        raise Descartar("texto_publicable_insuficiente")
    ref = hmac.new(settings.HUELLA_KEY.encode(), f"{destino['id']}:{dato['id']}".encode(), hashlib.sha256).hexdigest()
    existente = Aviso.objects.filter(origen_ref=ref).first()
    if not existente and url:
        existente = Aviso.objects.filter(enlace=url, tipo=tipo, origen=Aviso.Origen.IMPORTADO).first()
    if existente:
        return "aviso", existente.pk  # nunca desoculta ni modifica una moderación previa
    try:
        perfil, aviso, _ = cargar(tipo=ficha, texto=dato.get("texto") or "", zona=zona, whatsapp=cel, enlace=url)
    except CargaError as exc:
        if "ya está" not in str(exc):
            raise Descartar("validacion_o_perfil_protegido") from None
        perfil = Perfil.objects.filter(tipo="taller" if ficha == "personal" else ficha,
                                       celular_huella=hash_celular(cel), dueno=None).first() if cel else None
        if not perfil:
            raise Descartar("duplicado_sin_perfil_resoluble") from None
        aviso = None
    if aviso:
        aviso.creado, aviso.vence = cuando, cuando + timedelta(days=dias)
        aviso.save(update_fields=["creado", "vence"])
        return "aviso", aviso.pk
    from avisos.management.commands.importar_avisos_personal import RE_REVISAR
    aviso = Aviso.objects.create(perfil=perfil, origen=Aviso.Origen.IMPORTADO, origen_ref=ref, tipo=tipo,
                                 titulo=publico.splitlines()[0][:90], detalle=publico[:1200], zona=zona,
                                 enlace=url, categoria=regla.get("categoria", ""), creado=cuando,
                                 vence=cuando + timedelta(days=dias),
                                 estado=Aviso.Estado.OCULTO if RE_REVISAR.search(dato.get("texto") or "") else Aviso.Estado.ACTIVO)
    return "aviso", aviso.pk


def sincronizar(destino, ruta, limite=50, nicho=None, dry_run=False):
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SET lock_timeout = '5s'")
            cursor.execute("SET statement_timeout = '30s'")
    nichos = None if destino.get("todos_los_nichos") else set(destino["nichos"])
    if nicho:
        if nichos is not None and nicho not in nichos:
            raise ImproperlyConfigured("El nicho no está autorizado para este consumidor")
        nichos = {nicho}
    filas = leer(ruta, nichos)
    acuses = {r.origen_id: r for r in RecepcionBuzon.objects.filter(destino=destino["id"])}
    pendientes = [d for d in filas if not acuses.get(d["id"]) or acuses[d["id"]].estado not in ("confirmada", "descartada")]
    pendientes.sort(key=lambda d: (acuses[d["id"]].intentos if d["id"] in acuses else 0, d.get("capturado", "")))
    lote = pendientes[:limite]
    resultado = {"destino": destino["id"], "procesadas": 0, "confirmadas": 0, "descartadas": 0,
                 "errores": 0, "pendientes_antes": len(pendientes), "simulacion": dry_run}
    if dry_run:
        resultado["ids"] = [d["id"] for d in lote]
        return resultado
    contexto = {"zonas": {z.nombre.casefold(): z for z in Zona.objects.filter(activo=True)},
                "bloqueados": set(PedidoBloqueo.objects.values_list("huella", flat=True)),
                "otro_tipo": {telefono(d) for d in filas if d.get("tipo") != "cliente"},
                "pedidos_tel": defaultdict(set)}
    for d in filas:
        if d.get("tipo") == "cliente":
            contexto["pedidos_tel"][telefono(d)].add(d.get("url") or d["id"])
    for dato in lote:
        try:
            with transaction.atomic():
                recibo, _ = RecepcionBuzon.objects.get_or_create(destino=destino["id"], origen_id=dato["id"])
                recibo = RecepcionBuzon.objects.select_for_update().get(pk=recibo.pk)
                if recibo.estado in ("confirmada", "descartada"):
                    continue
                with transaction.atomic():
                    tipo, pk = importar(dato, destino, contexto)
                recibo.estado, recibo.tipo_objeto, recibo.objeto_id = "confirmada", tipo, pk
                recibo.detalle = ""
                recibo.intentos += 1
                recibo.actualizado = timezone.now()
                recibo.save()
                resultado["confirmadas"] += 1
        except Exception as exc:
            estado = "descartada" if isinstance(exc, Descartar) else "error"
            recibo, _ = RecepcionBuzon.objects.get_or_create(destino=destino["id"], origen_id=dato["id"])
            recibo.estado, recibo.detalle = estado, str(exc) if isinstance(exc, Descartar) else type(exc).__name__
            recibo.intentos += 1
            recibo.actualizado = timezone.now()
            recibo.save()
            resultado["descartadas" if estado == "descartada" else "errores"] += 1
        resultado["procesadas"] += 1
    resultado["pendientes_despues"] = RecepcionBuzon.objects.filter(destino=destino["id"], estado="error").count() + max(0, len(pendientes)-len(lote))
    return resultado

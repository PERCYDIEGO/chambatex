"""Leads para mandar por WhatsApp (bot Telegram). Solo LEE. Salida: una linea JSON.
Devuelve enlaces publicos de ChambaTex (nunca celulares).
"""
import json

from django.core.management.base import BaseCommand
from django.db.models import Q

TIPOS = {
    "clientes": "Clientes con pedido",
    "talleres": "Talleres",
    "maquinistas": "Maquinistas",
    "personal": "Talleres que buscan personal",
    "maquinas": "Maquinas en venta",
}
PUBLICO = "https://www.chambatex.pe"


def _base():
    return PUBLICO


def _raiz(nombre):
    n = (nombre or "").lower().split(" y ")[0].strip()
    return n[:-1] if n.endswith("s") and len(n) > 4 else n


def buscar(tipo, prenda="", zona="", cantidad=10, excluir=(), especialidad="", tipo_maquina="", marca=""):
    from avisos.models import Aviso, PedidoVisto
    from directorio.models import Perfil, Prenda, Tipo, Zona, TipoMaquina, Especialidad

    excluir = set(excluir)
    z = Zona.objects.filter(slug=zona).first() if zona else None
    p = Prenda.objects.filter(slug=prenda).first() if prenda else None
    esp = Especialidad.objects.filter(slug=especialidad).first() if especialidad else None
    tm = TipoMaquina.objects.filter(slug=tipo_maquina).first() if tipo_maquina else None
    filas = []

    if tipo == "clientes":
        qs = PedidoVisto.contactables().order_by("-publicado", "-pk")
        if z:
            qs = qs.filter(zona=z)
        if p:
            qs = qs.filter(prendas__icontains=_raiz(p.nombre))
        for x in qs[:500]:
            que = (x.prendas or "confeccion").split(",")[0].strip()
            cant = f" - {x.cantidad} u." if x.cantidad else ""
            filas.append({"clave": f"c{x.pk}", "titulo": f"Pedido de {que}{cant}",
                          "lugar": x.zona.nombre if x.zona_id else "Lima", "url": f"{_base()}/avisos/pedido/{x.pk}/"})

    elif tipo == "talleres":
        qs = (Perfil.objects.recientes().filter(tipo=Tipo.TALLER).exclude(nombre__iregex=r"\b(qa|test|prueba)\b")
              .select_related("zona").order_by("-ultimo_anuncio", "-actualizado"))
        if z:
            qs = qs.filter(zona=z)
        if p:
            qs = qs.filter(prendas=p)
        for x in qs.distinct()[:500]:
            filas.append({"clave": f"p{x.pk}", "titulo": x.nombre,
                          "lugar": x.zona.nombre if x.zona_id else "Lima", "url": _base() + x.get_absolute_url()})

    elif tipo == "maquinistas":
        qs = (Perfil.objects.recientes().filter(tipo=Tipo.MAQUINISTA).exclude(nombre__iregex=r"\b(qa|test|prueba)\b")
              .select_related("zona", "especialidad").order_by("-ultimo_anuncio", "-actualizado"))
        if z:
            qs = qs.filter(zona=z)
        if esp:
            qs = qs.filter(Q(especialidad=esp) | Q(otros_oficios=esp))
        for x in qs.distinct()[:500]:
            oficio = x.especialidad.nombre if x.especialidad_id else "Maquinista"
            filas.append({"clave": f"p{x.pk}", "titulo": f"{x.nombre} - {oficio}",
                          "lugar": x.zona.nombre if x.zona_id else "Lima", "url": _base() + x.get_absolute_url()})

    elif tipo == "personal":
        qs = Aviso.vigentes().filter(tipo=Aviso.Tipo.PERSONAL).select_related("zona", "perfil__zona").order_by("-creado")
        if z:
            qs = qs.filter(Q(zona=z) | Q(zona__isnull=True, perfil__zona=z))
        if esp:
            q = Q(titulo__icontains=esp.nombre) | Q(texto__icontains=esp.nombre)
            raiz = _raiz(esp.nombre)
            if raiz and len(raiz) >= 4:
                q |= Q(titulo__icontains=raiz) | Q(texto__icontains=raiz)
            qs = qs.filter(q)
        for x in qs[:500]:
            lugar = x.zona.nombre if x.zona_id else (x.perfil.zona.nombre if x.perfil_id and x.perfil.zona_id else "Lima")
            filas.append({"clave": f"a{x.pk}", "titulo": x.titulo[:70], "lugar": lugar, "url": f"{_base()}/avisos/{x.pk}/"})

    elif tipo == "maquinas":
        qs = (Aviso.vigentes().filter(tipo=Aviso.Tipo.VENTA, categoria=Aviso.Categoria.MAQUINA)
              .select_related("zona", "tipo_maquina", "perfil__zona").order_by("-creado"))
        if z:
            qs = qs.filter(Q(zona=z) | Q(zona__isnull=True, perfil__zona=z))
        if tm:
            qs = qs.filter(Q(tipo_maquina=tm) | Q(tipo_maquina__padre=tm))
        if marca:
            qs = qs.filter(marca__icontains=marca)
        for x in qs[:500]:
            lugar = x.zona.nombre if x.zona_id else (x.perfil.zona.nombre if x.perfil_id and x.perfil.zona_id else "Lima")
            maq = x.tipo_maquina.nombre if x.tipo_maquina_id else "Maquina"
            nom = f"{maq} {x.marca}".strip()
            filas.append({"clave": f"a{x.pk}", "titulo": nom[:70], "lugar": lugar, "url": f"{_base()}/avisos/{x.pk}/"})

    nuevas = [f for f in filas if f["clave"] not in excluir]
    return {"total": len(filas), "nuevos": len(nuevas), "items": nuevas[:max(1, min(int(cantidad), 30))]}


class Command(BaseCommand):
    help = "Leads (enlaces publicos) para mandar por WhatsApp. Salida: una linea JSON."

    def add_arguments(self, parser):
        parser.add_argument("--tipo", choices=sorted(TIPOS), required=True)
        parser.add_argument("--prenda", default="")
        parser.add_argument("--zona", default="")
        parser.add_argument("--cantidad", type=int, default=10)
        parser.add_argument("--excluir", default="", help="claves ya enviadas, separadas por coma")
        parser.add_argument("--especialidad", default="")
        parser.add_argument("--tipo_maquina", default="")
        parser.add_argument("--marca", default="")

    def handle(self, *args, **o):
        datos = buscar(o["tipo"], o["prenda"], o["zona"], o["cantidad"],
                       [c for c in o["excluir"].split(",") if c],
                       o.get("especialidad", ""), o.get("tipo_maquina", ""), o.get("marca", ""))
        self.stdout.write(json.dumps(datos, ensure_ascii=False))

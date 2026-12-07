#!/usr/bin/env python
"""Script para verificar el estado de los pedidos de "Busco taller (clientes)".
Uso: python manage.py shell < scripts/verificar_pedidos_talleres.py
"""
import json
from pathlib import Path

from django.core.cache import cache
from django.db.models import Count
from django.utils import timezone

from avisos.models import Aviso, PedidoVisto


def verificar():
    print("=" * 60)
    print("VERIFICACIÓN DE 'BUSCO TALLER (CLIENTES)'")
    print("=" * 60)

    # Limpiar caché
    cache.clear()

    # Verificar conteo de tipos de avisos
    conteo_tipos = dict(Aviso.vigentes().values_list('tipo').annotate(n=Count('id')))
    print(f"\nAvisos vigentes por tipo:")
    for t, n in conteo_tipos.items():
        print(f"  {t}: {n}")

    # Verificar pedidos
    todos_pedidos = PedidoVisto.objects.all().count()
    recientes = PedidoVisto.recientes().count()
    contactables = PedidoVisto.contactables().count()

    print(f"\nPedidos de clientes:")
    print(f"  Total: {todos_pedidos}")
    print(f"  Recientes (7 días): {recientes}")
    print(f"  Contactables (con WhatsApp, enlace o Facebook): {contactables}")

    # Verificar desglose de contactables
    con_wa = PedidoVisto.recientes().exclude(whatsapp='').count()
    con_enlace = PedidoVisto.recientes().exclude(enlace='').count()
    con_fb = PedidoVisto.recientes().exclude(facebook='').count()

    print(f"\nDesglose de contactos:")
    print(f"  Con WhatsApp: {con_wa}")
    print(f"  Con enlace: {con_enlace}")
    print(f"  Con Facebook: {con_fb}")

    # Verificar fotos
    con_foto = PedidoVisto.recientes().exclude(foto='').count()
    sin_foto = PedidoVisto.recientes().filter(foto='').count()

    print(f"\nFotos de pedidos:")
    print(f"  Con foto: {con_foto}")
    print(f"  Sin foto: {sin_foto}")

    # Calcular el contador esperado para TALLER
    avisos_taller = conteo_tipos.get(Aviso.Tipo.TALLER, 0)
    total_taller = avisos_taller + contactables

    print(f"\n" + "=" * 60)
    print(f"RESUMEN:")
    print(f"  Avisos TALLER: {avisos_taller}")
    print(f"  Pedidos contactables: {contactables}")
    print(f"  TOTAL BUSCO TALLER (clientes): {total_taller}")
    print("=" * 60)

    return {
        'avisos_taller': avisos_taller,
        'pedidos_contactables': contactables,
        'total_taller': total_taller,
        'con_foto': con_foto,
        'sin_foto': sin_foto,
    }


if __name__ == "__main__":
    verificar()
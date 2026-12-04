"""Reporte de leads por hora en Telegram (Percy 01-12-2026)."""
from datetime import datetime, timedelta, timezone as dt_timezone

from django.test import TestCase
from django.utils import timezone

from avisos.models import PedidoVisto
from publicidad import reporte


def _utc(y, mo, d, h, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=dt_timezone.utc)


class ReportePorHoraTests(TestCase):
    def test_hora_local_convierte_utc_a_lima(self):
        # Lima es UTC-5: las 14:00 UTC son las 09:00 de Lima
        assert reporte.hora_local(_utc(2026, 12, 1, 14, 0)) == 9
        # las 23:00 UTC son las 18:00 de Lima (mismo día)
        assert reporte.hora_local(_utc(2026, 12, 1, 23, 0)) == 18

    def test_mejor_hora_gana_la_mas_frecuente_y_desempata_la_temprana(self):
        conteo = reporte.conteo_por_hora([
            _utc(2026, 12, 1, 14), _utc(2026, 12, 1, 14),  # 09:00 Lima x2
            _utc(2026, 12, 1, 23),                          # 18:00 Lima x1
        ])
        assert reporte.mejor_hora(conteo) == (9, 2)

    def test_hora_para_lanzar_prefiere_el_horario_util(self):
        # 03:00 Lima (08:00 UTC) cae fuera de 8-21; 09:00 Lima está dentro
        conteo = reporte.conteo_por_hora([
            _utc(2026, 12, 1, 8),   # 03:00 Lima
            _utc(2026, 12, 1, 8),   # 03:00 Lima
            _utc(2026, 12, 1, 14),  # 09:00 Lima
        ])
        assert reporte.hora_para_lanzar(conteo) == 9

    def test_formatear_sin_leads_avisa(self):
        texto = reporte.formatear_reporte(conteo={}, total_semana=0, total_hoy=0)
        assert "Sin leads" in texto


class CmdReporteTests(TestCase):
    def _pedido(self, publicado):
        return PedidoVisto.objects.create(
            ref=f"r{PedidoVisto.objects.count()}", prendas="polos",
            publicado=publicado, whatsapp="987654321", enlace="https://x.test/p")

    def test_leads_de_la_semana_ignora_viejos_y_ocultos(self):
        self._pedido(timezone.now() - timedelta(hours=2))
        self._pedido(timezone.now() - timedelta(days=9))          # viejo
        oculto = self._pedido(timezone.now() - timedelta(hours=1))
        PedidoVisto.objects.filter(pk=oculto.pk).update(oculto=True)
        assert len(reporte.leads_de_la_semana()) == 1

    def test_formatear_propone_lanzamiento_en_horario_util(self):
        # 10 leads a las 18:00 Lima (23:00 UTC), 2 a las 09:00 Lima (14:00 UTC)
        for _ in range(10):
            self._pedido(timezone.now().replace(hour=23, minute=0, second=0, microsecond=0))
        for _ in range(2):
            self._pedido(timezone.now().replace(hour=14, minute=0, second=0, microsecond=0))
        pedidos = reporte.leads_de_la_semana()
        conteo = reporte.conteo_por_hora(pedidos)
        texto = reporte.formatear_reporte(
            conteo=conteo, total_semana=len(pedidos), total_hoy=len(pedidos))
        assert "Hora con más leads: 18:00" in texto
        assert "Propuesta de lanzamiento: 18:00" in texto

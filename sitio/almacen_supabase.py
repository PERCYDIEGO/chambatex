"""Archivos subidos en Supabase Storage (para la nube, donde Vercel no tiene disco propio).

- Bucket «media» (público): fotos de las fichas. La URL es directa y se puede guardar en caché.
- Bucket «privado»: capturas de Yape y pruebas de reclamo. Solo se leen con la clave del servidor
  (la vista /privado/ ya exige ser del equipo).

Usa la API REST de Supabase con la clave de servicio (SUPABASE_SERVICE_KEY), sin librerías extra.
"""
import json
import mimetypes

mimetypes.add_type("image/webp", ".webp")  # 19-11-2026: en Windows guess_type(".webp") da None → Supabase responde 415
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.db import DatabaseError, connection, transaction
from django.utils.deconstruct import deconstructible


@deconstructible
class AlmacenSupabase(Storage):
    def __init__(self, bucket="media", publico=True):
        self.bucket = bucket
        self.publico = publico

    # ── conexión ──
    @property
    def _base(self):
        return settings.SUPABASE_URL.rstrip("/") + "/storage/v1"

    def _pedir(self, metodo, ruta, datos=None, tipo=None, extra=None):
        cab = {"Authorization": f"Bearer {settings.SUPABASE_SERVICE_KEY}", "apikey": settings.SUPABASE_SERVICE_KEY}
        if tipo:
            cab["Content-Type"] = tipo
        cab.update(extra or {})
        req = urllib.request.Request(self._base + ruta, data=datos, method=metodo, headers=cab)
        return urllib.request.urlopen(req, timeout=20)

    def _ruta(self, nombre):
        return f"/object/{self.bucket}/" + urllib.parse.quote(nombre.replace("\\", "/").lstrip("/"))

    # ── API de Storage de Django ──
    def _save(self, name, content):
        name = self.get_available_name(name)
        content.seek(0)
        tipo = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._pedir("POST", self._ruta(name), content.read(), tipo, {"x-upsert": "false", "cache-control": "max-age=31536000"})
        return name

    def _open(self, name, mode="rb"):
        try:
            with self._pedir("GET", self._ruta(name).replace("/object/", "/object/authenticated/", 1)) as r:
                return ContentFile(r.read(), name=name)
        except urllib.error.HTTPError as e:
            raise FileNotFoundError(name) from e

    def exists(self, name):
        try:
            with self._pedir("HEAD", self._ruta(name).replace("/object/", "/object/authenticated/", 1)):
                return True
        except urllib.error.HTTPError:
            return False

    def listar(self, carpeta):
        """Nombres de los archivos de una carpeta. 28-12-2026: por la base bajan solo los nombres; la API manda ~500 bytes
        por foto en cada carga y ayudó a agotar el cupo de tráfico de Supabase. Sin acceso a storage.objects, usa la API."""
        prefijo = carpeta.strip("/") + "/"
        if connection.vendor == "postgresql":
            try:
                with transaction.atomic(), connection.cursor() as c:
                    c.execute("SELECT substr(name, %s) FROM storage.objects WHERE bucket_id = %s AND starts_with(name, %s)",
                              [len(prefijo) + 1, self.bucket, prefijo])
                    return [n for (n,) in c.fetchall() if n and "/" not in n]
            except DatabaseError:
                pass
        nombres, desde = [], 0
        while True:
            datos = json.dumps({"prefix": carpeta.strip("/"), "limit": 1000, "offset": desde}).encode()
            with self._pedir("POST", f"/object/list/{self.bucket}", datos, "application/json") as r:
                lote = json.load(r)
            nombres += [x["name"] for x in lote if x.get("id")]  # sin id = subcarpeta
            if len(lote) < 1000:
                return nombres
            desde += 1000

    def delete(self, name):
        try:
            datos = json.dumps({"prefixes": [name]}).encode()
            self._pedir("DELETE", f"/object/{self.bucket}", datos, "application/json").close()
        except urllib.error.HTTPError:
            pass

    def size(self, name):
        with self._pedir("HEAD", self._ruta(name).replace("/object/", "/object/authenticated/", 1)) as r:
            return int(r.headers.get("Content-Length") or 0)

    def info(self, name):
        """(tamaño, tipo) del archivo ya subido (03-12-2026: el video de la muestra sube directo desde el navegador)."""
        with self._pedir("HEAD", self._ruta(name).replace("/object/", "/object/authenticated/", 1)) as r:
            return int(r.headers.get("Content-Length") or 0), (r.headers.get("Content-Type") or "")

    def url(self, name):
        if self.publico:
            return self._base + self._ruta(name).replace("/object/", "/object/public/", 1)
        from django.urls import reverse
        return reverse("privado", args=[name])  # pasa por la vista que exige ser del equipo


def crear_buckets():
    """Crea los buckets «media» (público) y «privado» si no existen. Se corre una vez por proyecto."""
    a = AlmacenSupabase()
    hechos = []
    pre = settings.SUPABASE_BUCKET_PREFIJO
    for nombre, publico in ((pre + "media", True), (pre + "privado", False)):
        datos = json.dumps({"id": nombre, "name": nombre, "public": publico, "file_size_limit": 8 * 1024 * 1024,
                            "allowed_mime_types": ["image/webp", "image/jpeg", "image/png"]}).encode()
        try:
            a._pedir("POST", "/bucket", datos, "application/json").close()
            hechos.append(f"{nombre}: creado")
        except urllib.error.HTTPError as e:
            hechos.append(f"{nombre}: ya existía" if e.code in (400, 409) else f"{nombre}: error {e.code}")
    return hechos

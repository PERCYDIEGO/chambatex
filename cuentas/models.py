import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models

from directorio.models import Tipo
from django.utils import timezone

from sitio.models import celular_valido


def normalizar_celular(valor: str) -> str:
    d = "".join(c for c in str(valor or "") if c.isdigit())
    if d.startswith("51") and len(d) == 11:
        d = d[2:]
    return d


def hash_celular(celular: str) -> str:
    """Huella del celular para comparar sin guardar el número (fichas importadas)."""
    return hmac.new(settings.HUELLA_KEY.encode(), normalizar_celular(celular).encode(), hashlib.sha256).hexdigest()


class UsuarioManager(BaseUserManager):
    def create_user(self, celular, nombre="", password=None, **extra):
        usuario = self.model(celular=normalizar_celular(celular), nombre=nombre, **extra)
        if password:
            usuario.set_password(password)
        else:
            usuario.set_unusable_password()
        usuario.full_clean(exclude=["password"])
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, celular, nombre="Administrador", password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, celular_verificado=True)
        return self.create_user(celular, nombre, password, **extra)


class Usuario(AbstractBaseUser, PermissionsMixin):
    class Rol(models.TextChoices):
        TALLER = "taller", "Taller"
        MAQUINISTA = "maquinista", "Maquinista"
        PROVEEDOR = "proveedor", "Proveedor de servicios"
        TIENDA = "tienda", "Tienda de máquinas, telas o insumos"
        MARCA = "marca", "Marca o emprendimiento"
        CLIENTE = "cliente", "Cliente: busco quién me confeccione"
        PARTICULAR = "particular", "Compro o vendo (sin tienda)"

    celular = models.CharField(max_length=9, unique=True, validators=[celular_valido])
    email = models.EmailField("correo", blank=True, null=True)
    nombre = models.CharField(max_length=80)
    rol = models.CharField(max_length=12, choices=Rol.choices, default=Rol.TALLER)
    celular_verificado = models.BooleanField(default=False)
    is_active = models.BooleanField("activo", default=True)
    is_staff = models.BooleanField("equipo", default=False)
    creado = models.DateTimeField(default=timezone.now)
    acepto_privacidad = models.DateTimeField("aceptó la política de privacidad", null=True, blank=True)
    privacidad_version = models.CharField("versión aceptada", max_length=16, blank=True)
    debe_cambiar_clave = models.BooleanField("debe cambiar su contraseña", default=False,
                                             help_text="Se marca al darle una contraseña temporal desde el Admin.")
    clave_temporal_hasta = models.DateTimeField("la contraseña temporal vence", null=True, blank=True)
    invitado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="invitados")
    ofertas_pendientes = models.BooleanField("ofertas de bienvenida por entregar", default=False)

    objects = UsuarioManager()
    USERNAME_FIELD = "celular"
    REQUIRED_FIELDS = ["nombre"]

    class Meta:
        verbose_name = "usuario"

    def __str__(self):
        return f"{self.nombre} ({self.celular})"

    @property
    def primer_nombre(self):
        return (self.nombre or "").split(" ")[0] or "Tú"

    ROLES_SIN_FICHA = ("marca", "cliente", "particular")

    @property
    def tiene_ficha_propia(self):
        """Marcas y clientes contratan: no tienen ficha en el directorio."""
        return self.rol not in self.ROLES_SIN_FICHA


class CodigoIngreso(models.Model):
    """Código de 6 dígitos que llega por SMS. Se guarda solo su huella."""
    celular = models.CharField(max_length=9, db_index=True)
    huella = models.CharField(max_length=64)
    creado = models.DateTimeField(default=timezone.now)
    intentos = models.PositiveSmallIntegerField(default=0)
    usado = models.BooleanField(default=False)

    VIGENCIA = timedelta(minutes=10)
    MAX_INTENTOS = 5

    class Meta:
        verbose_name = "código de ingreso"
        verbose_name_plural = "códigos de ingreso"

    @staticmethod
    def _huella(codigo: str) -> str:
        return hashlib.sha256((settings.SECRET_KEY + codigo).encode()).hexdigest()

    @classmethod
    def nuevo(cls, celular: str):
        cls.objects.filter(celular=celular, usado=False).update(usado=True)
        codigo = f"{secrets.randbelow(1_000_000):06d}"
        return cls.objects.create(celular=celular, huella=cls._huella(codigo)), codigo

    def vigente(self) -> bool:
        return not self.usado and self.intentos < self.MAX_INTENTOS and timezone.now() - self.creado < self.VIGENCIA

    def comprobar(self, codigo: str) -> bool:
        if not self.vigente():
            return False
        self.intentos += 1
        ok = hmac.compare_digest(self.huella, self._huella(codigo.strip()))
        if ok:
            self.usado = True
        self.save(update_fields=["intentos", "usado"])
        return ok

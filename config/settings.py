"""Configuración de ChambaTex.

Todo lo que cambia entre la PC y el servidor se lee de variables de entorno
(ver .env.example). Así el mismo código corre en desarrollo (SQLite) y en
producción (PostgreSQL, HTTPS) sin tocar nada.
"""
import os
import sys
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def _cargar_env(ruta: Path) -> None:
    """Lee un .env simple (CLAVE=valor) sin depender de librerías extra."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip())


_cargar_env(BASE_DIR / ".env")


def env_bool(nombre: str, defecto: bool = False) -> bool:
    return os.environ.get(nombre, str(defecto)).lower() in {"1", "true", "si", "sí", "yes"}


DEBUG = env_bool("DEBUG", False)
# Vercel (nube): cada visita la atiende una función que nace y muere; no hay disco propio ni procesos fijos
EN_VERCEL = bool(os.environ.get("VERCEL"))
SECRET_KEY = os.environ.get("SECRET_KEY") or ("solo-desarrollo-no-usar-en-produccion" if DEBUG else "")
if not SECRET_KEY:
    raise RuntimeError("Falta SECRET_KEY en el entorno (ver .env.example)")

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()]
# Un formulario viejo (pestaña abierta antes de entrar en otra, o token caducado) no debe terminar en un 403 seco:
# las vistas públicas de cuenta vuelven al formulario con un aviso y un token nuevo.
CSRF_FAILURE_VIEW = "sitio.views.fallo_csrf"
SITE_ID = 1
if EN_VERCEL:
    # la dirección que Vercel le da a cada versión (producción y desarrollo)
    ALLOWED_HOSTS += [h for h in (os.environ.get("VERCEL_URL"), os.environ.get("VERCEL_BRANCH_URL"),
                                  os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")) if h]
    # 30-11-2026: al sumar chambatex.pe, Vercel cambió VERCEL_PROJECT_PRODUCTION_URL y chambatex.vercel.app daba 400
    # (los avisos ya publicados enlazan a vercel.app). Los tres dominios fijos quedan siempre permitidos.
    ALLOWED_HOSTS += [h for h in ("chambatex.pe", "www.chambatex.pe", "chambatex.vercel.app") if h not in ALLOWED_HOSTS]
    CSRF_TRUSTED_ORIGINS += [f"https://{h}" for h in ALLOWED_HOSTS if "." in h and not h.startswith(".")]
SITIO_URL = os.environ.get("SITIO_URL", "http://127.0.0.1:8100")
# Claude 01-12-2026 (Percy «corrige todo»): Google indexa solo el dominio propio, aunque siga MODO_PRUEBA (código en
# pantalla por falta de SMS). vercel.app y las vistas previas quedan con noindex para no duplicar páginas.
DOMINIOS_INDEXABLES = [h.strip().lower() for h in os.environ.get("DOMINIOS_INDEXABLES", "chambatex.pe,www.chambatex.pe" if os.environ.get("VERCEL") else "").split(",") if h.strip()]
DOMINIO_CANONICO = os.environ.get("DOMINIO_CANONICO", "chambatex.pe" if os.environ.get("VERCEL") else "")
PROXY_CONFIABLE = env_bool("PROXY_CONFIABLE", False)  # true solo detrás de nuestro Nginx/balanceador
ADMIN_RUTA = os.environ.get("ADMIN_RUTA", "admin").strip("/")  # en producción, una ruta difícil de adivinar
# Clave propia para las huellas de celular: así cambiar SECRET_KEY no invalida los reclamos de fichas
HUELLA_KEY = os.environ.get("HUELLA_KEY") or SECRET_KEY
SMS_TOPE_DIARIO = int(os.environ.get("SMS_TOPE_DIARIO", "500"))  # freno contra fraude de SMS
MODERADOR_IA = env_bool("MODERADOR_IA", False)
MODERADOR_IA_TOPE = int(os.environ.get("MODERADOR_IA_TOPE", "1000"))
MODERADOR_IA_MODELO = os.environ.get("MODERADOR_IA_MODELO", "gemini-flash-lite-latest")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
TURNSTILE_SITE_KEY = os.environ.get("TURNSTILE_SITE_KEY", "")
# Avisos al celular (Web Push, Percy 03-12-2026). La clave pública no es secreta; la privada solo vive en la PC
# (.env.nube), que es desde donde salen los avisos. Sin clave pública la web no ofrece activar avisos.
VAPID_PUBLICO = os.environ.get("VAPID_PUBLICO", "")
VAPID_PRIVADO = os.environ.get("VAPID_PRIVADO", "")
VAPID_CONTACTO = os.environ.get("VAPID_CONTACTO", "mailto:soporte@chambatex.pe")
TURNSTILE_SECRET_KEY = os.environ.get("TURNSTILE_SECRET_KEY", "")
# 30-11-2026: el widget de Cloudflare solo autoriza ciertos dominios; en otro dominio falla y nadie puede entrar.
# Solo se exige en estos hosts (vacío = en todos). Al autorizar chambatex.pe en Cloudflare, sumarlo aquí o en la variable.
TURNSTILE_HOSTS = [h.strip() for h in os.environ.get("TURNSTILE_HOSTS", "chambatex.vercel.app" if os.environ.get("VERCEL") else "").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sitemaps",
    "django.contrib.postgres",
    "django.contrib.sites",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.socialaccount.providers.facebook",
    # módulos de ChambaTex: cada uno se puede mejorar por separado
    "sitio",
    "cuentas",
    "directorio",
    "resenas",
    "avisos",
    "comunidad",
    "opiniones",
    "guia",
    "chat",
    "armado",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "sitio.middleware.FrenoLoginAdmin",
    "cuentas.dispositivo.RecordarDispositivo",
    "cuentas.dispositivo.ObligarCambioClave",
    "sitio.visitas.RegistrarEnLinea",
    "sitio.visitas.ContarVisitantes",  # visitantes distintos por día, sin IP ni equipo (01-12-2026)
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "sitio.context.sitio",
        "opiniones.context.opinion",
    ]},
}]

# Base de datos: SQLite en la PC; en el servidor DATABASE_URL=postgres://...
# En Vercel + Supabase se usa el «pooler» de Supabase: la conexión se cierra al terminar cada visita.
DATABASES = {"default": dj_database_url.config(
    default=f"sqlite:///{BASE_DIR / 'datos' / 'chambatex.sqlite3'}",
    conn_max_age=int(os.environ.get("DB_CONN_MAX_AGE", "0" if EN_VERCEL else "600")), conn_health_checks=True)}
ES_POSTGRES = DATABASES["default"]["ENGINE"].endswith("postgresql")
if ES_POSTGRES and env_bool("DB_POOLER", EN_VERCEL):
    # el pooler de Supabase (modo transacción) no admite cursores del lado del servidor
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
# Desarrollo en la nube: mismo proyecto de Supabase, tablas aparte en otro esquema (DB_SCHEMA=dev)
DB_SCHEMA = os.environ.get("DB_SCHEMA", "")
if ES_POSTGRES and DB_SCHEMA:
    DATABASES["default"].setdefault("OPTIONS", {})["options"] = f"-c search_path={DB_SCHEMA}"

# Caché: memoria en la PC; en el servidor REDIS_URL para compartirla entre procesos
if os.environ.get("REDIS_URL"):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": os.environ["REDIS_URL"]}}
elif EN_VERCEL:
    # sin Redis: la caché y los límites de intentos van a una tabla (manage.py createcachetable)
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "chambatex_cache"}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

AUTH_USER_MODEL = "cuentas.Usuario"
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
LOGIN_URL = "cuentas:entrar"
LOGIN_REDIRECT_URL = "/"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
SESSION_COOKIE_AGE = 60 * 60 * 24 * 60  # 60 días: la gente entra desde el celular

ACCOUNT_SIGNUP_ENABLED = False
ACCOUNT_LOGIN_METHODS = {"username"}
ACCOUNT_SIGNUP_FIELDS = ["username*", "email"]  # el formulario quita el correo: solo se guarda el que confirma Google/Facebook
ACCOUNT_USER_MODEL_USERNAME_FIELD = "celular"
ACCOUNT_USER_MODEL_EMAIL_FIELD = "email"
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_PREVENT_ENUMERATION = False
SOCIALACCOUNT_AUTO_SIGNUP = False  # siempre pedimos celular, rol y aceptar la política
SOCIALACCOUNT_EMAIL_AUTHENTICATION = False  # un correo igual NUNCA abre una cuenta ajena
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = False
SOCIALACCOUNT_LOGIN_ON_GET = False  # el botón es un formulario POST (protege contra CSRF de inicio de sesión)
SOCIALACCOUNT_STORE_TOKENS = False  # no guardamos tokens de Google/Facebook: no los usamos
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "http" if DEBUG else "https"
SOCIALACCOUNT_QUERY_EMAIL = True
SOCIALACCOUNT_ADAPTER = "cuentas.adapter.AdaptadorSocial"
SOCIALACCOUNT_FORMS = {"signup": "cuentas.forms.SocialSignupForm"}


def _oauth_app(cliente: str, secreto: str, nombre: str) -> dict | None:
    return {"name": nombre, "client_id": cliente, "secret": secreto} if cliente and secreto else None


_oauth_apps = {
    "google": _oauth_app(os.environ.get("GOOGLE_CLIENT_ID", ""), os.environ.get("GOOGLE_CLIENT_SECRET", ""), "Google"),
    "facebook": _oauth_app(os.environ.get("FACEBOOK_CLIENT_ID", ""), os.environ.get("FACEBOOK_CLIENT_SECRET", ""), "Facebook"),
}
_oauth_extra = {
    "google": {"SCOPE": ["profile", "email"], "AUTH_PARAMS": {"prompt": "select_account"}},
    "facebook": {"METHOD": "oauth2", "SCOPE": ["public_profile", "email"], "FIELDS": ["id", "name", "email"]},
}
# Un botón solo aparece si su proveedor tiene credenciales en el entorno (.env / Vercel)
SOCIALACCOUNT_PROVIDERS = {clave: {"APPS": [app], **_oauth_extra[clave]} for clave, app in _oauth_apps.items() if app}

LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True
USE_THOUSAND_SEPARATOR = False  # los montos se formatean con |soles (S/ 1,500.00)

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "media"))
# Archivos PRIVADOS (capturas de Yape, pruebas de reclamo): fuera de MEDIA_ROOT, solo los ve el equipo
PRIVADO_ROOT = Path(os.environ.get("PRIVADO_ROOT", BASE_DIR / "datos" / "privado"))
if len(sys.argv) > 1 and sys.argv[1] == "test":
    # las pruebas suben capturas y fotos: que no ensucien datos/ ni media/ reales
    import tempfile
    _tmp = Path(tempfile.mkdtemp(prefix="chambatex-test-"))
    MEDIA_ROOT, PRIVADO_ROOT = _tmp / "media", _tmp / "privado"
# En producción con Nginx: PRIVADO_X_ACCEL=/_privado/ (location interna) para no servirlos con Python
PRIVADO_X_ACCEL = os.environ.get("PRIVADO_X_ACCEL", "")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "privado": {"BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": str(PRIVADO_ROOT), "base_url": "/privado/"}},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage" if not DEBUG
                    else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
# Supabase Storage: fotos públicas en el bucket «media»; capturas de Yape y reclamos en «privado»
SUPABASE_URL = os.environ.get("SUPABASE_URL", "")  # https://<ref>.supabase.co
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")  # clave de servicio: solo en el servidor
SUPABASE_BUCKET_PREFIJO = os.environ.get("SUPABASE_BUCKET_PREFIJO", "")  # «dev-» en el ambiente de desarrollo
SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "")  # clave pública: el navegador la usa para Realtime (Broadcast)
if SUPABASE_URL and SUPABASE_SERVICE_KEY:
    STORAGES["default"] = {"BACKEND": "sitio.almacen_supabase.AlmacenSupabase", "OPTIONS": {"bucket": SUPABASE_BUCKET_PREFIJO + "media", "publico": True}}
    STORAGES["privado"] = {"BACKEND": "sitio.almacen_supabase.AlmacenSupabase", "OPTIONS": {"bucket": SUPABASE_BUCKET_PREFIJO + "privado", "publico": False}}
    # 03-12-2026: fotos y videos de la muestra (bucket propio: hasta 50 MB, imagen y video)
    STORAGES["videos"] = {"BACKEND": "sitio.almacen_supabase.AlmacenSupabase", "OPTIONS": {"bucket": SUPABASE_BUCKET_PREFIJO + "muestras", "publico": True}}
if EN_VERCEL:
    # sin «collectstatic»: WhiteNoise sirve los estáticos directo desde las carpetas del código
    WHITENOISE_USE_FINDERS = True
    STATIC_ROOT = None  # no hay carpeta de collectstatic en Vercel
    WHITENOISE_MAX_AGE = 7 * 24 * 60 * 60  # los enlaces llevan ?v= con el contenido (sitio/context.py)
    STORAGES["staticfiles"] = {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}
DATA_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# SMS para el código de ingreso: en la PC se muestra en consola/pantalla
SMS_BACKEND = os.environ.get("SMS_BACKEND", "cuentas.sms.ConsolaSMS")
# Aviso opcional al equipo sobre reseñas pendientes (sin celulares ni datos personales)
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
# MODO_PRUEBA: lanzamiento de prueba sin proveedor de SMS. El código se muestra en pantalla,
# pero esas cuentas quedan "sin verificar": no reclaman fichas solas y sus reseñas lo dicen.
MODO_PRUEBA = env_bool("MODO_PRUEBA", False)
OTP_MOSTRAR_EN_PANTALLA = (DEBUG and env_bool("OTP_MOSTRAR_EN_PANTALLA", True)) or MODO_PRUEBA
# En la PC sin Nginx, Django sirve las fotos subidas (solo las públicas; las privadas van por /privado/)
SERVIR_MEDIA = DEBUG or env_bool("SERVIR_MEDIA", False)

# Seguridad en producción
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"

LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["consola"], "level": "INFO"},
}

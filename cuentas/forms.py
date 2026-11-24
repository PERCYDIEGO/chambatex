from allauth.socialaccount.forms import SignupForm as BaseSocialSignupForm
from django import forms
from django.utils import timezone

from sitio.limites import excede, ip
from sitio.politica import POLITICA_VERSION

from .models import Usuario, normalizar_celular


class CelularForm(forms.Form):
    celular = forms.CharField(label="Celular", max_length=15, widget=forms.TextInput(
        attrs={"inputmode": "tel", "autocomplete": "tel", "placeholder": "9XX XXX XXX"}))

    def clean_celular(self):
        cel = normalizar_celular(self.cleaned_data["celular"])
        if len(cel) != 9 or not cel.startswith("9"):
            raise forms.ValidationError("Escribe tu celular de 9 dígitos, empieza con 9.")
        return cel


class CodigoForm(forms.Form):
    """El formulario es igual para cuentas nuevas y existentes: así nadie puede averiguar
    qué celulares están registrados. Nombre y rol solo se usan si la cuenta es nueva."""
    codigo = forms.CharField(label="Código de 6 dígitos", max_length=6, min_length=6, widget=forms.TextInput(
        attrs={"inputmode": "numeric", "autocomplete": "one-time-code", "pattern": "[0-9]{6}"}))
    nombre = forms.CharField(label="Tu nombre o el de tu taller", max_length=80, required=False,
                             help_text="Solo si es tu primera vez.")
    rol = forms.ChoiceField(label="Soy", choices=Usuario.Rol.choices, required=False)
    acepto = forms.BooleanField(label="Acepto la política de privacidad y los términos de uso", required=True,
                                error_messages={"required": "Para entrar tienes que aceptar la política de privacidad."})


class BienvenidaForm(forms.Form):
    nombre = forms.CharField(label="Tu nombre o el de tu taller", max_length=80,
                             error_messages={"required": "Escribe cómo quieres que te vean los demás."})
    rol = forms.ChoiceField(label="Soy", choices=Usuario.Rol.choices, widget=forms.RadioSelect,
                            error_messages={"required": "Elige qué eres, así te mostramos los avisos que te sirven."})

    def clean_nombre(self):
        nombre = " ".join(self.cleaned_data["nombre"].split())
        if nombre.lower().startswith("usuario "):  # «Usuario 123» es el nombre provisional (aviso «Cuéntanos quién eres»)
            raise forms.ValidationError("Escribe tu nombre o el de tu taller, como te conocen.")
        return nombre


def _validar_clave(clave: str, celular: str = "") -> None:
    """Contraseña de usuarios del sitio: 8 o más caracteres, no una de las más usadas, no el propio celular.
    (El equipo usa el panel, con su propia regla de 10 caracteres en AUTH_PASSWORD_VALIDATORS.)"""
    from django.contrib.auth.password_validation import CommonPasswordValidator
    if len(clave) < 8:
        raise forms.ValidationError(f"Es muy corta: tiene {len(clave)}. Necesitas 8 o más letras o números.")
    if celular and normalizar_celular(clave).endswith(celular[-6:]) and len(normalizar_celular(clave)) >= 6:
        raise forms.ValidationError("No uses tu número de celular como contraseña.")
    try:
        CommonPasswordValidator().validate(clave)
    except Exception:
        raise forms.ValidationError("Esa contraseña es muy común y fácil de adivinar. Elige otra.")
    if len(set(clave)) < 4:
        raise forms.ValidationError("Esa contraseña es muy fácil de adivinar. Mezcla letras y números.")


def _campo_clave(label="Contraseña", autocomplete="current-password", ayuda=""):
    return forms.CharField(label=label, strip=False, max_length=128, help_text=ayuda,
                           widget=forms.PasswordInput(attrs={"autocomplete": autocomplete, "data-ver-clave": ""}),
                           error_messages={"required": "Escribe tu contraseña."})


def _campo_celular():
    return forms.CharField(label="Celular", max_length=15, widget=forms.TextInput(
        attrs={"inputmode": "tel", "autocomplete": "username", "placeholder": "9XX XXX XXX"}),
        error_messages={"required": "Escribe tu celular de 9 dígitos, empieza con 9."})


def _limpiar_celular(valor):
    cel = normalizar_celular(valor)
    if len(cel) != 9 or not cel.startswith("9"):
        raise forms.ValidationError("Escribe tu celular de 9 dígitos, empieza con 9.")
    return cel


class EntrarForm(forms.Form):
    celular = _campo_celular()
    clave = _campo_clave()

    def clean_celular(self):
        return _limpiar_celular(self.cleaned_data["celular"])


class RegistroForm(forms.Form):
    celular = _campo_celular()
    clave = _campo_clave("Crea una contraseña", "new-password", "8 o más letras o números. Anótala en un lugar seguro.")
    acepto = forms.BooleanField(label="Acepto la política de privacidad y los términos de uso", required=True,
                                error_messages={"required": "Para crear tu cuenta tienes que aceptar la política de privacidad."})

    def clean_celular(self):
        return _limpiar_celular(self.cleaned_data["celular"])

    def clean(self):
        datos = super().clean()
        if datos.get("clave") and datos.get("celular"):
            try:
                _validar_clave(datos["clave"], datos["celular"])
            except forms.ValidationError as e:
                self.add_error("clave", e)
        return datos


class ClaveForm(forms.Form):
    """Crear o cambiar la contraseña. Pide la actual solo si la cuenta ya tiene una y no es temporal."""
    actual = _campo_clave("Contraseña actual")
    nueva = _campo_clave("Contraseña nueva", "new-password", "8 o más letras o números.")

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        if not usuario.has_usable_password() or usuario.debe_cambiar_clave:
            del self.fields["actual"]

    def clean_actual(self):
        if not self.usuario.check_password(self.cleaned_data["actual"]):
            raise forms.ValidationError("La contraseña actual no es correcta.")
        return self.cleaned_data["actual"]

    def clean_nueva(self):
        clave = self.cleaned_data["nueva"]
        _validar_clave(clave, self.usuario.celular)
        if self.usuario.has_usable_password() and self.usuario.check_password(clave):
            raise forms.ValidationError("Elige una contraseña distinta a la anterior.")
        return clave


class SocialSignupForm(BaseSocialSignupForm):
    """«Falta un paso» tras Google/Facebook. El correo NO se escribe: solo se guarda el que el proveedor confirma
    (council 24-11: un correo editable y único permitía apropiarse del correo de otro)."""
    nombre = forms.CharField(label="Tu nombre o el de tu taller", max_length=80,
                             error_messages={"required": "Escribe cómo quieres que te vean los demás."})
    rol = forms.ChoiceField(label="Soy", choices=Usuario.Rol.choices, widget=forms.RadioSelect,
                            error_messages={"required": "Elige qué eres, así te mostramos los avisos que te sirven."})
    acepto = forms.BooleanField(label="Acepto la política de privacidad y los términos de uso", required=True,
                                error_messages={"required": "Para entrar tienes que aceptar la política de privacidad."})
    field_order = ["username", "nombre", "rol", "acepto"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop("email", None)
        # mismo campo que el ingreso normal: acepta «912 345 678» (se limpia en clean_username)
        self.fields["username"] = forms.CharField(label="Celular", max_length=15, widget=forms.TextInput(
            attrs={"inputmode": "tel", "autocomplete": "tel", "placeholder": "9XX XXX XXX"}),
            help_text="9 dígitos, empieza con 9.",
            error_messages={"required": "Escribe tu celular de 9 dígitos, empieza con 9."})
        if not self.is_bound and getattr(self.sociallogin.user, "nombre", ""):
            self.initial.setdefault("nombre", self.sociallogin.user.nombre)  # el nombre que trae Google/Facebook

    def clean_username(self):
        cel = normalizar_celular(self.cleaned_data.get("username", ""))
        if len(cel) != 9 or not cel.startswith("9"):
            raise forms.ValidationError("Escribe tu celular de 9 dígitos, empieza con 9.")
        return cel

    def clean(self):
        datos = super().clean()
        cel = datos.get("username")
        if cel and not self.errors:
            # «ese celular ya tiene cuenta» revela números registrados: solo se responde con el formulario completo
            # y con límite por IP (council 24-11), así averiguar números cuesta una cuenta de Google por intento
            from allauth.core import context
            if context.request is not None and excede(f"social:cel:{ip(context.request)}", 6, 3600):
                self.add_error("username", "Demasiados intentos. Espera una hora o entra con tu celular.")
            elif Usuario.objects.filter(celular=cel).exists():
                self.add_error("username", "Ese celular ya tiene cuenta. Vuelve y entra con tu celular.")
        return datos

    def save(self, request):
        from allauth.account.models import EmailAddress
        sl = self.sociallogin
        user = sl.user
        user.nombre = self.cleaned_data["nombre"].strip()
        user.rol = self.cleaned_data["rol"]
        user.celular_verificado = False
        user.acepto_privacidad = user.acepto_privacidad or timezone.now()
        user.privacidad_version = POLITICA_VERSION
        # solo el correo que Google/Facebook confirman y que nadie más usa
        libres = [e for e in sl.email_addresses
                  if e.verified and not EmailAddress.objects.filter(email__iexact=e.email).exists()
                  and not Usuario.objects.filter(email__iexact=e.email).exists()]
        sl.email_addresses = libres[:1]
        user.email = libres[0].email if libres else ""
        user = super().save(request)
        # igual que «Bienvenida»: cada «qué soy» abre su ficha propia (marca y cliente no tienen ficha)
        if user.rol not in Usuario.ROLES_SIN_FICHA:
            from directorio.models import Perfil
            Perfil.objects.create(tipo=user.rol, nombre=user.nombre, dueno=user)
        return user

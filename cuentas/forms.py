from django import forms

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

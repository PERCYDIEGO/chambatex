from django import forms

from .models import SolicitudDatos, celular_valido


def solo_digitos(valor):
    digitos = "".join(c for c in str(valor or "") if c.isdigit())
    if digitos.startswith("51") and len(digitos) == 11:
        digitos = digitos[2:]
    return digitos


class SolicitudDatosForm(forms.ModelForm):
    def __init__(self, *args, para_clave=False, **kwargs):
        self.para_clave = para_clave
        if args and args[0] is not None and hasattr(args[0], "copy"):
            datos = args[0].copy()
            if "celular" in datos:
                datos["celular"] = solo_digitos(datos["celular"])
            args = (datos, *args[1:])
        super().__init__(*args, **kwargs)
        if para_clave:
            self.fields["celular"].required = True
            self.fields["celular"].help_text = "El celular de tu cuenta, para confirmar que eres tú."
            self.fields["detalle"].help_text = "Solo confirma que el celular de arriba es tuyo. Nosotros preparamos el pedido."
            self.initial["tipo"] = "acceso"
            self.initial["detalle"] = "Recuperar contraseña de mi cuenta: "
        # Claude 01-12-2026 (auditoría UX): la lista decía «---------»; ahora invita a elegir
        self.fields["tipo"].choices = [("", "Elige una opción")] + [c for c in self.fields["tipo"].choices if c[0]]
        if not para_clave:
            self.fields["detalle"].help_text = "Cuéntanos qué dato quieres ver, corregir o borrar. No incluyas datos de otras personas."

    class Meta:
        model = SolicitudDatos
        fields = ["tipo", "nombre", "celular", "correo", "detalle"]
        widgets = {"detalle": forms.Textarea(attrs={"rows": 4}),
                   "nombre": forms.TextInput(attrs={"autocomplete": "name"}),
                   "celular": forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}),
                   "correo": forms.EmailInput(attrs={"autocomplete": "email"})}
        help_texts = {
            "celular": "Solo si quieres que te respondamos por WhatsApp.",
            "correo": "Opcional: úsalo si no quieres dar tu celular.",
            "detalle": "Cuéntanos qué dato quieres ver, corregir o borrar. No incluyas datos de otras personas.",
        }

    def clean_celular(self):
        return solo_digitos(self.cleaned_data.get("celular", ""))

    def clean_detalle(self):
        detalle = self.cleaned_data.get("detalle", "").strip()
        if self.para_clave:
            return f"Recuperar contraseña de mi cuenta: {self.cleaned_data.get('celular', '')}"
        return detalle

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("celular") and not cleaned.get("correo"):
            raise forms.ValidationError("Deja un celular o un correo para poder responderte.")
        return cleaned


class PreferenciaClaseForm(forms.Form):
    """Para decidir dónde y cuándo dar una clase presencial. Todo opcional: un valor raro no impide anotarse."""
    horario = forms.ChoiceField(label="¿Cuándo puedes?", required=False)
    zona = forms.ModelChoiceField(label="¿Qué zona te queda cerca?", required=False, queryset=None, empty_label="Cualquier zona")

    def __init__(self, *args, **kwargs):
        from directorio.models import Zona

        from .models import InteresCurso
        super().__init__(*args, **kwargs)
        self.fields["horario"].choices = [("", "Cualquier día"), *InteresCurso.HORARIOS]
        self.fields["zona"].queryset = Zona.objects.filter(activo=True)

    def elegidas(self):
        self.is_valid()
        return {"horario": self.cleaned_data.get("horario") or "", "zona": self.cleaned_data.get("zona")}


class InteresCursoForm(forms.Form):
    celular = forms.CharField(label="Tu celular", max_length=20, error_messages={"required": "Escribe tu celular para avisarte."},
                              widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel", "inputmode": "tel",
                                                            "placeholder": "9XX XXX XXX"}))

    def clean_celular(self):
        celular = solo_digitos(self.cleaned_data["celular"])
        celular_valido(celular)
        return celular

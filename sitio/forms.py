from django import forms

from .models import SolicitudDatos


class SolicitudDatosForm(forms.ModelForm):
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

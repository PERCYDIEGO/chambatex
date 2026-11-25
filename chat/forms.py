from django import forms
from .models import Mensaje


class MensajeForm(forms.ModelForm):
    class Meta:
        model = Mensaje
        fields = ["texto", "adjunto"]
        widgets = {
            "texto": forms.Textarea(attrs={"rows": 2, "maxlength": 4000, "placeholder": "Escribe un mensaje..."}),
        }

    def clean(self):
        data = super().clean()
        texto = (data.get("texto") or "").strip()
        adj = data.get("adjunto")
        if not texto and not adj:
            raise forms.ValidationError("Escribe un mensaje o adjunta un archivo.")
        data["texto"] = texto
        if adj and adj.size > 5 * 1024 * 1024:
            self.add_error("adjunto", "El archivo debe pesar máximo 5 MB.")
        return data

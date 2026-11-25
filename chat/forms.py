import os

from django import forms
from sitio.imagenes import limpiar

from .models import Mensaje


EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}


class MensajeForm(forms.ModelForm):
    class Meta:
        model = Mensaje
        fields = ["texto", "adjunto"]
        widgets = {
            "texto": forms.Textarea(attrs={"rows": 2, "maxlength": 4000, "placeholder": "Escribe un mensaje…"}),
            "adjunto": forms.ClearableFileInput(attrs={"accept": ".jpg,.jpeg,.png,.webp,.pdf"}),
        }

    def clean(self):
        data = super().clean()
        texto = (data.get("texto") or "").strip()
        adj = data.get("adjunto")
        if not texto and not adj:
            raise forms.ValidationError("Escribe un mensaje o adjunta un archivo.")
        data["texto"] = texto
        if adj and os.path.splitext(adj.name)[1].lower() not in EXTENSIONES:
            self.add_error("adjunto", "Solo fotos (JPG, PNG, WEBP) o PDF.")
        elif adj and adj.size > 5 * 1024 * 1024:
            self.add_error("adjunto", "El archivo debe pesar máximo 5 MB.")
        elif adj:
            self.nombre_original = os.path.basename(adj.name)[:180]
            if adj.name.lower().endswith(".pdf"):
                inicio = adj.read(5); adj.seek(0)
                if inicio != b"%PDF-":
                    self.add_error("adjunto", "Ese archivo no es un PDF válido.")
            else:
                try:  # se vuelve a guardar: sin EXIF (ubicación GPS) y confirma que es una foto de verdad
                    data["adjunto"] = limpiar(adj)
                except forms.ValidationError as e:
                    self.add_error("adjunto", e)
        return data

from decimal import Decimal
import os

from django import forms
from sitio.imagenes import limpiar

from django.utils import timezone

from .models import Mensaje, Propuesta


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
        elif adj and adj.size > 4 * 1024 * 1024:  # Vercel corta los envíos de más de ~4.5 MB
            self.add_error("adjunto", "El archivo debe pesar máximo 4 MB.")
        elif adj:
            self.nombre_original = os.path.basename(adj.name)[:180]
            if adj.name.lower().endswith(".pdf"):
                inicio = adj.read(1024); adj.seek(0)
                if not inicio.startswith(b"%PDF-") or b"/JS" in inicio or b"/JavaScript" in inicio or b"/AA" in inicio or b"/Launch" in inicio:
                    self.add_error("adjunto", "Ese PDF no parece seguro o no es válido.")
            else:
                try:  # se vuelve a guardar: sin EXIF (ubicación GPS) y confirma que es una foto de verdad
                    data["adjunto"] = limpiar(adj)
                except forms.ValidationError as e:
                    self.add_error("adjunto", e)
        return data


class PropuestaForm(forms.ModelForm):
    """Propuesta para cerrar el trato. Precio por unidad o total: con uno basta (el otro se calcula)."""
    class Meta:
        model = Propuesta
        fields = ["que", "cantidad", "precio_unitario", "total", "fecha_entrega", "adelanto", "nota"]
        labels = {"que": "¿Qué se hará o venderá?", "cantidad": "Cantidad", "precio_unitario": "Precio por unidad (S/)",
                  "total": "Total (S/)", "fecha_entrega": "Fecha de entrega", "adelanto": "Adelanto (S/)",
                  "nota": "Nota (opcional)"}
        widgets = {
            "que": forms.TextInput(attrs={"placeholder": "Ej.: 300 polos jersey, cuello redondo", "maxlength": 120}),
            "cantidad": forms.NumberInput(attrs={"inputmode": "numeric", "min": 1}),
            "precio_unitario": forms.NumberInput(attrs={"inputmode": "decimal", "min": 0, "step": "0.01"}),
            "total": forms.NumberInput(attrs={"inputmode": "decimal", "min": 0, "step": "0.01"}),
            "fecha_entrega": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "adelanto": forms.NumberInput(attrs={"inputmode": "decimal", "min": 0, "step": "0.01"}),
            "nota": forms.TextInput(attrs={"placeholder": "Ej.: tela la pone el cliente, entrega en Gamarra", "maxlength": 300}),
        }

    def clean(self):
        d = super().clean()
        cant, pu, total, adelanto, fecha = (d.get(k) for k in ("cantidad", "precio_unitario", "total", "adelanto", "fecha_entrega"))
        if cant is not None and cant < 1:
            self.add_error("cantidad", "La cantidad debe ser 1 o más.")
        if pu is None and total is None:
            self.add_error("precio_unitario", "Pon el precio por unidad o el total.")
        if total is None and pu is not None and cant:
            d["total"] = total = pu * cant
        elif total is not None and pu is not None and cant and abs(pu * cant - total) > Decimal("0.05"):
            # Claude 29-11-2026 (council UX): la contrapropuesta traía el total viejo y se cerraba 500 × S/ 7.50 = S/ 4,000
            self.add_error("total", f"{cant} × S/ {pu:,.2f} = S/ {pu * cant:,.2f}, pero pusiste S/ {total:,.2f} de total. "
                                    "Corrige uno de los dos o deja el total vacío y lo calculamos.")
        if adelanto is not None and total is not None and adelanto > total:
            self.add_error("adelanto", "El adelanto no puede ser mayor que el total.")
        if fecha and fecha < timezone.localdate():
            self.add_error("fecha_entrega", "La fecha de entrega ya pasó.")
        return d

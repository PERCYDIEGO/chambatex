from django import forms

from .models import Perfil, Tipo

CAMPOS_POR_TIPO = {
    Tipo.TALLER: ["nombre", "zona", "descripcion", "prendas", "capacidad_semana", "pedido_minimo", "anios_experiencia", "busca_personal"],
    Tipo.MAQUINISTA: ["nombre", "zona", "especialidad", "descripcion", "prendas", "modalidad", "tarifa", "disponibilidad", "anios_experiencia"],
    Tipo.PROVEEDOR: ["nombre", "zona", "servicios", "descripcion", "prendas", "pedido_minimo", "entrega", "anios_experiencia"],
    Tipo.TIENDA: ["nombre", "zona", "rubros", "descripcion", "entrega", "anios_experiencia"],
    Tipo.MUESTRISTA: ["nombre", "zona", "descripcion", "prendas", "busca_personal", "anios_experiencia"],
    Tipo.RECTA: ["nombre", "zona", "descripcion", "prendas", "capacidad_semana", "pedido_minimo", "anios_experiencia"],
    Tipo.REMALLO: ["nombre", "zona", "descripcion", "prendas", "tarifa", "pedido_minimo", "anios_experiencia"],
}


class PerfilForm(forms.ModelForm):
    class Meta:
        model = Perfil
        fields = sorted({c for campos in CAMPOS_POR_TIPO.values() for c in campos})
        widgets = {"prendas": forms.CheckboxSelectMultiple, "servicios": forms.CheckboxSelectMultiple,
                   "rubros": forms.CheckboxSelectMultiple,
                   "busca_personal": forms.CheckboxSelectMultiple, "descripcion": forms.Textarea(attrs={"rows": 4})}
        labels = {"nombre": "Nombre que verán los demás", "descripcion": "Cuéntanos de ti",
                  "busca_personal": "¿Buscas personal ahora?"}

    def __init__(self, *args, tipo, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in list(self.fields):
            if campo not in CAMPOS_POR_TIPO[tipo]:
                del self.fields[campo]
        for campo in ("zona", "especialidad"):
            if campo in self.fields:
                self.fields[campo].required = True
        if "rubros" in self.fields:
            self.fields["rubros"].label = "¿Qué vendes?"
            self.fields["rubros"].required = True
            self.fields["rubros"].queryset = self.fields["rubros"].queryset.filter(activo=True)
        if "prendas" in self.fields:
            self.fields["prendas"].queryset = self.fields["prendas"].queryset.filter(activo=True)


class ReclamoForm(forms.Form):
    prueba = forms.ImageField(label="Foto del taller o del RUC (opcional)", required=False)
    mensaje = forms.CharField(label="Algo que nos ayude a confirmar (opcional)", required=False, max_length=300,
                              widget=forms.Textarea(attrs={"rows": 3}))

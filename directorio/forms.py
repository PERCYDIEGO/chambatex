from django import forms

from sitio.imagenes import cuadrar

from .models import Perfil, Tipo

CAMPOS_POR_TIPO = {
    Tipo.TALLER: ["avatar", "nombre", "zona", "descripcion", "prendas", "capacidad_semana", "pedido_minimo", "anios_experiencia", "busca_personal"],
    Tipo.MAQUINISTA: ["avatar", "nombre", "zona", "especialidad", "descripcion", "prendas", "modalidad", "tarifa", "disponibilidad", "anios_experiencia"],
    Tipo.PROVEEDOR: ["avatar", "nombre", "zona", "servicios", "descripcion", "prendas", "pedido_minimo", "entrega", "anios_experiencia"],
    Tipo.TIENDA: ["avatar", "nombre", "zona", "rubros", "descripcion", "entrega", "anios_experiencia"],
}


class PerfilForm(forms.ModelForm):
    class Meta:
        model = Perfil
        fields = sorted({c for campos in CAMPOS_POR_TIPO.values() for c in campos})
        widgets = {"prendas": forms.CheckboxSelectMultiple, "servicios": forms.CheckboxSelectMultiple,
                   "rubros": forms.CheckboxSelectMultiple,
                   "busca_personal": forms.CheckboxSelectMultiple, "descripcion": forms.Textarea(attrs={"rows": 4}),
                   "avatar": forms.ClearableFileInput(attrs={"accept": "image/*"})}
        labels = {"nombre": "Nombre que verán los demás", "descripcion": "Cuéntanos de ti",
                  "busca_personal": "¿Buscas personal ahora?"}

    # Council móvil 18-11-2026: lo mínimo arriba; el resto se abre en «Completa tu ficha».
    BASICOS = ("avatar", "nombre", "zona", "especialidad", "servicios", "rubros", "prendas")

    def __init__(self, *args, tipo, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in list(self.fields):
            if campo not in CAMPOS_POR_TIPO[tipo]:
                del self.fields[campo]
        # antes salían en orden alfabético (Meta.fields usa sorted): «Años de experiencia» primero, Zona al final
        self.order_fields(CAMPOS_POR_TIPO[tipo])
        if "zona" in self.fields:
            self.fields["zona"].empty_label = "Elige tu distrito"
        if "especialidad" in self.fields:
            self.fields["especialidad"].empty_label = "Elige lo que haces"
        textos = {"descripcion": ("¿Qué haces mejor?", "Ej.: polos en algodón, remalle fino, entregas a tiempo."),
                  "capacidad_semana": ("¿Cuántas prendas sacas a la semana?", ""),
                  "pedido_minimo": ("¿Desde cuántas prendas aceptas un pedido?", ""),
                  "anios_experiencia": ("¿Cuántos años tienes en el rubro?", "")}
        for campo, (etiqueta, ayuda) in textos.items():
            if campo in self.fields:
                self.fields[campo].label = etiqueta
                if ayuda:
                    self.fields[campo].widget.attrs.setdefault("placeholder", ayuda)
        for campo in ("capacidad_semana", "pedido_minimo", "anios_experiencia"):
            if campo in self.fields:  # teclado de solo números en el celular
                self.fields[campo].widget.attrs.update({"inputmode": "numeric", "pattern": "[0-9]*"})
        for campo in ("zona", "especialidad"):
            if campo in self.fields:
                self.fields[campo].required = True
        if "rubros" in self.fields:
            self.fields["rubros"].label = "¿Qué vendes?"
            self.fields["rubros"].required = True
            self.fields["rubros"].queryset = self.fields["rubros"].queryset.filter(activo=True)
        if "prendas" in self.fields:
            self.fields["prendas"].queryset = self.fields["prendas"].queryset.filter(activo=True)

    def basicos(self):
        return [self[c] for c in self.fields if c in self.BASICOS and c != "avatar"]

    def extras(self):
        return [self[c] for c in self.fields if c not in self.BASICOS]


    def clean_avatar(self):
        foto = self.cleaned_data.get("avatar")
        # solo se procesa una foto recién subida (no la que ya estaba ni «quitar»)
        if foto and hasattr(foto, "content_type"):
            return cuadrar(foto)
        return foto


class ReclamoForm(forms.Form):
    prueba = forms.ImageField(label="Foto del taller o del RUC (opcional)", required=False)
    mensaje = forms.CharField(label="Algo que nos ayude a confirmar (opcional)", required=False, max_length=300,
                              widget=forms.Textarea(attrs={"rows": 3}))

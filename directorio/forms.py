import re

from django import forms
from django.utils.safestring import mark_safe

from sitio.avatar import ETIQUETAS_NEGOCIO, GRUPOS_NEGOCIO, MUESTRAS, MUESTRAS_NEGOCIO, NEGOCIOS
from sitio.imagenes import cuadrar

from .models import MaquinaPerfil, Perfil, Tipo

AVATAR_FIELDS = ("av_piel", "av_genero", "av_lentes", "av_pelo", "av_peinado", "av_accesorio", "av_ropa", "av_fondo", "av_sonrisa")
AVATAR_GRUPOS = (
    ("av_piel", "Color de piel", "Elige el tono que te representa."),
    ("av_genero", "Género del dibujo", "Solo cambia un detalle del dibujo. Es opcional."),
    ("av_lentes", "Lentes", "Puedes dejar que el dibujo decida por ti."),
    ("av_pelo", "Color de cabello", ""),
    ("av_peinado", "Peinado", "Gorra y pañuelo usan el color que elijas más abajo."),
    ("av_accesorio", "Color de gorra o pañuelo", ""),
    ("av_ropa", "Color de ropa", ""),
    ("av_fondo", "Fondo", ""),
    ("av_sonrisa", "Sonrisa", ""),
)

CAMPOS_POR_TIPO = {
    Tipo.TALLER: ["avatar", "nombre", "zona", "descripcion", "trabajadores", "prendas", "capacidad_semana", "pedido_minimo",
                  "anios_experiencia", "direccion", "mostrar_direccion", "latitud", "longitud", "busca_personal", *AVATAR_FIELDS],
    Tipo.MAQUINISTA: ["avatar", "nombre", "zona", "especialidad", "otros_oficios", "descripcion", "prendas", "modalidad", "disponibilidad", "anios_experiencia", "direccion", "latitud", "longitud", *AVATAR_FIELDS],
    Tipo.PROVEEDOR: ["avatar", "nombre", "zona", "servicios", "descripcion", "trabajadores", "prendas", "pedido_minimo", "entrega",
                     "anios_experiencia", "direccion", "mostrar_direccion", "latitud", "longitud", *AVATAR_FIELDS],
    Tipo.TIENDA: ["avatar", "nombre", "zona", "rubros", "descripcion", "trabajadores", "entrega", "anios_experiencia",
                  "direccion", "mostrar_direccion", "latitud", "longitud", *AVATAR_FIELDS],
}

# Percy 07-12-2026: «indícale un ejemplo de cómo debe ir para que no lo coloque como aviso»
EJEMPLOS_DESCRIPCION = {
    Tipo.TALLER: "Ej.: Somos un taller de 8 personas en Gamarra. Confeccionamos polos, poleras y buzos en algodón y franela. "
                 "Tenemos 6 rectas, 4 remalladoras y 2 recubridoras. Trabajamos desde 300 prendas y entregamos en 10 días.",
    Tipo.MAQUINISTA: "Ej.: Soy remalladorista con 6 años de experiencia en polos y poleras. Manejo remalladora de 4 y 5 hilos "
                     "y recubridora. Trabajo a destajo o por jornal en SJL o Gamarra.",
    Tipo.PROVEEDOR: "Ej.: Hacemos estampado en serigrafía y DTF para polos y poleras, desde 50 prendas. Entregamos en 3 días "
                    "en La Victoria.",
    Tipo.TIENDA: "Ej.: Vendemos máquinas rectas y remalladoras nuevas y usadas, con garantía y repuestos. Atendemos en Gamarra "
                 "de lunes a sábado.",
}
# frases de aviso, no de descripción: «se necesita costurera», «busco remallador», «necesito personal», «urgente»
RE_AVISO = re.compile(r"\b(se\s+necesita|se\s+busca|se\s+requiere|se\s+solicita|requiero|busco\s+(trabajo|chamba|empleo)|busco\s+(personal|costurer|remallador|recubridor|operari|ayudante|taller|cliente)"
                      r"|necesito\s+(personal|costurer|remallador|operari|ayudante)|urgente\s*:?\s*(se\s+)?(necesita|busca|requiere))", re.I)

TIPO_FICHA_OPCIONES = (  # mismos tipos e íconos que «¿Qué haces en el rubro?» de la bienvenida
    ("maquinista", "Maquinista, muestrista u otro oficio", "ph-needle", "Recta, remalle, corte, muestras…"),
    ("taller", "Taller", "ph-factory", "Confecciones para marcas y emprendedores"),
    ("proveedor", "Doy un servicio", "ph-scissors", "Bordado, estampado, corte, ojal y botón…"),
    ("tienda", "Vendo máquinas, telas o insumos", "ph-storefront", "Tienda o vendedor"),
    ("no", "Cliente o marca", "ph-t-shirt", "Publico un aviso con lo que necesito y los talleres me escriben"),
)


class TipoFichaForm(forms.Form):
    tipo = forms.ChoiceField(label="¿Qué eres?", choices=(), widget=forms.RadioSelect,
                             error_messages={"required": "Elige qué eres para armar tu ficha."})

    def __init__(self, *args, actual="no", **kwargs):
        super().__init__(*args, **kwargs)
        self._opciones = list(TIPO_FICHA_OPCIONES)
        self.fields["tipo"].choices = [(valor, titulo) for valor, titulo, _, _ in self._opciones]
        if not self.is_bound and any(valor == actual for valor, *_ in self._opciones):
            self.initial["tipo"] = actual

    def opciones(self):
        actual = str(self["tipo"].value() or "")
        return [{"valor": valor, "titulo": titulo, "ejemplo": ejemplo, "icono": icono, "marcado": actual == valor}
                for valor, titulo, icono, ejemplo in self._opciones]


class PerfilForm(forms.ModelForm):
    class Meta:
        model = Perfil
        fields = sorted({c for campos in CAMPOS_POR_TIPO.values() for c in campos})
        widgets = {"prendas": forms.CheckboxSelectMultiple, "servicios": forms.CheckboxSelectMultiple,
                   "rubros": forms.CheckboxSelectMultiple, "otros_oficios": forms.CheckboxSelectMultiple,
                    "busca_personal": forms.CheckboxSelectMultiple, "descripcion": forms.Textarea(attrs={"rows": 4}),
                   "latitud": forms.HiddenInput, "longitud": forms.HiddenInput,
                     "avatar": forms.ClearableFileInput(attrs={"accept": "image/*"}),
                     **{campo: forms.RadioSelect for campo in AVATAR_FIELDS}}
        labels = {"nombre": "Nombre que verán los demás", "descripcion": "Cuéntanos de ti",
                  "especialidad": "Tu oficio principal",
                  "otros_oficios": "Otros oficios que también haces",
                  "busca_personal": "¿Buscas personal ahora?"}

    # Council móvil 18-11-2026: lo mínimo arriba; el resto se abre en «Completa tu ficha».
    BASICOS = ("avatar", "nombre", "zona", "direccion", "descripcion", "trabajadores", "especialidad", "otros_oficios", "servicios", "rubros", "prendas")

    def __init__(self, *args, tipo, **kwargs):
        super().__init__(*args, **kwargs)
        self.tipo = tipo
        for campo in list(self.fields):
            if campo not in CAMPOS_POR_TIPO[tipo]:
                del self.fields[campo]
        # antes salían en orden alfabético (Meta.fields usa sorted): «Años de experiencia» primero, Zona al final
        self.order_fields(CAMPOS_POR_TIPO[tipo])
        if "zona" in self.fields:
            self.fields["zona"].empty_label = "Elige tu distrito"
        if "especialidad" in self.fields:
            self.fields["especialidad"].empty_label = "Elige tu oficio principal"
        if "disponibilidad" in self.fields:  # council 27-11-2026: sin el «---------» de Django
            self.fields["disponibilidad"].choices = [("", "Sin indicar")] + [c for c in self.fields["disponibilidad"].choices if c[0]]
        if "modalidad" in self.fields:  # Percy 14-12-2026: modalidad = cómo cobra, jornal o destajo
            opciones = [("", "Sin indicar"), ("Jornal", "Jornal (por día)"), ("Destajo", "Destajo (por prenda)"), ("Jornal y destajo", "Jornal y destajo")]
            actual = (getattr(self.instance, "modalidad", "") or "").strip()
            if actual and actual not in [o[0] for o in opciones]:
                opciones.append((actual, actual))  # no se pierde lo que ya escribió
            self.fields["modalidad"] = forms.ChoiceField(label="¿Cómo cobras?", required=False, choices=opciones,
                                                         help_text="Jornal: por día de trabajo. Destajo: por prenda.")
        textos = {"descripcion": ({Tipo.MAQUINISTA: "Descripción de tu trabajo", Tipo.TIENDA: "Qué vendes y cómo atiendes"}.get(tipo, "Descripción de tu negocio"), ""),
                  "trabajadores": ("¿Cuántas personas trabajan contigo?", "Ej.: 8"),
                  # Percy 07-12-2026: «muestristas que coloquen en qué tipo de prenda es experto»
                  "prendas": ({Tipo.MAQUINISTA: "¿En qué prendas eres experto?", Tipo.PROVEEDOR: "¿Con qué prendas trabajas?"}
                              .get(tipo, "¿Qué prendas confeccionas?"), ""),
                  "direccion": ("Dirección del local", "Ej.: Jr. Gamarra 1050, galería El Rey, stand 214"),
                  "capacidad_semana": ("¿Cuántas prendas sacas a la semana?", ""),
                  "pedido_minimo": ("¿Desde cuántas prendas aceptas un pedido?", ""),
                  "anios_experiencia": ("¿Cuántos años tienes en el rubro?", "")}
        for campo, (etiqueta, ayuda) in textos.items():
            if campo in self.fields:
                self.fields[campo].label = etiqueta
                if ayuda:
                    self.fields[campo].widget.attrs.setdefault("placeholder", ayuda)
        if "descripcion" in self.fields:
            self.fields["descripcion"].help_text = ("Cuenta quién eres y qué haces, para que te elijan. Así se ve una buena descripción: "
                                                    + EJEMPLOS_DESCRIPCION[tipo].removeprefix("Ej.: ") + " — No es un aviso: si ahora buscas "
                                                    "personal o clientes, publícalo en Avisos y saldrá en tu ficha como «Lo que busca ahora».")
            self.fields["descripcion"].widget.attrs["placeholder"] = "Quién eres, qué haces y con qué máquinas" if tipo != Tipo.MAQUINISTA else "Tu oficio, experiencia y dónde trabajas"
            self.fields["descripcion"].widget.attrs["rows"] = 5
        if "direccion" in self.fields:
            vivienda = tipo == Tipo.MAQUINISTA
            self.fields["direccion"].required = True
            self.fields["direccion"].label = "Dirección de tu vivienda" if vivienda else "Dirección exacta de tu local"
            self.fields["direccion"].widget.attrs["placeholder"] = ("Ej.: Av. Los Álamos 320, Comas" if vivienda
                                                                   else "Ej.: Jr. Gamarra 1050, galería El Rey, stand 214")
            self.fields["direccion"].help_text = ("Es obligatoria. Solo la ve ChambaTex para verificarte; no se muestra al público." if vivienda
                                                  else "Es obligatoria: calle y número, galería y stand. Solo se muestra si marcas la casilla de abajo.")
        if "mostrar_direccion" in self.fields:
            self.fields["mostrar_direccion"].label = "Mostrar mi dirección exacta en la ficha (si no, solo se ve el distrito)"
        for campo in ("capacidad_semana", "pedido_minimo", "anios_experiencia", "trabajadores"):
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
            if tipo == Tipo.MAQUINISTA:
                self.fields["prendas"].label = "¿En qué prendas eres experto?"
                self.fields["prendas"].help_text = "Toca una o más. Así los talleres te encuentran por lo que sabes hacer."
                self.fields["prendas"].widget.attrs.update({"class": "tags-prenda"})
        if "otros_oficios" in self.fields:
            # council 27-11-2026: todos los oficios; el JS oculta el principal actual y clean_otros_oficios lo quita
            self.fields["otros_oficios"].queryset = self.fields["otros_oficios"].queryset.filter(activo=True)
            self.fields["otros_oficios"].required = False
            self.fields["otros_oficios"].label = "¿Haces otros oficios?"
            self.fields["otros_oficios"].help_text = "Toca todos los que también sabes hacer. Tu oficio principal ya cuenta y no sale aquí."
            self.fields["otros_oficios"].widget.attrs.update({"class": "tags-prenda oficios-extra"})

    def clean_direccion(self):
        d = " ".join((self.cleaned_data.get("direccion") or "").split())
        if len(d) < 8:
            raise forms.ValidationError("Escribe la dirección completa: calle y número (o galería y stand).", code="direccion")
        return d

    def clean_latitud(self):  # Percy 14-12-2026: el GPS se pide como beneficio («cerca de ti»), no bloquea el guardado
        v = self.cleaned_data.get("latitud")
        return v if v is None or -90 <= v <= 90 else None

    def clean_longitud(self):
        v = self.cleaned_data.get("longitud")
        return v if v is None or -180 <= v <= 180 else None

    def clean_descripcion(self):
        texto = self.cleaned_data.get("descripcion", "")
        if RE_AVISO.search(texto):
            raise forms.ValidationError("Eso parece un aviso («se necesita…», «busco…»). Aquí cuenta quién eres y qué haces; "
                                        "lo que buscas ahora publícalo en Avisos y saldrá en tu ficha.", code="aviso")
        from avisos.views import RE_CELULAR
        if RE_CELULAR.search(texto):
            raise forms.ValidationError("Quita el celular del texto: te escriben por Mensajes o WhatsApp desde tu ficha.", code="celular")
        return texto

    def basicos(self):
        return [self[c] for c in self.fields if c in self.BASICOS and c != "avatar"]

    @property
    def pide_gps(self):
        return "latitud" in self.fields

    def extras(self):
        return [self[c] for c in self.fields if c not in self.BASICOS and c not in AVATAR_FIELDS and c not in ("latitud", "longitud")]

    @property
    def es_negocio(self):
        return self.tipo in NEGOCIOS

    def avatar_grupos(self):
        """Grupos del editor. Negocio (Percy 25-11-2026): toldo, fachada, letrero y fondo de su local dibujado."""
        negocio = self.es_negocio
        definicion = GRUPOS_NEGOCIO if negocio else AVATAR_GRUPOS
        muestras = MUESTRAS_NEGOCIO if negocio else MUESTRAS
        grupos = []
        for campo, titulo, ayuda in definicion:
            if campo not in self.fields:
                continue
            opciones = []
            for radio in self[campo]:
                valor = str(radio.data["value"] or "")
                muestra = muestras[campo][int(valor)] if campo in muestras and valor.isdigit() and int(valor) < len(muestras[campo]) else ""
                etiqueta = radio.choice_label
                if negocio and campo in ETIQUETAS_NEGOCIO and valor.isdigit():
                    nombres = ETIQUETAS_NEGOCIO[campo]
                    if int(valor) >= len(nombres):
                        continue  # la fachada tiene 5 colores y el toldo 3 formas: el resto no aplica
                    etiqueta = nombres[int(valor)]
                opciones.append({"input": mark_safe(radio.tag()), "id": radio.id_for_label, "valor": valor,
                                 "etiqueta": etiqueta, "muestra": muestra,
                                 "seleccionado": bool(radio.data["selected"])})
            grupos.append({"campo": self[campo], "titulo": titulo, "ayuda": ayuda,
                           "opciones": opciones, "color": campo in muestras})
        return grupos

    def clean_avatar(self):
        foto = self.cleaned_data.get("avatar")
        # solo se procesa una foto recién subida (no la que ya estaba ni «quitar»)
        if foto and hasattr(foto, "content_type"):
            return cuadrar(foto)
        return foto

    def clean_otros_oficios(self):
        otros = self.cleaned_data["otros_oficios"]
        principal = self.cleaned_data.get("especialidad")
        if principal is None and self.instance:
            principal = self.instance.especialidad
        if principal:
            otros = [o for o in otros if o.pk != principal.pk]
        return otros


class MaquinaPerfilForm(forms.ModelForm):
    class Meta:
        model = MaquinaPerfil
        # Percy 07-12-2026: las máquinas de la ficha son las que TIENE (con su foto); venderlas va en Avisos
        fields = ["tipo", "marca", "estado", "cantidad", "serie", "foto"]
        labels = {"tipo": "Tipo de máquina", "marca": "Marca", "estado": "Estado", "cantidad": "Cantidad",
                  "foto": "Foto de la máquina", "serie": "N.º de serie (opcional)"}
        widgets = {"cantidad": forms.NumberInput(attrs={"min": 1, "inputmode": "numeric"}),
                   "serie": forms.TextInput(attrs={"placeholder": "Ej.: 8L7K2051, 8L7K2068", "autocapitalize": "characters",
                                                   "autocomplete": "off", "spellcheck": "false"}),
                   "foto": forms.ClearableFileInput(attrs={"accept": "image/*", "data-comprimir": "1280", "data-max-fotos": "1"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cantidad"].required = False

    def clean_cantidad(self):
        return self.cleaned_data["cantidad"] or 1

    def clean(self):
        datos = super().clean()
        # Percy 07-12-2026: la serie hace única a cada máquina → una por máquina, nunca más series que máquinas
        series = MaquinaPerfil.normalizar_series(datos.get("serie"))
        if datos.get("serie") and not series:
            self.add_error("serie", "Escribe la serie como está en la placa de la máquina (letras y números).")
        elif len(series) > (datos.get("cantidad") or 1):
            self.add_error("serie", f"Escribiste {len(series)} series pero pusiste {datos.get('cantidad') or 1} "
                                    "máquina(s). Sube la cantidad o quita una serie.")
        return datos


MaquinaFormSet = forms.inlineformset_factory(
    Perfil, MaquinaPerfil, form=MaquinaPerfilForm, extra=1, can_delete=True,
)


class ReclamoForm(forms.Form):
    prueba = forms.ImageField(label="Foto del taller o del RUC (opcional)", required=False)
    mensaje = forms.CharField(label="Algo que nos ayude a confirmar (opcional)", required=False, max_length=300,
                              widget=forms.Textarea(attrs={"rows": 3}))

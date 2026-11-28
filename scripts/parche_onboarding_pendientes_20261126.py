"""26-11-2026 (claude) Percy: «corrige todo». Pendientes del council de onboarding."""
import shutil
from pathlib import Path

R = Path(__file__).resolve().parents[1]


def parchar(rel, cambios):
    p = R / rel
    bak = p.with_name(p.name + ".bak.20261126claudeb")
    if not bak.exists():
        shutil.copy2(p, bak)
    s = p.read_text(encoding="utf-8")
    for viejo, nuevo in cambios:
        assert s.count(viejo) == 1, f"{rel}: no encontré (o hay varios) {viejo[:80]!r}"
        s = s.replace(viejo, nuevo, 1)
    p.write_text(s, encoding="utf-8")
    print("ok", rel, len(cambios))


parchar("cuentas/views.py", [
    # (3) cliente/marca: la ficha solo se oculta (igual que «No tengo ficha» en Mi ficha); antes quedaba huérfana
    # (dueno=None) y al volver a «taller» se creaba otra vacía, perdiendo fotos y reseñas.
    # (1) sin celular confirmado no puede publicar: va directo a confirmar con UN solo mensaje
    ('''        if request.user.rol in Usuario.ROLES_SIN_FICHA:
            Perfil.objects.filter(dueno=request.user).update(dueno=None, tiene_dueno=False, activo=False)
            messages.success(request, f"Listo, {nombre}. Publica lo que necesitas en Avisos y los talleres te escriben.")
            return redirect(f"{reverse('avisos:nuevo')}")''',
     '''        if request.user.rol in Usuario.ROLES_SIN_FICHA:
            Perfil.objects.filter(dueno=request.user).update(activo=False)  # se oculta, no se pierde (council 26-11)
            if not celular_verificado(request.user):
                messages.success(request, f"Listo, {nombre}. Falta un paso para publicar tu pedido: confirma tu celular.")
                return redirect(f"{reverse('cuentas:verificar_celular')}?{urlencode({'next': reverse('avisos:nuevo')})}")
            messages.success(request, f"Listo, {nombre}. Publica lo que necesitas en Avisos y los talleres te escriben.")
            return redirect(f"{reverse('avisos:nuevo')}")'''),
    ('''        else:
            creada = False
            # cambió lo que hace''',
     '''        else:
            creada = False
            perfiles.filter(activo=False).update(activo=True)  # volvió de cliente/marca: recupera su ficha
            # cambió lo que hace'''),
    ('''        if getattr(form, "busca_personal", False):  # «Tengo un taller y busco personal»: directo a publicar el aviso
            messages.success(request, ("Tu ficha de taller ya está creada. " if creada else "") + "Ahora cuéntanos a quién buscas.")
            return redirect(f"{reverse('avisos:nuevo')}?tipo=personal")
        messages.success(request, f"Listo, {nombre}. Tu ficha ya está creada: complétala en Mi ficha." if creada
                         else f"Listo, {nombre}. Ya puedes usar {Configuracion.actual().nombre_sitio}.")
        return redirect(_siguiente(request))''',
     '''        if getattr(form, "busca_personal", False):  # «Tengo un taller y busco personal»: directo a publicar el aviso
            destino = f"{reverse('avisos:nuevo')}?tipo=personal"
            if not celular_verificado(request.user):
                messages.success(request, ("Tu ficha de taller ya está creada. " if creada else "")
                                 + "Para publicar «Busco personal» falta un paso: confirma tu celular.")
                return redirect(f"{reverse('cuentas:verificar_celular')}?{urlencode({'next': destino})}")
            messages.success(request, ("Tu ficha de taller ya está creada. " if creada else "") + "Ahora cuéntanos a quién buscas.")
            return redirect(destino)
        sig = _siguiente(request)
        if creada and sig in ("", "/"):
            # council 26-11: la ficha recién creada está vacía y no sale en búsquedas; se lleva a completarla
            if request.user.rol == "maquinista":
                messages.success(request, f"Listo, {nombre}. Estos talleres buscan personal. Completa tu perfil en Mi ficha para que te encuentren.")
                return redirect(f"{reverse('directorio:explorar', args=['talleres'])}?personal=1")
            messages.success(request, f"Listo, {nombre}. Agrega tu zona y una foto para salir en las búsquedas.")
            return redirect("directorio:mi_ficha")
        messages.success(request, f"Listo, {nombre}. Tu ficha ya está creada: complétala en Mi ficha." if creada
                         else f"Listo, {nombre}. Ya puedes usar {Configuracion.actual().nombre_sitio}.")
        return redirect(sig)'''),
    # (6) enlace de WhatsApp con quote() y el nombre del sitio
    ('''    wa_link = f"https://wa.me/51{wa}?text=" + "%20".join(["Hola,", "quiero", "verificar", "mi", "celular", "en", "ChambaTex.", "Mi", "n%C3%BAmero", "es", request.user.celular]) if len(wa) == 9 else ""''',
     '''    from urllib.parse import quote
    texto = f"Hola, quiero confirmar mi celular en {cfg.nombre_sitio}. Mi número es {request.user.celular}."
    wa_link = f"https://wa.me/51{wa}?text={quote(texto)}" if len(wa) == 9 else ""'''),
    ('''from .dispositivo import cuentas_recordadas, recordar''',
     '''from .dispositivo import cuentas_recordadas, recordar
from .verificacion import celular_verificado'''),
])

parchar("cuentas/forms.py", [
    ('''"cliente": "ph-t-shirt", "marca": "ph-crown"}''',
     '''"cliente": "ph-t-shirt", "marca": "ph-tag"}  # ph-crown no está en el subset'''),
])

parchar("templates/cuentas/bienvenida.html", [
    ('''<li class="actual" data-bi-paso="1"><span class="bi-num">1</span><span><b>Tu rol</b>''',
     '''<li class="actual" data-bi-paso="1" aria-current="step"><span class="bi-num">1</span><span><b>Qué haces</b>'''),
])

parchar("static/js/chambatex.js", [
    ('''      li.classList.toggle("actual", k === n);
      li.classList.toggle("hecho", k < n);''',
     '''      li.classList.toggle("actual", k === n);
      li.classList.toggle("hecho", k < n);
      if (k === n) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");'''),
    ('''      if (!r.checked) return;
      marcar(2);''',
     '''      if (!r.checked) return;
      marcar(2);
      // council 26-11: en celular el nombre y «Continuar» quedan 1,5 pantallas abajo: se acercan solos
      var campo = document.getElementById("campo-nombre");
      if (campo && window.innerWidth < 640) {
        var quieto = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        setTimeout(function () { campo.scrollIntoView({ behavior: quieto ? "auto" : "smooth", block: "center" }); }, 250);
      }'''),
])

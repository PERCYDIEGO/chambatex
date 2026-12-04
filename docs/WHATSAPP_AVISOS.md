# Avisos de «Para ti» por WhatsApp (03-12-2026)

La web ya pide el permiso (Para ti → «Sí, avísame por WhatsApp») y el comando `novedades enviar` (tarea horaria)
manda **un resumen al día** desde las 12 h a quien aceptó. Solo falta conectar Meta:

1. **Chip nuevo** solo para ChambaTex (no el 982 878 896). Que no tenga WhatsApp instalado.
2. **business.facebook.com** → Configuración → Centro de seguridad → **Verificar la empresa** (RUC, recibo o
   documento con la razón social). Tarda de días a 2 semanas.
3. **developers.facebook.com** → Crear app (tipo «Empresa») → agregar **WhatsApp** → agregar el número del chip.
4. **Usuario del sistema** con permiso `whatsapp_business_messaging` → token permanente.
5. **Plantilla** en el Administrador de WhatsApp → Plantillas → Nueva → categoría **Utilidad**, idioma Español:
   - Nombre: `novedades_chambatex`
   - Cuerpo: `Hola {{1}}, tienes novedades en ChambaTex: {{2}} Míralas aquí: {{3}}`
   - Ejemplos: `Rosa` · `Nuevo: 500 polos · Gamarra (y 2 más).` · `https://www.chambatex.pe/para-ti/`
   Si suena a publicidad, Meta la pasa a Marketing (cuesta unas 3 veces más).
6. En `D:\proyectos\chambatex\.env.nube` (nunca en Vercel ni en git):
   ```
   WHATSAPP_TOKEN=...
   WHATSAPP_PHONE_ID=...
   WHATSAPP_PLANTILLA_NOVEDADES=novedades_chambatex
   ```
7. Prueba: `manage.py novedades enviar --forzar-hora` con la base de la nube (como `scripts\avisar_novedades.ps1`).

Costo aproximado (confirmar en la tabla de precios de Meta para Perú): unos US$0.02 por mensaje de utilidad.
Pendiente: webhook para leer «BAJA» (hoy se apaga desde Para ti) y para ver entregados/leídos.

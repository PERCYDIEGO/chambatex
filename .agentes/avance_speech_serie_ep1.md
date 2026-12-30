# Avance: speech vendedor «serie» episodio 1 — ChambaTex

**Tarea:** Escribir un speech de vendedor como si fuera una serie (episodio 1) y enviarlo al modo dios a los grupos de WhatsApp de ChambaTex.
**Agente:** Claude
**Iniciado:** 2026-12-28 15:15
**Estado:** preparando texto (no enviado todavía)

## Contexto
- El Tío ChambaTex = don Ramón peruano con traje del Chapulín azul y logo de ChambaTex. Nicho textil peruano.
- Pedido del usuario: «modo dios a los grupos de WhatsApp», «speech vendedor», «como que será una serie», «esta es la primera».
- Video de campaña: `publicidad/videos/chambatex_leads_reel_v3.mp4` (leads reales, teléfonos ocultos).
- Plan de publicidad ChambaTex (monitor-scraping): `datos/campanas_publicidad.json`, campaña `chambatex-video`, red `whatsapp`, cuenta `wa-001`.
- Modo dios existe en `ejecutar_publicidad.py --red whatsapp --dios` (salta descansos y topes, envía uno por uno con pausas cortas). Hoy 12:53 ya hubo un modo dios (2 ok, 6 fallos). No lanzar sin confirmación explícita de Percy.

## Pasos
- [ ] Escribir speech vendedor episodio 1 (serie, texto corto, intriga, recomendación, «ChambaTex te conecta. Tú cierras el trato.»)
- [ ] Mostrar el texto al usuario y pedir OK antes de publicar
- [ ] Si dice sí: lanzar `python D:\proyectos\monitor-scraping\ejecutar_publicidad.py chambatex-video --red whatsapp --dios --real`
- [ ] Capturar antes/después y validar con Percy (regla ANTES/DESPUÉS a Telegram)
- [ ] Anotar en bitacora.md y borrar línea de en_curso.md

## Archivos que tocaría
- `D:\proyectos\chambatex\publicidad\campanas_video\chambatex-video-leads.json` (nuevo mensaje de speech serie ep1)
- `D:\proyectos\chambatex\.agentes\en_curso.md` y `.agentes\bitacora.md`

## Comandos para retomar
- Ver último envío: `cd D:\proyectos\monitor-scraping && cat datos/campanas_publicidad.json | jq '.campanas["chambatex-video"].redes.whatsapp.ultima'`
- Lanzar modo dios (solo con OK de Percy): `python D:\proyectos\monitor-scraping\ejecutar_publicidad.py chambatex-video --red whatsapp --dios --real`

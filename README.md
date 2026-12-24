# ChambaTex

> **ChambaTex** · "La chamba textil, al toque". Marca elegida el 11-11-2026 (antes "Puntada", nombre provisional); carpeta, archivos y módulos internos renombrados a `chambatex`.

Directorio del mundo textil tipo Airbnb: **talleres, maquinistas y proveedores** con fichas, **reseñas** en 4 puntos,
**avisos** con planes y una **comunidad** para preguntar y cotizar. Proyecto independiente de Hipertex (marca neutral).

## Correr en la PC

```bat
INICIAR_CHAMBATEX.bat
```
Abre http://127.0.0.1:8100. A mano:

```bat
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py sembrar_demo          :: datos de ejemplo (se borran con --borrar)
.venv\Scripts\python.exe manage.py createsuperuser       :: tu usuario de administrador (celular + clave)
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8100
```
- En desarrollo el código SMS aparece en pantalla.
- **Administración:** http://127.0.0.1:8100/admin/. Ahí se validan los pagos de Yape, se moderan las reseñas, se aprueban los reclamos y se editan los planes, precios, zonas, prendas, servicios y el número de Yape.
- **Pruebas:** `.venv\Scripts\python.exe manage.py test tests` (tienen que pasar todas antes de subir un cambio).

## Exportar leads

Usa un Python con las dependencias del módulo de directorio.

```bat
python scripts\exportar_leads.py --help
python scripts\exportar_leads.py --avisos-jsonl ruta\a\avisos.jsonl --directorio-modulo ruta\a\directorio.py
.venv\Scripts\python.exe manage.py importar_hipertex --archivo datos\leads.json
```

Las opciones de la línea de comandos tienen prioridad sobre las variables de entorno indicadas en la ayuda.
Por defecto, el exportador busca `datos/avisos.jsonl` y `directorio.py` en la raíz del repositorio y escribe
`datos/leads.json` y `datos/pedidos_clientes.json`. Busca las miniaturas junto al JSONL y la configuración y
los módulos opcionales en la carpeta de la fuente (un nivel por encima si el JSONL está en `datos/`).

`scripts/exportar_hipertex.py` sigue disponible como entrada de compatibilidad. Conserva las ubicaciones de
la fuente anterior y la salida `datos/hipertex.json` que usa la sincronización existente.

Crea fichas **sin reclamar**: sin el nombre de la persona y sin celular visible. Solo se guarda una huella del celular,
para que el dueño reclame su ficha al instante cuando entra con ese mismo número. Las fichas sin zona, prendas ni
servicios quedan ocultas. El JSON exportado tiene celulares y vive solo en `datos/` (no se sube a ningún lado).

## Arquitectura (por qué escala)

| Pieza | Decisión | Por qué |
|---|---|---|
| Framework | Django 5.2 LTS, páginas armadas en el servidor | Cada ficha es una página que Google indexa (sitemap.xml, datos estructurados). Panel de admin incluido. |
| Base de datos | SQLite en la PC, **PostgreSQL** en el servidor (`DATABASE_URL`) | Búsqueda de texto en español, índices, transacciones. |
| Módulos | `sitio`, `cuentas`, `directorio`, `resenas`, `avisos`, `comunidad`, `guia` (portada, precios, guías, zonas) | Cada parte se mejora sin tocar las otras. Las reglas viven en `servicios.py` y tienen pruebas. |
| Reseñas | Resumen guardado en la ficha + **promedio bayesiano** para ordenar | El listado no recalcula estrellas en cada visita, y 1 reseña de 5 no le gana a 40 de 4.8. |
| Filtros | Definidos una vez en `directorio/busqueda.py` | Para agregar un filtro nuevo basta sumar un grupo. El panel muestra cuántos resultados deja cada opción. |
| Catálogos y planes | Tablas editables en el admin | Zonas, prendas, servicios, máquinas y precios se cambian sin programar. |
| Ingreso | Celular + código SMS, con límite de intentos | Sin contraseñas; el proveedor de SMS se cambia en `SMS_BACKEND`. |
| Fotos | Se achican, pasan a WEBP y se les quita el EXIF (ubicación) | Pesan poco y protegen la privacidad. |
| Caché y límites | Memoria en la PC, **Redis** en el servidor (`REDIS_URL`) | Varios procesos comparten límites y caché. |
| Pagos | Yape/Plin manual: captura → admin aprueba → plan activo | Sin comisiones al inicio. Una pasarela se agrega después en `avisos/servicios.py`. |

## Llevarlo a internet (cuando el prototipo esté aprobado)
1. Un servidor Linux (VPS) o una plataforma administrada, con PostgreSQL y Redis. Para empezar alcanza un plan
   pequeño (aprox. 1–2 GB de RAM); hay que cotizar porque los precios cambian.
2. Dominio (por ejemplo `.pe` o `.com`) con HTTPS.
3. Variables de entorno según `.env.example` (`DEBUG=false`, `SECRET_KEY` nueva, `DATABASE_URL`, `REDIS_URL`, `ALLOWED_HOSTS`).
4. `pip install -r requirements.txt`, `manage.py migrate`, `manage.py collectstatic`, y `gunicorn config.wsgi` detrás de Nginx o Caddy.
5. Fotos en un almacenamiento de objetos (tipo S3) con `django-storages` cuando crezcan.
6. Proveedor de SMS (cotizar el precio por mensaje en Perú) y su clase en `cuentas/sms.py`.
7. Copias de seguridad diarias de la base de datos y monitoreo de `/salud/`.
8. Lo legal: política de privacidad y registro del banco de datos ante la ANPD (Ley 29733), libro de reclamaciones y términos de uso.

## Seguridad y privacidad (revisión council del 11-11-2026)
- **El celular nunca está en el HTML.** El botón de WhatsApp pasa por `/contactar/…`, que pide cuenta, limita a 40 contactos por persona al día y registra cada contacto (estadística para el dueño).
- **Comprobantes de Yape y pruebas de reclamo son privados:** se guardan en `PRIVADO_ROOT` (fuera de la carpeta pública), con nombres al azar, y solo el equipo los abre (`/privado/…`; en producción con `PRIVADO_X_ACCEL` lo sirve Nginx).
- **SMS:** límite por celular, por IP y un tope diario global (`SMS_TOPE_DIARIO`) contra el fraude de SMS. La IP solo se toma de `X-Forwarded-For` con `PROXY_CONFIABLE=true` (detrás de nuestro Nginx).
- **No se puede averiguar qué celulares están registrados:** la pantalla del código es igual para cuentas nuevas y viejas.
- **Panel de administración:** ruta configurable (`ADMIN_RUTA`) y máximo 10 intentos por IP cada 15 minutos. Pendiente: segundo factor (django-otp) para el equipo.
- **Ley 29733:** aceptación de la política al registrarse, página `/privacidad/` (borrador para revisar con un abogado), "Eliminar mi cuenta" y borrado diario de códigos viejos.
- `HUELLA_KEY` aparte: cambiar `SECRET_KEY` no invalida los reclamos de fichas.

## Tareas programadas en el servidor
| Cada | Comando |
|---|---|
| 10 minutos | `manage.py volcar_vistas` (las visitas se cuentan en Redis y se guardan en bloque) |
| 1 día | `manage.py limpiar_codigos` |
| 1 día | `manage.py recordatorios_resena` (aviso en el chat el día después de la entrega y 7 días después; máx. 2) |
| 1 día | copia de seguridad de PostgreSQL y de `PRIVADO_ROOT` (probar restaurarla una vez al mes) |

## Al pasar a PostgreSQL (siguiente paso de escala)
- Campo `SearchVectorField` con índice GIN y `pg_trgm` para que la búsqueda de texto use índice con 50 000+ fichas (hoy se calcula al vuelo; con miles de fichas va bien).
- Las pruebas automáticas de GitHub (`.github/workflows/pruebas.yml`) ya corren contra PostgreSQL real.

## Mejorar sin romper
- Todo cambio de datos va con su migración (`makemigrations`). Nunca se edita la base a mano.
- Cada regla nueva lleva su prueba en `tests/`.
- Antes de subir un cambio: pasan las pruebas, se prueba en el navegador (escritorio, celular, oscuro) y se revisa con el council.

## Pendiente / ideas siguientes
- Guía pública de precios por prenda (con las respuestas de "Ayúdame a cotizar").
- Avisos por WhatsApp cuando te dejan una reseña o responden tu pregunta.
- Mapa por zonas, fichas destacadas por zona, estadísticas para el dueño de la ficha.
- Pasarela de pago automática cuando haya volumen.

## En la nube: Vercel + Supabase (17-11-2026)

Dos ambientes, cada uno con su base propia en Supabase (región São Paulo, la más cercana a Lima):

| Ambiente | Para qué | Vercel | Supabase |
|---|---|---|---|
| **Producción** | lo que ve la gente: https://www.chambatex.pe | `vercel deploy --prod` | proyecto `chambatex` (sa-east-1) |
| **Desarrollo** | probar cambios antes | `vercel deploy` (vista previa, privada) | mismo proyecto, esquema `dev` y buckets `dev-…` |

- Entrada de Vercel: `api/index.py` + `vercel.json` (todas las rutas van a Django). Región `gru1` (São Paulo).
- `.vercelignore` impide subir `.env`, `datos/` (celulares exportados), `media/` y la base local.
- Estáticos: WhiteNoise los sirve directo del código (`WHITENOISE_USE_FINDERS`), sin `collectstatic`.
- Base: `DATABASE_URL` del **pooler** de Supabase (puerto 6543, modo transacción) en Vercel; para migrar desde la PC,
  el pooler de sesión (puerto 5432). Caché y límites de intentos en la tabla `chambatex_cache`.
- Fotos: Supabase Storage por su API (`sitio/almacen_supabase.py`): bucket `media` público y `privado` (Yape y reclamos).
- `HUELLA_KEY` tiene que ser la misma que en la PC: si cambia, los dueños ya no reclaman su ficha con su celular.
- Preparar una base nueva: `manage.py preparar_nube --datos datos\nube_datos.json` (migraciones, caché, buckets, fichas).
- Sin proveedor de SMS todavía: ambos ambientes van con `MODO_PRUEBA=true` (código en pantalla, `noindex`).
- El plan gratis de Supabase permite 2 proyectos activos (el otro es auto-marketplace): por eso desarrollo usa el
  esquema `dev` (`DB_SCHEMA=dev`, pooler de sesión 5432) y `SUPABASE_BUCKET_PREFIJO=dev-`.
- Claves de la nube (contraseña de la base, clave de servicio, ruta del admin): `.env.nube`, solo en esta PC.
- Subir desarrollo: `npx vercel deploy` y luego `npx vercel alias set <url-que-sale> chambatex-dev.vercel.app`
  (dirección fija, privada: pide entrar con la cuenta de Vercel). Producción: `npx vercel deploy --prod`.

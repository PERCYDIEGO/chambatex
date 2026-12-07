# Deploy Preview - Flujo previo al despliegue de ChambaTex

## Qué hace

Este script (`scripts/deploy_preview.py`) crea un flujo previo al deploy que:

1. **Detiene** el servidor local si existe (basado en `deploy_preview_server.lock`)
2. **Inicia** el servidor Django local en `http://127.0.0.1:8100`
3. **Verifica** que los endpoints clave respondan correctamente
4. **Captura screenshots** con Playwright de las páginas principales
5. **Ejecuta tests** Django
6. **Envía imágenes** a Telegram usando `@Pc_percy_bot`
7. **Pregunta confirmación** al usuario
8. **Ejecuta deploy** a producción si se confirma

## Uso

```bash
# Modo interactivo (pregunta confirmación)
python scripts/deploy_preview.py

# Modo automático (CI/CD, sin preguntar)
python scripts/deploy_preview.py --auto
```

## Configuración

### Token de Telegram

El script busca el token en este orden:
1. Variable de entorno `TELEGRAM_TOKEN`
2. Variable de entorno `OWNER_ID` 
3. Archivo `telegram_bot/.env`

### Endpoints capturados

- `/` - Página principal
- `/salud/` - Estado de salud de leads
- `/avisos/` - Lista de avisos
- `/cuenta/entrar/` - Página de login
- `/avisos/planes/` - Planes disponibles

## Archivos generados

- `capturas/deploy_preview/` - Screenshots del preview
- `deploy_preview_server.lock` - PID del servidor local
- `deploy_preview_server.log` - Log del servidor

## Integración con otros scripts

Este script reemplaza al flujo manual de:
1. `DEPLOY_LOCAL.bat` → Inicia servidor local
2. Verificar manualmente → Playwright captura screenshots
3. Enviar imágenes manualmente → Envío automático a Telegram
4. `DEPLOY_PRODUCCION.bat` → Ejecutado después de confirmación

## Ejemplo de flujo completo

```bash
# Ejecutar preview con confirmación
python scripts/deploy_preview.py

# Salida esperada:
# ============================================
#   CHAMBATEX - PREVIEW PRE-DEPLOY
# ============================================
# Verificando endpoints locales:
#   ✅ /
#   ✅ /salud/
#   ✅ /avisos/
#   ✅ /cuenta/entrar/
#   ✅ /avisos/planes/
# ✅ Todos los endpoints responden correctamente
#
# Capturando screenshots...
# Captura: / -> home_20261206_183000.png
# ...
# ✅ Capturadas 5 imágenes en capturas/deploy_preview/
#
# Ejecutando tests Django...
# ✅ Tests Django pasaron (522/522)
#
# Enviando screenshot a Telegram...
# Mensaje de texto enviado a Telegram
# ✅ Imagen enviada: home_20261206_183000.png
# ...
#
# ¿Continuar con el deploy a www.chambatex.pe? (s/N): s
#
# ============================================
#   EJECUTANDO DEPLOY A PRODUCCIÓN
# ============================================
# 🎉 DEPLOY A PRODUCCIÓN EXITOSO
# URL: https://www.chambatex.pe
```

## Detalles técnicos

### Estructura del código

- `detener_servidor()`: Mata el proceso Django anterior usando `taskkill /PID` con el PID guardado en el archivo `.lock`
- `iniciar_servidor()`: Ejecuta migraciones y levanta `runserver 127.0.0.1:8100` en segundo plano
- `capturar_pantallas()`: Usa Playwright chromium headless con viewport 1440x900, locale es-PE
- `enviar_a_telegram()`: Envia mensajes y fotos usando la API `sendMessage` y `sendPhoto` con multipart/form-data
- `verificar_endpointos()`: Verifica que cada endpoint devuelva código 2xx
- `ejecutar_tests()`: Corre `manage.py test tests` con timeout de 5 minutos

### Seguridad

- Se usa `CREATE_NO_WINDOW` (0x08000000) para no generar ventanas de consola
- El servidor se detiene automáticamente en el bloque `finally` al terminar
- Los screenshots se guardan en `capturas/deploy_preview/` con timestamp

## Requisitos previos

Antes de usar este script, asegúrate de tener:

1. **Playwright instalado**:
   ```bash
   pip install playwright
   playwright install chromium
   ```

2. **Token de Telegram válido** en `telegram_bot/.env`:
   ```
   TELEGRAM_TOKEN=tu_token_aqui
   OWNER_ID=775220441
   ```

3. **DEPLOY_PRODUCCION.bat** disponible en la raíz del proyecto

## Flujo de CI/CD

Para automatizar, usa el modo `--auto`:

```bash
python scripts/deploy_preview.py --auto
```

Este modo:
- No pregunta confirmación
- Continua automáticamente al deploy si todo pasa
- Ideal para pipelines de CI/CD
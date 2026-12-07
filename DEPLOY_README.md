# Flujo de Deploy ChambaTex

## ⚠️ Camino ÚNICO a producción (desde 06-12-2026)

El 06-12-2026 varios agentes desplegaron con el CLI de Vercel desde el mismo árbol con cambios sin commit,
y a producción llegó un cambio de logo/iconos que nadie revisó. Desde entonces **solo hay un camino**:

```bat
REM Cualquier agente o Percy:
set AGENTE=claude          REM (o hermes, opencode, percy) - queda en el registro
DEPLOY_PRODUCCION.bat
```
o en PowerShell: `$env:AGENTE='claude'; .\scripts\verificar_predeploy.ps1 -Desplegar`

Qué hace, en orden (si un paso falla, **no se despliega**):
1. **Candado** `.agentes/deploy.lock`: si otro agente está desplegando, se detiene (vence a los 30 min o si su proceso murió).
2. **Árbol limpio**: si hay cambios de código sin commit (aunque sean de otro agente), no sigue. Producción recibe
   **solo HEAD**, copiado con `git archive` (nada del árbol de trabajo).
3. **Identidad visual**: revisa logo índigo (`--logo-bg:#2E3D8F`, C blanca, aguja `--brand-2`) y los 4 atajos
   `ph-fill` de la portada. Si Percy aprueba un cambio, actualiza `scripts/candado_deploy.py` (revisar) en el mismo commit.
4. Checks de Django y despliegue con `npx.cmd --yes vercel@latest deploy --prod` (no hace falta `vercel` en el PATH).
5. Anota fecha, agente, commit y URL en `.agentes/deploys.log`, y suelta el candado.

**Prohibido**: `vercel --prod` suelto, `vercel deploy` desde la carpeta del proyecto, pasar `--env`/`--token` en
la línea de comandos. Las variables de producción viven en el panel de Vercel.

**Antes del deploy:** council (regla de Percy) y commit de lo que sí va. Si `push` a main ya no dispara deploy
(la integración GitHub→Vercel parece desconectada desde 06-12), el deploy es este script.

---

## Resumen (flujo anterior, referencia)

**LOCAL → DESARROLLO → PRODUCCIÓN**

Cada paso tiene verificaciones automáticas. No saltes pasos.

---

## Scripts disponibles

| Script | Qué hace | Cuándo usar |
|--------|----------|-------------|
| `DEPLOY_LOCAL.bat` | Tests, check --deploy, migraciones, linting | **Siempre primero** |
| `DEPLOY_DESARROLLO.bat` | Deploy a Vercel preview (chambatex-dev.vercel.app) | Después de LOCAL OK |
| `VERIFICAR_DEPLOY.bat/ps1` | Verifica endpoints clave (2xx) | Después de cada deploy |
| `DEPLOY_PRODUCCION.bat` | Deploy a Vercel --prod (www.chambatex.pe) | Solo si DESARROLLO OK |
| `DEPLOY_COMPLETO.bat/ps1` | Orquesta todo el flujo | Deploy completo asistido |

---

## Flujo recomendado (manual)

```bat
REM 1. Verificación local (OBLIGATORIO)
DEPLOY_LOCAL.bat

REM 2. Deploy a desarrollo
DEPLOY_DESARROLLO.bat

REM 3. Verificar desarrollo (esperar 15s tras deploy)
VERIFICAR_DEPLOY.bat desarrollo

REM 4. Si desarrollo OK → producción
DEPLOY_PRODUCCION.bat

REM 5. Verificar producción (esperar 20s tras deploy)
VERIFICAR_DEPLOY.bat produccion
```

---

## Flujo asistido (recomendado)

```bat
DEPLOY_COMPLETO.bat
# o en PowerShell:
.\DEPLOY_COMPLETO.ps1
```

Te pregunta en cada paso y muestra estado claro.

---

## Qué verifica DEPLOY_LOCAL.bat

1. ✅ Dependencias instaladas (`requirements.txt`)
2. ✅ Sin migraciones pendientes (`makemigrations --check`)
3. ✅ Configuración producción OK (`check --deploy --fail-level ERROR`)
4. ✅ Tests pasan (`manage.py test tests`)
5. ✅ Estáticos OK (`collectstatic --dry-run`)
6. ⚠️ Linting con Ruff (si está instalado, no bloquea)

---

## Variables de entorno

| Archivo | Para qué | Dónde está |
|---------|----------|------------|
| `.env.nube` | Claves Supabase, VAPID, admin rutas (dev + prod) | **Solo en PC de Percy**, en `.gitignore` |
| `.env.produccion` | `DATABASE_URL` prod + `SECRET_KEY` prod | **Solo en PC de Percy**, en `.gitignore` |
| `.env.local` | Token Vercel OIDC (para CLI) | **Solo en PC de Percy**, en `.gitignore` |

**Nunca commitees** estos archivos. Están en `.gitignore` y `.vercelignore`.

---

## Endpoints verificados

| Endpoint | Qué prueba |
|----------|------------|
| `/salud/` | Health check (DB, caché, storage) |
| `/` | Portada carga |
| `/avisos/` | Listado avisos + planes |
| `/cuenta/entrar/` | Login / registro |
| `/avisos/planes/` | Página de planes |
| `/<ADMIN_RUTA>/` | Panel admin (solo producción) |

---

## Troubleshooting

### Deploy falla en Vercel
1. Revisa logs en Vercel Dashboard → Deployments
2. Errores comunes:
   - `DATABASE_URL` mal formado → revisa pooler (6543 prod, 5432 dev)
   - `SECRET_KEY` faltante → debe estar en `.env.produccion`
   - `SUPABASE_SERVICE_KEY` inválida → revisa `.env.nube`
   - Build timeout → `maxDuration: 30` en `vercel.json`

### Verificación falla (no 2xx)
1. Abre la URL en navegador
2. Revisa logs Vercel → Functions → View Function Logs
3. Errores comunes:
   - 500: error en código → revisa logs
   - 403 CSRF: token caducado → ya manejado con `CSRF_FAILURE_VIEW`
   - 404: ruta no existe → revisa `urls.py`

### Cache Vercel no invalida
- Los estáticos llevan `?v=<hash>` (ver `sitio/context.py`)
- Si persiste: `vercel deploy --prod --force` o nuevo commit

---

## Migraciones en producción

Las migraciones se aplican **automáticamente en el primer request** tras deploy (Vercel no tiene build step con `migrate`).

Para forzar migraciones manualmente:
```bash
# Desde PC con .env.produccion cargado
source .env.produccion
python manage.py migrate
```

O usa el script:
```bat
EJECUTAR_SEMBAR_ARMADO.bat
# (solo siembra datos de armado, no migraciones generales)
```

---

## Rollback

En Vercel Dashboard → Deployments → elige deployment anterior → "Promote to Production"

O desde CLI:
```bat
vercel rollback <deployment-url> --token=%VERCEL_OIDC_TOKEN%
```

---

## Checklist pre-deploy (mental)

- [ ] `DEPLOY_LOCAL.bat` pasó sin errores
- [ ] Cambios probados en navegador local (escritorio + móvil + dark)
- [ ] Revisado con Council si es cambio visual/UX
- [ ] `.env.nube` actualizado si cambiaron claves
- [ ] `.env.produccion` tiene `SECRET_KEY` correcta
- [ ] Commit y push a main (trigger CI/CD GitHub Actions)
- [ ] GitHub Actions verde ✅
- [ ] Deploy desarrollo verificado
- [ ] Deploy producción verificado
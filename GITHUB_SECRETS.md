# GitHub Actions Secrets para ChambaTex

Configura estos secrets en: **GitHub → Settings → Secrets and variables → Actions**

---

## Secrets REQUERIDOS

| Secret | Valor | Dónde conseguirlo |
|--------|-------|-------------------|
| `VERCEL_TOKEN` | Token de acceso Vercel | `vercel tokens create` o Vercel Dashboard → Settings → Tokens |
| `VERCEL_ORG_ID` | ID de organización Vercel | `vercel inspect <deployment>` → `meta.orgId` |
| `VERCEL_PROJECT_ID` | ID de proyecto Vercel | `vercel inspect <deployment>` → `meta.projectId` |

---

## Secrets DE DESARROLLO

| Secret | Valor | Notas |
|--------|-------|-------|
| `DEV_DB_PASSWORD` | `kqZeOTysRVnZdjVTJ0xKHY0v0qKCqOhz` | De `.env.nube` → `DEV_DB_PASSWORD` |
| `DEV_ADMIN_RUTA` | `panel-dev-9c514a60a7` | De `.env.nube` → `DEV_ADMIN_RUTA` |

---

## Secrets DE PRODUCCIÓN

| Secret | Valor | Notas |
|--------|-------|-------|
| `PROD_DB_PASSWORD` | `TaB7a2ZlpocW8-KiOPyEa7jiqYlcI_3u` | De `.env.nube` → `PROD_DB_PASSWORD` |
| `PROD_POOLER` | `aws-1-sa-east-1.pooler.supabase.com` | De `.env.nube` → `PROD_POOLER` |
| `PROD_ADMIN_RUTA` | `panel-7385270d0317` | De `.env.nube` → `PROD_ADMIN_RUTA` |
| `PROD_SECRET_KEY` | *(tu SECRET_KEY real de producción)* | De `.env.produccion` → `SECRET_KEY` |
| `HUELLA_KEY` | *(clave huella, igual que en PC)* | De `.env.produccion` → `HUELLA_KEY` o `SECRET_KEY` |

---

## Secrets SUPABASE (compartidos dev/prod)

| Secret | Valor | Notas |
|--------|-------|-------|
| `SUPABASE_URL` | `https://qrbqkacoesfjctldcwaz.supabase.co` | De `.env.nube` → `SUPABASE_URL` |
| `SUPABASE_SERVICE_KEY` | `eyJhbGciOiJIUzI1NiIs...` (clave servicio) | De `.env.nube` → `SUPABASE_SERVICE_KEY` |
| `SUPABASE_ANON_KEY` | `sb_publishable_2r6fvXEo...` (clave pública) | De `.env.nube` → `SUPABASE_ANON_KEY` |

---

## Secrets VAPID (Web Push)

| Secret | Valor | Notas |
|--------|-------|-------|
| `VAPID_PUBLICO` | `BL9MVIFBDxVSP2KeGysdOsmwudzQXjIHnFnXq2ROjwZ73BDXAoeEAHH8_KP-MukTMVCsI1ZZKFDC-KTAQ29aTmg` | De `.env.nube` → `VAPID_PUBLICO` |
| `VAPID_PRIVADO` | `qnnf5LtplXDRvDmDdqgNbVVA19EytWh5KyP8MxPP304` | De `.env.nube` → `VAPID_PRIVADO` |

---

## Cómo obtener VERCEL_ORG_ID y VERCEL_PROJECT_ID

```bash
# Opción 1: Desde un deploy existente
vercel inspect <url-deployment> --token=<tu-token>

# Opción 2: Listar proyectos
vercel projects list --token=<tu-token>
```

Busca en la salida JSON:
- `meta.orgId` → `VERCEL_ORG_ID`
- `meta.projectId` → `VERCEL_PROJECT_ID`

---

## Environments en GitHub

Crea dos environments en **Settings → Environments**:

1. **desarrollo** - Sin protection rules (deploy automático en push a main)
2. **produccion** - **Required reviewers**: @PercyDiego (o tu usuario) → deploy manual via workflow_dispatch

---

## Flujo con GitHub Actions

### Automático (push a main → desarrollo)
```bash
git add .
git commit -m "feat: mi cambio"
git push origin main
# → Corre pruebas.yml + deploy.yml (desarrollo)
# → Verifica en https://chambatex-dev.vercel.app
```

### Manual (producción)
1. Ve a **Actions → deploy → Run workflow**
2. Selecciona `ambiente: produccion`
3. Click **Run workflow**
4. Espera a que termine y verifica en https://www.chambatex.pe

---

## Checklist de configuración inicial

- [ ] `VERCEL_TOKEN` creado y agregado
- [ ] `VERCEL_ORG_ID` y `VERCEL_PROJECT_ID` obtenidos y agregados
- [ ] Todos los secrets de desarrollo agregados
- [ ] Todos los secrets de producción agregados
- [ ] Environments `desarrollo` y `produccion` creados
- [ ] Environment `produccion` tiene required reviewer
- [ ] Push de prueba a main → verifica que deploy desarrollo funciona
- [ ] Run workflow manual → verifica que deploy producción funciona
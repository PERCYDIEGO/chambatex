<#
.SYNOPSIS
    Deploy completo ChambaTex: Local -> Desarrollo -> Producción
.DESCRIPTION
    Orquesta todo el flujo de deploy con verificaciones en cada paso.
    Versión PowerShell más robusta que la .bat.
#>

Write-Host "`n═══════════════════════════════════════════════"
Write-Host "   CHAMBATEX - DEPLOY COMPLETO (LOCAL -> DEV -> PROD)"
Write-Host "═══════════════════════════════════════════════`n"

Write-Host "Este script ejecuta el flujo completo:"
Write-Host "  1. Verificación local (tests, check, migraciones, linting)"
Write-Host "  2. Deploy a Vercel preview (desarrollo)"
Write-Host "  3. Verifica desarrollo"
Write-Host "  4. Deploy a Vercel producción (con confirmación)"
Write-Host "  5. Verifica producción"
Write-Host "`nPuedes cancelar en cualquier paso (Ctrl+C o respuesta N).`n"

# Función para ejecutar script y verificar resultado
function Invoke-Script {
    param([string]$Script, [string]$Paso)

    Write-Host "`n═══════════════════════════════════════════════"
    Write-Host " PASO: $Paso"
    Write-Host "═══════════════════════════════════════════════"

    & $Script
    $exitCode = $LASTEXITCODE

    if ($exitCode -ne 0) {
        Write-Host "`n❌ $Paso FALLÓ (código: $exitCode) - Deploy abortado" -ForegroundColor Red
        exit $exitCode
    }

    Write-Host "`n✅ $Paso COMPLETADO" -ForegroundColor Green
    return $true
}

# Función para confirmación
function Confirm-Action {
    param([string]$Message)

    $choice = Read-Host "`n$Message (S/N)"
    return $choice -eq 'S' -or $choice -eq 's'
}

# PASO 1: Verificación local
if (-not (Confirm-Action "¿Ejecutar VERIFICACIÓN LOCAL?")) {
    Write-Host "Cancelado." -ForegroundColor Yellow
    exit 0
}
Invoke-Script ".\DEPLOY_LOCAL.bat" "VERIFICACIÓN LOCAL"

# PASO 2: Deploy desarrollo
if (-not (Confirm-Action "¿Continuar con DEPLOY DESARROLLO?")) {
    Write-Host "Cancelado en paso 2." -ForegroundColor Yellow
    exit 0
}
Invoke-Script ".\DEPLOY_DESARROLLO.bat" "DEPLOY DESARROLLO"

# PASO 3: Verificar desarrollo
Write-Host "`nEsperando 15 segundos para que Vercel propague..." -ForegroundColor Cyan
Start-Sleep -Seconds 15

Invoke-Script ".\VERIFICAR_DEPLOY.ps1 desarrollo" "VERIFICAR DESARROLLO"

$devOk = $true
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n❌ VERIFICACIÓN DESARROLLO FALLÓ" -ForegroundColor Red
    Write-Host "Revisa https://chambatex-dev.vercel.app y logs en Vercel" -ForegroundColor Yellow
    $devOk = $false

    if (-not (Confirm-Action "¿Forzar deploy a producción de todos modos?")) {
        Write-Host "Deploy abortado." -ForegroundColor Yellow
        exit 1
    }
    Write-Host "⚠️  Continuando a producción BAJO TU RESPONSABILIDAD..." -ForegroundColor Red
} else {
    Write-Host "`n✅ Desarrollo verificado OK" -ForegroundColor Green
}

# PASO 4: Deploy producción
if (-not (Confirm-Action "¿Continuar con DEPLOY PRODUCCIÓN?")) {
    Write-Host "Cancelado en paso 4. Desarrollo queda en: https://chambatex-dev.vercel.app" -ForegroundColor Yellow
    exit 0
}
Invoke-Script ".\DEPLOY_PRODUCCION.bat" "DEPLOY PRODUCCIÓN"

# PASO 5: Verificar producción
Write-Host "`nEsperando 20 segundos para que Vercel propague..." -ForegroundColor Cyan
Start-Sleep -Seconds 20

Invoke-Script ".\VERIFICAR_DEPLOY.ps1 produccion" "VERIFICAR PRODUCCIÓN"

Write-Host "`n═══════════════════════════════════════════════"
Write-Host "  🎉 DEPLOY COMPLETO EXITOSO" -ForegroundColor Green
Write-Host "═══════════════════════════════════════════════"
Write-Host "`nProducción: https://www.chambatex.pe"
Write-Host "Desarrollo: https://chambatex-dev.vercel.app`n"
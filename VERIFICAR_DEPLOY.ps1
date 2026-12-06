<#
.SYNOPSIS
    Verificación post-deploy de ChambaTex usando PowerShell (sin curl)
.DESCRIPTION
    Verifica endpoints clave después de un deploy a Vercel
.PARAMETER Ambiente
    'desarrollo' o 'produccion'
.EXAMPLE
    .\VERIFICAR_DEPLOY.ps1 desarrollo
    .\VERIFICAR_DEPLOY.ps1 produccion
#>

param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('desarrollo','produccion')]
    [string]$Ambiente
)

Write-Host "`n═══════════════════════════════════════════════"
Write-Host "   VERIFICACIÓN POST-DEPLOY: $Ambiente"
Write-Host "═══════════════════════════════════════════════`n"

if ($Ambiente -eq 'desarrollo') {
    $baseUrl = 'https://chambatex-dev.vercel.app'
} else {
    $baseUrl = 'https://www.chambatex.pe'
}

Write-Host "URL base: $baseUrl`n"

$endpoints = @(
    @{ path = '/salud/';        desc = 'Health check' },
    @{ path = '/';              desc = 'Portada' },
    @{ path = '/avisos/';       desc = 'Listado avisos' },
    @{ path = '/cuenta/entrar/'; desc = 'Login' },
    @{ path = '/avisos/planes/'; desc = 'Planes avisos' }
)

if ($Ambiente -eq 'produccion') {
    # Cargar admin ruta desde .env.nube
    if (Test-Path '.env.nube') {
        $envContent = Get-Content '.env.nube' -Raw
        $matches = [regex]::Matches($envContent, '^PROD_ADMIN_RUTA=(.+)$', 'Multiline')
        if ($matches.Count -gt 0) {
            $adminRuta = $matches[0].Groups[1].Value.Trim()
            $endpoints += @{ path = "/$adminRuta/"; desc = 'Panel admin' }
        }
    }
}

$fallos = 0

foreach ($ep in $endpoints) {
    $url = "$baseUrl$($ep.path)"
    Write-Host "Verificando $($ep.desc)..."
    Write-Host "  $url"

    try {
        $response = Invoke-WebRequest -Uri $url -Method Head -TimeoutSec 15 -ErrorAction Stop
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 300) {
            Write-Host "  ✅ OK ($($response.StatusCode))`n" -ForegroundColor Green
        } else {
            Write-Host "  ❌ FALLÓ ($($response.StatusCode))`n" -ForegroundColor Red
            $fallos++
        }
    } catch {
        Write-Host "  ❌ ERROR: $($_.Exception.Message)`n" -ForegroundColor Red
        $fallos++
    }
}

Write-Host "═══════════════════════════════════════════════"
if ($fallos -eq 0) {
    Write-Host "  ✅ TODAS LAS VERIFICACIONES PASARON" -ForegroundColor Green
} else {
    Write-Host "  ❌ $fallos VERIFICACIÓN(ES) FALLARON" -ForegroundColor Red
}
Write-Host "═══════════════════════════════════════════════"

exit $fallos
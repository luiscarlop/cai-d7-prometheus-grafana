# Arranca la app P6 para la demo D7 sobre una COPIA de su carpeta instance/ en $env:TEMP.
# Así el tráfico de la demo (registros, valoraciones, el bloqueo de demo/provocar_5xx.py)
# nunca modifica app_completa/instance/articles.db, que está versionada.
#
# Uso (desde la raíz del repo, con el entorno CAI activado):
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\demo\arrancar-app.ps1            # reutiliza la copia
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\demo\arrancar-app.ps1 -Limpia    # copia nueva
#
# -NoProfile es necesario: si no, el perfil de conda reactiva el entorno base en la nueva
# ventana de PowerShell y la app no encuentra sus dependencias (flask_sqlalchemy...).
param([switch]$Limpia)

$ErrorActionPreference = 'Stop'
$repo  = Split-Path -Parent $PSScriptRoot
$copia = Join-Path $env:TEMP 'cai-d7-app\instance'

if ($Limpia -and (Test-Path $copia)) { Remove-Item -Recurse -Force $copia }
if (-not (Test-Path (Join-Path $copia 'articles.db'))) {
    New-Item -ItemType Directory -Force -Path $copia | Out-Null
    Copy-Item -Recurse -Force (Join-Path $repo 'app_completa\instance\*') $copia
    Write-Host "Copia nueva de instance/ en $copia"
} else {
    Write-Host "Usando la copia existente en $copia (-Limpia para empezar de cero)"
}

$env:INSTANCE_DIR = $copia
Set-Location $repo
flask --app app_completa/wsgi run --host 127.0.0.1 --port 5000

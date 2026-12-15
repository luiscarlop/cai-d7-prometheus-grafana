# Arranca Grafana para la demo D7 con la configuración versionada en grafana/.
# Uso (desde la raíz del repo):  powershell -NoProfile -ExecutionPolicy Bypass -File .\grafana\arrancar-grafana.ps1
# Grafana queda en http://127.0.0.1:3000 (usuario admin / admin; pide cambiarla la primera vez).

$ErrorActionPreference = 'Stop'
$repo    = Split-Path -Parent $PSScriptRoot
$home_gf = Join-Path $repo 'herramientas\grafana'
$exe     = Join-Path $home_gf 'bin\grafana.exe'
if (-not (Test-Path $exe)) {
    throw "No encuentro $exe. Descomprime Grafana en herramientas\grafana (ver grafana\README.md)."
}

# Datos, logs y plugins fuera del repo.
$datos = Join-Path $env:TEMP 'cai-d7-grafana'

$env:GF_PATHS_PROVISIONING   = Join-Path $PSScriptRoot 'provisioning'
$env:GF_PATHS_DATA           = Join-Path $datos 'data'
$env:GF_PATHS_LOGS           = Join-Path $datos 'logs'
$env:GF_PATHS_PLUGINS        = Join-Path $datos 'plugins'
$env:CAI_D7_DASHBOARDS       = Join-Path $PSScriptRoot 'dashboards'   # lo usa provisioning/dashboards/cai-d7.yml

# Grafana no crea estas carpetas por su cuenta: si no existen, falla al crear grafana.db.
foreach ($d in $env:GF_PATHS_DATA, $env:GF_PATHS_LOGS, $env:GF_PATHS_PLUGINS) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
}

# Solo local, sin telemetría ni comprobación de actualizaciones.
$env:GF_SERVER_HTTP_ADDR               = '127.0.0.1'
$env:GF_SERVER_HTTP_PORT               = '3000'
$env:GF_ANALYTICS_REPORTING_ENABLED    = 'false'
$env:GF_ANALYTICS_CHECK_FOR_UPDATES    = 'false'
$env:GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES = 'false'
$env:GF_NEWS_NEWS_FEED_ENABLED         = 'false'

& $exe server --homepath $home_gf

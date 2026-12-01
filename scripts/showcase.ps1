# Starts StackNova Gjakova Tourism in Docker at ONE address: http://localhost:5180 (http://127.0.0.1:5180 also works).
#
#   .\scripts\showcase.ps1          build and start the latest code and make sure the demo tour is in place
#   .\scripts\showcase.ps1 -Stop    stop it
#   .\scripts\showcase.ps1 -OfflineMap   same, with the 2D map drawn from the local OSM extract (no internet needed;
#                                         recommended for presentations). Run it without the switch to go back.
#
# Uses the development database (your accounts and records are kept; nothing is reset). The first time, it imports
# the pilot places, museum story and festival overview as drafts and publishes the pilot tour as clearly labelled
# DEMO DATA through the real editor -> approver workflow (infrastructure/development/single_address_demo.py).
# Running it again changes nothing that is already in place.
param([switch]$Stop, [switch]$OfflineMap)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$compose = @('compose', '-f', 'docker-compose.yml', '-f', 'docker-compose.dev.yml', '-p', 'stacknova')

function Invoke-Compose([string[]]$Arguments) {
    & docker @compose @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed with exit code $LASTEXITCODE." }
}
function Invoke-DevTool([string]$Code) {
    Invoke-Compose @('exec', '-T', 'backend', 'python', '/dev-tools/with_database.py', 'python', '-c', $Code)
}

Push-Location -LiteralPath $root
try {
    if ($Stop) {
        Invoke-Compose @('stop')
        Write-Host 'Stopped.'
        return
    }
    $env:STACKNOVA_OFFLINE_MAP = if ($OfflineMap) { 'true' } else { 'false' }
    Write-Host 'Building and starting (the first build takes a few minutes)...'
    Invoke-Compose @('up', '-d', '--build', '--wait', '--wait-timeout', '240')

    Write-Host 'Making sure the demo tour is in place...'
    Invoke-Compose @('exec', '-T', 'backend', 'python', '/dev-tools/with_database.py', 'python', '-m',
        'app.scripts.import_heritage', '--as', 'editor.dev@stacknova.test')
    Invoke-Compose @('exec', '-T', 'backend', 'python', '/dev-tools/with_database.py', 'python', '-m',
        'app.scripts.import_municipal', '--as', 'editor.dev@stacknova.test', '--approver', 'approver.dev@stacknova.test',
        '--source-dir', '/municipal-sources/2026-11-25')
    Invoke-DevTool "import runpy; runpy.run_path('/dev-tools/single_address_demo.py', run_name='__main__')"

    Write-Host ''
    Write-Host 'Ready at one address:'
    Write-Host '  Visitor site   http://localhost:5180/en   (Albanian: http://localhost:5180/sq)'
    Write-Host '  3D city map    http://localhost:5180/en/map?view=city'
    Write-Host '  Staff sign-in  http://localhost:5180/admin/login'
    Write-Host '  Guided tours   http://localhost:5180/en/tours'
    Write-Host '  Business owners http://localhost:5180/sq/business'
} finally {
    Pop-Location
}

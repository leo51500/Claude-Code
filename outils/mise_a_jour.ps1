param(
    [Parameter(Mandatory = $true)][string]$InstallRoot,
    [Parameter(Mandatory = $true)][string]$StagingRoot,
    [Parameter(Mandatory = $true)][string]$TemporaryRoot,
    [Parameter(Mandatory = $true)][int]$StatusPid,
    [Parameter(Mandatory = $true)][string]$ReadyMarker,
    [Parameter(Mandatory = $true)][string]$CompleteMarker,
    [Parameter(Mandatory = $true)][int]$ParentPid,
    [Parameter(Mandatory = $true)][string]$PythonExe
)

$ErrorActionPreference = "Stop"
$log = Join-Path $env:LOCALAPPDATA "CompagnonFranceStudentIA\mises_a_jour.log"

try {
    Wait-Process -Id $ParentPid -ErrorAction SilentlyContinue
    # connecteur.exe s'arrete juste apres le compagnon : tant qu'il tourne, il ne peut pas etre remplace.
    $engine = Join-Path $InstallRoot "connecteur.exe"
    Get-Process -Name connecteur -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $engine } |
        Wait-Process -Timeout 20 -ErrorAction SilentlyContinue
    $env:COMPAGNON_PERSO = $null
    $deadline = (Get-Date).AddSeconds(20)
    while (-not (Test-Path -LiteralPath $ReadyMarker) -and (Get-Date) -lt $deadline) {
        if (-not (Get-Process -Id $StatusPid -ErrorAction SilentlyContinue)) {
            break
        }
        Start-Sleep -Milliseconds 100
    }
    Get-ChildItem -LiteralPath $StagingRoot -Force | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination $InstallRoot -Recurse -Force
    }
    New-Item -ItemType File -Path $CompleteMarker -Force | Out-Null
    Wait-Process -Id $StatusPid -Timeout 20 -ErrorAction SilentlyContinue
    $launcher = Join-Path $InstallRoot "lanceur.pyw"
    Start-Process -FilePath $PythonExe -ArgumentList ('"' + $launcher + '"') -WorkingDirectory $InstallRoot
    Add-Content -LiteralPath $log -Value ("{0} Mise à jour appliquée." -f (Get-Date -Format o))
} catch {
    Add-Content -LiteralPath $log -Value ("{0} Échec de mise à jour : {1}" -f (Get-Date -Format o), $_)
} finally {
    if (-not (Test-Path -LiteralPath $CompleteMarker)) {
        New-Item -ItemType File -Path $CompleteMarker -Force | Out-Null
    }
    Wait-Process -Id $StatusPid -Timeout 15 -ErrorAction SilentlyContinue
    if (Test-Path $TemporaryRoot) {
        Remove-Item -LiteralPath $TemporaryRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

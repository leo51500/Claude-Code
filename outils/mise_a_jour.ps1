param(
    [Parameter(Mandatory = $true)][string]$InstallRoot,
    [Parameter(Mandatory = $true)][string]$StagingRoot,
    [Parameter(Mandatory = $true)][string]$TemporaryRoot,
    [Parameter(Mandatory = $true)][int]$ParentPid,
    [Parameter(Mandatory = $true)][string]$PythonExe
)

$ErrorActionPreference = "Stop"
$log = Join-Path $env:LOCALAPPDATA "CompagnonFranceStudentIA\mises_a_jour.log"

try {
    Wait-Process -Id $ParentPid -ErrorAction SilentlyContinue
    Get-ChildItem -LiteralPath $StagingRoot -Force | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination $InstallRoot -Recurse -Force
    }
    $launcher = Join-Path $InstallRoot "lanceur.pyw"
    Start-Process -FilePath $PythonExe -ArgumentList ('"' + $launcher + '"') -WorkingDirectory $InstallRoot
    Add-Content -LiteralPath $log -Value ("{0} Mise à jour appliquée." -f (Get-Date -Format o))
} catch {
    Add-Content -LiteralPath $log -Value ("{0} Échec de mise à jour : {1}" -f (Get-Date -Format o), $_)
} finally {
    if (Test-Path $TemporaryRoot) {
        Remove-Item -LiteralPath $TemporaryRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

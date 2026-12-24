$ErrorActionPreference = "Stop"

$owner = "leo51500"
$repository = "Compagnon-France-Student-IA-Non-Officiel"
$assetName = "CompagnonFranceStudentIA.zip"
$installRoot = Join-Path $env:LOCALAPPDATA "Programs\CompagnonFranceStudentIA"
$runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$runName = "CompagnonFranceStudentIA"
$temporaryRoot = Join-Path $env:TEMP ("CompagnonFranceStudentIA-" + [guid]::NewGuid())

try {
    $pythonLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($pythonLauncher) {
        $pythonCommand = $pythonLauncher.Source
        $pythonArguments = @("-3")
    } else {
        $pythonLauncher = Get-Command python.exe -ErrorAction SilentlyContinue
        if (-not $pythonLauncher) {
            throw "Python 3 est requis. Installez-le depuis https://www.python.org/downloads/ puis relancez l'installation."
        }
        $pythonCommand = $pythonLauncher.Source
        $pythonArguments = @()
    }

    $pythonPath = (& $pythonCommand @pythonArguments -c "import sys; print(sys.executable)").Trim()
    if ($LASTEXITCODE -ne 0 -or -not $pythonPath) {
        throw "Python 3 est introuvable. Installez Python 3 puis relancez l'installation."
    }
    & $pythonCommand @pythonArguments -c "import tkinter"
    if ($LASTEXITCODE -ne 0) {
        throw "Tkinter est absent de cette installation de Python. Réinstallez Python depuis python.org en incluant Tcl/Tk."
    }

    Write-Host "Installation de la dépendance..."
    & $pythonCommand @pythonArguments -m pip install --user --upgrade uiautomation
    if ($LASTEXITCODE -ne 0) {
        throw "L'installation de la dépendance uiautomation a échoué."
    }

    $pythonw = Join-Path (Split-Path $pythonPath) "pythonw.exe"
    if (-not (Test-Path $pythonw)) {
        throw "pythonw.exe est introuvable à côté de Python : $pythonw"
    }

    Write-Host "Téléchargement de la dernière version publiée..."
    $headers = @{ "User-Agent" = "CompagnonFranceStudentIA-Installer" }
    $releaseUrl = "https://api.github.com/repos/$owner/$repository/releases/latest"
    $release = Invoke-RestMethod -Uri $releaseUrl -Headers $headers
    $asset = $release.assets | Where-Object { $_.name -eq $assetName } | Select-Object -First 1
    if (-not $asset) {
        throw "La dernière version GitHub ne contient pas $assetName. Vérifiez la publication de la release."
    }

    New-Item -ItemType Directory -Path $temporaryRoot -Force | Out-Null
    $archive = Join-Path $temporaryRoot $assetName
    Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $archive -Headers $headers
    $stagingRoot = Join-Path $temporaryRoot "package"
    Expand-Archive -LiteralPath $archive -DestinationPath $stagingRoot -Force
    if (-not (Test-Path (Join-Path $stagingRoot "lanceur.pyw")) -or
        -not (Test-Path (Join-Path $stagingRoot "VERSION"))) {
        throw "L'archive téléchargée ne contient pas les fichiers attendus."
    }

    New-Item -ItemType Directory -Path $installRoot -Force | Out-Null
    Copy-Item -Path (Join-Path $stagingRoot "*") -Destination $installRoot -Recurse -Force
    Set-Content -LiteralPath (Join-Path $installRoot ".installed") -Value "github-release" -Encoding ascii

    $launcher = Join-Path $installRoot "lanceur.pyw"
    $shell = New-Object -ComObject WScript.Shell
    $startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
    $shortcutPaths = @(
        (Join-Path $startMenu "Compagnon IA.lnk"),
        (Join-Path ([Environment]::GetFolderPath("Desktop")) "Compagnon IA.lnk")
    )
    foreach ($shortcutPath in $shortcutPaths) {
        $shortcut = $shell.CreateShortcut($shortcutPath)
        $shortcut.TargetPath = $pythonw
        $shortcut.Arguments = '"' + $launcher + '"'
        $shortcut.WorkingDirectory = $installRoot
        $shortcut.Description = "Compagnon de bureau France Student IA"
        $shortcut.Save()
    }

    New-Item -Path $runKey -Force | Out-Null
    Set-ItemProperty -Path $runKey -Name $runName -Value ('"{0}" "{1}"' -f $pythonw, $launcher)
    Write-Host "Installation terminée. Le compagnon est dans le menu Démarrer et démarrera avec Windows."
} catch {
    Write-Error $_
    exit 1
} finally {
    if (Test-Path $temporaryRoot) {
        Remove-Item -LiteralPath $temporaryRoot -Recurse -Force
    }
}

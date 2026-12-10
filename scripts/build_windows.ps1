# Build a portable Windows onedir bundle: dist/PDFForge/PDFForge.exe
#
# Runtime deps actually used by the app (see app/ features/ pdf/ imports):
#   - PySide6: QtCore / QtGui / QtWidgets (+ shiboken6)
#   - PyMuPDF (fitz)
#   - Pillow (PIL) — images-to-pdf EXIF transpose + PNG/JPEG codecs
#
# Intentionally avoids --collect-all PySide6 (would pull WebEngine/3D/QML/…).
# Only ship the Qt plugins this Widgets UI needs; exclude every other Qt binding.
$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$pyinstaller = Join-Path $Root ".venv\Scripts\pyinstaller.exe"
if (-not (Test-Path $pyinstaller)) {
    throw "PyInstaller not found at $pyinstaller. Create .venv and pip install -r requirements.txt first."
}

$entry = Join-Path $Root "main.py"
if (-not (Test-Path $entry)) {
    throw "Entry script not found: $entry"
}

$pyside = & (Join-Path $Root ".venv\Scripts\python.exe") -c "import PySide6, pathlib; print(pathlib.Path(PySide6.__file__).parent)"
$pyside = $pyside.Trim()
if (-not (Test-Path $pyside)) {
    throw "PySide6 package not found"
}

$extraArgs = @()

$icon = Join-Path $Root "assets\app.ico"
if (Test-Path $icon) {
    $extraArgs += @("--icon", $icon)
    $extraArgs += @("--add-data", "$icon;assets")
}

# Only the Qt plugins this app needs (windowing / style / ico+jpeg+gif icons).
$pluginMap = @{
    "platforms\qwindows.dll" = "PySide6/plugins/platforms"
    "styles\qmodernwindowsstyle.dll" = "PySide6/plugins/styles"
    "imageformats\qico.dll" = "PySide6/plugins/imageformats"
    "imageformats\qjpeg.dll" = "PySide6/plugins/imageformats"
    "imageformats\qgif.dll" = "PySide6/plugins/imageformats"
}
foreach ($rel in $pluginMap.Keys) {
    $src = Join-Path $pyside "plugins\$rel"
    if (Test-Path $src) {
        $extraArgs += @("--add-binary", "$src;$($pluginMap[$rel])")
    } else {
        Write-Warning "Missing plugin: $src"
    }
}

# Keep: QtCore / QtGui / QtWidgets. Exclude all other PySide6.Qt* bindings so their
# hooks do not collect WebEngine, Multimedia, QML, 3D, Charts, … binaries.
$excludeQtModules = @(
    "Qt3DAnimation", "Qt3DCore", "Qt3DExtras", "Qt3DInput", "Qt3DLogic", "Qt3DRender",
    "QtAxContainer",
    "QtBluetooth",
    "QtCanvasPainter",
    "QtCharts",
    "QtConcurrent",
    "QtDBus",
    "QtDataVisualization",
    "QtDesigner",
    "QtGraphs", "QtGraphsWidgets",
    "QtHelp",
    "QtHttpServer",
    "QtLocation",
    "QtMultimedia", "QtMultimediaWidgets",
    "QtNetwork", "QtNetworkAuth",
    "QtNfc",
    "QtOpenGL", "QtOpenGLWidgets",
    "QtPdf", "QtPdfWidgets",
    "QtPositioning",
    "QtPrintSupport",
    "QtQml",
    "QtQuick", "QtQuick3D", "QtQuickControls2", "QtQuickTest", "QtQuickWidgets",
    "QtRemoteObjects",
    "QtScxml",
    "QtSensors",
    "QtSerialBus", "QtSerialPort",
    "QtSpatialAudio",
    "QtSql",
    "QtStateMachine",
    "QtSvg", "QtSvgWidgets",
    "QtTest",
    "QtTextToSpeech",
    "QtUiTools",
    "QtWebChannel",
    "QtWebEngineCore", "QtWebEngineQuick", "QtWebEngineWidgets",
    "QtWebSockets",
    "QtWebView",
    "QtXml"
)
$excludeArgs = foreach ($m in $excludeQtModules) { @("--exclude-module", "PySide6.$m") }

& $pyinstaller `
    --noconfirm `
    --clean `
    --noconsole `
    --windowed `
    --onedir `
    --name PDFForge `
    --paths $Root `
    --hidden-import PySide6.QtCore `
    --hidden-import PySide6.QtGui `
    --hidden-import PySide6.QtWidgets `
    --hidden-import shiboken6 `
    --hidden-import fitz `
    --hidden-import pymupdf `
    --collect-binaries pymupdf `
    --collect-data pymupdf `
    --hidden-import PIL `
    --hidden-import PIL.Image `
    --hidden-import PIL.ImageOps `
    --hidden-import PIL.ExifTags `
    --hidden-import PIL.JpegImagePlugin `
    --hidden-import PIL.PngImagePlugin `
    --exclude-module PIL.AvifImagePlugin `
    --exclude-module PIL.WebPImagePlugin `
    --exclude-module PIL.TiffImagePlugin `
    --exclude-module PIL.GifImagePlugin `
    --exclude-module PIL.BmpImagePlugin `
    --collect-binaries PIL `
    --hidden-import app `
    --hidden-import features `
    --hidden-import pdf `
    --hidden-import fs `
    --hidden-import jobs `
    --hidden-import ui `
    @excludeArgs `
    @extraArgs `
    $entry

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$bundleDir = Join-Path $Root "dist\PDFForge"
$exe = Join-Path $bundleDir "PDFForge.exe"
if (-not (Test-Path $exe)) {
    throw "Expected executable not found: $exe"
}

# Post-build prune: PyInstaller / collect-* still pulls runtime-unused bulk.
$keepQtDll = @{
    "Qt6Core.dll" = $true
    "Qt6Gui.dll" = $true
    "Qt6Widgets.dll" = $true
}
$keepQtPyd = @{
    "QtCore.pyd" = $true
    "QtGui.pyd" = $true
    "QtWidgets.pyd" = $true
}
# Only the plugins we explicitly ship (see $pluginMap above).
$keepPlatformPlugins = @{ "qwindows.dll" = $true }
$keepImageformatPlugins = @{
    "qico.dll" = $true
    "qjpeg.dll" = $true
    "qgif.dll" = $true
}
$keepStylePlugins = @{ "qmodernwindowsstyle.dll" = $true }

$removed = 0
$removedBytes = [int64]0
function Remove-PrunedFile([System.IO.FileInfo]$file) {
    $script:removedBytes += $file.Length
    Remove-Item $file.FullName -Force
    $script:removed += 1
}

Get-ChildItem $bundleDir -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object {
    $name = $_.Name
    $full = $_.FullName
    $drop = $false

    # Qt software OpenGL (~20MB) — Widgets desktop UI does not need it.
    if ($name -eq "opengl32sw.dll") {
        $drop = $true
    }
    elseif ($name -like "Qt6*.dll" -and -not $keepQtDll.ContainsKey($name)) {
        $drop = $true
    }
    elseif ($name -like "Qt*.pyd" -and $name.StartsWith("Qt") -and -not $keepQtPyd.ContainsKey($name)) {
        $drop = $true
    }
    elseif ($name -match '^Qt(WebEngine|3D|Quick|Qml|Multimedia|Charts|Pdf)') {
        $drop = $true
    }
    elseif ($full -match '\\plugins\\platforms\\' -and -not $keepPlatformPlugins.ContainsKey($name)) {
        $drop = $true
    }
    elseif ($full -match '\\plugins\\imageformats\\' -and -not $keepImageformatPlugins.ContainsKey($name)) {
        $drop = $true
    }
    elseif ($full -match '\\plugins\\styles\\' -and -not $keepStylePlugins.ContainsKey($name)) {
        $drop = $true
    }
    elseif ($full -match '\\plugins\\(generic|iconengines|tls|networkinformation|sqldrivers)\\') {
        $drop = $true
    }
    elseif ($full -match '\\PySide6\\translations\\') {
        $drop = $true
    }
    # PyMuPDF C++ headers / .lib — not needed at runtime
    elseif ($full -match '\\pymupdf\\mupdf-devel\\') {
        $drop = $true
    }
    # Pillow codecs unused by this app (PNG/JPG + EXIF only)
    elseif ($name -match '^_avif\.' -or $name -match '^_webp\.' -or $name -match '^_imagingcms\.' -or $name -match '^_imagingtk\.' -or $name -match '^_imagingmath\.' -or $name -match '^_imagingmorph\.') {
        $drop = $true
    }

    if ($drop) {
        Remove-PrunedFile $_
    }
}

Get-ChildItem $bundleDir -Recurse -Directory -ErrorAction SilentlyContinue |
    Sort-Object { $_.FullName.Length } -Descending |
    ForEach-Object {
        if ((Get-ChildItem $_.FullName -Force -ErrorAction SilentlyContinue | Measure-Object).Count -eq 0) {
            Remove-Item $_.FullName -Force -ErrorAction SilentlyContinue
        }
    }

if ($removed -gt 0) {
    Write-Host ("Pruned {0} unused file(s) (~{1:N1} MB)." -f $removed, ($removedBytes / 1MB))
}

$total = (Get-ChildItem $bundleDir -Recurse -File | Measure-Object Length -Sum).Sum
Write-Host ("Build succeeded: {0}" -f $exe)
Write-Host ("Bundle size: {0:N1} MB" -f ($total / 1MB))

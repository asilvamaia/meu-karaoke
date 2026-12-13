<#
.SYNOPSIS
    Packages the compiled MeuKaraoke PyInstaller bundle into an MSIX package
    ready for upload to the Microsoft Store Partner Center.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File build_scripts\windows\build_msix.ps1
    powershell -ExecutionPolicy Bypass -File build_scripts\windows\build_msix.ps1 -RebuildBundle
#>
param(
    [switch]$RebuildBundle
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
$DistBundle = Join-Path $RepoRoot "dist\MeuKaraoke"
$StagingDir = Join-Path $RepoRoot "build\msix_staging"
$ManifestTemplate = Join-Path $ScriptDir "AppxManifest.xml"
$LogoSource = Join-Path $RepoRoot "pikaraoke\static\images\logo.png"
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) { $PythonExe = "python" }

# Read version from pikaraoke/version.py and normalize to 4-part MSIX format (Major.Minor.Build.Revision)
$VersionFile = Join-Path $RepoRoot "pikaraoke\version.py"
$Match = Select-String -Path $VersionFile -Pattern '__version__\s*=\s*"([^"]+)"'
if (-not $Match) { throw "Could not find __version__ in $VersionFile" }
$RawVersion = $Match.Matches[0].Groups[1].Value.Trim()
$NumericParts = @($RawVersion -replace '[^0-9.]', '' | ForEach-Object { $_.Split('.') } | Where-Object { $_ -ne '' })
while ($NumericParts.Count -lt 4) { $NumericParts += '0' }
$MsixVersion = ($NumericParts[0..3] -join '.')

Write-Host "=== Meu Karaoke MSIX Build (Microsoft Store) ==="
Write-Host "App version:  $RawVersion"
Write-Host "MSIX version: $MsixVersion"

# 1. Optionally rebuild the NoConsole PyInstaller bundle first
if ($RebuildBundle -or -not (Test-Path (Join-Path $DistBundle "MeuKaraoke.exe"))) {
    Write-Host "Building NoConsole PyInstaller bundle first..."
    & powershell -ExecutionPolicy Bypass -File (Join-Path $ScriptDir "build_windows.ps1") -NoConsole -SkipInstaller
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed with exit code $LASTEXITCODE" }
}

# 2. Locate makeappx.exe from Windows 10/11 SDK
$MakeAppx = Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\bin" -Recurse -Filter "makeappx.exe" -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -like "*\x64\*" } |
    Sort-Object FullName |
    Select-Object -Last 1 -ExpandProperty FullName
if (-not $MakeAppx) {
    throw "makeappx.exe not found. Install the Windows 10/11 SDK (Desktop C++ / App Certification Kit)."
}
Write-Host "Using makeappx: $MakeAppx"

# 3. Prepare clean staging directory
if (Test-Path $StagingDir) { Remove-Item -Recurse -Force $StagingDir }
New-Item -ItemType Directory -Force -Path $StagingDir | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $StagingDir "Assets") | Out-Null

Write-Host "Copying PyInstaller bundle into staging directory..."
Copy-Item -Path (Join-Path $DistBundle "*") -Destination $StagingDir -Recurse -Force

# 4. Write AppxManifest.xml with normalized version
$ManifestContent = (Get-Content $ManifestTemplate -Raw -Encoding UTF8).Replace("__VERSION__", $MsixVersion)
[System.IO.File]::WriteAllText((Join-Path $StagingDir "AppxManifest.xml"), $ManifestContent, [System.Text.UTF8Encoding]::new($false))

# 5. Generate Store visual assets from logo.png using Pillow
$StoreAssetsOut = Join-Path $RepoRoot "dist\store_assets"
New-Item -ItemType Directory -Force -Path $StoreAssetsOut | Out-Null

$PyGen = @"
from pathlib import Path
from PIL import Image

src = Path(r'$LogoSource')
assets_dir = Path(r'$(Join-Path $StagingDir "Assets")')
store_dir = Path(r'$StoreAssetsOut')
bg = (15, 23, 42, 255)  # #0f172a

logo = Image.open(src).convert('RGBA')

def make_tile(w, h, pad_ratio=0.14):
    canvas = Image.new('RGBA', (w, h), bg)
    avail_w = int(w * (1 - 2 * pad_ratio))
    avail_h = int(h * (1 - 2 * pad_ratio))
    copy = logo.copy()
    copy.thumbnail((avail_w, avail_h), Image.Resampling.LANCZOS)
    x = (w - copy.width) // 2
    y = (h - copy.height) // 2
    canvas.alpha_composite(copy, (x, y))
    return canvas

make_tile(50, 50, 0.08).save(assets_dir / 'StoreLogo.png')
make_tile(44, 44, 0.08).save(assets_dir / 'Square44x44Logo.png')
make_tile(150, 150, 0.12).save(assets_dir / 'Square150x150Logo.png')
make_tile(310, 150, 0.12).save(assets_dir / 'Wide310x150Logo.png')
make_tile(300, 300, 0.10).save(store_dir / 'StoreLogo_300x300.png')
print('Generated MSIX visual assets successfully.')
"@

& $PythonExe -c $PyGen
if ($LASTEXITCODE -ne 0) { throw "Failed to generate MSIX visual assets." }

# 6. Pack unsigned .msix (Microsoft Store signs it automatically during certification)
$OutMsix = Join-Path $RepoRoot "dist\MeuKaraoke-$MsixVersion-x64.msix"
Write-Host "Packing MSIX -> $OutMsix"
& $MakeAppx pack /d $StagingDir /p $OutMsix /o
if ($LASTEXITCODE -ne 0) { throw "makeappx pack failed with exit code $LASTEXITCODE" }

$SizeMB = [Math]::Round((Get-Item $OutMsix).Length / 1MB, 2)
Write-Host ""
Write-Host "--------------------------------------------------------"
Write-Host "MSIX package ready for Microsoft Store upload!"
Write-Host "Package:     $OutMsix ($SizeMB MB)"
Write-Host "Store Icon:  $(Join-Path $StoreAssetsOut 'StoreLogo_300x300.png')"
Write-Host "--------------------------------------------------------"

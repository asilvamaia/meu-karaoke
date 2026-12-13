Param(
    [string]$Version = "",
    [switch]$SkipInstaller = $false,
    [switch]$RefreshBinaries = $false,
    [switch]$NoConsole = $false
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

Write-Host "=== Meu Karaoke Windows Standalone Build ===" -ForegroundColor Cyan

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$venvDir = Join-Path $repoRoot ".venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"
$venvPyInstaller = Join-Path $venvDir "Scripts\pyinstaller.exe"
$specPath = Join-Path $PSScriptRoot "pikaraoke.spec"
$issPath = Join-Path $PSScriptRoot "pikaraoke_standalone.iss"
$vendorBinDir = Join-Path $PSScriptRoot "vendor_bin"
$distAppDir = Join-Path $repoRoot "dist\MeuKaraoke"
$distBinDir = Join-Path $distAppDir "bin"

# 1. Resolve version
if (!$Version) {
    $versionFile = Join-Path $repoRoot "pikaraoke\version.py"
    $match = Select-String -Path $versionFile -Pattern '__version__\s*=\s*"([^"]+)"'
    if (!$match) { throw "Could not read __version__ from $versionFile" }
    $Version = $match.Matches[0].Groups[1].Value
}
Write-Host "Target version: $Version" -ForegroundColor Yellow

# 2. Ensure clean virtual environment with dependencies + PyInstaller
if (!(Test-Path $venvPython)) {
    Write-Host "Creating virtual environment at $venvDir..." -ForegroundColor Yellow
    python -m venv $venvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create venv" }
}
if (!(Test-Path $venvPyInstaller)) {
    Write-Host "Installing PiKaraoke and PyInstaller into venv..." -ForegroundColor Yellow
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -e $repoRoot pyinstaller
    if ($LASTEXITCODE -ne 0) { throw "Failed to install dependencies" }
}

# 3. Pre-compile translations (.po -> .mo)
Write-Host "Compiling Babel translations..." -ForegroundColor Yellow
$translationsDir = Join-Path $repoRoot "pikaraoke\translations"
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $venvPython -m babel.messages.frontend compile -f -d $translationsDir
$babelExit = $LASTEXITCODE
$ErrorActionPreference = $prevEap
if ($babelExit -ne 0) { throw "Failed to compile translations (exit code $babelExit)" }

# 4. Stage standalone Windows binaries (ffmpeg, ffprobe, deno, yt-dlp)
New-Item -ItemType Directory -Force -Path $vendorBinDir | Out-Null
$headers = @{ "User-Agent" = "PiKaraoke-Builder/$Version"; "Accept" = "application/vnd.github+json" }

function Ensure-FFmpeg {
    $dstFfmpeg = Join-Path $vendorBinDir "ffmpeg.exe"
    $dstFfprobe = Join-Path $vendorBinDir "ffprobe.exe"
    if (!$RefreshBinaries -and (Test-Path $dstFfmpeg) -and (Test-Path $dstFfprobe)) {
        Write-Host "Using cached ffmpeg.exe and ffprobe.exe" -ForegroundColor Green
        return
    }

    # Prefer local ffmpeg if it already includes librubberband + ffprobe
    $localFfmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
    if ($localFfmpeg -and !$RefreshBinaries) {
        $localDir = Split-Path $localFfmpeg -Parent
        $localFfprobe = Join-Path $localDir "ffprobe.exe"
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $filterOut = & $localFfmpeg -hide_banner -filters 2>&1
        $ErrorActionPreference = $prevEap
        $hasRubberband = ($filterOut | Select-String "rubberband").Count -gt 0
        if ($hasRubberband -and (Test-Path $localFfprobe)) {
            Write-Host "Copying local FFmpeg (with librubberband) from $localDir..." -ForegroundColor Yellow
            Copy-Item $localFfmpeg $dstFfmpeg -Force
            Copy-Item $localFfprobe $dstFfprobe -Force
            return
        }
    }

    Write-Host "Downloading latest FFmpeg full build (with librubberband) from GitHub..." -ForegroundColor Yellow
    $rel = Invoke-RestMethod -Uri "https://api.github.com/repos/GyanD/codexffmpeg/releases/latest" -Headers $headers
    $asset = $rel.assets | Where-Object { $_.name -like "*-full_build.zip" } | Select-Object -First 1
    if (!$asset) { throw "Could not find FFmpeg full_build.zip asset in latest release" }

    $tmpZip = Join-Path $env:TEMP "pikaraoke_ffmpeg_build.zip"
    $tmpExtract = Join-Path $env:TEMP "pikaraoke_ffmpeg_extract"
    if (Test-Path $tmpExtract) { Remove-Item $tmpExtract -Recurse -Force }
    Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $tmpZip -Headers $headers
    Expand-Archive -Path $tmpZip -DestinationPath $tmpExtract -Force
    $ffBin = Get-ChildItem -Path $tmpExtract -Recurse -Filter "ffmpeg.exe" | Select-Object -First 1
    $fpBin = Get-ChildItem -Path $tmpExtract -Recurse -Filter "ffprobe.exe" | Select-Object -First 1
    if (!$ffBin -or !$fpBin) { throw "ffmpeg.exe or ffprobe.exe not found in archive" }
    Copy-Item $ffBin.FullName $dstFfmpeg -Force
    Copy-Item $fpBin.FullName $dstFfprobe -Force
    Remove-Item $tmpZip -Force -ErrorAction SilentlyContinue
    Remove-Item $tmpExtract -Recurse -Force -ErrorAction SilentlyContinue
}

function Ensure-Deno {
    $dstDeno = Join-Path $vendorBinDir "deno.exe"
    if (!$RefreshBinaries -and (Test-Path $dstDeno)) {
        Write-Host "Using cached deno.exe" -ForegroundColor Green
        return
    }
    Write-Host "Downloading latest Deno Windows x64 binary from GitHub..." -ForegroundColor Yellow
    $rel = Invoke-RestMethod -Uri "https://api.github.com/repos/denoland/deno/releases/latest" -Headers $headers
    $asset = $rel.assets | Where-Object { $_.name -eq "deno-x86_64-pc-windows-msvc.zip" } | Select-Object -First 1
    if (!$asset) { throw "Could not find deno-x86_64-pc-windows-msvc.zip asset" }

    $tmpZip = Join-Path $env:TEMP "pikaraoke_deno_build.zip"
    $tmpExtract = Join-Path $env:TEMP "pikaraoke_deno_extract"
    if (Test-Path $tmpExtract) { Remove-Item $tmpExtract -Recurse -Force }
    Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $tmpZip -Headers $headers
    Expand-Archive -Path $tmpZip -DestinationPath $tmpExtract -Force
    $denoBin = Get-ChildItem -Path $tmpExtract -Recurse -Filter "deno.exe" | Select-Object -First 1
    if (!$denoBin) { throw "deno.exe not found in archive" }
    Copy-Item $denoBin.FullName $dstDeno -Force
    Remove-Item $tmpZip -Force -ErrorAction SilentlyContinue
    Remove-Item $tmpExtract -Recurse -Force -ErrorAction SilentlyContinue
}

function Ensure-YtDlp {
    $dstYtDlp = Join-Path $vendorBinDir "yt-dlp.exe"
    if (!$RefreshBinaries -and (Test-Path $dstYtDlp)) {
        Write-Host "Using cached yt-dlp.exe" -ForegroundColor Green
        return
    }
    Write-Host "Downloading latest yt-dlp.exe from GitHub..." -ForegroundColor Yellow
    $baseUrl = "https://github.com/yt-dlp/yt-dlp/releases/latest/download"
    $sumsResp = Invoke-WebRequest -UseBasicParsing -Uri "$baseUrl/SHA2-256SUMS" -Headers $headers
    $sumsText = if ($sumsResp.Content -is [byte[]]) { [System.Text.Encoding]::UTF8.GetString($sumsResp.Content) } else { [string]$sumsResp.Content }
    $expectedHash = ($sumsText -split "`r?`n" | Where-Object { $_.Trim() -match "\syt-dlp\.exe$" } | Select-Object -First 1) -split "\s+" | Select-Object -First 1
    if (!$expectedHash) { throw "Could not find SHA256 for yt-dlp.exe" }

    $tmpExe = Join-Path $env:TEMP "pikaraoke_ytdlp_build.exe"
    Invoke-WebRequest -UseBasicParsing -Uri "$baseUrl/yt-dlp.exe" -OutFile $tmpExe -Headers $headers
    $actualHash = (Get-FileHash -Path $tmpExe -Algorithm SHA256).Hash.ToLower()
    if ($actualHash -ne $expectedHash.ToLower()) {
        Remove-Item $tmpExe -Force -ErrorAction SilentlyContinue
        throw "yt-dlp.exe checksum mismatch! Expected $expectedHash, got $actualHash"
    }
    Move-Item $tmpExe $dstYtDlp -Force
}

Ensure-FFmpeg
Ensure-Deno
Ensure-YtDlp

# 5. Build standalone executable with PyInstaller
Write-Host "Running PyInstaller..." -ForegroundColor Yellow
$env:MEUKARAOKE_NOCONSOLE = if ($NoConsole) { "1" } else { "0" }
Write-Host "Console mode: $(if ($NoConsole) { 'OFF (Production GUI)' } else { 'ON (Debug Terminal)' })" -ForegroundColor Cyan
Push-Location $repoRoot
try {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $venvPyInstaller --noconfirm --clean $specPath
    $pyiExit = $LASTEXITCODE
    $ErrorActionPreference = $prevEap
    if ($pyiExit -ne 0) { throw "PyInstaller build failed with exit code $pyiExit" }
} finally {
    Pop-Location
}

# 6. Copy bundled binaries into dist/PiKaraoke/bin
Write-Host "Bundling ffmpeg, ffprobe, deno, and yt-dlp into $distBinDir..." -ForegroundColor Yellow
New-Item -ItemType Directory -Force -Path $distBinDir | Out-Null
Copy-Item (Join-Path $vendorBinDir "*.exe") $distBinDir -Force

Write-Host "Standalone executable ready: $(Join-Path $distAppDir 'MeuKaraoke.exe')" -ForegroundColor Green

# 7. Compile Inno Setup installer
if ($SkipInstaller) {
    Write-Host "Skipping Inno Setup compilation (-SkipInstaller)." -ForegroundColor Yellow
    exit 0
}

$iscc = ""
$isccPaths = @(
    (Get-Command iscc -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
)
foreach ($p in $isccPaths) { if ($p -and (Test-Path $p)) { $iscc = $p; break } }

if (!$iscc) {
    Write-Error "Inno Setup compiler (ISCC.exe) not found. Install with: winget install -e --id JRSoftware.InnoSetup"
    exit 1
}

Write-Host "Compiling Inno Setup installer using $iscc..." -ForegroundColor Yellow
$numParts = ([regex]::Matches($Version, '\d+') | ForEach-Object { $_.Value })
while ($numParts.Count -lt 4) { $numParts += "0" }
$numericVersion = ($numParts[0..3] -join ".")
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $iscc "/DAppVersion=$Version" "/DAppNumericVersion=$numericVersion" $issPath
$isccExit = $LASTEXITCODE
$ErrorActionPreference = $prevEap
if ($isccExit -ne 0) { throw "Inno Setup compilation failed with exit code $isccExit" }

$installerOut = Join-Path $repoRoot "dist\MeuKaraoke-$Version-windows-setup.exe"
$manifestOut = Join-Path $repoRoot "dist\update.json"
$manifestObj = [ordered]@{
    version      = $Version
    download_url = "https://SEU-SERVIDOR-OU-GITHUB/MeuKaraoke-$Version-windows-setup.exe"
    release_url  = "https://SEU-SERVIDOR-OU-GITHUB/releases/latest"
    notes        = "Versao $Version do Meu Karaoke"
}
$manifestObj | ConvertTo-Json -Depth 3 | Set-Content -Path $manifestOut -Encoding UTF8

Write-Host "`n--------------------------------------------------------" -ForegroundColor Green
Write-Host "Build complete!" -ForegroundColor Green
Write-Host "Executable: $(Join-Path $distAppDir 'MeuKaraoke.exe')"
Write-Host "Installer:  $installerOut"
Write-Host "Manifest:   $manifestOut"
Write-Host "--------------------------------------------------------"

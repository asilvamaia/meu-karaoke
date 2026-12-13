Param(
    # New version to publish (e.g. "1.0"). Defaults to pikaraoke/version.py.
    [string]$Version = "",
    [string]$Notes = "",
    [string]$Repo = "asilvamaia/meu-karaoke",
    [switch]$SkipBuild = $false,
    [switch]$NoConsole = $false
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$versionFile = Join-Path $repoRoot "pikaraoke\version.py"
$pyprojectFile = Join-Path $repoRoot "pyproject.toml"
$buildScript = Join-Path $PSScriptRoot "build_windows.ps1"

if (!(Get-Command gh -ErrorAction SilentlyContinue)) {
    throw "GitHub CLI (gh) not found. Install it with: winget install GitHub.cli"
}

# 1. Resolve or bump version
$currentMatch = Select-String -Path $versionFile -Pattern '__version__\s*=\s*"([^"]+)"'
if (!$currentMatch) { throw "Could not read __version__ from $versionFile" }
$currentVersion = $currentMatch.Matches[0].Groups[1].Value

if (!$Version) {
    $Version = $currentVersion
} elseif ($Version -ne $currentVersion) {
    Write-Host "Updating version from $currentVersion to $Version..." -ForegroundColor Yellow
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $newVersionText = (Get-Content $versionFile -Raw) -replace '__version__\s*=\s*"[^"]+"', "__version__ = `"$Version`""
    [System.IO.File]::WriteAllText($versionFile, $newVersionText, $utf8NoBom)
    $newPyprojectText = (Get-Content $pyprojectFile -Raw) -replace '(?m)^version\s*=\s*"[^"]+"', "version = `"$Version`""
    [System.IO.File]::WriteAllText($pyprojectFile, $newPyprojectText, $utf8NoBom)
}

$tag = "v$Version"
Write-Host "=== Publishing Meu Karaoke $tag to $Repo ===" -ForegroundColor Cyan

# 2. Build standalone executable & Windows installer
if (!$SkipBuild) {
    $buildArgs = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $buildScript, "-Version", $Version)
    if ($NoConsole) { $buildArgs += "-NoConsole" }
    & powershell @buildArgs
    if ($LASTEXITCODE -ne 0) { throw "Windows build failed with exit code $LASTEXITCODE" }
}

$installerPath = Join-Path $repoRoot "dist\MeuKaraoke-$Version-windows-setup.exe"
if (!(Test-Path $installerPath)) {
    throw "Installer not found at $installerPath"
}

# 3. Commit version bump (if changed) & push branch + tag
Push-Location $repoRoot
try {
    $status = git status --porcelain
    if ($status) {
        git add pikaraoke/version.py pyproject.toml
        git commit -m "chore(release): bump version to $Version" 2>$null
    }
    git push origin master
    if ($LASTEXITCODE -ne 0) { throw "git push failed" }

    # 4. Create or update GitHub Release with the Windows installer attached
    if (!$Notes) {
        $Notes = "Atualizacao do Meu Karaoke versao $Version para Windows.`n`nInclui executavel standalone, FFmpeg (com mudanca de tom), Deno e yt-dlp."
    }

    $notesFile = Join-Path $env:TEMP "meukaraoke_release_notes_$Version.md"
    Set-Content -Path $notesFile -Value $Notes -Encoding UTF8

    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    gh release view $tag --repo $Repo 2>&1 | Out-Null
    $exists = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = $prevEap

    try {
        if ($exists) {
            Write-Host "Release $tag already exists - uploading/replacing installer asset..." -ForegroundColor Yellow
            gh release upload $tag $installerPath --clobber --repo $Repo
        } else {
            Write-Host "Creating GitHub Release $tag..." -ForegroundColor Yellow
            gh release create $tag $installerPath --repo $Repo --title "Meu Karaoke $tag" --notes-file $notesFile --latest
        }
        if ($LASTEXITCODE -ne 0) { throw "gh release command failed" }
    } finally {
        Remove-Item $notesFile -Force -ErrorAction SilentlyContinue
    }
} finally {
    Pop-Location
}

Write-Host "`n--------------------------------------------------------" -ForegroundColor Green
Write-Host "Release $tag published successfully!" -ForegroundColor Green
Write-Host "URL: https://github.com/$Repo/releases/tag/$tag"
Write-Host "--------------------------------------------------------"

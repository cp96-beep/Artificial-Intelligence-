# =====================================================================
#  Local AI Studio - Updater
#  Gets the newest version from your GitHub repo, updates the AI engines
#  and your text models. Turns the internet on only while updating, then
#  restores offline mode if it was on.
# =====================================================================
$ErrorActionPreference = 'Continue'
$Host.UI.RawUI.WindowTitle = 'Local AI Studio - Update'
$Tools = $PSScriptRoot
$Root = Split-Path $Tools -Parent
function Say($t, $c = 'Gray') { Write-Host $t -ForegroundColor $c }

$settingsFile = Join-Path $Root 'settings.json'
$settings = $null
try { $settings = Get-Content $settingsFile -Raw | ConvertFrom-Json } catch {}
$wasOffline = $true
if ($settings -and ($settings.PSObject.Properties.Name -contains 'offline')) { $wasOffline = [bool]$settings.offline }
$repo = $null
if ($settings -and ($settings.PSObject.Properties.Name -contains 'repo_dir')) { $repo = $settings.repo_dir }

Say '  LOCAL AI STUDIO UPDATE' Cyan
Say "  AI home: $Root"
if ($wasOffline) {
    Say '  Offline mode is on - turning internet on for the update (Windows will ask permission)...' Yellow
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Tools 'Network-Mode.ps1') -Mode On -Root $Root -Quiet
}

try {
    # 1. app files from GitHub
    if ($repo -and (Test-Path (Join-Path $repo '.git'))) {
        Say "`n  [1/4] Getting the newest Local AI Studio from GitHub..." White
        & git -C $repo pull --ff-only
        $src = Join-Path $repo 'studio'
        if (Test-Path $src) {
            Copy-Item -Path $src -Destination $Root -Recurse -Force
            foreach ($f in 'Network-Mode.ps1', 'Update-LocalAI.ps1') { Copy-Item (Join-Path $repo "setup\$f") $Tools -Force }
            Say '  [OK] App files updated.' Green
        }
    } else {
        Say "`n  [1/4] App files: your copy was not downloaded with Git, so it can't auto-update." Yellow
        Say '        Download the newest ZIP or installer from your GitHub repo and run it.'
    }

    # 2. Python libraries
    Say "`n  [2/4] Updating Python libraries..." White
    $vpy = Join-Path $Root 'venv\Scripts\python.exe'
    if (Test-Path $vpy) { & $vpy -m pip install --upgrade -r (Join-Path $Root 'studio\requirements.txt') --quiet; Say '  [OK] Studio libraries.' Green }

    # 3. ComfyUI
    $comfy = Join-Path $Root 'ComfyUI'
    if (Test-Path (Join-Path $comfy '.git')) {
        Say "`n  [3/4] Updating ComfyUI (image/video engine)..." White
        & git -C $comfy pull --ff-only
        $cpy = Join-Path $comfy 'venv\Scripts\python.exe'
        if (Test-Path $cpy) { & $cpy -m pip install -r (Join-Path $comfy 'requirements.txt') --quiet }
        Say '  [OK] ComfyUI.' Green
    }

    # 4. Ollama models
    if (Get-Command ollama -ErrorAction SilentlyContinue) {
        Say "`n  [4/4] Updating your text AI models..." White
        $names = (& ollama list) | Select-Object -Skip 1 | ForEach-Object { ($_ -split '\s+')[0] } | Where-Object { $_ -and $_ -notmatch 'cloud' }
        foreach ($n in $names) { Say "    $n"; & ollama pull $n | Out-Null }
        Say '  [OK] Models up to date.' Green
        Say '  (To update the Ollama program itself, open the Ollama app while online.)'
    }
} finally {
    if ($wasOffline) {
        Say "`n  Turning offline mode back on..." Yellow
        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Tools 'Network-Mode.ps1') -Mode Off -Root $Root -Quiet
    }
}
Say "`n  Update finished." Green
Read-Host '  Press Enter to close'

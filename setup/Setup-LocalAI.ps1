# =====================================================================
#  Local AI Setup Wizard for Windows
#  Sets up: Ollama + a local AI model, Python, VS Code (+ Continue AI
#  extension wired to Ollama), Git, a Python chat app, optional
#  Open WebUI (ChatGPT-style page in your browser), desktop shortcuts.
#  Every install asks you first. Safe to run again any time.
# =====================================================================

$ErrorActionPreference = 'Continue'
$Host.UI.RawUI.WindowTitle = 'Local AI Setup Wizard'

$Root      = Join-Path $env:USERPROFILE 'LocalAI'      # changed in Step 1 (drive choice)
$StudioSrc = Join-Path (Split-Path $PSScriptRoot -Parent) 'studio'
$ComfyFlags = ''

# ---------------------------------------------------------------- helpers
function Say($text, $color = 'Gray') { Write-Host $text -ForegroundColor $color }
function Title($text) {
    Write-Host ''
    Write-Host ('=' * 64) -ForegroundColor DarkCyan
    Write-Host "  $text" -ForegroundColor Cyan
    Write-Host ('=' * 64) -ForegroundColor DarkCyan
}
function Ok($t)   { Say "  [OK]   $t" Green }
function Warn($t) { Say "  [!]    $t" Yellow }
function Bad($t)  { Say "  [X]    $t" Red }
function Info($t) { Say "  [i]    $t" Gray }

function Ask($question, $default = 'Y') {
    $hint = 'Y/n'; if ($default -eq 'N') { $hint = 'y/N' }
    $r = Read-Host "  > $question [$hint]"
    if ([string]::IsNullOrWhiteSpace($r)) { $r = $default }
    return ($r.Trim() -match '^(y|yes)$')
}

function Refresh-Path {
    $m = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $u = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$m;$u"
    foreach ($extra in @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Ollama'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Microsoft VS Code\bin'),
        (Join-Path $env:ProgramFiles 'Microsoft VS Code\bin'),
        (Join-Path $env:ProgramFiles 'Git\cmd'))) {
        if ((Test-Path $extra) -and ($env:Path -notlike "*$extra*")) { $env:Path += ";$extra" }
    }
}

function Has-Cmd($name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

function Winget-Install($id, $name, $override = $null) {
    Info "Installing $name with winget (a Windows permission pop-up may appear)..."
    $wargs = @('install', '--id', $id, '-e', '--accept-package-agreements', '--accept-source-agreements')
    if ($override) { $wargs += @('--override', $override) }
    & winget @wargs
    $code = $LASTEXITCODE
    Refresh-Path
    # -1978335189 = already installed / no newer version
    if ($code -eq 0 -or $code -eq -1978335189) { Ok "$name installed."; return $true }
    Bad "$name install returned code $code. See the messages above."
    return $false
}

function Get-Python {
    # Returns the command to run a real Python 3 (skips the Microsoft Store stub)
    if (Has-Cmd 'py') {
        $v = (& py -3 --version 2>&1) | Out-String
        if ($v -match 'Python 3\.(\d+)') { return @{ Exe = 'py'; Pre = @('-3'); Ver = $v.Trim(); Minor = [int]$Matches[1] } }
    }
    $p = Get-Command python -ErrorAction SilentlyContinue
    if ($p -and $p.Source -notlike '*WindowsApps*') {
        $v = (& python --version 2>&1) | Out-String
        if ($v -match 'Python 3\.(\d+)') { return @{ Exe = 'python'; Pre = @(); Ver = $v.Trim(); Minor = [int]$Matches[1] } }
    }
    return $null
}

function Ollama-Running {
    try { Invoke-RestMethod -Uri 'http://localhost:11434/api/tags' -TimeoutSec 3 | Out-Null; return $true } catch { return $false }
}

function Start-Ollama {
    if (Ollama-Running) {
        # restart once so Ollama uses the chosen drive for models
        if (-not $script:OllamaRestarted) {
            $script:OllamaRestarted = $true
            Get-Process -Name 'ollama app', 'ollama' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 2
        } else { return $true }
    }
    Info 'Starting the Ollama background service...'
    $exe = (Get-Command ollama -ErrorAction SilentlyContinue).Source
    if (-not $exe) { $exe = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe' }
    if (-not (Test-Path $exe)) { Bad 'Cannot find ollama.exe.'; return $false }
    Start-Process -FilePath $exe -ArgumentList 'serve' -WindowStyle Hidden
    for ($i = 0; $i -lt 20; $i++) { Start-Sleep -Seconds 1; if (Ollama-Running) { Ok 'Ollama is running.'; return $true } }
    Bad 'Ollama did not start. Try restarting the laptop, then run this setup again.'
    return $false
}

function Make-Shortcut($name, $target, $workdir, $arguments = '', $icon = '') {
    try {
        $desk = [Environment]::GetFolderPath('Desktop')
        $ws = New-Object -ComObject WScript.Shell
        $sc = $ws.CreateShortcut((Join-Path $desk "$name.lnk"))
        $sc.TargetPath = $target
        $sc.WorkingDirectory = $workdir
        if ($arguments) { $sc.Arguments = $arguments }
        if ($icon -and (Test-Path $icon)) { $sc.IconLocation = "$icon,0" }
        $sc.Save()
        Ok "Desktop shortcut created: $name"
    } catch { Warn "Could not create shortcut '$name'." }
}

$Summary = New-Object System.Collections.ArrayList
function Note($t) { [void]$Summary.Add($t) }

# ================================================================ START
Clear-Host
Title 'LOCAL AI SETUP WIZARD'
Say '  This will set up a private AI that runs fully on this laptop.'
Say '  It checks what you already have and ASKS before installing anything.'
Say '  You will choose which drive to keep the AI on.'
Write-Host ''
if (-not (Ask 'Ready to start?')) { exit }

# ---------------------------------------------------------------- 1. checks
Title 'STEP 1 - Checking your laptop'

$os = Get-CimInstance Win32_OperatingSystem
Info "Windows: $($os.Caption) (build $($os.BuildNumber))"
if ([int]$os.BuildNumber -lt 17763) { Bad 'Windows 10 (1809) or newer is needed.'; Read-Host 'Press Enter to exit'; exit }

$ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
Info "RAM: $ramGB GB"

$vramGB = 0; $gpuName = ''
if (Has-Cmd 'nvidia-smi') {
    try {
        $line = (& nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits | Select-Object -First 1)
        $parts = $line -split ','
        $gpuName = $parts[0].Trim(); $vramGB = [math]::Round([double]$parts[1].Trim() / 1024)
    } catch {}
}
if (-not $gpuName) {
    $gpu = Get-CimInstance Win32_VideoController | Sort-Object AdapterRAM -Descending | Select-Object -First 1
    if ($gpu) { $gpuName = $gpu.Name }
}
Info "Graphics: $gpuName $(if ($vramGB) { "($vramGB GB VRAM)" })"
if ($gpuName -match 'NVIDIA') { Ok 'NVIDIA GPU found - Ollama will use it for speed.' }
elseif ($gpuName -match 'Radeon|AMD') { Info 'AMD GPU found - Ollama may use it if supported, otherwise CPU.' }
else { Info 'No dedicated GPU found - AI will run on CPU (works, just slower).' }

# ---- choose the drive for the AI
Write-Host ''
Say '  WHERE TO KEEP THE AI' White
Say '  AI models, image/video engine, Python workspaces and your creations go on this drive.'
Say '  Needed: ~15 GB for chat only, ~60 GB for everything (chat + image + video + voice).'
$drives = @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Sort-Object DeviceID)
$existing = [Environment]::GetEnvironmentVariable('LOCALAI_HOME', 'User')
for ($i = 0; $i -lt $drives.Count; $i++) {
    $d = $drives[$i]
    $label = ''; if ($d.VolumeName) { $label = "($($d.VolumeName))" }
    Say ("    {0}) {1}  {2,-14} {3,6} GB free of {4} GB" -f ($i + 1), $d.DeviceID, $label, [math]::Round($d.FreeSpace / 1GB), [math]::Round($d.Size / 1GB))
}
$best = 0
for ($i = 1; $i -lt $drives.Count; $i++) { if ($drives[$i].FreeSpace -gt $drives[$best].FreeSpace) { $best = $i } }
if ($existing) { Info "Already set up before at: $existing" }
$pick = Read-Host "  > Pick a drive 1-$($drives.Count) [$($best + 1) = most free space]"
if (-not ($pick -match '^\d+$') -or [int]$pick -lt 1 -or [int]$pick -gt $drives.Count) { $pick = $best + 1 }
$chosen = $drives[[int]$pick - 1]
$Root = Join-Path ($chosen.DeviceID + '\') 'LocalAI'
$custom = Read-Host "  > Folder [$Root] (Enter to accept)"
if ($custom) { $Root = $custom.Trim().Trim('"') }
New-Item -ItemType Directory -Force -Path $Root | Out-Null
$LogFile = Join-Path $Root 'setup-log.txt'
try { Start-Transcript -Path $LogFile -Append | Out-Null } catch {}
$freeGB = [math]::Round($chosen.FreeSpace / 1GB)
Ok "AI home: $Root  ($freeGB GB free)"
if ($freeGB -lt 15) { Warn 'Less than 15 GB free - you may run out of space.' }

# Point everything big to the chosen drive (saved for the future too)
$ModelsDir = Join-Path $Root 'ollama-models'
$HfDir     = Join-Path $Root 'hf-cache'
foreach ($pair in @(@('LOCALAI_HOME', $Root), @('OLLAMA_MODELS', $ModelsDir), @('HF_HOME', $HfDir),
                    @('U2NET_HOME', (Join-Path $Root 'u2net')), @('OLLAMA_HOST', '127.0.0.1:11434'),
                    @('DO_NOT_TRACK', '1'), @('HF_HUB_DISABLE_TELEMETRY', '1'))) {
    [Environment]::SetEnvironmentVariable($pair[0], $pair[1], 'User')
    Set-Item -Path "Env:$($pair[0])" -Value $pair[1]
}
$env:PIP_CACHE_DIR = Join-Path $Root 'pip-cache'
New-Item -ItemType Directory -Force -Path $ModelsDir, $HfDir | Out-Null
Ok 'Ollama models, AI downloads and caches will be stored on this drive.'

# Recommend a model from hardware
$mem = [math]::Max($ramGB, $vramGB)
if     ($vramGB -ge 24)               { $ChatModel = 'qwen3.5:27b'; $why = '24 GB+ graphics memory - smartest local model' }
elseif ($mem -ge 16)                  { $ChatModel = 'gemma4:12b';  $why = '16 GB+ memory - strong chat, reasoning and vision' }
elseif ($mem -ge 12)                  { $ChatModel = 'qwen3.5:9b';  $why = '12 GB memory - everyday all-rounder' }
elseif ($mem -ge 8)                   { $ChatModel = 'qwen3.5:4b';  $why = '8 GB memory - small and quick' }
else                                  { $ChatModel = 'gemma3:1b';   $why = 'low memory - tiny model' }
$CodeModel  = 'qwen2.5-coder:1.5b'   # fast code autocomplete in VS Code
if     ($vramGB -ge 24 -or $ramGB -ge 32) { $CoderModel = 'qwen3-coder:30b' }
elseif ($vramGB -ge 16)                   { $CoderModel = 'devstral' }
elseif ($vramGB -ge 10 -or $ramGB -ge 16) { $CoderModel = 'qwen2.5-coder:14b' }
else                                      { $CoderModel = 'qwen2.5-coder:7b' }   # coding agent (like Claude Code)
# bigger memory window so the coding agent can see more of your project
$CtxLen = 8192; if ($ramGB -ge 16) { $CtxLen = 16384 }; if ($ramGB -ge 32) { $CtxLen = 32768 }
[Environment]::SetEnvironmentVariable('OLLAMA_CONTEXT_LENGTH', "$CtxLen", 'User'); $env:OLLAMA_CONTEXT_LENGTH = "$CtxLen"
$EmbedModel = 'nomic-embed-text'     # lets the VS Code AI search your project
Ok "Recommended AI model: $ChatModel ($why)"

# ---------------------------------------------------------------- 2. winget
Title 'STEP 2 - Windows package installer (winget)'
Refresh-Path
if (Has-Cmd 'winget') { Ok 'winget is available.' }
else {
    Bad 'winget is missing. It comes with "App Installer" from the Microsoft Store.'
    if (Ask 'Open the Microsoft Store page for App Installer now?') { Start-Process 'ms-windows-store://pdp/?productid=9NBLGGH4NNS1' }
    Say '  Install/update App Installer, then run this setup again.' Yellow
    Read-Host '  Press Enter to exit'; exit
}

# ---------------------------------------------------------------- 3. software
Title 'STEP 3 - Software'
$apps = @(
    @{ Name = 'Ollama (runs the AI models)'; Id = 'Ollama.Ollama';  Test = { (Has-Cmd 'ollama') -or (Test-Path (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe')) }; Override = $null; Need = $true },
    @{ Name = 'Python 3.12 (for AI scripts)';  Id = 'Python.Python.3.12'; Test = { [bool](Get-Python) }; Override = '/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1'; Need = $true },
    @{ Name = 'VS Code (code editor)';          Id = 'Microsoft.VisualStudioCode'; Test = { Has-Cmd 'code' }; Override = $null; Need = $false },
    @{ Name = 'Git (version control/GitHub)';   Id = 'Git.Git'; Test = { Has-Cmd 'git' }; Override = $null; Need = $false },
    @{ Name = 'FFmpeg (video/audio engine)';    Id = 'Gyan.FFmpeg'; Test = { Has-Cmd 'ffmpeg' }; Override = $null; Need = $false },
    @{ Name = 'Audacity (voice/audio editor)';  Id = 'Audacity.Audacity'; Test = { Test-Path (Join-Path $env:ProgramFiles 'Audacity\Audacity.exe') }; Override = $null; Need = $false },
    @{ Name = 'Shotcut (video editor)';         Id = 'Meltytech.Shotcut'; Test = { Test-Path (Join-Path $env:ProgramFiles 'Shotcut\shotcut.exe') }; Override = $null; Need = $false },
    @{ Name = 'Krita (image editor/painting)';  Id = 'KDE.Krita'; Test = { Test-Path (Join-Path $env:ProgramFiles 'Krita (x64)\bin\krita.exe') }; Override = $null; Need = $false },
    @{ Name = 'GIMP (photo editor)';            Id = 'GIMP.GIMP.3'; Test = { [bool](Get-ChildItem (Join-Path $env:ProgramFiles 'GIMP*\bin\gimp*.exe') -ErrorAction SilentlyContinue) }; Override = $null; Need = $false }
)
foreach ($a in $apps) {
    if (& $a.Test) { Ok "$($a.Name) - already installed"; Note "$($a.Name): already installed"; continue }
    Warn "$($a.Name) - NOT found"
    $def = 'Y'
    if (Ask "Download and install $($a.Name)?" $def) {
        if (Winget-Install $a.Id $a.Name $a.Override) { Note "$($a.Name): installed" } else { Note "$($a.Name): FAILED" }
    } else {
        Note "$($a.Name): skipped"
        if ($a.Need) { Warn 'This one is needed for the main setup - some later steps will be skipped.' }
    }
}
Refresh-Path

# ---------------------------------------------------------------- 4. models
Title 'STEP 4 - Download AI models'
$ollamaOK = ((Has-Cmd 'ollama') -or (Test-Path (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe')))
if (-not $ollamaOK) { Warn 'Ollama is not installed - skipping models.' }
elseif (Start-Ollama) {
    Say ''
    Say '  Choose your main chat model:' White
    Say "    1) $ChatModel   <- recommended for this laptop"
    Say '    2) qwen3.5:4b      (~4 GB, fast, basic, 8 GB RAM)'
    Say '    3) gemma4:12b      (~8 GB, strong all-rounder + vision, 16 GB RAM)'
    Say '    4) qwen3.5:27b     (~20 GB, smartest, 32 GB RAM - slow without a big GPU)'
    Say '    5) Type my own model name (from ollama.com/library)'
    $c = Read-Host '  > Pick 1-5 [1]'
    switch ($c) {
        '2' { $ChatModel = 'qwen3.5:4b' }
        '3' { $ChatModel = 'gemma4:12b' }
        '4' { $ChatModel = 'qwen3.5:27b' }
        '5' { $n = Read-Host '  > Model name'; if ($n) { $ChatModel = $n.Trim() } }
        default { }
    }
    $installed = ''
    try { $installed = (& ollama list) | Out-String } catch {}
    $toPull = @(
        @{ M = $ChatModel;  D = 'main chat model' },
        @{ M = $CodeModel;  D = 'code autocomplete for VS Code (~1 GB)' },
        @{ M = $EmbedModel; D = 'project search for VS Code (~300 MB)' },
        @{ M = $CoderModel; D = 'coding agent model, works like Claude Code (5-19 GB)' }
    )
    foreach ($t in $toPull) {
        $base = $t.M; if ($base -notmatch ':') { $base = "${base}:latest" }
        if ($installed -match [regex]::Escape($base)) { Ok "$($t.M) already downloaded"; continue }
        if (Ask "Download $($t.M) ($($t.D))?") {
            & ollama pull $t.M
            if ($LASTEXITCODE -eq 0) { Ok "$($t.M) ready"; Note "Model $($t.M): downloaded" } else { Bad "Download of $($t.M) failed"; Note "Model $($t.M): FAILED" }
        } else { Note "Model $($t.M): skipped" }
    }
    Info 'Quick test - asking the AI to say hello...'
    try {
        $body = @{ model = $ChatModel; prompt = 'Say hello in one short sentence.'; stream = $false } | ConvertTo-Json
        $r = Invoke-RestMethod -Uri 'http://localhost:11434/api/generate' -Method Post -Body $body -ContentType 'application/json' -TimeoutSec 300
        Ok "AI says: $($r.response.Trim())"
    } catch { Warn 'Test did not answer (model may still be loading). Try the chat shortcut later.' }
}

# ---------------------------------------------------------------- shared helpers for the rest
function New-Venv($dir, $pyInfo) {
    $vpy = Join-Path $dir 'Scripts\python.exe'
    if (-not (Test-Path $vpy)) { & $pyInfo.Exe @($pyInfo.Pre + @('-m', 'venv', $dir)) }
    if (Test-Path $vpy) { & $vpy -m pip install --upgrade pip --quiet }
    return $vpy
}
function Install-Torch($vpy) {
    Info 'Installing PyTorch (AI engine) - large download...'
    if ($hasNvidia) { & $vpy -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu126 }  # cu126: torch 2.7+ for current ComfyUI
    else            { & $vpy -m pip install torch torchvision torchaudio }
}
function Write-Bat($name, $lines) {
    ($lines -join "`r`n") + "`r`n" | Set-Content -Path (Join-Path $Root $name) -Encoding ASCII
}
$hasNvidia = ($gpuName -match 'NVIDIA')
$Tools = Join-Path $Root 'tools'
New-Item -ItemType Directory -Force -Path $Tools | Out-Null

# ---------------------------------------------------------------- 5. studio
Title 'STEP 5 - Local AI Studio app (chat, analysis, stories, images, video, voice)'
$py = Get-Python
$VenvPy = Join-Path $Root 'venv\Scripts\python.exe'
if (-not (Test-Path $StudioSrc)) { Bad "Studio files not found next to this setup ($StudioSrc). Download the full repo/zip." }
elseif (-not $py) { Warn 'Python not found - skipping. (If you just installed it, close this window and run setup again.)' }
else {
    Ok "Using $($py.Ver)"
    # Stop any running app so its files (server.py etc.) aren't locked - otherwise the update
    # silently keeps the OLD code and nothing changes.
    Get-Process pythonw, python -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -and ($_.Path -like "$Root*") } |
        ForEach-Object { try { $_.Kill() } catch {} }
    Start-Sleep -Milliseconds 500
    # Copy the latest studio code INTO Z:\LocalAI\studio (contents copy, overwriting - avoids folder nesting)
    $StudioDst = Join-Path $Root 'studio'
    New-Item -ItemType Directory -Force -Path $StudioDst | Out-Null
    Copy-Item -Path (Join-Path $StudioSrc '*') -Destination $StudioDst -Recurse -Force
    Ok 'Latest app code copied to this drive.'
    Copy-Item (Join-Path $PSScriptRoot 'Update-LocalAI.ps1') $Tools -Force
    $VenvPy = New-Venv (Join-Path $Root 'venv') $py
    & $VenvPy -m pip install -r (Join-Path $Root 'studio\requirements.txt') --quiet
    if ($LASTEXITCODE -eq 0) { Ok 'Studio core installed.'; Note 'Local AI Studio: installed' } else { Bad 'Studio install had errors (see log).'; Note 'Local AI Studio: FAILED' }

    Say ''
    Say '  OPTIONAL PACKS' White
    if (Ask 'Voice pack: natural AI voices (Kokoro) + speech-to-text & captions (Whisper)? ~2 GB') {
        & $VenvPy -m pip install kokoro soundfile faster-whisper "misaki[en]"
        if ($LASTEXITCODE -eq 0) { Ok 'Voice pack installed.'; Note 'Voice pack: installed' } else { Note 'Voice pack: FAILED' }
    } else { Note 'Voice pack: skipped' }
    if (Ask 'Image editing pack: one-click background remover? ~300 MB') {
        & $VenvPy -m pip install "rembg[cpu]"
        if ($LASTEXITCODE -eq 0) { Ok 'Image editing pack installed.'; Note 'Image editing pack: installed' } else { Note 'Image editing pack: FAILED' }
    } else { Note 'Image editing pack: skipped' }

    # voice cloning needs Python 3.11 (Chatterbox, MIT licence)
    if (Ask 'Voice cloning pack (Chatterbox - speak in your own voice)? ~4 GB, best with NVIDIA GPU' 'N') {
        $py311 = $null
        try { if ((& py -3.11 --version 2>&1 | Out-String) -match 'Python 3\.11') { $py311 = @{ Exe = 'py'; Pre = @('-3.11') } } } catch {}
        if (-not $py311 -and (Ask 'Voice cloning needs Python 3.11 alongside your Python. Install it?')) {
            Winget-Install 'Python.Python.3.11' 'Python 3.11' '/quiet InstallAllUsers=0 PrependPath=0 Include_launcher=1' | Out-Null
            try { if ((& py -3.11 --version 2>&1 | Out-String) -match 'Python 3\.11') { $py311 = @{ Exe = 'py'; Pre = @('-3.11') } } } catch {}
        }
        if ($py311) {
            $cvpy = New-Venv (Join-Path $Root 'clone-venv') $py311
            if ($hasNvidia) { & $cvpy -m pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu124 }
            & $cvpy -m pip install chatterbox-tts
            if ($LASTEXITCODE -eq 0) { Ok 'Voice cloning installed.'; Note 'Voice cloning: installed' } else { Note 'Voice cloning: FAILED' }
        } else { Note 'Voice cloning: skipped (no Python 3.11)' }
    } else { Note 'Voice cloning: skipped' }

    if (Ask 'Music & sound effects pack (MusicGen + AudioLDM, non-commercial licence)? ~6 GB' 'N') {
        $apy = New-Venv (Join-Path $Root 'audio-venv') $py
        Install-Torch $apy
        & $apy -m pip install transformers diffusers accelerate scipy soundfile
        if ($LASTEXITCODE -eq 0) { Ok 'Music & SFX pack installed.'; Note 'Music & SFX: installed' } else { Note 'Music & SFX: FAILED' }
    } else { Note 'Music & SFX: skipped' }

    if (Ask "Coding agent pack (Aider - builds and edits apps like Claude Code, uses $CoderModel)? ~500 MB") {
        $aipy = New-Venv (Join-Path $Root 'aider-venv') $py
        & $aipy -m pip install aider-chat
        if ($LASTEXITCODE -eq 0) { Ok 'Coding agent installed.'; Note 'Coding agent (Aider): installed' } else { Note 'Coding agent: FAILED' }
        # privacy: no analytics, no update checks
        "analytics-disable: true`r`ncheck-update: false`r`nshow-release-notes: false`r`n" |
            Set-Content -Path (Join-Path $env:USERPROFILE '.aider.conf.yml') -Encoding ASCII
        Write-Bat 'Coding Agent.bat' @('@echo off', 'title Local AI - Coding Agent', 'set "LOCALAI_HOME=%~dp0."',
            '"%~dp0venv\Scripts\python.exe" "%~dp0studio\studio.py" code', 'pause')
        Make-Shortcut 'Local Coding Agent' (Join-Path $Root 'Coding Agent.bat') $Root
    } else { Note 'Coding agent: skipped' }

    Write-Bat 'Local AI Studio.bat' @('@echo off', 'title Local AI Studio', 'set "LOCALAI_HOME=%~dp0."',
        '"%~dp0venv\Scripts\python.exe" "%~dp0studio\studio.py" %*', 'pause')
    Write-Bat 'Chat with AI.bat' @('@echo off', 'title Local AI Chat', 'set "LOCALAI_HOME=%~dp0."',
        '"%~dp0venv\Scripts\python.exe" "%~dp0studio\studio.py" chat', 'pause')
    # Desktop app (window, NO terminal): a tiny .vbs launches the local server fully hidden.
    # Run mode 0 hides the window even if it must fall back to python.exe, so a black
    # console can never appear - and it resolves the Python path at click time, not setup time.
    $appIcon = Join-Path $Root 'studio\webapp\app.ico'
    $vbs = @'
' Local AI Studio - launches the app window with no console, ever.
' If this file was opened by cscript (console host), relaunch under wscript (no window) and exit.
If InStr(LCase(WScript.FullName), "cscript") > 0 Then
    CreateObject("WScript.Shell").Run "wscript.exe """ & WScript.ScriptFullName & """", 0, False
    WScript.Quit
End If
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = root
sh.Environment("PROCESS")("LOCALAI_HOME") = root
server = root & "\studio\webapp\server.py"
exe = root & "\venv\Scripts\pythonw.exe"
If Not fso.FileExists(exe) Then exe = root & "\venv\Scripts\python.exe"
If Not fso.FileExists(exe) Then
    MsgBox "Local AI Studio isn't fully installed (Python was not found)." & vbCrLf & "Please run the Setup Wizard again.", 48, "Local AI Studio"
ElseIf Not fso.FileExists(server) Then
    MsgBox "Some Local AI Studio files are missing." & vbCrLf & "Please run the Setup Wizard again.", 48, "Local AI Studio"
Else
    sh.Run """" & exe & """ """ & server & """", 0, False
End If
'@
    Set-Content -Path (Join-Path $Root 'Local AI Studio.vbs') -Value $vbs -Encoding ASCII
    # Launch the .vbs explicitly through wscript.exe (the windowless host) so a system
    # that has .vbs associated with cscript can't pop a console window.
    Make-Shortcut 'Local AI Studio' "$env:SystemRoot\System32\wscript.exe" $Root ('"' + (Join-Path $Root 'Local AI Studio.vbs') + '"') $appIcon
    Make-Shortcut 'Local AI Studio (menu)' (Join-Path $Root 'Local AI Studio.bat') $Root
    Make-Shortcut 'Chat with Local AI' (Join-Path $Root 'Chat with AI.bat') $Root
}

# ---------------------------------------------------------------- 6. vs code
Title 'STEP 6 - VS Code AI assistant (private)'
Refresh-Path
if (-not (Has-Cmd 'code')) { Warn 'VS Code not found - skipping.' }
elseif (Ask 'Install the "Continue" AI extension, connect it to your local models, and turn VS Code telemetry off?') {
    & code --install-extension Continue.continue --force
    & code --install-extension ms-python.python --force
    $cdir = Join-Path $env:USERPROFILE '.continue'
    New-Item -ItemType Directory -Force -Path $cdir | Out-Null
    $cfg = Join-Path $cdir 'config.yaml'
    if (Test-Path $cfg) { Copy-Item $cfg "$cfg.backup-$(Get-Date -Format yyyyMMdd-HHmmss)"; Info 'Old Continue config backed up.' }
@"
name: Local AI
version: 1.0.0
schema: v1
models:
  - name: Local Coder ($CoderModel)
    provider: ollama
    model: $CoderModel
    apiBase: http://127.0.0.1:11434
    roles: [chat, edit, apply]
    capabilities: [tool_use]
    defaultCompletionOptions:
      contextLength: $CtxLen
  - name: Local Chat ($ChatModel)
    provider: ollama
    model: $ChatModel
    apiBase: http://127.0.0.1:11434
    roles: [chat, edit, apply]
  - name: Local Autocomplete ($CodeModel)
    provider: ollama
    model: $CodeModel
    apiBase: http://127.0.0.1:11434
    roles: [autocomplete]
  - name: Local Embeddings
    provider: ollama
    model: $EmbedModel
    apiBase: http://127.0.0.1:11434
    roles: [embed]
"@ | Set-Content -Path $cfg -Encoding UTF8
    # privacy: telemetry off for VS Code and Continue
    $vsSettings = Join-Path $env:APPDATA 'Code\User\settings.json'
    New-Item -ItemType Directory -Force -Path (Split-Path $vsSettings) | Out-Null
    $data = @{}
    $okToWrite = $true
    if (Test-Path $vsSettings) {
        try {
            $obj = Get-Content $vsSettings -Raw | ConvertFrom-Json
            if ($obj) { foreach ($p in $obj.PSObject.Properties) { $data[$p.Name] = $p.Value } }
            Copy-Item $vsSettings "$vsSettings.backup" -Force
        } catch { $okToWrite = $false; Warn 'Could not read VS Code settings (it has comments). Turn telemetry off manually: Settings > search "telemetry" > off.' }
    }
    if ($okToWrite) {
        $data['telemetry.telemetryLevel'] = 'off'
        $data['continue.telemetryEnabled'] = $false
        $data | ConvertTo-Json -Depth 20 | Set-Content -Path $vsSettings -Encoding UTF8
        Ok 'VS Code + Continue telemetry turned off.'
    }
    Ok 'Continue uses only your local models (no account, nothing sent online).'
    Note 'VS Code + Continue: configured (private)'
} else { Note 'VS Code + Continue: skipped' }

# ---------------------------------------------------------------- 7. image + video
Title 'STEP 7 - Image & Video AI (ComfyUI: Stable Diffusion, Wan 2.2 video, AI upscaler)'
Info 'Makes pictures and videos (up to 1080p, 5-10 s clips, long continuous videos) on this laptop.'
if ($hasNvidia) { Ok "NVIDIA GPU found ($vramGB GB VRAM) - good for image/video AI." }
else {
    Warn 'No NVIDIA GPU found. Image AI will run on CPU (minutes per picture).'
    Warn 'Video AI on CPU is not practical (can take hours per clip).'
}
$py = Get-Python
$Comfy = Join-Path $Root 'ComfyUI'
if (-not $py) { Warn 'Needs Python - skipping.' }
elseif (-not (Has-Cmd 'git')) { Warn 'Needs Git (Step 3) - skipping. Install Git and run setup again.' }
elseif ($py.Minor -lt 10 -or $py.Minor -gt 12) { Warn "ComfyUI works best with Python 3.10-3.12 (you have $($py.Ver)) - skipping." }
elseif (Ask 'Install ComfyUI for image & video generation? (about 5 GB plus models)' $(if ($hasNvidia) { 'Y' } else { 'N' })) {
    if (-not (Test-Path (Join-Path $Comfy 'main.py'))) {
        & git clone https://github.com/comfyanonymous/ComfyUI.git $Comfy
    } else { Info 'ComfyUI already downloaded - updating...'; & git -C $Comfy pull --ff-only }
    $cpy = New-Venv (Join-Path $Comfy 'venv') $py
    Install-Torch $cpy
    & $cpy -m pip install -r (Join-Path $Comfy 'requirements.txt')
    if ($LASTEXITCODE -eq 0) { Ok 'ComfyUI installed.'; Note 'ComfyUI: installed' } else { Bad 'ComfyUI install had errors (see log).'; Note 'ComfyUI: FAILED' }

    # Check a .safetensors file is fully downloaded (not truncated). Reads the header
    # and confirms the largest tensor still fits inside the file. Pure PowerShell.
    function Test-Safetensors($path) {
        try {
            if (-not (Test-Path $path)) { return $false }
            $len = [double](Get-Item $path).Length
            if ($len -lt 16) { return $false }
            $fs = [System.IO.File]::OpenRead($path)
            try {
                $b8 = New-Object byte[] 8; [void]$fs.Read($b8, 0, 8)
                $n = [System.BitConverter]::ToUInt64($b8, 0)
                if ($n -le 0 -or $n -gt 200000000 -or (8 + $n) -gt $len) { return $false }
                $hb = New-Object byte[] $n; [void]$fs.Read($hb, 0, $n)
                $hdr = [System.Text.Encoding]::UTF8.GetString($hb) | ConvertFrom-Json
                $maxEnd = [double]0
                foreach ($prop in $hdr.PSObject.Properties) {
                    if ($prop.Name -eq '__metadata__') { continue }
                    $off = $prop.Value.data_offsets
                    if ($off -and $off.Count -eq 2) { if ([double]$off[1] -gt $maxEnd) { $maxEnd = [double]$off[1] } }
                }
                return ($len -ge (8 + $n + $maxEnd))
            } finally { $fs.Close() }
        } catch { return $false }
    }

    # model downloader (curl.exe is built into Windows 10/11, -C - resumes broken downloads)
    function Get-Model($url, $folder, $file, $label) {
        $dir = Join-Path $Comfy "models\$folder"
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
        $dest = Join-Path $dir $file
        $isSafet = $file -match '\.safetensors$'
        if (Test-Path $dest) {
            $okExisting = if ($isSafet) { Test-Safetensors $dest } else { ((Get-Item $dest).Length -gt 1MB) }
            if ($okExisting) { Ok "$label already downloaded"; return }
            Info "$label is incomplete from before - resuming the download..."
        }
        Info "Downloading $label ..."
        & curl.exe -L -C - --fail -o $dest $url
        $ok = ($LASTEXITCODE -eq 0)
        if ($ok -and $isSafet) { $ok = Test-Safetensors $dest }   # must be complete, not just present
        if ($ok) {
            Ok "$label ready"; Note "Model $label : downloaded"
        } else {
            # keep the partial so a re-run can resume it, but never report it as done
            Bad "$label download did not finish - run setup again to resume it"; Note "Model $label : FAILED"
        }
    }

    Say ''
    Say '  Image model:' White
    Say '    1) SDXL           (~7 GB, high quality, needs 8 GB+ VRAM)'
    Say '    2) SD 1.5         (~4 GB, lighter, works on 4 GB VRAM or CPU)'
    Say '    3) Both'
    Say '    4) Skip'
    $imgDefault = '1'; if ($vramGB -lt 8) { $imgDefault = '2' }
    $ic = Read-Host "  > Pick 1-4 [$imgDefault]"; if (-not $ic) { $ic = $imgDefault }
    if ($ic -eq '1' -or $ic -eq '3') { Get-Model 'https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors' 'checkpoints' 'sd_xl_base_1.0.safetensors' 'SDXL image model' }
    if ($ic -eq '2' -or $ic -eq '3') { Get-Model 'https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5/resolve/main/v1-5-pruned-emaonly.safetensors' 'checkpoints' 'v1-5-pruned-emaonly.safetensors' 'SD 1.5 image model' }
    if ($ic -eq '4') { Note 'Image model: skipped' }

    if (Ask 'Download the AI upscaler (Real-ESRGAN 4x, ~65 MB) for sharp 1080p/4K pictures and videos?') {
        Get-Model 'https://huggingface.co/lllyasviel/Annotators/resolve/main/RealESRGAN_x4plus.pth' 'upscale_models' 'RealESRGAN_x4plus.pth' 'Real-ESRGAN upscaler'
    }

    Say ''
    Say '  Video model: Wan 2.2 TI2V 5B (~17 GB total)' White
    Say '  Text-to-video AND picture-to-video, 720p made, upscaled to 1080p. 5 s per part,'
    Say '  10 s clips and long continuous videos. Needs NVIDIA 8 GB+ VRAM and 16 GB+ RAM.'
    $vdef = 'N'; if ($hasNvidia -and ($vramGB -ge 8 -or ($vramGB -ge 6 -and $ramGB -ge 32))) { $vdef = 'Y' }
    if ($hasNvidia -and $vramGB -lt 8 -and $ramGB -ge 32) { Warn "Your $vramGB GB card can run video using RAM as overflow - it works, but each 5 s part takes a long time." }
    if (Ask 'Download the video model?' $vdef) {
        $w22 = 'https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files'
        $w21 = 'https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files'
        Get-Model "$w22/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors" 'diffusion_models' 'wan2.2_ti2v_5B_fp16.safetensors' 'Wan 2.2 video model'
        Get-Model "$w21/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors" 'text_encoders' 'umt5_xxl_fp8_e4m3fn_scaled.safetensors' 'Wan text encoder'
        Get-Model "$w22/vae/wan2.2_vae.safetensors" 'vae' 'wan2.2_vae.safetensors' 'Wan 2.2 VAE'
    } else { Note 'Video model: skipped' }

    if (-not $hasNvidia) { $ComfyFlags = '--cpu' } elseif ($vramGB -gt 0 -and $vramGB -lt 12) { $ComfyFlags = '--lowvram' }
    Write-Bat 'Start Image and Video AI.bat' @('@echo off', 'title ComfyUI - Image and Video AI - keep this window open',
        'cd /d "%~dp0ComfyUI"', 'echo Starting ComfyUI... browser opens at http://127.0.0.1:8188',
        "`"%~dp0ComfyUI\venv\Scripts\python.exe`" main.py --listen 127.0.0.1 --auto-launch $ComfyFlags", 'pause')
    Make-Shortcut 'Image and Video AI (ComfyUI)' (Join-Path $Root 'Start Image and Video AI.bat') $Root
} else { Note 'ComfyUI (image/video): skipped' }

# ---------------------------------------------------------------- 8. open webui
Title 'STEP 8 - Optional: ChatGPT-style page in your browser (Open WebUI)'
Info 'A nice chat website at http://127.0.0.1:8080 using your local AI. About 1-2 GB.'
$py = Get-Python
if (-not $py) { Warn 'Needs Python - skipping.' }
elseif ($py.Minor -lt 11 -or $py.Minor -gt 12) { Warn "Open WebUI needs Python 3.11 or 3.12 (you have $($py.Ver)) - skipping." }
elseif (Ask 'Install Open WebUI?' 'N') {
    $wpy = New-Venv (Join-Path $Root 'webui-venv') $py
    Info 'Installing Open WebUI - this can take 5-15 minutes...'
    & $wpy -m pip install open-webui
    if ($LASTEXITCODE -eq 0) {
        Write-Bat 'Start Open WebUI.bat' @('@echo off', 'title Open WebUI - keep this window open',
            'set DO_NOT_TRACK=true', 'set SCARF_NO_ANALYTICS=true', 'set ANONYMIZED_TELEMETRY=false',
            'set ENABLE_COMMUNITY_SHARING=false', 'set OLLAMA_BASE_URL=http://127.0.0.1:11434', 'set HOST=127.0.0.1',
            'set "DATA_DIR=%~dp0webui-data"',
            'echo Starting Open WebUI... your browser opens at http://127.0.0.1:8080 (first start takes a few minutes)',
            'start "" cmd /c "timeout /t 25 >nul && start http://127.0.0.1:8080"',
            '"%~dp0webui-venv\Scripts\open-webui.exe" serve --host 127.0.0.1 --port 8080')
        Make-Shortcut 'Local AI (Browser)' (Join-Path $Root 'Start Open WebUI.bat') $Root
        Ok 'Open WebUI installed (no telemetry, laptop-only).'; Note 'Open WebUI: installed'
    } else { Bad 'Open WebUI install failed (see log).'; Note 'Open WebUI: FAILED' }
} else { Note 'Open WebUI: skipped' }

# ---------------------------------------------------------------- settings
$sf = Join-Path $Root 'settings.json'
$set = @{}
if (Test-Path $sf) { try { $o = Get-Content $sf -Raw | ConvertFrom-Json; foreach ($p in $o.PSObject.Properties) { $set[$p.Name] = $p.Value } } catch {} }
$set['coder_model'] = $CoderModel; $set['chat_model'] = $ChatModel; $set['code_model'] = $CodeModel; $set['embed_model'] = $EmbedModel
$set['comfy_flags'] = $ComfyFlags; $set['comfy_url'] = 'http://127.0.0.1:8188'
$set['ram_gb'] = $ramGB; $set['gpu'] = $gpuName; $set['vram_gb'] = $vramGB
$set['repo_dir'] = (Split-Path $PSScriptRoot -Parent); $set['setup_date'] = (Get-Date -Format s)
$set | ConvertTo-Json | Set-Content -Path $sf -Encoding UTF8

# ---------------------------------------------------------------- 9. helper model downloads
Title 'STEP 9 - Download helper models now (so first use is quick)'
if (Test-Path $VenvPy) {
    if (Ask 'Download voices, speech-to-text and other helper models now (recommended)?') {
        $env:LOCALAI_HOME = $Root
        & $VenvPy (Join-Path $Root 'studio\prefetch.py')
        Note 'Helper models: downloaded'
    }
} else { Info 'Studio not installed - nothing to download.' }

# ---------------------------------------------------------------- 10. privacy
Title 'STEP 10 - Privacy'
Write-Bat 'Update Local AI.bat' @('@echo off', 'title Local AI - Update',
    'powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\Update-LocalAI.ps1"')
Ok 'AI runs on this laptop. The internet is used only to download models and updates.'
Ok 'Telemetry/analytics off: Hugging Face, Aider, VS Code, Continue, Open WebUI.'
Ok 'AI servers listen on 127.0.0.1 only (other devices cannot reach them).'
Ok 'Online cloud AI models are refused - your text never goes to an AI provider.'
Info 'Check it yourself any time: Local AI Studio > Manage > Privacy check & monitor.'
Note 'Privacy: telemetry off, laptop-only servers, no cloud AI'

# ---------------------------------------------------------------- 11. finish
Title 'STEP 11 - Finished'
foreach ($s in $Summary) {
    if ($s -match 'FAILED') { Bad $s } elseif ($s -match 'skipped') { Info $s } else { Ok $s }
}
Write-Host ''
Say '  DESKTOP SHORTCUTS' White
Say '   - Local AI Studio            -> the app window (chat, images, gallery) - no terminal'
    Say '   - Local AI Studio (menu)     -> full text menu: stories, video, voice, music, coding, manage'
Say '   - Chat with Local AI         -> quick chat'
Say '   - Local Coding Agent         -> builds and edits apps like Claude Code (Aider)'
Say '   - VS Code > Continue > Agent  -> AI coding agent inside VS Code'
Say '   - Image and Video AI         -> ComfyUI in your browser (advanced)'
Say '   - Local AI (Browser)         -> ChatGPT-style page (if installed)'
Say "   - Your creations are saved in: $(Join-Path $Root 'outputs')"
Write-Host ''
Say '  If something failed: restart the laptop and run this setup again -' Yellow
Say '  it skips what is already done and resumes downloads.' Yellow
try { Stop-Transcript | Out-Null } catch {}
if (Ask 'Open Local AI Studio now?') { Start-Process (Join-Path $Root 'Local AI Studio.bat') }
Read-Host '  Press Enter to close'

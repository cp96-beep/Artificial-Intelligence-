# =====================================================================
#  Local AI Studio - Internet Switch
#  OFFLINE: Windows Firewall blocks the AI programs (Ollama, the AI Python
#           environments, Open WebUI) from reaching the internet.
#           They can still talk to each other on this laptop (localhost).
#  ONLINE : removes those blocks (for downloading models / updates).
#  Usage: Network-Mode.ps1 [-Mode On|Off|Toggle|Status] [-Quiet]
# =====================================================================
param(
    [ValidateSet('On', 'Off', 'Toggle', 'Status')][string]$Mode = 'Toggle',
    [string]$Root = '',
    [switch]$Quiet
)

if (-not $Root) { $Root = Split-Path $PSScriptRoot -Parent }
if (-not (Test-Path (Join-Path $Root 'settings.json')) -and $env:LOCALAI_HOME) { $Root = $env:LOCALAI_HOME }
$Group = 'LocalAI Studio Offline'

# ---- need admin to change the firewall
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin -and $Mode -ne 'Status') {
    $argList = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Mode $Mode -Root `"$Root`""
    if ($Quiet) { $argList += ' -Quiet' }
    $p = Start-Process powershell -Verb RunAs -ArgumentList $argList -Wait -PassThru
    exit $p.ExitCode
}

function Get-AIPrograms {
    $list = New-Object System.Collections.ArrayList
    $add = { param($p) if ($p -and (Test-Path $p) -and -not $list.Contains($p)) { [void]$list.Add((Resolve-Path $p).Path) } }
    & $add (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe')
    & $add (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama app.exe')
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { & $add $cmd.Source }
    # every Python environment of Local AI Studio, plus the Python each one runs on
    $cfgs = Get-ChildItem -Path $Root -Filter 'pyvenv.cfg' -Recurse -Depth 3 -ErrorAction SilentlyContinue
    foreach ($cfg in $cfgs) {
        $venv = $cfg.DirectoryName
        foreach ($exe in 'python.exe', 'pythonw.exe', 'open-webui.exe') { & $add (Join-Path $venv "Scripts\$exe") }
        $pyHome = (Get-Content $cfg.FullName | Where-Object { $_ -match '^\s*home\s*=' }) -replace '^\s*home\s*=\s*', ''
        if ($pyHome) {
            & $add (Join-Path $pyHome.Trim() 'python.exe')
            & $add (Join-Path $pyHome.Trim() 'pythonw.exe')
        }
    }
    return $list
}

function Is-Offline { return [bool](Get-NetFirewallRule -Group $Group -ErrorAction SilentlyContinue) }

function Save-State($offline) {
    $f = Join-Path $Root 'settings.json'
    $data = @{}
    if (Test-Path $f) {
        try {
            $obj = Get-Content $f -Raw | ConvertFrom-Json
            foreach ($p in $obj.PSObject.Properties) { $data[$p.Name] = $p.Value }
        } catch {}
    }
    $data['offline'] = $offline
    $data | ConvertTo-Json | Set-Content -Path $f -Encoding UTF8
}

function Go-Offline {
    Remove-NetFirewallRule -Group $Group -ErrorAction SilentlyContinue
    $progs = Get-AIPrograms
    foreach ($p in $progs) {
        New-NetFirewallRule -DisplayName "LocalAI block internet - $(Split-Path $p -Leaf) ($([math]::Abs($p.GetHashCode())))" `
            -Group $Group -Direction Outbound -Action Block -Program $p -Profile Any | Out-Null
        New-NetFirewallRule -DisplayName "LocalAI block incoming - $(Split-Path $p -Leaf) ($([math]::Abs($p.GetHashCode())))" `
            -Group $Group -Direction Inbound -Action Block -Program $p -Profile Any -RemoteAddress Internet | Out-Null
    }
    Save-State $true
    Write-Host ''
    Write-Host '  OFFLINE MODE IS ON' -ForegroundColor Green
    Write-Host "  $($progs.Count) AI programs are blocked from the internet." -ForegroundColor Green
    Write-Host '  Your chats, stories, pictures, videos and voices stay on this laptop.'
    Write-Host '  (Note: the Python used by the AI is blocked too, so other Python scripts'
    Write-Host '   on this PC will also be offline until you switch the internet back on.)'
}

function Go-Online {
    Remove-NetFirewallRule -Group $Group -ErrorAction SilentlyContinue
    Save-State $false
    Write-Host ''
    Write-Host '  INTERNET IS ON for the AI programs' -ForegroundColor Yellow
    Write-Host '  You can now download models and updates.'
    Write-Host '  The studio still sends nothing about your work anywhere.'
    Write-Host '  Switch back to offline when you are done.'
}

switch ($Mode) {
    'Status' { if (Is-Offline) { Write-Host '  Offline mode: ON' -ForegroundColor Green } else { Write-Host '  Offline mode: OFF (internet allowed)' -ForegroundColor Yellow } }
    'Off'    { Go-Offline }
    'On'     { Go-Online }
    'Toggle' {
        if (Is-Offline) {
            Write-Host '  Currently: OFFLINE (AI blocked from internet)' -ForegroundColor Green
            $r = Read-Host '  > Turn the internet ON for the AI programs? [y/N]'
            if ($r -match '^(y|yes)$') { Go-Online }
        } else {
            Write-Host '  Currently: ONLINE (AI programs can reach the internet)' -ForegroundColor Yellow
            $r = Read-Host '  > Turn OFFLINE mode on? [Y/n]'
            if (-not $r -or $r -match '^(y|yes)$') { Go-Offline }
        }
    }
}
if (-not $Quiet -and $Mode -ne 'Status') { Write-Host ''; Read-Host '  Press Enter to close' }
exit 0

param(
    [string]$Workspace = (Split-Path -Parent $PSScriptRoot | Split-Path -Parent),
    [string]$DataRoot = '',
    [ValidateRange(1024, 65535)][int]$Port = 15173,
    [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
$tungosWorkspace = (Resolve-Path -LiteralPath $Workspace).Path
if (-not $DataRoot) { $DataRoot = Join-Path $tungosWorkspace '.tungos-data' }
$tungosData = [System.IO.Path]::GetFullPath($DataRoot)
if ($tungosData.TrimEnd('\') -ieq $tungosWorkspace.TrimEnd('\')) { throw 'Choose a separate data directory, not the workspace itself.' }
$tungosSource = Split-Path -Parent $PSScriptRoot
$tungosRuntime = Join-Path $tungosData 'runtime.json'
$tungosServer = Join-Path $tungosSource 'server.py'
$tungosPython = (Get-Command python -CommandType Application | Select-Object -First 1).Source
foreach ($tungosPart in @($tungosWorkspace, $tungosData, $tungosSource)) {
    if ($tungosPart.Contains('"')) { throw 'Path contains unsupported quote.' }
    $tungosAncestor = [IO.DirectoryInfo]::new($tungosPart)
    while ($null -ne $tungosAncestor) {
        if (Test-Path -LiteralPath $tungosAncestor.FullName) {
            if ((Get-Item -LiteralPath $tungosAncestor.FullName -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Use real directories rather than links/junctions.' }
        }
        $tungosAncestor = $tungosAncestor.Parent
    }
}
if (-not (Test-Path -LiteralPath $tungosData)) { New-Item -ItemType Directory -Path $tungosData | Out-Null }
$tungosLive = $false
if (Test-Path -LiteralPath $tungosRuntime) {
    $tungosState = Get-Content -LiteralPath $tungosRuntime -Raw | ConvertFrom-Json
    if ($tungosState.status -eq 'running') {
        try {
            $tungosHealth = Invoke-RestMethod -Uri "http://127.0.0.1:$($tungosState.port)/health" -TimeoutSec 2
            if ($tungosHealth.instance -eq $tungosState.instance) { $tungosLive = $true; $Port = [int]$tungosState.port }
        } catch { }
    }
}
if (-not $tungosLive) {
    $tungosListener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $Port)
    try { $tungosListener.Start() } catch { throw "Port $Port is busy. Choose -Port; existing processes are left running." } finally { $tungosListener.Stop() }
    $tungosArguments = @('-X', 'utf8', '-B', ('"' + $tungosServer + '"'), '--workspace', ('"' + $tungosWorkspace + '"'), '--data-root', ('"' + $tungosData + '"'), '--port', [string]$Port)
    $tungosStamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
    $tungosProcess = Start-Process -FilePath $tungosPython -ArgumentList $tungosArguments -WorkingDirectory $tungosSource -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $tungosData "startup-$tungosStamp.log") -RedirectStandardError (Join-Path $tungosData "startup-$tungosStamp.error.log")
    for ($tungosTry = 0; $tungosTry -lt 50; $tungosTry++) {
        Start-Sleep -Milliseconds 200
        if ($tungosProcess.HasExited) { throw "TungOS exited ($($tungosProcess.ExitCode)). Read startup-$tungosStamp.error.log in data root." }
        try {
            $tungosHealth = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 1
            $tungosState = Get-Content -LiteralPath $tungosRuntime -Raw | ConvertFrom-Json
            if ($tungosState.pid -eq $tungosProcess.Id -and $tungosHealth.instance -eq $tungosState.instance) { $tungosLive = $true; break }
        } catch { }
    }
    if (-not $tungosLive) { throw 'TungOS did not become ready; inspect retained startup logs. No external process was stopped.' }
}
$tungosAddress = "http://127.0.0.1:$Port"
if (-not $NoBrowser) {
    $tungosPairing = (Get-Content -LiteralPath (Join-Path $tungosData 'pairing-secret.txt') -Raw).Trim()
    Start-Process -FilePath "$tungosAddress/#pair=$tungosPairing"
}
Write-Output "TungOS ready: $tungosAddress"
Write-Output "Data: $tungosData"

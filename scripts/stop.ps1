param([string]$DataRoot = (Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) '.tungos-data'))
$ErrorActionPreference = 'Stop'
$tungosData = (Resolve-Path -LiteralPath $DataRoot).Path
$tungosState = Get-Content -LiteralPath (Join-Path $tungosData 'runtime.json') -Raw | ConvertFrom-Json
if ($tungosState.status -eq 'stopped') { Write-Output 'TungOS is already stopped.'; return }
$tungosAddress = "http://127.0.0.1:$($tungosState.port)"
$tungosHealth = Invoke-RestMethod -Uri "$tungosAddress/health" -TimeoutSec 3
if ($tungosHealth.instance -ne $tungosState.instance) { throw 'Instance mismatch. No process was stopped.' }
$tungosSecret = (Get-Content -LiteralPath (Join-Path $tungosData 'pairing-secret.txt') -Raw).Trim()
$tungosBody = @{ pairing_secret = $tungosSecret } | ConvertTo-Json -Compress
$tungosSession = Invoke-RestMethod -Uri "$tungosAddress/api/session" -Method Post -ContentType 'application/json' -Headers @{ Origin = $tungosAddress } -Body $tungosBody -SessionVariable tungosWebSession -TimeoutSec 5
Invoke-RestMethod -Uri "$tungosAddress/api/shutdown" -Method Post -ContentType 'application/json' -Headers @{ Origin = $tungosAddress; 'X-TungOS-CSRF' = $tungosSession.csrf } -Body '{}' -WebSession $tungosWebSession -TimeoutSec 10 | Out-Null
Write-Output 'Shutdown requested for the verified TungOS instance. Other processes are unchanged.'

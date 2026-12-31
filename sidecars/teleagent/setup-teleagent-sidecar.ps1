$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$default = Join-Path $env:USERPROFILE '.local\share\TeleAgent'
if (-not (Test-Path (Join-Path $default 'Local State'))) {
  foreach ($candidate in @('D:\TeleAgent\data', 'C:\TeleAgent\data')) {
    if (Test-Path (Join-Path $candidate 'Local State')) {
      $localDir = Join-Path $env:USERPROFILE '.local\share'
      New-Item -ItemType Directory -Force -Path $localDir | Out-Null
      if (Test-Path $default) { Remove-Item -Force $default -ErrorAction SilentlyContinue }
      New-Item -ItemType Junction -Path $default -Target $candidate | Out-Null
      break
    }
  }
}
$stateFile = Join-Path $default 'Local State'
if (-not (Test-Path $stateFile)) { throw 'TeleAgent Local State not found. Install and log in to TeleAgent Desktop first.' }
$state = Get-Content -Raw $stateFile | ConvertFrom-Json
$raw = [Convert]::FromBase64String($state.os_crypt.encrypted_key)
if ([Text.Encoding]::ASCII.GetString($raw, 0, 5) -ne 'DPAPI') { throw 'unexpected TeleAgent safeStorage key format' }
Add-Type -AssemblyName System.Security
$key = [System.Security.Cryptography.ProtectedData]::Unprotect($raw[5..($raw.Length - 1)], $null, [System.Security.Cryptography.DataProtectionScope]::CurrentUser)
$hex = ($key | ForEach-Object { $_.ToString('x2') }) -join ''
Set-Content -Path (Join-Path $here 'token.key') -Value $hex -NoNewline -Encoding ascii
Write-Output 'TeleAgent sidecar key ready.'

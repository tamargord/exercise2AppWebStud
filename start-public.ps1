param([int]$Port = 5001)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) {
    throw "Port $Port is in use. Stop the previous public app or choose -Port with a free port."
}
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$cloudflared = Join-Path $PSScriptRoot 'instance\cloudflared.exe'
if (!(Test-Path $python) -or !(Test-Path $cloudflared)) {
    throw 'This launcher needs .venv\Scripts\python.exe and instance\cloudflared.exe.'
}
if ((Get-AuthenticodeSignature $cloudflared).Status -ne 'Valid') {
    throw 'Cloudflare executable signature could not be verified.'
}
$previousPublicUrl = $env:APP_PUBLIC_URL
$previousPort = $env:PORT
$tunnel = Start-Process -FilePath $cloudflared -ArgumentList 'tunnel','--url',"http://127.0.0.1:$Port",'--no-autoupdate' -WindowStyle Hidden -RedirectStandardOutput "instance/tunnel-$Port-output.log" -RedirectStandardError "instance/tunnel-$Port-error.log" -PassThru
try {
    $deadline = (Get-Date).AddSeconds(60)
    $publicUrl = $null
    while ((Get-Date) -lt $deadline) {
        $tunnel.Refresh()
        if ($tunnel.HasExited) { throw "Cloudflare stopped. See instance/tunnel-$Port-error.log." }
        $log = Get-Content "instance/tunnel-$Port-error.log" -Raw -ErrorAction SilentlyContinue
        if ($log -match 'https://[a-z0-9-]+\.trycloudflare\.com') {
            $publicUrl = $Matches[0]
            break
        }
        Start-Sleep -Seconds 1
    }
    if (!$publicUrl) { throw 'Cloudflare did not provide a public address within 60 seconds.' }
    $env:APP_PUBLIC_URL = $publicUrl
    $env:PORT = "$Port"
    Set-Content 'instance/public-url.txt' $publicUrl
    Write-Host "Lecturer dashboard: $publicUrl/lecturer"
    Write-Host 'Every class QR uses this public HTTPS address. Keep this terminal and computer running.'
    Write-Host 'Restarting changes the address. Refresh the dashboard and share new QR codes.'
    & $python 'exer2WebAppStud.py'
} finally {
    $env:APP_PUBLIC_URL = $previousPublicUrl
    $env:PORT = $previousPort
    $tunnel.Refresh()
    if (!$tunnel.HasExited) { $tunnel.Kill() }
}

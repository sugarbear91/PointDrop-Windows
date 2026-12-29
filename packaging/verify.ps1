$ErrorActionPreference = 'Stop'
function Invoke-Verified([string]$File, [string]$Options) {
    $process = Start-Process -FilePath $File -ArgumentList $Options -PassThru
    if (!$process.WaitForExit(90000)) { $process.Kill(); throw "Timeout running $File" }
    if ($process.ExitCode -ne 0) {
        if (Test-Path "$env:TEMP\PointDrop-test-error.txt") { Get-Content "$env:TEMP\PointDrop-test-error.txt" }
        throw "Failed $File with exit code $($process.ExitCode)"
    }
}
$setup = (Get-Item output\*Setup.exe).FullName
$app = "$env:LOCALAPPDATA\Programs\Point Drop"
$profilePath = "$env:LOCALAPPDATA\PointDrop\Library"
if ((Test-Path $app) -or (Test-Path $profilePath)) {throw 'Use a fresh disposable runner'}
$flags = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-'
Invoke-Verified $setup $flags
if (!(Test-Path "$app\Guide.txt") -or !(Test-Path "$app\SMART-SELECT.md") -or (Test-Path $profilePath)) {throw 'Unclean install'}
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
Invoke-Verified "$app\PointDrop.exe" '--self-test'
New-Item $profilePath -Type Directory -Force | Out-Null
Set-Content "$profilePath\keep.txt" 'test'
Invoke-Verified $setup $flags
Invoke-Verified "$app\PointDrop.exe" '--self-test'
Invoke-Verified "$app\unins000.exe" $flags
if ((Test-Path "$app\PointDrop.exe") -or ((Get-Content "$profilePath\keep.txt") -ne 'test')) {throw 'Uninstall failed to preserve profile or remove app'}
Write-Output 'PASS: fresh install, frozen editor, native CUR, reinstall, uninstall and profile preservation'
$hash = Get-FileHash $setup -Algorithm SHA256
"$($hash.Hash.ToLower())  $(Split-Path $setup -Leaf)" | Set-Content output\SHA256SUMS.txt -Encoding ascii
"Source commit: $env:GITHUB_SHA" | Set-Content output\BUILDINFO.txt -Encoding ascii

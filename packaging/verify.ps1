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
if (!(Test-Path "$app\Guide.txt") -or (Test-Path $profilePath)) {throw 'Unclean install'}
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
# Verify the installed editor can exit while its real helper keeps running.
$env:POINTDROP_TEST_PERSIST = '1'
Invoke-Verified "$app\PointDrop.exe" '--self-test'
if (!(Get-Process PointDropEngine -ErrorAction SilentlyContinue)) {throw 'Cursor helper did not survive editor exit'}
Invoke-Verified "$app\PointDrop.exe" '--restore'
if (Get-Process PointDropEngine -ErrorAction SilentlyContinue) {throw 'Restore shortcut left the helper running'}
Invoke-Verified "$app\PointDrop.exe" '--self-test'
if (!(Get-Process PointDropEngine -ErrorAction SilentlyContinue)) {throw 'Second activation failed'}
New-Item $profilePath -Type Directory -Force | Out-Null
Set-Content "$profilePath\keep.txt" 'test'
# Mock the legacy bundled payload; upgrading must remove it without touching the library.
New-Item "$app\SmartSelect" -Type Directory -Force | Out-Null
Set-Content "$app\SmartSelect\legacy-model.txt" 'test'
Set-Content "$app\SMART-SELECT.md" 'test'
Invoke-Verified $setup $flags
if (Get-Process PointDropEngine -ErrorAction SilentlyContinue) {throw 'Upgrade left the helper running'}
if ((Test-Path "$app\SmartSelect") -or (Test-Path "$app\SMART-SELECT.md")) {throw 'Legacy AI payload was not removed'}
$installedBytes = (Get-ChildItem $app -File -Recurse | Measure-Object Length -Sum).Sum
Write-Output "Installed bytes: $installedBytes"

Invoke-Verified "$app\PointDrop.exe" '--self-test'
if (!(Get-Process PointDropEngine -ErrorAction SilentlyContinue)) {throw 'Reinstalled editor failed to leave helper active'}
Remove-Item Env:POINTDROP_TEST_PERSIST
Invoke-Verified "$app\unins000.exe" $flags
if (Get-Process PointDropEngine -ErrorAction SilentlyContinue) {throw 'Uninstall left the helper running'}
if ((Test-Path "$app\PointDrop.exe") -or ((Get-Content "$profilePath\keep.txt") -ne 'test')) {throw 'Uninstall failed to preserve profile or remove app'}
Write-Output 'PASS: fresh install, frozen editor, retained cursor, restore shortcut, reinstall, uninstall and profile preservation'
$hash = Get-FileHash $setup -Algorithm SHA256
"$($hash.Hash.ToLower())  $(Split-Path $setup -Leaf)" | Set-Content output\SHA256SUMS.txt -Encoding ascii
@("Source commit: $env:GITHUB_SHA","Installer bytes: $((Get-Item $setup).Length)","Installed bytes: $installedBytes") | Set-Content output\BUILDINFO.txt -Encoding ascii

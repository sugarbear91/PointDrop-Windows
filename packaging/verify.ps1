param([switch]$BundleAI)
$ErrorActionPreference = 'Stop'
function Invoke-Verified([string]$File, [string]$Options, [int]$TimeoutMs = 90000) {
    $process = Start-Process -FilePath $File -ArgumentList $Options -PassThru
    if (!$process.WaitForExit($TimeoutMs)) { $process.Kill(); throw "Timeout running $File" }
    if ($process.ExitCode -ne 0) {
        if (Test-Path "$env:TEMP\PointDrop-test-error.txt") { Get-Content "$env:TEMP\PointDrop-test-error.txt" }
        throw "Failed $File with exit code $($process.ExitCode)"
    }
}
$outputDir = if ($BundleAI) { "output-ai-setup" } else { "output" }
$setup = (Get-Item "$outputDir\*Setup.exe").FullName
$app = "$env:LOCALAPPDATA\Programs\Point Drop"
$profilePath = "$env:LOCALAPPDATA\PointDrop\Library"
if ((Test-Path $app) -or (Test-Path $profilePath)) {throw 'Use a fresh disposable runner'}
$flags = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-'
Invoke-Verified $setup $flags $(if ($BundleAI) {900000} else {90000})
if (!(Test-Path "$app\Guide.txt") -or !(Test-Path "$app\SMART-SELECT.md") -or (Test-Path $profilePath)) {throw 'Unclean install'}
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
if ($BundleAI) {
    foreach ($part in @("runtime\python.exe","model\model.safetensors","matting\model.safetensors")) {
        if (!(Test-Path "$app\SmartSelect\$part")) { throw "Bundled AI install missing $part" }
    }
    $env:POINTDROP_BUNDLE_SMOKE = '1'
    try { Invoke-Verified "$app\PointDrop.exe" '--self-test' 600000 }
    finally { Remove-Item Env:POINTDROP_BUNDLE_SMOKE -ErrorAction SilentlyContinue }
    Write-Output 'PASS: actual frozen application discovered installed AI and performed offline inference'
} else {
    Invoke-Verified "$app\PointDrop.exe" '--self-test'
}
New-Item $profilePath -Type Directory -Force | Out-Null
Set-Content "$profilePath\keep.txt" 'test'
Invoke-Verified $setup $flags $(if ($BundleAI) {900000} else {90000})
Invoke-Verified "$app\PointDrop.exe" '--self-test'
Invoke-Verified "$app\unins000.exe" $flags $(if ($BundleAI) {600000} else {90000})
if ((Test-Path "$app\PointDrop.exe") -or ($BundleAI -and (Test-Path "$app\SmartSelect\runtime\python.exe")) -or ((Get-Content "$profilePath\keep.txt") -ne 'test')) {throw 'Uninstall failed to preserve profile or remove app'}
Write-Output 'PASS: fresh install, frozen editor, native CUR, reinstall, uninstall and profile preservation'
$assets = Get-ChildItem $outputDir -File | Where-Object { $_.Extension -in @('.exe','.bin') }
$assets | ForEach-Object {
    "$((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLower())  $($_.Name)"
} | Set-Content "$outputDir\SHA256SUMS.txt" -Encoding ascii
"Source commit: $env:GITHUB_SHA" | Set-Content "$outputDir\BUILDINFO.txt" -Encoding ascii

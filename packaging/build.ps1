param([switch]$BundleAI)
$ErrorActionPreference = 'Stop'
$py = '.\.venv\Scripts\python.exe'
& $py packaging\prepare.py
if ($LASTEXITCODE) {throw 'Preparing installer resources failed'}
& $py -m PyInstaller --clean --noconfirm --onedir --windowed --noupx --name PointDrop --icon build\pointdrop.ico --add-data "pointdrop\pointdrop.png:pointdrop" --add-data "pointdrop\smart_worker.py:pointdrop" --add-binary "pointdrop\PointDropEngine.exe:pointdrop" launch.py
if ($LASTEXITCODE) {throw 'Freezing Point Drop failed'}
if (Get-ChildItem dist\PointDrop -Recurse -File -Include '*.pdrop*','library.json','project.json','*.cur','*.jpg','*.jpeg') {throw 'Unexpected profile or personal files'}
$compiler = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if ($BundleAI) {
    $pack = "output-ai\PointDrop-SmartSelect"
    foreach ($part in @("runtime\python.exe","model\model.safetensors","matting\model.safetensors","SHA256SUMS.txt","dependency-report.json","audit\security-report.json","audit\requirements-resolved-hashes.txt")) {
        if (!(Test-Path (Join-Path $pack $part) -PathType Leaf)) { throw "Incomplete bundled AI pack: $part" }
    }
    & $compiler /DBundleAI packaging\setup.iss
} else {
    & $compiler packaging\setup.iss
}
if ($LASTEXITCODE) {throw 'Compiling installer failed'}

$ErrorActionPreference = 'Stop'
$py = '.\.venv\Scripts\python.exe'
& $py packaging\prepare.py
if ($LASTEXITCODE) {throw 'Preparing installer resources failed'}
& $py -m PyInstaller --clean --noconfirm --onedir --windowed --noupx --exclude-module PIL.ImageMath --exclude-module PIL._imagingmath --name PointDrop --icon build\pointdrop.ico --add-data "pointdrop\pointdrop.png:pointdrop" --add-binary "pointdrop\PointDropEngine.exe:pointdrop" launch.py
if ($LASTEXITCODE) {throw 'Freezing Point Drop failed'}
if (Get-ChildItem dist\PointDrop -Recurse -File | Where-Object { $_.Name -match '(?i)imagingmath|imagemath' }) {throw 'Excluded Pillow arithmetic module is present'}
if (Get-ChildItem dist\PointDrop -Recurse -File -Include '*.pdrop*','library.json','project.json','*.cur','*.jpg','*.jpeg') {throw 'Unexpected profile or personal files'}
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" packaging\setup.iss
if ($LASTEXITCODE) {throw 'Compiling installer failed'}
$installer = Get-Item output\*Setup.exe
if ($installer.Length -gt 20000000) {throw 'Installer exceeds the 20 MB lightweight target'}
Write-Output "Installer bytes: $($installer.Length)"

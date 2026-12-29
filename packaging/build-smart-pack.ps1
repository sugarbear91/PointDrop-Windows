# Build an optional, portable Windows x64 AI pack. Only this build step uses the network.
param([string]$Destination = "output-ai\PointDrop-SmartSelect", [ValidateSet("cpu","cuda")][string]$Accelerator = "cpu")
$ErrorActionPreference = 'Stop'
if (Test-Path $Destination) { throw 'Choose an empty destination' }
$root = (New-Item -ItemType Directory -Force $Destination).FullName
$runtime = (New-Item -ItemType Directory "$root\runtime").FullName
$zip = "$root\python-embed.zip"
Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip' -OutFile $zip
Expand-Archive -LiteralPath $zip -DestinationPath $runtime
Remove-Item -LiteralPath $zip
$sig = Get-AuthenticodeSignature "$runtime\python.exe"
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
    throw 'Python runtime signature verification failed'
}
New-Item -ItemType Directory "$runtime\Lib\site-packages" -Force | Out-Null
@('python312.zip','.','Lib\site-packages','import site') | Set-Content "$runtime\python312._pth" -Encoding ascii
# Pin the official CPU or CUDA 12.8 wheel variants. CUDA builds remain CPU-capable.
$variant = if ($Accelerator -eq "cuda") { "cu128" } else { "cpu" }
# Resolve the two official torch wheels separately from ordinary PyPI dependencies.
$wheelDir = (New-Item -ItemType Directory "$root\wheel-staging").FullName
py -3.12 -m pip download --no-cache-dir --disable-pip-version-check --only-binary=:all: --no-deps --dest $wheelDir --index-url "https://download.pytorch.org/whl/$variant" "torch==2.8.0+$variant" "torchvision==0.23.0+$variant"
if ($LASTEXITCODE) { throw 'Downloading the pinned PyTorch wheels failed' }
$wheels = @(Get-ChildItem $wheelDir -Filter '*.whl' | Select-Object -ExpandProperty FullName)
if ($wheels.Count -ne 2) { throw 'Unexpected PyTorch wheel selection' }
py -3.12 -m pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: --target "$runtime\Lib\site-packages" --index-url 'https://pypi.org/simple' --report "$root\dependency-report.json" @wheels 'transformers==4.57.3' 'pillow==13.0.0'
if ($LASTEXITCODE) { throw 'Installing the selected AI runtime failed' }
# Record resolved wheel digests and query known advisories before discarding staged wheels.
py -3.12 packaging\audit_dependencies.py "$root\dependency-report.json" "$root\audit" --wheel-dir $wheelDir
if ($LASTEXITCODE) { throw 'AI dependency inventory failed' }
Remove-Item -LiteralPath $wheelDir -Recurse -Force
& "$runtime\python.exe" -I -c "import torch,sys; print(torch.__version__, torch.version.cuda); assert (torch.version.cuda == '12.8' if sys.argv[1]=='cuda' else torch.version.cuda is None)" $Accelerator
if ($LASTEXITCODE) { throw 'Installed runtime is not the selected build variant' }
@("Runtime: $Accelerator","PyTorch: 2.8.0+$variant","Source commit: $env:GITHUB_SHA") | Set-Content "$root\BUILDINFO.txt" -Encoding ascii
& "$runtime\python.exe" -I -c "from huggingface_hub import snapshot_download; import sys; snapshot_download(repo_id='facebook/sam2.1-hiera-base-plus', revision='b7320756a13354e7530a63935656d35b2f91a290', local_dir=sys.argv[1], allow_patterns=['model.safetensors','config.json','preprocessor_config.json','processor_config.json','README.md','LICENSE*'])" "$root\model"
if ($LASTEXITCODE) { throw 'Downloading the pinned model failed' }
# ViTMatte adds partial-alpha edge estimation; never download pickle weights.
& "$runtime\python.exe" -I -c "from huggingface_hub import snapshot_download; import sys; snapshot_download(repo_id='hustvl/vitmatte-small-composition-1k', revision='6a58ad7646403c1df626fbd746900aec7361ea1d', local_dir=sys.argv[1], allow_patterns=['model.safetensors','config.json','preprocessor_config.json','README.md','LICENSE*'])" "$root\matting"
if ($LASTEXITCODE) { throw 'Downloading the pinned matting model failed' }
$expected = @{
    "model\model.safetensors" = "2012733a0de5d03efd1bba550a2847c4551be9ef2e0d497c83074df66189f780"
    "matting\model.safetensors" = "bda9289db1bb6762d978b42d1c62ae3f34daf7497171a347a1d09657efd788cb"
}
foreach ($item in $expected.GetEnumerator()) {
    if ((Get-FileHash -LiteralPath (Join-Path $root $item.Key) -Algorithm SHA256).Hash.ToLower() -ne $item.Value) {
        throw "Model checksum verification failed: $($item.Key)"
    }
}

# Keep upstream model card, license text, and distribution metadata with the pack.
Invoke-WebRequest -Uri 'https://www.apache.org/licenses/LICENSE-2.0.txt' -OutFile "$root\model\LICENSE-Apache-2.0.txt"
Copy-Item "$root\model\LICENSE-Apache-2.0.txt" "$root\matting\LICENSE-Apache-2.0.txt"
Copy-Item docs\SMART-SELECT.md "$root\README.md"
Copy-Item LICENSE "$root\PointDrop-LICENSE.txt"
Get-ChildItem "$root\model","$root\matting" -Force -Directory -Filter '.cache' | Remove-Item -Recurse -Force
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:POINTDROP_AI_DEVICE = 'auto'
& "$runtime\python.exe" -I tests\smart_model_smoke.py "$root\model"
if ($LASTEXITCODE) { throw 'Offline model smoke test failed' }
& "$runtime\python.exe" -I -c "import sys, unittest; sys.path.insert(0,'.'); r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover('tests',pattern='test_matting.py')); sys.exit(not r.wasSuccessful())"
if ($LASTEXITCODE) { throw 'Native matting regression tests failed' }
$manifest = Get-ChildItem $root -Recurse -File | Sort-Object FullName | ForEach-Object {
    $relative = $_.FullName.Substring($root.Length + 1).Replace('\', '/')
    "$((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLower())  $relative"
}
$manifest | Set-Content "$root\SHA256SUMS.txt" -Encoding utf8
Write-Output "Validated $Accelerator pack: $root"

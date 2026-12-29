# Build-time downloads only. The runtime sees local files and blocks network access.
$ErrorActionPreference = 'Stop'
$root = (New-Item -ItemType Directory -Force "photo-benchmark").FullName
$fixtures = (New-Item -ItemType Directory -Force "$root\fixtures").FullName
$expected = @{
    "astronaut.png" = "88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5"
    "chelsea.png" = "596aa1e7cb875eb79f437e310381d26b338a81c2da23439704a73c4651e8c4bb"
}
foreach ($item in $expected.GetEnumerator()) {
    $file = Join-Path $fixtures $item.Key
    Invoke-WebRequest "https://raw.githubusercontent.com/scikit-image/scikit-image/v0.25.2/skimage/data/$($item.Key)" -OutFile $file
    if ((Get-FileHash $file -Algorithm SHA256).Hash.ToLower() -ne $item.Value) {
        throw "Photo fixture hash mismatch: $($item.Key)"
    }
}
$pack = (Resolve-Path "output-ai\PointDrop-SmartSelect").Path
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:POINTDROP_AI_DEVICE = 'cpu'
& "$pack\runtime\python.exe" -I -B tests\smart_photo_benchmark.py $pack $fixtures "$root\results"
if ($LASTEXITCODE) {throw 'Real-photo inference benchmark failed'}
@(
    "astronaut.png: NASA, Eileen Collins photograph; public domain.",
    "chelsea.png: Stefan van der Walt, CC0.",
    "Source: scikit-image v0.25.2. File hashes checked against its data registry.",
    "https://scikit-image.org/docs/stable/api/skimage.data.html",
    "Results are qualitative smoke tests and elapsed time, not ground-truth accuracy measurements."
) | Set-Content "$root\results\README.txt" -Encoding utf8

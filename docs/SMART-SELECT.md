# Smart Select — experimental Windows AI preview

Point Drop's existing manual editing works without an AI pack. The optional Smart Select CPU and NVIDIA CUDA packs use pinned Meta SAM 2.1 Base Plus and ViTMatte Small (Composition-1k) safetensors models via Transformers and PyTorch. Model inference is local, with offline flags set before imports and explicit network connections blocked in the worker. Point Drop never downloads a model or sends an image to a server. Building the AI pack is the only step that requires internet.

## Bundled offline installer (Beta 5+)

The lightweight editor remains available. The **full offline candidate** includes the CPU runtime and both AI models in the installer data. Download the entire candidate artifact, extract the ZIP, keep its Setup.exe and all numbered .bin files together, and run Setup.exe. The numbered files are not separate installers. The split format keeps individual files below common distribution size limits. After installation, Smart Select finds the bundled runtime in the Point Drop application directory without needing a separate Python or model download. Keep sufficient disk space for the download and installation. An existing complete user-installed AI pack (such as the optional NVIDIA pack) takes precedence. Uninstall removes bundled application files while preserving the separately stored user cursor library.

The automated candidate check installs the bundled edition, runs actual inference through the frozen PointDrop application with Python removed from PATH, verifies reinstall and uninstallation, and produces SHA-256 checksums for every setup part. It is not a public release or a claim that code signing, license review, GPU testing and physical-machine testing have finished.

## Beta 6: memory and build security

Native edge refinement accumulates overlapping tiles in a rolling row stripe rather than keeping full-image floating-point prediction and weight buffers. A controlled Linux 20-megapixel regression with simulated predictions (41 inference calls) produced byte-identical alpha; process peak RSS decreased from approximately 358 MiB to 212 MiB. This isolates blending memory and is not a real-model or Windows hardware benchmark.

CI now records a platform-specific, SHA-256-pinned wheel inventory and checks resolved Python distributions against OSV's PyPI advisory database during the **build**, never during application use. The security report and hash inventory are included in the AI pack and editor notices, with small separate CI artifacts for the CPU, CUDA and editor builds. The hash inventory describes what was resolved; it does not yet constrain future dependency resolution. CPU/CUDA local version variants are queried using their upstream public versions. A missing scan, network error or discovered advisory is not a passing security check; candidate builds may continue to enable controlled testing. Review the report and use `packaging/audit_dependencies.py <pip-report> <output-dir> --strict` to recheck the same resolved dependencies before any publication. Strict mode exits nonzero for both found advisories and unavailable scans. Preserve the original pip reports with the build records. A successful OSV check does not certify native DLLs, model licenses, installer trust or the absence of malware. Keep official releases gated on the remaining reviews.

## Build or install a separate pack

The build is for Windows x64 with Python 3.12 and pip available. From a checked-out, reviewed Point Drop source tree run:

```powershell
.\packaging\build-smart-pack.ps1
```

For the optional CUDA 12.8 candidate, build instead with:

```powershell
.\packaging\build-smart-pack.ps1 -Accelerator cuda
```

This downloads the official signed Python embeddable runtime, pinned primary runtime dependencies and both pinned model checkpoints from their model repositories. It tests actual inference of both models on a synthetic picture with offline mode and Python socket connection blocking in the inference process (not an OS firewall). The build may use several GB of temporary storage and takes time on slower connections. The CUDA variant is substantially larger; download only one variant and do not mix the two runtimes.

For a test build, the Offline Smart Select model workflow provides the bundled CPU installer and the experimental standalone CUDA candidate after their checks pass. Artifacts expire after seven days. The standalone pack is not an installer and is not required for manual editing.

The builder resolves the official PyTorch wheels directly from their selected index, and resolves other dependencies using PyPI. It records exact resolved versions, origins and available wheel hashes in dependency-report.json. Each model checkpoint is pinned to a revision and a published SHA-256 digest; the worker checks the digest before loading weights. This prevents accidental corruption or unexpected checkpoint substitution, not arbitrary tampering with user-writable source/runtime files. A reproducible, enforced transitive dependency lock, advisory remediation and redistribution-license review, physical-device testing and installer signing are still release gates. Do not redistribute an unreviewed pack as an official release. Use only a trusted build, verify the supplied checksums and retain all dependency and model notices.

On your Windows test machine, quit Point Drop. Copy the completed pack folder to:

```text
%LOCALAPPDATA%\PointDrop\SmartSelect
```

The folder must contain `runtime\python.exe`, `model\model.safetensors` and `matting\model.safetensors` plus their respective configurations. Replace the old pack with the updated pack while Point Drop is closed; the old pack is still supported for segmentation without refinement. No Python installation or internet should be needed on the target machine once the validated pack is copied. A supported Microsoft Visual C++ runtime may be required by PyTorch. Do not install unsigned third-party runtimes.

## Use the tool

Open an image in Create and click Smart Select. Wait for the local model to load. Click a subject with Keep selected. Add Keep and Remove clicks to refine the same image. Switch masks to compare up to three options and turn on Preview cutout to see transparency. Apply changes only after reviewing the selection. Cancel at any time. Startup, selection, color processing and fallback show activity; native refinement shows actual tile counts, including tiles that need no inference (not a time-remaining estimate). Apply creates one undo snapshot and preserves existing transparency and the click point. Original RGB is retained unless optional halo correction is enabled. Manual tools still work when the AI pack is absent.

### GPU acceleration (Beta 4)

The ordinary CPU pack works without a discrete GPU. The optional NVIDIA CUDA pack contains PyTorch 2.8 built for CUDA 12.8. With a supported NVIDIA GPU and compatible installed driver, Smart Select automatically executes SAM and ViTMatte tensors on CUDA. It uses full precision. If no compatible CUDA device is detected, it uses CPU. If CUDA initialization or inference raises a recoverable runtime/OS error (including memory exhaustion), the worker discards GPU models and cached embeddings, retries the failed request on CPU, and remains on CPU for that session. The dialog displays the detected backend. Color correction and tile compositing stay on CPU. A fatal driver/process crash cannot be caught inside the worker; use the standard CPU pack if the CUDA runtime cannot start.

To explicitly disable CUDA for a troubleshooting session, close Point Drop, then launch it from PowerShell:

```powershell
$env:POINTDROP_AI_DEVICE = "cpu"
& "$env:LOCALAPPDATA\Programs\Point Drop\PointDrop.exe"
```

Close the PowerShell window afterward to restore its default environment. Hardware-accelerated inference must be validated on a physical supported NVIDIA GPU; the standard Windows CI runner exercises the CUDA pack on CPU without a graphics device. To require CUDA success in a local model smoke test, set `POINTDROP_EXPECT_DEVICE=cuda` and run the existing smoke script with the CUDA runtime. AMD and Intel GPU acceleration are not yet supported; CPU remains available. No network connection is needed for either pack after installation, but a compatible driver must already be installed.

### Refine edges (Beta 3+)

After selecting a subject, choose Narrow, Normal or Wide and click **Refine edges**. ViTMatte estimates partial alpha inside the uncertainty band around the selected SAM mask, not a generic blur. Wider bands permit more correction at the cost of potentially changing more of the boundary. Toggle **Show refined edges** to compare raw and refined selections. The original mask remains available. Adding a new Keep/Remove point clears previous refined results; refining a different candidate works independently. A failed refinement retains your original mask.

Choose **Native** (default) to process original pixels in overlapping tiles up to 896 pixels per side, blending predictions only in uncertain edge regions. This preserves native output resolution and avoids downsampling, but can be considerably slower on large images; CPU inference and overlap accumulators use additional memory. The editor's 20 megapixel limit remains. **Fast** retains Beta 2's resized-crop mode (maximum 1024 pixels on its longest edge). Tiles with no confident foreground seed retain their original selection where no other tile has a prediction.

Enable **Reduce background color halos** to compare a locally estimated background-color correction. It estimates nearby background from confidently excluded opaque pixels and only modifies RGB of newly partially selected pixels that were originally opaque. Existing alpha, fully selected original color and dimensions are preserved. Correction is optional and disabled by default; uneven backgrounds, very low opacity, and complex materials can produce inaccurate colors. Toggle it off to retain original RGB. No source pixels change until Apply; Undo restores the original.

The model cannot recover omitted strands far outside the chosen mask or reliably separate every translucent object. The Beta 5 build runs real-photo smoke/latency tests on the public-domain NASA astronaut photograph and CC0 Chelsea cat photograph using verified scikit-image fixture hashes. The separate benchmark artifact contains cutout previews and timing metrics; it is not a ground-truth accuracy benchmark. GPU performance measurement, comprehensive photo-quality evaluation and better foreground color estimation remain future work. CPU first-click latency and peak memory are not yet measured on physical Windows hardware. See the roadmap for the benchmark and release gates.

Temporary image and masks are private local files in the OS temporary directory, removed when the worker closes normally. A sudden process or machine termination may leave temporary files.

Model: [Meta SAM 2.1 Base Plus](https://huggingface.co/facebook/sam2.1-hiera-base-plus/tree/b7320756a13354e7530a63935656d35b2f91a290) (Apache-2.0 model card). Runtime: [PyTorch](https://pytorch.org/) and [Transformers](https://huggingface.co/docs/transformers/v4.57.3/en/model_doc/sam2).

Matting model: [ViTMatte Small Composition-1k](https://huggingface.co/hustvl/vitmatte-small-composition-1k/tree/6a58ad7646403c1df626fbd746900aec7361ea1d) (Apache-2.0 model card; pinned safetensors only, approximately 103 MB of additional weights).

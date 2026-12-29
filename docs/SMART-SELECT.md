# Smart Select — experimental Windows AI preview

Point Drop's existing manual editing works without an AI pack. The optional Smart Select CPU pack uses pinned Meta SAM 2.1 Base Plus and ViTMatte Small (Composition-1k) safetensors models via Transformers and PyTorch. Model inference is local, with offline flags set before imports and explicit network connections blocked in the worker. Point Drop never downloads a model or sends an image to a server. Building the AI pack is the only step that requires internet.

## Build or install a pack

The build is for Windows x64 with Python 3.12 and pip available. From a checked-out, reviewed Point Drop source tree run:

```powershell
.\packaging\build-smart-pack.ps1
```

This downloads the official signed Python embeddable runtime, pinned primary runtime dependencies and both pinned model checkpoints from their model repositories. It tests actual inference of both models on a synthetic picture with offline mode and Python socket connection blocking in the inference process (not an OS firewall). The build may use several GB of temporary storage and takes time on slower connections.

For a test build, the Offline Smart Select model workflow provides a downloadable candidate artifact after the smoke test passes. Download and extract the artifact on the test machine; then put its contents into the folder below. Artifacts expire after seven days. The pack is not an installer and is not required for manual editing.

The package is a development candidate until Windows tests and full transitive dependency lock and dependency/model redistribution review are completed. Do not redistribute an unreviewed pack as an official release. Use only a trusted build, verify the supplied checksums and retain all dependency and model notices.

On your Windows test machine, quit Point Drop. Copy the completed pack folder to:

```text
%LOCALAPPDATA%\PointDrop\SmartSelect
```

The folder must contain `runtime\python.exe`, `model\model.safetensors` and `matting\model.safetensors` plus their respective configurations. Replace the old pack with the updated pack while Point Drop is closed; the old pack is still supported for segmentation without refinement. No Python installation or internet should be needed on the target machine once the validated pack is copied. A supported Microsoft Visual C++ runtime may be required by PyTorch. Do not install unsigned third-party runtimes.

## Use the tool

Open an image in Create and click Smart Select. Wait for the local model to load. Click a subject with Keep selected. Add Keep and Remove clicks to refine the same image. Switch masks to compare up to three options and turn on Preview cutout to see transparency. Apply changes only after reviewing the selection. Cancel at any time. Apply creates one undo snapshot and preserves existing transparency and the click point. Original RGB is retained unless optional halo correction is enabled. Manual tools still work when the AI pack is absent.

### Refine edges (Beta 3)

After selecting a subject, choose Narrow, Normal or Wide and click **Refine edges**. ViTMatte estimates partial alpha inside the uncertainty band around the selected SAM mask, not a generic blur. Wider bands permit more correction at the cost of potentially changing more of the boundary. Toggle **Show refined edges** to compare raw and refined selections. The original mask remains available. Adding a new Keep/Remove point clears previous refined results; refining a different candidate works independently. A failed refinement retains your original mask.

Choose **Native** (default) to process original pixels in overlapping tiles up to 896 pixels per side, blending predictions only in uncertain edge regions. This preserves native output resolution and avoids downsampling, but can be considerably slower on large images; CPU inference and overlap accumulators use additional memory. The editor's 20 megapixel limit remains. **Fast** retains Beta 2's resized-crop mode (maximum 1024 pixels on its longest edge). Tiles with no confident foreground seed retain their original selection where no other tile has a prediction.

Enable **Reduce background color halos** to compare a locally estimated background-color correction. It estimates nearby background from confidently excluded opaque pixels and only modifies RGB of newly partially selected pixels that were originally opaque. Existing alpha, fully selected original color and dimensions are preserved. Correction is optional and disabled by default; uneven backgrounds, very low opacity, and complex materials can produce inaccurate colors. Toggle it off to retain original RGB. No source pixels change until Apply; Undo restores the original.

The model cannot recover omitted strands far outside the chosen mask or reliably separate every translucent object. Real-photo benchmarking, GPU optimization and better foreground color estimation remain future work. CPU first-click latency and peak memory are not yet measured on physical Windows hardware. See the roadmap for the benchmark and release gates.

Temporary image and masks are private local files in the OS temporary directory, removed when the worker closes normally. A sudden process or machine termination may leave temporary files.

Model: [Meta SAM 2.1 Base Plus](https://huggingface.co/facebook/sam2.1-hiera-base-plus/tree/b7320756a13354e7530a63935656d35b2f91a290) (Apache-2.0 model card). Runtime: [PyTorch](https://pytorch.org/) and [Transformers](https://huggingface.co/docs/transformers/v4.57.3/en/model_doc/sam2).

Matting model: [ViTMatte Small Composition-1k](https://huggingface.co/hustvl/vitmatte-small-composition-1k/tree/6a58ad7646403c1df626fbd746900aec7361ea1d) (Apache-2.0 model card; pinned safetensors only, approximately 103 MB of additional weights).

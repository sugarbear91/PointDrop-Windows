# Smart Select — experimental Windows AI preview

Point Drop's existing manual editing works without an AI pack. The optional Smart Select CPU pack uses the pinned Meta SAM 2.1 Base Plus safetensors model via Transformers and PyTorch. Model inference is local, with offline flags set before imports and explicit network connections blocked in the worker. Point Drop never downloads a model or sends an image to a server. Building the AI pack is the only step that requires internet.

## Build or install a pack

The build is for Windows x64 with Python 3.12 and pip available. From a checked-out, reviewed Point Drop source tree run:

```powershell
.\packaging\build-smart-pack.ps1
```

This downloads the official signed Python embeddable runtime, pinned primary runtime dependencies and the pinned model weights from the official model repository. It tests actual inference on a synthetic photo with network access disabled in the inference process. The build may use several GB of temporary storage and takes time on slower connections.

For a test build, the Offline Smart Select model workflow provides a downloadable candidate artifact after the smoke test passes. Download and extract the artifact on the test machine; then put its contents into the folder below. Artifacts expire after seven days. The pack is not an installer and is not required for manual editing.

The package is a development candidate until Windows tests and full transitive dependency lock and dependency/model redistribution review are completed. Do not redistribute an unreviewed pack as an official release. Use only a trusted build, verify the supplied checksums and retain all dependency and model notices.

On your Windows test machine, quit Point Drop. Copy the completed pack folder to:

```text
%LOCALAPPDATA%\PointDrop\SmartSelect
```

The folder must contain `runtime\python.exe` and `model\model.safetensors` plus the model configuration. No Python installation or internet should be needed on the target machine once the validated pack is copied. A supported Microsoft Visual C++ runtime may be required by PyTorch. Do not install unsigned third-party runtimes.

## Use the tool

Open an image in Create and click Smart Select. Wait for the local model to load. Click a subject with Keep selected. Add Keep and Remove clicks to refine the same image. Switch masks to compare up to three options and turn on Preview cutout to see transparency. Apply changes only after reviewing the selection. Cancel at any time. Apply creates one undo snapshot and retains the original RGB, existing transparency and click point. Manual tools still work when the AI pack is absent.

This first preview uses segmentation masks. Fine alpha matting of fur, hair, glass and soft edges is future work. CPU first-click latency and peak memory are not yet measured on physical Windows hardware. See the roadmap for the benchmark and release gates.

Temporary image and masks are private local files in the OS temporary directory, removed when the worker closes normally. A sudden process or machine termination may leave temporary files.

Model: [Meta SAM 2.1 Base Plus](https://huggingface.co/facebook/sam2.1-hiera-base-plus/tree/b7320756a13354e7530a63935656d35b2f91a290) (Apache-2.0 model card). Runtime: [PyTorch](https://pytorch.org/) and [Transformers](https://huggingface.co/docs/transformers/v4.57.3/en/model_doc/sam2).

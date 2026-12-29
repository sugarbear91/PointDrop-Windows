# Point Drop for Windows — development roadmap

## Product direction

Make subject isolation as simple as clicking the desired object in a photo. Point Drop will keep a local, editable transparent cutout that can be used as a mouse cursor. The existing crop, outline, eraser, hotspot, library and reactive animation workflow remains available. Quality matters more than keeping the optional AI components unusually small. The core editor will stay free, offline-capable and usable without those components.

Current status: the Windows beta has manual crop, outline and erase tools. Smart Select is being implemented on a development branch as an optional local CPU model pack. Model quality, latency and Windows compatibility still require validation. The milestones below remain the release gates.

## Milestone 1 — measure and choose the segmentation model

- Add a repeatable comparison harness, with synthetic and permissively licensed photos. Cover people, animals, vehicles, equipment, small foreground objects, overlapping subjects, similarly colored backgrounds, hair, fur, thin spokes and holes in objects.
- Benchmark Meta SAM 2.1 Hiera small and base-plus as quality candidates. Include tiny as the lower-resource comparison and large as the maximum-quality comparator. Use positive and negative clicks and compare multiple candidate masks. Start with the upstream PyTorch implementation as a reference and test on Windows; it may require a separate larger environment.
- Compare MobileSAM as a lightweight fallback. Larger model parameter counts alone do not prove better single-image cursor cutouts.
- Record segmentation overlap (IoU), boundary accuracy, unwanted background retained, subject detail lost, first-click time, follow-up click time, peak RAM/VRAM, interpreter startup and model storage. Evaluate on actual cursor renders at 32, 48, 64, 96 and 128 px, as well as native master resolution.
- Select a model using Windows measurements and representative visual examples. Preserve the test fixtures, model versions and results. No release-quality claims before this comparison.

Reference sizes from SAM 2.1 upstream: tiny 38.9M parameters, small 46M, base-plus 80.8M and large 224.4M. Raw FP32 parameter storage alone is roughly 156, 184, 323 and 898 MB respectively (decimal MB, not actual installer or memory estimates). Runtime, working buffers and graph files add overhead. Do not promise GPU benchmark results from upstream on regular Windows PCs.

## Milestone 2 — Smart Select

- Add **Smart Select** beside the manual editing tools. Click a person, animal or object to preview its mask. Highlight retained pixels and show the original image with the selection boundary.
- Provide **Add to selection** and **Remove from selection** clicks, an optional box prompt and alternate candidate selection for ambiguous objects such as a whole person versus a jacket.
- Offer **Preview**, **Apply cutout**, **Cancel** and **Reset selection**. Applying changes alpha only; preserve the original color pixels, transparency and editable master, with one full undo step. Saving still requires the user's explicit action.
- Reuse the image embedding for follow-up clicks. Keep zoom, pan, source-coordinate mapping, existing click point, existing collection and manual editor consistent. Do not apply a mask to a different image after changing documents.
- Run inference away from the Tk event loop with a bounded worker and request IDs. Show progress and errors, discard stale results, support cancellation, avoid unbounded queues and release cached embeddings when the image changes.
- Prototype with a pinned reference model. Then validate an exported ONNX encoder/decoder against the reference on the same fixtures, including preprocessing, point coordinate transforms and output mask alignment. Do not ship an export with materially degraded masks.

## Milestone 3 — clean edges and real transparency

Object selection is different from alpha matting. The first stage identifies the object. The second stage estimates partially transparent boundary pixels.

- Derive a narrow uncertain edge band (trimap) from the selected mask. Evaluate an alpha matting model such as ViTMatte against a simpler guided refinement baseline. Optionally compare BiRefNet for automatic foreground suggestions; do not allow a foreground-only model to silently replace the user's clicked subject.
- Preserve internal holes, thin structures, hair/fur and semitransparency. Prevent detached mask islands from being retained by default, while allowing intentional disconnected selections. Avoid aggressive smoothing that erases small details.
- Limit refinement to the uncertain boundary and preserve trusted foreground/background pixels. Evaluate optional edge color decontamination for dark or light halos around the selected object.
- Show a zoomable checkerboard preview and previews on both white and black. Provide adjustable edge refinement, a reset option, manual erase/restore and undo. Keep alpha math consistent through crop, resample, PNG and CUR output.
- Compare mask and alpha quality against the original manual workflow. Record difficult failures rather than hiding them.

## Milestone 4 — Windows acceleration and optional AI pack

- Preserve CPU inference as a supported fallback. Benchmark reference PyTorch first, then ONNX Runtime CPU and acceleration where model export and operator support are verified.
- Evaluate Windows ML for supported Windows 11 hardware, and DirectML as a compatibility candidate. Test on NVIDIA, AMD and Intel systems where available. Hardware provider choice is conditional on actual driver and runtime support. A GPU is recommended for larger models, but the basic editor must never require one.
- Offer a balanced default model and a higher-quality model choice only if benchmarks justify the larger download. Test an optional compact profile for low-memory systems.
- Keep the base installer lean. Offer a separately versioned AI pack downloaded only with user approval, with a fully offline installer option. No background downloads or paid API calls. When installed, all inference runs on-device.
- Audit redistribution rights for each exact model checkpoint, source, exporter, runtime and transitive dependency before publishing. Retain required license notices, pin dependency/model versions and SHA-256 digests, verify package contents, and use non-executable graph/weight formats where feasible. Never load arbitrary pickle checkpoints from users or unverified download URLs. Reject custom graph operators unless required and reviewed.
- Apply image dimension and decompression limits, validate model input/output shapes, and cap memory requirements; a failed inference must leave the image unchanged. Use signed build provenance, protected branches and immutable releases where available. No new administrator privilege or changes to Windows security settings.

## Milestone 5 — Windows beta acceptance and distribution

Suggested next release series: v0.2.0-beta.1 (Smart Select preview), subsequent beta with quality refinement, then release candidate after hardware validation. These are milestones, not a calendar promise.

Proposed acceptance targets, to confirm against the baseline:
- At least 90% of the curated representative object cases produce an acceptable subject selection with one positive click, and remaining cases can be corrected with a small number of additional clicks. Report the overall result and breakdown by difficult category; replace target with measured results if not met.
- Measure edge accuracy and visual halos on at least 50 annotated images with difficult boundaries. Document where manual editing is still needed.
- Aim for first-click preview within 3 seconds on the chosen GPU test configuration and within 15 seconds on a representative CPU-only machine; follow-up clicks should feel interactive after embedding. Record exact hardware, model, input size and measured p50/p95. These are targets, not verified claims.
- Verify non-destructive preview/cancel, undo, repeated clicks, crop, rotate, zoom, alpha export, click point, Windows cursor roles, reactive animation and cross-platform package round trips.
- Check low memory, missing/corrupt model, CPU-only mode, no network, cancellation, rapid image switches, high DPI and multiple monitors.
- Test on a clean Windows 11 standard-user account with and without AI packs. Run existing regression tests and installation smoke checks. Confirm package checksums and licensing. Do not call it stable until physical Windows desktop acceptance is complete.

## Existing Windows beta work to retain

- Validate display scaling, multiple monitors, app-specific pointer behavior and recovery on Windows 11 hardware.
- Test the release on a separate offline computer with a standard user account.
- Record cold startup time, memory use and battery impact while minimized.
- Review installer signing and public distribution with the maintainer.
- Evaluate ARM64 and accessible keyboard navigation with real-device feedback.
- Maintain portable package compatibility with Linux and macOS. Preserve offline editing and opt-in reactive sessions.
- Keep platform releases independent. Mac and Linux can adopt the AI approach later following separate performance and compatibility validation.

## Technical references

- [Meta SAM 2 and model checkpoints](https://github.com/facebookresearch/sam2)
- [MobileSAM](https://github.com/ChaoningZhang/MobileSAM)
- [ViTMatte](https://github.com/hustvl/ViTMatte)
- [BiRefNet](https://github.com/ZhengPeng7/BiRefNet)
- [ONNX Runtime DirectML](https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html)
- [Windows ML supported execution providers](https://learn.microsoft.com/windows/ai/new-windows-ml/supported-execution-providers)

Reviewed 29 December 2026. Upstream documentation and redistribution terms must be rechecked when choosing the production artifacts.

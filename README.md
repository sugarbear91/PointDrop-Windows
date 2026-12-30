![Point Drop for Windows 11](docs/point-drop.svg)

[Linux](https://github.com/sugarbear91/PointDrop)  ·  **Windows**  ·  [Mac](https://github.com/sugarbear91/PointDrop-macOS)  ·  [User guide](docs/Guide.txt)  ·  [Report a bug](https://github.com/sugarbear91/PointDrop-Windows/issues/new/choose)  ·  [Security](SECURITY.md)

Turn a photo or drawing into a Windows pointer. Set the exact click point, animate a held click and export a Windows cursor file.

## [Download Point Drop for Windows 11 x64 (.exe)](https://github.com/sugarbear91/PointDrop-Windows/releases/download/v0.1.0-beta.1/PointDrop-Windows-11-x64-0.1.0-beta.1-Setup.exe)

v0.1.0-beta.1 · Beta · Intel and AMD · [Release notes](https://github.com/sugarbear91/PointDrop-Windows/releases/tag/v0.1.0-beta.1) · [SHA-256 checksums](https://github.com/sugarbear91/PointDrop-Windows/releases/download/v0.1.0-beta.1/SHA256SUMS.txt)

One installer includes the Python runtime, Tcl/Tk, Pillow, drag and drop and the native Windows helper. Run Setup as your normal user. Open **Point Drop** from Start. You can copy Setup to a USB drive for offline installation. No GitHub account is required to download it. The installed app works offline without an account.

This is an unsigned beta for Intel and AMD x64 PCs. Windows may warn about an unknown publisher. Verify the source and [download checksum](docs/TROUBLESHOOTING.md) before installing. Automated checks run on Windows Server 2025. Physical Windows 11 desktop testing is still pending.

Future official builds will include GitHub-signed build provenance. See [signature verification](docs/RELEASING.md#verify-signed-build-provenance). The current installer predates this protection.

## Current development preview

The v0.2.0-beta.9 manual editor candidate drops the experimental AI pipeline.
It adds **Cut out to keep** and **Cut out to remove**, with connected outline
points, an Apply button and a smoother divider. Applied cursors now stay active when the editor closes; Restore Windows turns them off. The public download above
remains the original tested release until the new candidate is accepted.
Beta 9 expands Reactive to a scrollable thumbnail grid, 128 frames, all 13
supported Windows roles, bulk selection, timing and reordering, Clear all
and Undo. Oversized GIFs can be fitted across the entire animation or
trimmed to available slots. No AI or new runtime dependencies.

## Try it in a minute

1. Drag a photo into **Create**. Crop around the face. In the new candidate, choose **Cut out to keep**, click around the edges and select **Apply**. The original beta uses Outline / Finish outline.
2. Choose 48 px. Click **Click point**, mark the tip and save.
3. Under **Cursor roles**, choose it for **Normal** and click **Apply roles**. In Beta 8 you can close the editor and keep the cursor active.
4. Choose **Restore Windows** to return to the saved scheme.

| What you want | Where to go |
| --- | --- |
| Clean up a detailed photo | Ctrl + wheel, middle drag, brush slider, right-click undo |
| Keep two revisions | My cursors → Edit → Save copy |
| Use a Tom at rest and a Jerry on click | Reactive → Tom under Released → Jerry under Held → Use only → Start reactive |
| Move a Linux collection over USB | Import .pdrop, .pdropset or .pdropanime |
| Use a Windows cursor file elsewhere | Create → Export .cur |

**Limits.** Windows supplies 13 supported roles. App-specific cursors, secure desktops and some web content can ignore changes. Reactive mode samples the physical left button. Very short clicks may be missed. High-DPI rendering and oversized cursors need real-device testing. Beta 8 and later changes survive editor exit during the current Windows login session; Windows can reset them on theme changes or sign-out. Saved artwork and assignments survive restart.

## Share a cursor

| File | What travels with it |
| --- | --- |
| `.pdrop` | One editable cursor and its click point |
| `.pdropset` | A collection of cursors and role assignments |
| `.pdropanime` | Released artwork, held frames and playback settings |

Export the package, move it to the other computer and import it in Point Drop. Check the assignments before applying them. Supported pointer shapes vary by platform. Animations above older applications’ frame or role limits require a compatible version.

## For testers and developers

[![Build checks](https://github.com/sugarbear91/PointDrop-Windows/actions/workflows/windows.yml/badge.svg?branch=main)](https://github.com/sugarbear91/PointDrop-Windows/actions/workflows/windows.yml) · [MIT license](LICENSE)

- [Offline guide](docs/Guide.txt) and [beta acceptance checklist](docs/BETA-TEST-CHECKLIST.md)
- [How it works](docs/ARCHITECTURE.md) and [build and release procedure](docs/RELEASING.md)
- [Report an issue](https://github.com/sugarbear91/PointDrop-Windows/issues/new/choose) or read the [security policy](SECURITY.md)
- [Changelog](CHANGELOG.md), [roadmap](ROADMAP.md), [contribution guide](CONTRIBUTING.md) and [community expectations](CODE_OF_CONDUCT.md)

## Open source, official downloads

Point Drop is free and open source under the [MIT license](LICENSE). Anyone can download or fork the project and modify their own copy. Public access does not grant permission to write to the official repository. Proposed changes are reviewed by the maintainer before acceptance. Obtain official installers from this repository's [Releases](https://github.com/sugarbear91/PointDrop-Windows/releases), not third-party forks or repackaged copies. No personal cursor collection is bundled.

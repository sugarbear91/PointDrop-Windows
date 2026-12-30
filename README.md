![Point Drop for Windows 11](docs/point-drop.svg)

[Linux](https://github.com/sugarbear91/PointDrop)  ·  **Windows**  ·  [Mac](https://github.com/sugarbear91/PointDrop-macOS)  ·  [User guide](docs/Guide.txt)  ·  [Report a bug](https://github.com/sugarbear91/PointDrop-Windows/issues/new/choose)  ·  [Security](SECURITY.md)

Turn a photo or drawing into a Windows pointer. Set the exact click point, animate a held click and export a Windows cursor file.

## [Download Point Drop for Windows 11 x64 (.exe)](https://github.com/sugarbear91/PointDrop-Windows/releases/download/v0.1.0/PointDrop-Windows-11-x64-0.1.0-Setup.exe)

v0.1.0 · Current release · Intel and AMD · [Release notes](https://github.com/sugarbear91/PointDrop-Windows/releases/tag/v0.1.0) · [SHA-256 checksums](https://github.com/sugarbear91/PointDrop-Windows/releases/download/v0.1.0/SHA256SUMS.txt)

One installer includes the Python runtime, Tcl/Tk, Pillow, drag and drop and the native Windows helper. Run Setup as your normal user. Open **Point Drop** from Start. You can copy Setup to a USB drive for offline installation. No GitHub account is required to download it. The installed app works offline without an account.

This is a free, offline Windows 11 x64 application. The installer does not include AI, require an account or download additional components. It is not Authenticode-signed; Windows may still warn about an unknown publisher. Keep Windows security protections enabled.

## What's new in v0.1.0

- **Create:** connected click-to-outline cutouts (keep or remove), precise erasing, crop, rotate, undo, hotspot and a responsive divider.
- **Reactive:** actual frame thumbnails, continuous held-click animation, 128 frames, 13 Windows roles, bulk selection, reordering, timing, deletion, Clear all, Undo and GIF fitting.
- **Persistent pointers:** close the editor and keep your pointer active until Restore Windows or Windows resets the login session.
- **Offline:** one small installer, no AI or network runtime dependencies.
- **Trusted distribution:** tested by Windows CI, dependency audit, SHA-256 checksums and signed GitHub build provenance. See [verification](docs/RELEASING.md#verify-signed-build-provenance).

[Archived Beta 1](https://github.com/sugarbear91/PointDrop-Windows/releases/tag/v0.1.0-beta.1) is retained for historical reference; use v0.1.0 for new installations.

## Try it in a minute

1. Drag a photo into **Create**. Crop around the face. Choose **Cut out to keep**, click around the edges and select **Apply**.
2. Choose 48 px. Click **Click point**, mark the tip and save.
3. Under **Cursor roles**, choose it for **Normal** and click **Apply roles**. You can close the editor and keep the cursor active.
4. Choose **Restore Windows** to return to the saved scheme.

| What you want | Where to go |
| --- | --- |
| Clean up a detailed photo | Ctrl + wheel, middle drag, brush slider, right-click undo |
| Keep two revisions | My cursors → Edit → Save copy |
| Use a Tom at rest and a Jerry on click | Reactive → Tom under Released → Jerry under Held → Use only → Start reactive |
| Move a Linux collection over USB | Import .pdrop, .pdropset or .pdropanime |
| Use a Windows cursor file elsewhere | Create → Export .cur |

**Limits.** Windows supplies 13 supported roles. App-specific cursors, secure desktops and some web content can ignore changes. Reactive mode samples the physical left button. Very short clicks may be missed. Automated testing runs on Windows Server 2025, and the maintainer has tested the reactive preview on a Windows laptop. Different hardware, high-DPI rendering and oversized cursors may still behave differently. Changes survive editor exit during the current Windows login session; Windows can reset them on theme changes or sign-out. Saved artwork and assignments survive restart.

## Share a cursor

| File | What travels with it |
| --- | --- |
| `.pdrop` | One editable cursor and its click point |
| `.pdropset` | A collection of cursors and role assignments |
| `.pdropanime` | Released artwork, held frames and playback settings |

Export the package, move it to the other computer and import it in Point Drop. Check the assignments before applying them. Supported pointer shapes vary by platform. Animations above older applications’ frame or role limits require a compatible version.

## For testers and developers

[![Build checks](https://github.com/sugarbear91/PointDrop-Windows/actions/workflows/windows.yml/badge.svg?branch=main)](https://github.com/sugarbear91/PointDrop-Windows/actions/workflows/windows.yml) · [MIT license](LICENSE)

- [Offline guide](docs/Guide.txt) and [desktop acceptance checklist](docs/BETA-TEST-CHECKLIST.md)
- [How it works](docs/ARCHITECTURE.md) and [build and release procedure](docs/RELEASING.md)
- [Report an issue](https://github.com/sugarbear91/PointDrop-Windows/issues/new/choose) or read the [security policy](SECURITY.md)
- [Changelog](CHANGELOG.md), [roadmap](ROADMAP.md), [contribution guide](CONTRIBUTING.md) and [community expectations](CODE_OF_CONDUCT.md)

## Open source, official downloads

Point Drop is free and open source under the [MIT license](LICENSE). Anyone can download or fork the project and modify their own copy. Public access does not grant permission to write to the official repository. Proposed changes are reviewed by the maintainer before acceptance. Obtain official installers from this repository's [Releases](https://github.com/sugarbear91/PointDrop-Windows/releases), not third-party forks or repackaged copies. No personal cursor collection is bundled.

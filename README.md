# Point Drop for Windows 11

<img src="pointdrop/pointdrop.png" width="84" alt="Point Drop">

Turn a photo, a screenshot or a drawing into a mouse pointer. Cut around the subject, choose the exact click point and try it across Windows. Switch to a second image or play a sequence while you hold the left mouse button.

[![Windows build and install tests](https://github.com/sugarbear91/PointDrop-Windows/actions/workflows/windows.yml/badge.svg)](https://github.com/sugarbear91/PointDrop-Windows/actions/workflows/windows.yml)
[MIT license](LICENSE) · [Guide](docs/Guide.txt) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Linux edition](https://github.com/sugarbear91/PointDrop)

## Install the Windows beta

**[Download Point Drop for Windows 11 x64](https://github.com/sugarbear91/PointDrop-Windows/releases/download/v0.1.0-beta.1/PointDrop-Windows-11-x64-0.1.0-beta.1-Setup.exe)**

One installer includes the Python runtime, Tcl/Tk, Pillow, drag and drop and the native Windows helper. Run Setup as your normal user. Open **Point Drop** from Start. You can copy Setup to a USB drive for offline installation. No GitHub account is required to download it. The installed app works offline without an account.

This is an unsigned beta for Intel and AMD x64 PCs. Windows may warn about an unknown publisher. Verify the source and [download checksum](docs/TROUBLESHOOTING.md) before installing. Automated checks run on Windows Server 2025. Physical Windows 11 desktop testing is still pending.

Future official builds will include GitHub-signed build provenance. See [signature verification](docs/RELEASING.md#verify-signed-build-provenance). The current installer predates this protection.

## Try it in a minute

1. Drag a photo into **Create**. Crop around the face. Pick **Outline**, click around the edges and finish the outline.
2. Choose 48 px. Click **Click point**, mark the tip and save.
3. Under **Cursor roles**, choose it for **Normal** and click **Apply roles**. Keep the editor minimized while you work.
4. Choose **Restore Windows** or exit to return to the saved scheme.

| What you want | Where to go |
| --- | --- |
| Clean up a detailed photo | Ctrl + wheel, middle drag, brush slider, right-click undo |
| Keep two revisions | My cursors → Edit → Save copy |
| Use a rat at rest and a cat on click | Reactive → rat under Released → cat under Held → Use only this → Start reactive |
| Move a Linux collection over USB | Import .pdrop, .pdropset or .pdropanime |
| Use a Windows cursor file elsewhere | Create → Export .cur |

**Limits.** Windows supplies 13 supported roles. App-specific cursors, secure desktops and some web content can ignore changes. Reactive mode samples the physical left button. Very short clicks may be missed. High-DPI rendering and oversized cursors need real-device testing. Changes last for the current Point Drop session. Saved artwork and assignments survive restart.

## For testers and developers

- [Offline guide](docs/Guide.txt) and [beta acceptance checklist](docs/BETA-TEST-CHECKLIST.md)
- [How it works](docs/ARCHITECTURE.md) and [build and release procedure](docs/RELEASING.md)
- [Report an issue](https://github.com/sugarbear91/PointDrop-Windows/issues/new/choose) or read the [security policy](SECURITY.md)
- [Changelog](CHANGELOG.md), [roadmap](ROADMAP.md), [contribution guide](CONTRIBUTING.md) and [community expectations](CODE_OF_CONDUCT.md)

## Open source, official downloads

Point Drop is free and open source under the [MIT license](LICENSE). Anyone can download or fork the project and modify their own copy. Public access does not grant permission to write to the official repository. Proposed changes are reviewed by the maintainer before acceptance. Obtain official installers from this repository's [Releases](https://github.com/sugarbear91/PointDrop-Windows/releases), not third-party forks or repackaged copies. No personal cursor collection is bundled.


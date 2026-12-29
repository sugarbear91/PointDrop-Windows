# Release history

## 0.2.0-beta.8 · Persistent login-session cursors

- Closing the editor keeps static and reactive cursors active. Reopening detects the existing session; Restore Windows (including the Start-menu shortcut) stops it.
- Static helper sleeps until stopped. Reactive animation continues locally without the editor. No permanent registry changes or startup task.
- Setup stops the old helper and restores the Windows scheme before update or uninstall.

## 0.2.0-beta.7 · Manual editing preview

- Two explicit click-to-outline modes: Cut out to keep and Cut out to remove. Apply commits a hard-edged cutout, Clear cancels it, and Undo restores the image.
- Solid connecting lines and a dashed live guide to the mouse and first point.
- Divider uses a drag indicator and resizes the workspace on release; cached cursor preview avoids unnecessary re-rendering.
- Single lightweight offline installer; no AI or Magic Eraser. Upgrades remove the old bundled experimental AI payload.
- Build records installer and installed size, limits setup to 20 MB, and records dependency advisory checks.


## 0.1.0-beta.1 · First Windows 11 x64 beta

- Standalone per-user Setup with bundled runtime, offline help and recovery shortcut.
- Drag and drop, clipboard paste, high-resolution editing, adjustable eraser, polygon cutout, crop, rotate, trim, zoom, pan and undo.
- Local collection with editable masters, revision tracking, favorites and duplication.
- Native CUR export and temporary cursor assignments for 13 Windows roles.
- Released and held images, GIF sequences, adjustable timing and manual activation.
- Import and export of Linux-compatible cursor, collection and animation packages.
- Automated Windows builds and installed-app lifecycle tests.

Windows has its own version numbers. The Linux project retains its existing releases.

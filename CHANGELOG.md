# Release history

## 0.1.0 · First official Windows release

- Promotes the accepted manual-editor and reactive Beta 9 build to the first official v0.1.0 release.
- Combines the manual cutouts, persistent pointers and expanded Reactive workspace described in the development history below.
- Includes SHA-256 checksums, a SHA-256-pinned dependency lock, a required OSV dependency audit with verified ImageMath exclusion and signed GitHub build provenance.
- Retains v0.1.0-beta.1 as an archived prerelease. Internal 0.2.0 beta numbers were development candidates, not public version tags.

### Development history (pre-release candidates)

### 0.2.0-beta.9 · Reactive workspace

- Actual thumbnails, frame duration and scrollable queue; click, Ctrl/Shift,
  drag a selection box, Ctrl+A, reorder via grip, edit timing in bulk.
- Clear all affects held frames only; 12 frame edits can be undone per session.
- 128 held frames, all 13 supported Windows roles; Select all / Deselect all.
- GIF fit samples the whole source and combines delays; Keep first and Cancel
  remain alternatives. Bounded decode protects against oversized imports.
- Same offline runtime, native helper, and persistent cursor behavior.
- Automated native capacity checks at 32, 64, 128, 256 and 512 frames;
  production remains limited to 128 pending physical-device testing.

### 0.2.0-beta.8 · Persistent login-session cursors

- Closing the editor keeps static and reactive cursors active. Reopening detects the existing session; Restore Windows (including the Start-menu shortcut) stops it.
- Static helper sleeps until stopped. Reactive animation continues locally without the editor. No permanent registry changes or startup task.
- Setup stops the old helper and restores the Windows scheme before update or uninstall.

### 0.2.0-beta.7 · Manual editing preview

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

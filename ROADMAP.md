# Point Drop for Windows — development roadmap

The goal is a small, fast, offline cursor editor with a few dependable tools.
The experimental AI direction is retired following real laptop feedback.
No Magic Eraser, AI models, GPU packs, color tolerance settings or automatic
edge smoothing will ship in the manual editor.

## v0.2.0-beta.7: manual editing
- Separate click-based Cut out to keep and Cut out to remove, visible
  connecting lines, closing guide, Apply and Clear.
- Preserve hard edges, original transparency, cursor library and undo.
- Improve Create divider dragging; resize the workspace on release.
- Keep a single installer under 20 MB, record actual installed size.
- Test on a normal Windows 11 laptop: cutouts should feel instantaneous
  and dragging should not show ghosting. The 3-second ceiling is a target,
  not a verified physical-device measurement.
- Recheck dependency advisories, installer provenance and physical cursor
  behavior before a public release.

## Later
- Validate display scaling, multiple monitors, keyboard navigation,
  recovery, battery impact and performance on Windows 11.
- Retain portable package compatibility with Linux and macOS.
- When revisiting macOS, ask the maintainer about adding the same connecting
  string for clicked outline points. Keep platform releases independent.

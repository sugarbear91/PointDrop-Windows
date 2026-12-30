# Windows 11 v0.1.0 desktop acceptance checklist

Record the build, Windows version, processor type, display scaling and result for each section. Automated Windows Server results do not complete these desktop tests.

- [ ] On a clean x64 Windows 11 account without Python, copy Setup from USB, disconnect and install. Confirm Start menu entries and an empty collection.
- [ ] Try dark and light mode at 100%, 125% and 150% display scaling. Resize the window and editor divider. Verify all controls are reachable.
- [ ] Drop a JPEG, paste a screenshot, open a transparent PNG and use a path containing spaces and non-ASCII characters.
- [ ] Crop, rotate, zoom, pan and erase. Check the brush ring. Draw both cutout modes, verify the live connector, undo one point, Apply, then undo the cutout. Verify the divider moves without trailing controls and resizes on release. Try 40 edits.
- [ ] Verify actual-size previews and edge click targets at 16, 24, 32, 48, 96 and 256 px. Test large pointers at monitor boundaries.
- [ ] Save, edit in place, confirm the revision, duplicate, favorite, rename and delete. Verify assignments survive edits.
- [ ] Apply Normal, Link, Text and Move separately. Clear one and reapply. Try Notepad, Explorer and a browser. Restore the original Windows scheme.
- [ ] Test rat released and cat held. Add a GIF and try multiple roles, quick clicks, long presses and a drag across windows.
- [ ] Minimize, restore, exit, reopen and restart the computer. Activation should require a manual action.
- [ ] Export a CUR. Round-trip a .pdrop, .pdropset and .pdropanime with Linux using compatible frame and role limits. Confirm imports never auto-activate.
- [ ] Reinstall and uninstall. Verify the library survives and no helper remains after normal exit.

For errors include steps, expected behavior and actual behavior. Use a disposable test image. Follow SECURITY.md for sensitive issues.

- [ ] Apply roles, close the editor with X, and check the pointer remains. Reopen, verify Roles active, and Restore Windows. Repeat with reactive animation; test the Start-menu Restore Windows pointers shortcut while the editor is closed.

- [ ] Reactive: import 128 frames; check thumbnails and effective durations,
  scroll, Ctrl/Shift select, box-select, drag grip, bulk timing/delete,
  Clear all and Undo. Confirm released cursor stays unchanged. Test a
  longer transparent GIF with Fit, Keep first and Cancel, speed and loops.
- [ ] Select all 13 roles, then deselect all and choose a subset. Hold the
  left button for several loops and release. Measure responsiveness and
  battery/CPU impact on a real laptop with 128 frames at 25–100 ms.

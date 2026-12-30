# How Point Drop v0.1.0 works

The Windows edition shares its initial editing and package code with [Point Drop for Linux](https://github.com/sugarbear91/PointDrop/tree/8eb062ce72b1dee778d6a6204f97499ef21dda31). Windows has its own interface, platform integration, build and version history.

## Follow one cursor through the code

1. **launch.py** creates a Tk window with native file-drop support and takes an exclusive profile lock. The lock is released when the process exits.
2. **pointdrop/app.py** connects Create, My cursors, Cursor roles, Reactive and Settings. Opening an image or package leaves system cursors unchanged.
3. **editor.py**, **viewport.py** and **core.py** keep a master image up to 1600 pixels per side. Zoom maps screen coordinates to that master. Each eraser stroke stores one undo snapshot on disk. A separate small render fits the subject inside a transparent square. The hotspot is measured from the top left of that square.
4. **core.Library** stores the master, rendered PNG and revision metadata using generated identifiers. Edits replace the image under the same ID. Saving a copy generates a new ID. Collection imports validate ZIP members without extracting names as local paths.
5. **reactive.py** and **portable.py** handle projects and exchange files. The frame grid caches cursor-sized thumbnails, and frame-only Undo retains up to 12 metadata snapshots. The idle hotspot also applies to the held frames so the click target stays put. An animation contains one idle cursor, an optional master and up to 128 held PNGs.
6. **windows.py** writes a native CUR directory, BGRA bitmap and padded transparency mask. A temporary plan maps Windows role IDs to numbered files. Only the local compiled helper receives a plan. The helper loads and validates the whole plan before activation.
7. **native/engine.c** loads each cursor with LoadImageW and checks hotspots with GetIconInfo. A fresh copy is passed to SetSystemCursor for each replacement. The helper checks the physical left mouse button during reactive sessions. It swaps images on state or frame changes. A session-local named stop event allows the editor or Start-menu recovery shortcut to end a cursor session. The helper is independent of the editor; static sessions sleep indefinitely and reactive sessions wake every 12 ms. A command mutex serializes start and restore, and a session owner mutex prevents concurrent helpers. Stop and recoverable helper errors call SPI_SETCURSORS.

## Build integrity

The release workflow pins dependencies, scans Python distributions against OSV, checks the exact installer and accompanying audit files, and binds them to the official source commit with GitHub artifact attestations. This is not a native Windows publisher certificate or a complete native-library audit.

## Boundaries

The app never writes the user's Windows cursor registry settings. Static and reactive changes survive editor exit during the current Windows login session. Windows itself can reset temporary cursors on theme changes or sign-out. Activation replaces the previous session, and updating or uninstalling stops the helper. No automatic startup or registry writes. Another app using temporary cursor changes can conflict. An abrupt termination of both processes can require manual recovery.

Personal artwork stays under the current user's local application data. Undo snapshots normally disappear on close. A crash may leave temporary files there. Setup takes only the frozen application, its dependencies, the guide and notices. No personal cursor collection, telemetry, network service or startup agent is included.

## Windows references

- [SetSystemCursor and role IDs](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-setsystemcursor)
- [GetAsyncKeyState](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-getasynckeystate)
- [LoadImageW](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-loadimagew)

# Troubleshooting

## Getting the installer

No GitHub account is required. Under [Releases](https://github.com/sugarbear91/PointDrop-Windows/releases/latest), open v0.1.0 and choose the asset ending in Setup.exe. The source archives are for development. Once installed, open **Point Drop** from Start. Running Setup again starts installation again.

For an optional integrity check, compare this PowerShell output with the SHA-256 digest on the release page or in SHA256SUMS.txt.

~~~powershell
Get-FileHash "$HOME\Downloads\PointDrop-Windows-11-x64-0.1.0-Setup.exe" -Algorithm SHA256
~~~

If the values differ, discard the download. The installer has GitHub build provenance but no embedded Windows publisher signature. See [provenance verification](RELEASING.md#verify-signed-build-provenance). Leave security protections enabled. If Windows blocks it, record the exact message and stop.

## My cursor looks wrong

- **White rectangle.** The image contains a background. Use Cut out to keep, click around the subject, Apply and erase stray pixels. Check transparency against both preview colors.
- **Blurry face.** Crop tighter, enable Small detail and try 48 or 64 px. A 16 px output has only 256 pixels.
- **Incorrect click location.** Set the click point after the last crop, then save and apply again.
- **The wrong image stays on screen.** Use Stop. Check Released and the held frame grid, select the roles again, then Start reactive. For a single held image choose Use only.
- **A browser ignores a role.** Try Normal and Link together. Web content can supply custom cursor graphics. Elevated apps and secure screens may be outside the current input desktop.

## Recover the original scheme

Use **Restore Windows** in the editor or open **Restore Windows pointers** from Start. Closing the editor alone does not stop the cursor. If needed, use Win+R → main.cpl → Pointers and apply your preferred scheme. Reloading the saved scheme may also clear temporary changes from other cursor utilities.

## The library is locked or damaged

Close the other editor. With Point Drop closed, back up the entire folder at
~~~
%LOCALAPPDATA%\PointDrop\Library
~~~
before making changes. Keep the original files. The app refuses to overwrite an unreadable library. Send a sanitized error message through the issue form. Never attach a private collection.

## Updating or removing

Export a collection and animation separately. Stop active cursors and close Point Drop. Run the new installer under the same Windows account. To remove the app, use Settings → Apps → Installed apps → Point Drop → Uninstall. The library remains in your profile.

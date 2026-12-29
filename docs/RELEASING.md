# Building and releasing the Windows edition

## Developer build

These tools are only needed by developers. Use x64 CPython 3.12 with Tcl/Tk, Visual Studio Build Tools with the C++ desktop workload and Windows SDK, and Inno Setup 6. In PowerShell, from a clean checkout, run

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\packaging\compile.cmd
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe launch.py
~~~

Stop on a failed command. The ordinary suite skips desktop-changing tests. Only the disposable Windows runner sets POINTDROP_CI_DESKTOP=1 for those checks. To build Setup locally, run

~~~powershell
.\packaging\build.ps1
~~~

PyInstaller builds a self-contained directory. Inno Setup compresses it into one per-user installer in output. The installer does not run pip or include AI. The build rejects an installer above 20 MB; BUILDINFO records installer and installed bytes. The versioned dependency list pins direct packages. Transitive packages, the runner and build tools can change between builds.

## Automated checks

The Windows workflow builds on main, pull requests and manual dispatch. The runner compiles the helper with the static C runtime, checks frame timing, runs unit and Windows API tests and builds an installer. The lifecycle script is for a disposable Windows machine. It installs with a fresh profile, removes Python from PATH for its launch test, runs the packaged UI on synthetic data, reinstalls and uninstalls, and checks that a profile marker survives. It refuses to run over an existing installation or library.

## Beta publication

A separate job has permission to create a prerelease after a successful main build with the exact release commit subject configured in windows.yml. It downloads only the artifact from that run, checks the installer against the SHA-256 manifest, verifies the source commit, and verifies cryptographically signed build provenance for each release asset. The job refuses an existing release. Pull requests cannot publish. Manual runs on main build, test and attest candidate assets; they never publish. Pull requests cannot attest or publish.

For another version, update the version in pointdrop/__init__.py, packaging/setup.iss, both workflow release-commit conditions, installer filename and tag, README, changelog, guide and release notes together. Review the installer contents, dependency notices and checklist. Use a fresh tag for fixes and retain the prior build. Keep the Windows and Linux repositories independent. Visibility and signing are separate from releasing a private beta.

## Verify signed build provenance

Official future release builds use GitHub artifact attestations (Sigstore) to bind the exact file bytes to this repository, the GitHub-hosted workflow and the source commit. No persistent private signing key is stored here. Existing published installers predate this change and are not retroactively signed; their checksums remain available. Attestations are not an embedded Windows Authenticode signature and do not guarantee the code is malware-free.

Install a current GitHub CLI from its official source, authenticate if prompted and download the installer and BUILDINFO from the official release. To verify a future attested release, replace the example filename and SOURCE_COMMIT with the actual installer filename and full commit SHA shown in that release's BUILDINFO (use the release's source tag to independently confirm the SHA):

```bash
gh attestation verify INSTALLER_FILENAME --repo sugarbear91/PointDrop-Windows --signer-workflow sugarbear91/PointDrop-Windows/.github/workflows/windows.yml --source-ref refs/heads/main --source-digest SOURCE_COMMIT --deny-self-hosted-runners
```

Stop if verification fails. Do not treat a matching checksum alone as a signature. For a signing-only test, manually run Windows x64 on main. Download the resulting candidate artifact from that run, verify the installer with the same command using its BUILDINFO SHA, and do not label it as a new public version. Publish only tested, attested assets under new version tags. Windows may still show an unknown-publisher or SmartScreen warning until native Authenticode signing with a trusted publisher certificate is configured.

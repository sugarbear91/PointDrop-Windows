# Building and releasing the Windows edition

## Developer build

These tools are only needed by developers. Use x64 CPython 3.12 with Tcl/Tk, Visual Studio Build Tools with the C++ desktop workload and Windows SDK, and Inno Setup 6. In PowerShell, from a clean checkout, run

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --require-hashes -r requirements.txt
.\packaging\compile.cmd
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe launch.py
~~~

Stop on a failed command. The ordinary suite skips desktop-changing tests. Only the disposable Windows runner sets POINTDROP_CI_DESKTOP=1 for those checks. To build Setup locally, run

~~~powershell
.\packaging\build.ps1
~~~

PyInstaller builds a self-contained directory. Inno Setup compresses it into one per-user installer in output. The installer does not run pip or include AI. The build rejects an installer above 20 MB; BUILDINFO records installer and installed bytes. The Windows CPython 3.12 x64 wheel lock pins every direct and transitive Python distribution to an exact version and SHA-256. The runner image, CPython patch level, Visual Studio and Inno Setup can still change between builds; this is not a byte-for-byte reproducible build.

## Automated checks

The Windows workflow builds on main, pull requests and manual dispatch. The runner compiles the helper with the static C runtime, checks frame timing, runs unit and Windows API tests and builds an installer. The lifecycle script is for a disposable Windows machine. It installs with a fresh profile, removes Python from PATH for its launch test, runs the packaged UI on synthetic data, reinstalls and uninstalls, and checks that a profile marker survives. It refuses to run over an existing installation or library.

## Official publication

A separate job has permission to create an official versioned release after a successful main build with the release commit subject configured in windows.yml. It downloads only the artifact from that run, checks the installer against the SHA-256 manifest, verifies the source commit, and verifies cryptographically signed build provenance for each release asset. The job refuses an existing release, requires a successful strict OSV scan with no unreviewed advisories, including any required verified exclusion, and includes the resolved dependency inventory and advisory report. The initial official v0.1.0 publication labels v0.1.0-beta.1 as archived without deleting its tag or installer. Pull requests cannot publish. Manual runs on main build, test and attest candidate assets; they never publish. Pull requests cannot attest or publish.

For another version, update the version in pointdrop/__init__.py, packaging/setup.iss, both workflow release-commit conditions, installer filename and tag, README, changelog, guide and release notes together. Review the installer contents, dependency notices and checklist. Use a fresh tag for fixes and retain the prior build. Keep the Windows and Linux repositories independent. The Windows repository is public; visibility does not grant write access.

## Reviewed advisory and release gate

The OSV report retains **all** findings. GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940) concerns Pillow's optional ImageMath integer arithmetic. Point Drop does not use it, and no upstream fixed release was available at review (2026-12-30). The only reviewed mitigation is scoped to the exact Pillow 13.0.0 Windows wheel hash recorded in requirements.txt and the exact advisory ID. PyInstaller excludes both PIL.ImageMath and PIL._imagingmath; the build scans the distribution and the installed self-test proves both modules are unimportable. The publication gate requires the final audit to mark this exclusion verified. Any other advisory or unavailable scan fails the build. Do not waive new advisories or claim a clean upstream package when the finding is mitigated by excluding its code. Upgrade to the upstream patched version when available, refresh the lock, rerun the tests and remove this exception.

The installed Notices directory contains the pre-verification audit, which may say mitigation_required; the release's attested security-report.json records final verification. The report is limited to known PyPI advisories, not a native-library or general malware audit.

## Verify signed build provenance

Official release builds starting with v0.1.0 use GitHub artifact attestations (Sigstore) to bind the exact file bytes to this repository, the GitHub-hosted workflow and the source commit. No persistent private signing key is stored here. The archived Beta 1 installer predates this change and are not retroactively signed; their checksums remain available. Attestations are not an embedded Windows Authenticode signature and do not guarantee the code is malware-free.

Install a current GitHub CLI from its official source, authenticate if prompted and download the installer and BUILDINFO from the official release. To verify an attested release, replace the example filename and SOURCE_COMMIT with the actual installer filename and full commit SHA shown in that release's BUILDINFO (use the release's source tag to independently confirm the SHA):

```bash
gh attestation verify INSTALLER_FILENAME --repo sugarbear91/PointDrop-Windows --signer-workflow sugarbear91/PointDrop-Windows/.github/workflows/windows.yml --source-ref refs/heads/main --source-digest SOURCE_COMMIT --deny-self-hosted-runners
```

Stop if verification fails. Do not treat a matching checksum alone as a signature. For a signing-only test, manually run Windows x64 on main. Download the resulting candidate artifact from that run, verify the installer with the same command using its BUILDINFO SHA, and do not label it as a new public version. Publish only tested, attested assets under new version tags. Windows may still show an unknown-publisher or SmartScreen warning until native Authenticode signing with a trusted publisher certificate is configured.

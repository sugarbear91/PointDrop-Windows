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

PyInstaller builds a self-contained directory. Inno Setup compresses it into one per-user installer in output. The installer does not run pip. The versioned dependency list pins direct packages. Transitive packages, the runner and build tools can change between builds.

## Automated checks

The Windows workflow builds on main, pull requests and manual dispatch. The runner compiles the helper with the static C runtime, checks frame timing, runs unit and Windows API tests and builds an installer. The lifecycle script is for a disposable Windows machine. It installs with a fresh profile, removes Python from PATH for its launch test, runs the packaged UI on synthetic data, reinstalls and uninstalls, and checks that a profile marker survives. It refuses to run over an existing installation or library.

## Beta publication

A separate job has permission to create a prerelease after a successful main build with the exact release commit subject configured in windows.yml. It downloads only the artifact from that run, checks the installer against the SHA-256 manifest and verifies the source commit. The job refuses an existing release. Pull requests cannot publish. Manual runs only build and test.

For another version, update the version in pointdrop/__init__.py, packaging/setup.iss, the workflow release condition and tag, README, changelog, guide and release notes together. Review the installer contents, dependency notices and checklist. Use a fresh tag for fixes and retain the prior build. Keep the Windows and Linux repositories independent. Visibility and signing are separate from releasing a private beta.

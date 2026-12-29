[Setup]
AppId=Sugarbear91.PointDrop.Windows
AppName=Point Drop
AppVersion=0.2.0-beta.7
VersionInfoVersion=0.2.0.7
AppPublisher=Point Drop contributors
AppPublisherURL=https://github.com/sugarbear91/PointDrop-Windows
DefaultDirName={localappdata}\Programs\Point Drop
DefaultGroupName=Point Drop
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
UninstallDisplayIcon={app}\PointDrop.exe
SetupIconFile=..\build\pointdrop.ico
OutputDir=..\output
OutputBaseFilename=PointDrop-Windows-11-x64-0.2.0-beta.7-Setup
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Files]
Source: "..\dist\PointDrop\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\docs\Guide.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\build\notices\*"; DestDir: "{app}\Notices"; Flags: ignoreversion recursesubdirs

; Delete the obsolete bundled experimental AI payload when upgrading.
; The separately stored cursor library is never touched.
[InstallDelete]
Type: filesandordirs; Name: "{app}\SmartSelect"
Type: files; Name: "{app}\SMART-SELECT.md"
Type: files; Name: "{app}\_internal\pointdrop\smart_worker.py"

[Icons]
Name: "{group}\Point Drop"; Filename: "{app}\PointDrop.exe"
Name: "{group}\Restore Windows pointers"; Filename: "{app}\PointDrop.exe"; Parameters: "--restore"
Name: "{group}\Point Drop Guide"; Filename: "{app}\Guide.txt"

[Run]
Filename: "{app}\PointDrop.exe"; Description: "Open Point Drop"; Flags: postinstall nowait skipifsilent

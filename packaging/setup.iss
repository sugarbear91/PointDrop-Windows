[Setup]
AppId=Sugarbear91.PointDrop.Windows
AppName=Point Drop
AppVersion=0.2.0-beta.5
VersionInfoVersion=0.2.0.5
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
#ifdef BundleAI
OutputDir=..\output-ai-setup
OutputBaseFilename=PointDrop-Windows-11-x64-0.2.0-beta.5-Offline-Setup
DiskSpanning=yes
DiskSliceSize=1500000000
SlicesPerDisk=8
Compression=lzma2/fast
SolidCompression=no
#else
OutputDir=..\output
OutputBaseFilename=PointDrop-Windows-11-x64-0.2.0-beta.5-Setup
Compression=lzma2
SolidCompression=yes
#endif
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Files]
Source: "..\dist\PointDrop\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\docs\Guide.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\docs\SMART-SELECT.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\build\notices\*"; DestDir: "{app}\Notices"; Flags: ignoreversion recursesubdirs
#ifdef BundleAI
Source: "..\output-ai\PointDrop-SmartSelect\*"; DestDir: "{app}\SmartSelect"; Flags: ignoreversion recursesubdirs createallsubdirs
#endif

[Icons]
Name: "{group}\Point Drop"; Filename: "{app}\PointDrop.exe"
Name: "{group}\Restore Windows pointers"; Filename: "{app}\PointDrop.exe"; Parameters: "--restore"
Name: "{group}\Point Drop Guide"; Filename: "{app}\Guide.txt"

[Run]
Filename: "{app}\PointDrop.exe"; Description: "Open Point Drop"; Flags: postinstall nowait skipifsilent

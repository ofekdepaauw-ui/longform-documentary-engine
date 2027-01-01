[Setup]
AppId={{8E9F1C4E-5A23-4B89-9D71-A1B2C3D4E5F6}
AppName=Documentary Studio
AppVersion=1.3.0
AppPublisher=Documentary Studio
DefaultDirName={autopf}\Documentary Studio
DefaultGroupName=Documentary Studio
OutputDir=..\dist
OutputBaseFilename=DocumentaryStudio-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\DocumentaryStudio.exe
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\DocumentaryStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Documentary Studio"; Filename: "{app}\DocumentaryStudio.exe"
Name: "{autodesktop}\Documentary Studio"; Filename: "{app}\DocumentaryStudio.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\DocumentaryStudio.exe"; Description: "{cm:LaunchProgram,Documentary Studio}"; Flags: nowait postinstall skipifsilent

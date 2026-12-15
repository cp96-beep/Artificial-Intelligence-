; Inno Setup script - builds LocalAIStudio-Setup.exe (GitHub Actions does this automatically)
#ifndef AppVer
  #define AppVer "0.1.0"
#endif

[Setup]
AppId={{6C1C3E7B-9A55-4E0F-9D3B-5A1F0C2B7A11}
AppName=Local AI Studio
AppVersion={#AppVer}
AppPublisher=cp96-beep
DefaultDirName={localappdata}\Programs\Local AI Studio
DefaultGroupName=Local AI Studio
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=LocalAIStudio-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=Local AI Studio (setup files)

[Files]
Source: "..\studio\*"; DestDir: "{app}\studio"; Flags: recursesubdirs ignoreversion; Excludes: "__pycache__,*.pyc"
Source: "..\setup\*.ps1"; DestDir: "{app}\setup"; Flags: ignoreversion
Source: "..\docs\*"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\START HERE - Setup Local AI.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme

[Icons]
Name: "{group}\Local AI Setup Wizard"; Filename: "{app}\START HERE - Setup Local AI.bat"; WorkingDir: "{app}"
Name: "{group}\Read me"; Filename: "{app}\README.md"

[Run]
Filename: "{app}\START HERE - Setup Local AI.bat"; WorkingDir: "{app}"; Description: "Run the Local AI setup wizard now"; Flags: postinstall shellexec nowait

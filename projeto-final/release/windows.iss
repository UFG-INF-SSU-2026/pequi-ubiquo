[Setup]
AppId=TowerAI.Alpha.{#TowerComponent}
AppName=Tower AI {#TowerDisplay}
AppVersion={#TowerVersion}
AppPublisher=Tower AI
DefaultDirName={localappdata}\Programs\TowerAI\{#TowerComponent}
DefaultGroupName=Tower AI
PrivilegesRequired=lowest
MinVersion=10.0
ArchitecturesAllowed=x64compatible
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
OutputDir={#TowerOutput}
OutputBaseFilename=tower-ai-{#TowerComponent}-windows-{#TowerVersion}-setup
UninstallDisplayName=Tower AI {#TowerDisplay}
UsePreviousAppDir=no

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Files]
Source: "{#TowerSource}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
#if TowerComponent == "processamento"
  #define DesktopCommand "sala-local"
#else
  #define DesktopCommand "--help"
#endif
Name: "{group}\Tower AI {#TowerDisplay} (terminal)"; Filename: "{cmd}"; Parameters: "/k cd /d ""{app}"" && tower-{#TowerCommand}.cmd --help"; WorkingDir: "{app}"
Name: "{userdesktop}\Tower AI {#TowerDisplay}"; Filename: "{cmd}"; Parameters: "/k cd /d ""{app}"" && tower-{#TowerCommand}.cmd {#DesktopCommand}"; WorkingDir: "{app}"
Name: "{group}\Tower AI {#TowerDisplay} (guia)"; Filename: "{app}\README.md"

[Run]
Filename: "{group}\Tower AI {#TowerDisplay} (terminal).lnk"; Description: "Abrir terminal do Tower AI {#TowerDisplay}"; Flags: postinstall shellexec skipifsilent

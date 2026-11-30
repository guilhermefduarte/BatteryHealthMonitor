; Instalador do Battery Health Monitor (Inno Setup 7 ou 6)
; Compilar:  build.bat   (ou abrir este ficheiro no Inno Setup e carregar em Compile)
; Requer que dist\BatteryHealthMonitor.exe já tenha sido gerado pelo PyInstaller.

#define AppName "Battery Health Monitor"
#define AppExe "BatteryHealthMonitor.exe"
#define AppPublisher "Guilherme Duarte"
; O build.bat passa a versão de app_info.py; este valor é só o de recurso.
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
; Não mudar o AppId: é o que identifica a app em atualizações e na desinstalação.
AppId={{70B733B3-F280-4898-8F6B-5B2550AADA5C}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Instala sem pedir permissões de administrador (o utilizador pode escolher).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=installer
OutputBaseFilename=BatteryHealthMonitor-Setup-{#AppVersion}
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "portuguese"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

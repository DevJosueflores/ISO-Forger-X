; ISO Forger X — Inno Setup 6 installer script
; Standard, clean installer flow in Portuguese, no ads, no bundled
; software: Welcome -> License (MIT) -> Install folder -> Shortcuts
; -> Install -> Finish (option to launch the program). Uninstaller
; included in Control Panel > Programs. Requires admin.
;
; The wizard's look follows Josué's design reference: dark installer
; window, left panel with the ISO disc icon and the text
; "ISO Forger X — Gerencie suas ISOs com eficiência", welcome text
; "Bem-vindo ao ISO Forger X", Avançar / Cancelar buttons.
; (Inno Setup draws the wizard chrome itself; the left panel image and
; the small header image carry the ISO Forger X branding.)

#define MyAppName "ISO Forger X"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "DevJosueflores"
#define MyAppURL "https://github.com/DevJosueflores/ISO-Forger-X"
#define MyAppExeName "ISOForgerX.exe"

[Setup]
AppId={{3F7A1C2E-9B4D-4A6E-8C1F-7A2B3C4D5E6F}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\ISO Forger X
DefaultGroupName=ISO Forger X
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputDir=..\dist-installer
OutputBaseFilename=ISOForgerX-Setup
SetupIconFile=icon.ico
WizardImageFile=wizard-image.bmp
WizardSmallImageFile=wizard-small-image.bmp
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#MyAppExeName}
ShowLanguageDialog=no
LanguageDetectionMethod=none

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[CustomMessages]
brazilianportuguese.WelcomeLabel1=Bem-vindo ao ISO Forger X
brazilianportuguese.WelcomeLabel2=Este assistente irá instalar o ISO Forger X em seu computador.%n%nRecomendamos que você feche todos os outros aplicativos antes de continuar.%n%nClique em Avançar para continuar, ou em Cancelar para sair.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\ISOForgerX.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion; DestName: "README.txt"
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\ISO Forger X"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,ISO Forger X}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\ISO Forger X"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,ISO Forger X}"; Flags: nowait postinstall skipifsilent runascurrentuser

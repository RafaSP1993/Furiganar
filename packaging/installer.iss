; Inno Setup 6 (Fase 7, ADR-11): FuriEdit-Setup.exe a partir de la carpeta que deja PyInstaller (dist\FuriEdit\).
;
; Antes:  python -m PyInstaller packaging\furiedit.spec
; Luego:  "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" packaging\installer.iss
;         (o "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" si se instaló para todos los usuarios; el 2026-12-02 se
;         instaló con winget en modo usuario, sin administrador: Inno Setup 6.7.3)
;
; Deja el instalador en packaging\salida\FuriEdit-Setup.exe (esa carpeta está en .gitignore). Se instala por usuario
; (sin administrador) en %LOCALAPPDATA%\Programs\FuriEdit y lleva el icono de la app.
#define MiApp "FuriEdit"
#define MiVersion "0.1.0"

[Setup]
AppId={{7C3B2F5E-5A1D-4E0B-9C2F-3D6A8B1E4F20}
AppName={#MiApp}
AppVersion={#MiVersion}
AppPublisherURL=https://github.com/
DefaultDirName={localappdata}\Programs\{#MiApp}
DefaultGroupName={#MiApp}
DisableProgramGroupPage=yes
OutputDir=salida
OutputBaseFilename=FuriEdit-Setup
SetupIconFile=..\src\furiedit\ui\icon.ico
UninstallDisplayIcon={app}\FuriEdit.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked

[Files]
; La carpeta entera que deja PyInstaller (el .exe y todo lo que necesita).
Source: "..\dist\FuriEdit\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MiApp}"; Filename: "{app}\FuriEdit.exe"
Name: "{group}\Desinstalar {#MiApp}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MiApp}"; Filename: "{app}\FuriEdit.exe"; Tasks: escritorio

[Run]
Filename: "{app}\FuriEdit.exe"; Description: "Abrir {#MiApp}"; Flags: nowait postinstall skipifsilent

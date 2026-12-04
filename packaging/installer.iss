; Inno Setup 6 (Fase 7, ADR-11): Furiganar-Setup.exe a partir de la carpeta que deja PyInstaller (dist\Furiganar\).
;
; Antes:  python -m PyInstaller packaging\furiganar.spec
; Luego:  "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" packaging\installer.iss
;         (o "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" si se instaló para todos los usuarios; el 2026-12-02 se
;         instaló con winget en modo usuario, sin administrador: Inno Setup 6.7.3)
;
; Deja el instalador en packaging\salida\Furiganar-Setup.exe (esa carpeta está en .gitignore). Se instala por usuario
; (sin administrador) en %LOCALAPPDATA%\Programs\Furiganar y lleva el icono de la app.
#define MiApp "Furiganar"
#define MiVersion "0.1.0"

[Setup]
AppId={{55A16BB2-FF08-4A8A-91D0-18254169B393}
AppName={#MiApp}
AppVersion={#MiVersion}
AppPublisherURL=https://github.com/RafaSP1993/Furiganar
DefaultDirName={localappdata}\Programs\{#MiApp}
DefaultGroupName={#MiApp}
DisableProgramGroupPage=yes
OutputDir=salida
OutputBaseFilename=Furiganar-Setup
SetupIconFile=..\src\furiganar\ui\icon.ico
UninstallDisplayIcon={app}\Furiganar.exe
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
Source: "..\dist\Furiganar\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MiApp}"; Filename: "{app}\Furiganar.exe"
Name: "{group}\Desinstalar {#MiApp}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MiApp}"; Filename: "{app}\Furiganar.exe"; Tasks: escritorio

[Run]
Filename: "{app}\Furiganar.exe"; Description: "Abrir {#MiApp}"; Flags: nowait postinstall skipifsilent

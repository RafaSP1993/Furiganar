; Inno Setup 6: builds packaging\salida\Furiganar-Setup.exe from the folder that PyInstaller leaves (dist\Furiganar\).
;
; First:  python -m PyInstaller packaging\furiganar.spec
; Then:   ISCC.exe packaging\installer.iss
;
; It installs per user, without administrator rights, in %LOCALAPPDATA%\Programs\Furiganar.
#define MiApp "Furiganar"
#define MiExe SourcePath + "..\dist\Furiganar\Furiganar.exe"
; The version, the publisher and the copyright are the ones of Furiganar.exe.
#define MiVersion GetStringFileInfo(MiExe, "ProductVersion")
#define MiEditor GetStringFileInfo(MiExe, "CompanyName")
#define MiCopyright GetStringFileInfo(MiExe, "LegalCopyright")
#if MiVersion == ""
  #error Furiganar.exe has no version: build it first with PyInstaller
#endif

[Setup]
AppId={{55A16BB2-FF08-4A8A-91D0-18254169B393}
AppName={#MiApp}
AppVersion={#MiVersion}
AppPublisher={#MiEditor}
AppCopyright={#MiCopyright}
AppPublisherURL=https://github.com/RafaSP1993/Furiganar
VersionInfoVersion={#MiVersion}
VersionInfoTextVersion={#MiVersion}
VersionInfoProductName={#MiApp}
VersionInfoProductVersion={#MiVersion}
VersionInfoProductTextVersion={#MiVersion}
LicenseFile=..\LICENSE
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
Name: "escritorio"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; An update must not leave files of the earlier version. Documents and settings are not in this folder.
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{group}\Desinstalar {#MiApp}.lnk"

[Files]
; The whole folder that PyInstaller leaves.
Source: "..\dist\Furiganar\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MiApp}"; Filename: "{app}\Furiganar.exe"
Name: "{group}\{cm:UninstallProgram,{#MiApp}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MiApp}"; Filename: "{app}\Furiganar.exe"; Tasks: escritorio

[Run]
Filename: "{app}\Furiganar.exe"; Description: "{cm:LaunchProgram,{#MiApp}}"; Flags: nowait postinstall skipifsilent

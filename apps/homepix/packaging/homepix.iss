; SPDX-License-Identifier: AGPL-3.0-or-later
; Inno Setup's recipe for HomePixSetup.exe (build_windows.ps1). Installs for the current user only: no administrator
; password. Your photos, index and names live in %LOCALAPPDATA%\homepix and stay on uninstall, so reinstalling
; picks up where you left off.
; Given by build_windows.ps1: AppVersion (homepix_server.__version__), AppFolder (the built HomePix folder),
; IconFile, OutDir.

#define AppName "HomePix"

[Setup]
; (this ID is HomePix's from now on: never change it, or an update installs beside the old copy)
AppId={{E38D23E9-FDDE-4D26-BCAD-821454E9706B}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName}
AppPublisher=HomePix
DefaultDirName={localappdata}\Programs\HomePix
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir={#OutDir}
OutputBaseFilename=HomePixSetup
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\HomePix.exe
UninstallDisplayName={#AppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; an update closes the running HomePix first
CloseApplications=force

[Tasks]
Name: "desktopicon"; Description: "Put a shortcut on the desktop"

[Files]
Source: "{#AppFolder}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; what an earlier build put there and this one may not have (its libraries)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\HomePix.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\HomePix.exe"; Tasks: desktopicon

[Registry]
; Start with this computer (the tray and ☰ write it): gone with HomePix, or it would fail at every sign-in
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "homepix"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\HomePix.exe"; Description: "Open HomePix now"; Flags: nowait postinstall skipifsilent

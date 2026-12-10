; SPDX-License-Identifier: AGPL-3.0-or-later
; HomePix's Windows installer (Inno Setup, the installers spec). Per person, no administrator rights:
; installed to %LOCALAPPDATA%\Programs\HomePix. Built by .github/workflows/homepix-windows.yml with
;   iscc /DMyVersion=0.1.0 homepix.iss
; The bundle is apps\homepix\packaging\dist\homepix\ (build-windows.ps1). "Start with this computer" is the app's own
; setting (home_core/autostart.py, the per-user Run key), not something the installer adds.

#ifndef MyVersion
  #define MyVersion "0.0.0"
#endif

[Setup]
AppId={{8F4C2B1E-6A3D-4E7B-9C21-4A0F5D7E1B02}
AppName=HomePix
AppVersion={#MyVersion}
AppPublisher=HomePix
DefaultDirName={localappdata}\Programs\HomePix
DefaultGroupName=HomePix
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=HomePix-{#MyVersion}-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName=HomePix

[Files]
Source: "..\dist\homepix\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\HomePix"; Filename: "{app}\homepix.exe"
Name: "{group}\Uninstall HomePix"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\homepix.exe"; Description: "Start HomePix"; Flags: nowait postinstall skipifsilent

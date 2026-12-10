; SPDX-License-Identifier: AGPL-3.0-or-later
; The apps' Windows installer (Inno Setup, the installers spec). Per person, no administrator rights: installed to
; %LOCALAPPDATA%\Programs\<Name>. Built by .github/workflows/release-windows.yml with
;   iscc /DApp=homepix /DName=HomePix /DAppGuid=... /DMyVersion=0.2.0 app.iss
; The bundle is apps\packaging\dist\<app>\<app>\ (build-windows.ps1). "Start with this computer" is the app's own
; setting (home_core/autostart.py, the per-user Run key), not something the installer adds. An update (the app's
; own, home_core/update.py) runs this installer silently; the app is started again after it.

#ifndef MyVersion
  #define MyVersion "0.0.0"
#endif

[Setup]
AppId={{{#AppGuid}}
AppName={#Name}
AppVersion={#MyVersion}
AppPublisher={#Name}
DefaultDirName={localappdata}\Programs\{#Name}
DefaultGroupName={#Name}
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist\{#App}
OutputBaseFilename={#Name}-{#MyVersion}-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#Name}
CloseApplications=force

[Files]
Source: "..\dist\{#App}\{#App}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#Name}"; Filename: "{app}\{#App}.exe"
Name: "{group}\Uninstall {#Name}"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\{#App}.exe"; Description: "Start {#Name}"; Flags: nowait postinstall skipifsilent
; (an update runs silently: start the app again)
Filename: "{app}\{#App}.exe"; Flags: nowait skipifnotsilent

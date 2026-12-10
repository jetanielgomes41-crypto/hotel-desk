; Hotel Desk for Windows: one Setup file that installs (or updates) the program.
; Built on GitHub by the release workflow: ISCC /DAppVer=3.5.0 installer\setup.iss
; The program always lives in %LOCALAPPDATA%\Programs\HotelDesk (no administrator rights needed), the same place
; it installs itself to from the FULL zip, so both ways end in the same program and the same data.
; Running a newer Setup over an installed program updates it: the data, update and fonts folders are never touched.

#ifndef AppVer
  #define AppVer "0.0.0"
#endif

[Setup]
AppId={{5C1D9E42-7B3A-4E8F-A6D2-9F0B3C7E1A54}
AppName=Hotel Desk
AppVersion={#AppVer}
AppVerName=Hotel Desk V{#AppVer}
AppPublisher=Eiger Visuals
AppPublisherURL=https://www.eigervisuals.com
DefaultDirName={localappdata}\Programs\HotelDesk
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableWelcomePage=yes
UsePreviousAppDir=no
PrivilegesRequired=lowest
OutputDir=..\dist_setup
OutputBaseFilename=HotelDesk-Setup
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\HotelDesk.exe
UninstallDisplayName=Hotel Desk
VersionInfoVersion={#AppVer}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=auto

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
pt.StartWithWindows=Abrir o Hotel Desk sozinho quando o Windows arranca (recomendado no computador da receção)
en.StartWithWindows=Open Hotel Desk by itself when Windows starts (recommended on the reception computer)
fr.StartWithWindows=Ouvrir Hotel Desk au démarrage de Windows (recommandé sur l'ordinateur de la réception)
es.StartWithWindows=Abrir Hotel Desk al iniciar Windows (recomendado en el ordenador de recepción)

[Tasks]
Name: "startup"; Description: "{cm:StartWithWindows}"

[InstallDelete]
; the program's own libraries are replaced whole, so nothing of an older version stays behind
Type: filesandordirs; Name: "{app}\_internal"
; one shortcut of each, named with the version (an older one is replaced; one pinned to the taskbar is left alone)
Type: files; Name: "{userdesktop}\Hotel Desk*.lnk"
Type: files; Name: "{userprograms}\Hotel Desk*.lnk"
Type: files; Name: "{userstartup}\Hotel Desk*.lnk"

[Files]
Source: "..\dist\HotelDesk\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userdesktop}\Hotel Desk V{#AppVer}"; Filename: "{app}\HotelDesk.exe"; WorkingDir: "{app}"; Comment: "Hotel Desk V{#AppVer} by Eiger Visuals"
Name: "{userprograms}\Hotel Desk V{#AppVer}"; Filename: "{app}\HotelDesk.exe"; WorkingDir: "{app}"; Comment: "Hotel Desk V{#AppVer} by Eiger Visuals"

Name: "{userstartup}\Hotel Desk"; Filename: "{app}\HotelDesk.exe"; WorkingDir: "{app}"; Tasks: startup

[Run]
Filename: "{app}\HotelDesk.exe"; Description: "{cm:LaunchProgram,Hotel Desk}"; Flags: nowait postinstall skipifsilent

; Uninstalling removes the program files only: the archive (in Documents or wherever it was set) and the program's
; data folder stay, so a reinstall finds everything as it was.

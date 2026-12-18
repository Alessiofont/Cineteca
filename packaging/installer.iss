; Installer di Cineteca (Inno Setup 6).
; Compilare dalla cartella packaging: iscc /DAppVersion=0.1.0+57 installer.iss
; Installa per l'utente corrente, senza permessi di amministratore.

#ifndef AppVersion
  #define AppVersion "0.0.0+0"
#endif

#define AppGuid "A5BDD26B-96B4-4AAE-BC13-25596B147A03"

[Setup]
AppId={{{#AppGuid}}
AppName=Cineteca
AppVersion={#AppVersion}
AppVerName=Cineteca {#AppVersion}
AppPublisher=Alessio Fontana
AppPublisherURL=https://github.com/Alessiofont/Cineteca
DefaultDirName={localappdata}\Programs\Cineteca
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=Output
OutputBaseFilename=Cineteca-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\Cineteca.exe
UninstallDisplayName=Cineteca
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
CloseApplicationsFilter=Cineteca.exe
RestartApplications=no
SetupLogging=yes

[Languages]
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"

[InstallDelete]
; Ogni versione sostituisce del tutto le librerie della precedente
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Cineteca\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Cineteca"; Filename: "{app}\Cineteca.exe"
Name: "{userdesktop}\Cineteca"; Filename: "{app}\Cineteca.exe"; Check: IsFirstInstall

[Registry]
; Avvio con Windows: scritto solo alla prima installazione, così gli aggiornamenti
; non riaccendono un'opzione spenta in Impostazioni.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Cineteca"; ValueData: """{app}\Cineteca.exe"" --avvio"; Flags: uninsdeletevalue; Check: IsFirstInstall

[Run]
; Installazione a mano: tasto «Avvia Cineteca» alla fine
Filename: "{app}\Cineteca.exe"; Description: "Avvia Cineteca"; Flags: nowait postinstall skipifsilent
; Aggiornamento automatico (silenzioso): l'app si riapre da sola
Filename: "{app}\Cineteca.exe"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM Cineteca.exe /F"; Flags: runhidden; RunOnceId: "ChiudiCineteca"

[Code]
var
  FirstInstall: Boolean;

function InitializeSetup(): Boolean;
begin
  FirstInstall := not RegKeyExists(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#AppGuid}}_is1');
  Result := True;
end;

function IsFirstInstall(): Boolean;
begin
  Result := FirstInstall;
end;

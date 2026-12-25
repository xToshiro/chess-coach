; Instalador do Chess Coach. Gerado com scripts/build_setup.py.
; As escolhas vão para instalacao.json, ao lado do programa, e são lidas por app/paths.py e app/prefs.py.
; Instalação silenciosa: /SILENT /CURRENTUSER ou /ALLUSERS, /DIR="...", /DATA=documents|program|"pasta", /TASKS="startmenu,desktop,updates,backup"

#ifndef Version
  #define Version "0.0.0"
#endif
#define Site "https://github.com/xToshiro/chess-coach"

[Setup]
AppId={{B6E0B0E4-6D0B-4F6C-9C55-1D9C7B0A64C1}
AppName=Chess Coach
AppVersion={#Version}
AppVerName=Chess Coach {#Version}
AppPublisher=Jairo Ivo
AppPublisherURL={#Site}
AppSupportURL={#Site}/issues
AppUpdatesURL={#Site}/releases/latest
VersionInfoVersion={#Version}
VersionInfoProductName=Chess Coach
VersionInfoProductTextVersion={#Version}
VersionInfoDescription=Chess Coach Setup
DefaultDirName={autopf}\Chess Coach
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=yes
AlwaysShowDirOnReadyPage=yes
LicenseFile=..\..\LICENSE
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\ChessCoach.exe
UninstallDisplayName=Chess Coach
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
OutputDir=..\..\dist
OutputBaseFilename=ChessCoachSetup

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"; InfoBeforeFile: "info.en.txt"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"; InfoBeforeFile: "info.pt.txt"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"; InfoBeforeFile: "info.es.txt"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"; InfoBeforeFile: "info.fr.txt"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"; InfoBeforeFile: "info.de.txt"

#include "texts.iss"

[Tasks]
Name: "startmenu"; Description: "{cm:StartMenu}"; GroupDescription: "{cm:Shortcuts}"
Name: "desktop"; Description: "{cm:Desktop}"; GroupDescription: "{cm:Shortcuts}"
Name: "updates"; Description: "{cm:Updates}"; GroupDescription: "{cm:Preferences}"
Name: "backup"; Description: "{cm:Backup}"; GroupDescription: "{cm:Preferences}"; Check: BackupMakesSense

[Files]
Source: "..\..\dist\ChessCoach\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs
Source: "..\..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Chess Coach"; Filename: "{app}\ChessCoach.exe"; WorkingDir: "{app}"; Tasks: startmenu
Name: "{autodesktop}\Chess Coach"; Filename: "{app}\ChessCoach.exe"; WorkingDir: "{app}"; Tasks: desktop

[InstallDelete]
; Partes da versão anterior que a nova talvez não use.
Type: filesandordirs; Name: "{app}\_internal"
; Ao instalar de novo, um atalho desmarcado sai.
Type: files; Name: "{autoprograms}\Chess Coach.lnk"
Type: files; Name: "{autodesktop}\Chess Coach.lnk"

[UninstallDelete]
Type: files; Name: "{app}\instalacao.json"

[Run]
Filename: "{app}\ChessCoach.exe"; Description: "{cm:LaunchProgram,Chess Coach}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[Code]
var
  PlacePage, DataPage: TInputOptionWizardPage;
  FolderPage: TInputDirWizardPage;

function OneDrive: String;
begin
  Result := GetEnv('OneDrive');
  if Result = '' then Result := GetEnv('OneDriveConsumer');
  if Result = '' then Result := GetEnv('OneDriveCommercial');
  if (Result <> '') and not DirExists(Result) then Result := '';
end;

function Inside(Path, Folder: String): Boolean;
begin
  Result := (Folder <> '') and (Pos(Lowercase(AddBackslash(Folder)), Lowercase(AddBackslash(Path))) = 1);
end;

function ProgramsDir: String;
begin
  Result := ExpandConstant('{autopf}\Chess Coach');
end;

function BesideDir: String;
begin
  Result := AddBackslash(ExpandConstant('{src}')) + 'Chess Coach';
end;

{ documents, program ou uma pasta. Para todos os usuários, sempre os Documentos de cada um. }
function DataChoice: String;
begin
  if IsAdminInstallMode or (DataPage.SelectedValueIndex = 0) then Result := 'documents'
  else if DataPage.SelectedValueIndex = 1 then Result := 'program'
  else Result := FolderPage.Values[0];
end;

function DataFolder: String;
begin
  Result := DataChoice;
  if IsAdminInstallMode then Result := CustomMessage('EachDocuments')
  else if Result = 'documents' then Result := ExpandConstant('{userdocs}\Chess Coach')
  else if Result = 'program' then Result := WizardDirValue + '\games';
end;

{ Sem OneDrive, ou com os dados já dentro dele, a cópia não serve para nada. }
function BackupMakesSense: Boolean;
begin
  Result := IsAdminInstallMode or ((OneDrive <> '') and not Inside(DataFolder, OneDrive));
end;

procedure InitializeWizard;
var
  Docs, Chosen: String;
begin
  PlacePage := CreateInputOptionPage(wpInfoBefore, CustomMessage('PlaceTitle'), CustomMessage('PlaceAbout'), CustomMessage('PlaceAsk'), True, False);
  PlacePage.Add(FmtMessage(CustomMessage('PlacePrograms'), [ProgramsDir]));
  PlacePage.Add(FmtMessage(CustomMessage('PlaceBeside'), [BesideDir]));
  PlacePage.Add(CustomMessage('PlaceOther'));
  { Uma pasta diferente da padrão veio de uma instalação anterior ou de /DIR. }
  if CompareText(WizardDirValue, ProgramsDir) = 0 then PlacePage.SelectedValueIndex := 0
  else if CompareText(WizardDirValue, BesideDir) = 0 then PlacePage.SelectedValueIndex := 1
  else PlacePage.SelectedValueIndex := 2;

  DataPage := CreateInputOptionPage(wpSelectDir, CustomMessage('DataTitle'), CustomMessage('DataAbout'), CustomMessage('DataAsk'), True, False);
  Docs := '';
  if not IsAdminInstallMode then begin
    Docs := ExpandConstant('{userdocs}\Chess Coach');
    if Inside(Docs, OneDrive) then Docs := Docs + ' ' + CustomMessage('DataSynced');
  end;
  DataPage.Add(FmtMessage(CustomMessage('DataDocuments'), [Docs]));
  DataPage.Add(CustomMessage('DataProgram'));
  DataPage.Add(CustomMessage('DataOther'));
  FolderPage := CreateInputDirPage(DataPage.ID, CustomMessage('DataTitle'), CustomMessage('DataAbout'), CustomMessage('FolderAsk'), False, 'Chess Coach');
  FolderPage.Add('');

  Chosen := ExpandConstant('{param:DATA|}');
  if Chosen = '' then Chosen := GetPreviousData('Data', 'documents');
  if Chosen = 'documents' then DataPage.SelectedValueIndex := 0
  else if Chosen = 'program' then DataPage.SelectedValueIndex := 1
  else begin
    DataPage.SelectedValueIndex := 2;
    FolderPage.Values[0] := Chosen;
  end;
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'Data', DataChoice);
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if PageID = wpSelectDir then Result := PlacePage.SelectedValueIndex <> 2
  else if PageID = DataPage.ID then Result := IsAdminInstallMode
  else if PageID = FolderPage.ID then Result := IsAdminInstallMode or (DataPage.SelectedValueIndex <> 2);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = PlacePage.ID then begin
    if PlacePage.SelectedValueIndex = 0 then WizardForm.DirEdit.Text := ProgramsDir
    else if PlacePage.SelectedValueIndex = 1 then WizardForm.DirEdit.Text := BesideDir;
  end;
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := MemoDirInfo + NewLine + NewLine + CustomMessage('DataTitle') + ':' + NewLine + Space + DataFolder;
  if MemoTasksInfo <> '' then Result := Result + NewLine + NewLine + MemoTasksInfo;
end;

function JsonText(Text: String): String;
begin
  StringChangeEx(Text, '\', '\\', True);
  StringChangeEx(Text, '"', '\"', True);
  Result := '"' + Text + '"';
end;

function JsonBool(Value: Boolean): String;
begin
  if Value then Result := 'true' else Result := 'false';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Lines: TArrayOfString;
begin
  if CurStep <> ssPostInstall then exit;
  SetArrayLength(Lines, 1);
  Lines[0] := '{"data": ' + JsonText(DataChoice) + ', "updates": ' + JsonBool(WizardIsTaskSelected('updates')) +
    ', "backup": ' + JsonBool(WizardIsTaskSelected('backup')) + '}';
  if not SaveStringsToUTF8File(ExpandConstant('{app}\instalacao.json'), Lines, False) then
    RaiseException('instalacao.json');
end;

{ As partidas nunca são apagadas. O que foi baixado só sai se a pessoa quiser. }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Local: String;
begin
  if (CurUninstallStep <> usPostUninstall) or UninstallSilent or IsAdminInstallMode then exit;
  Local := ExpandConstant('{app}');
  if not DirExists(Local + '\engine') then Local := GetEnv('USERPROFILE') + '\.chess-coach';
  if not DirExists(Local + '\engine') then exit;
  if MsgBox(FmtMessage(CustomMessage('RemoveDownloads'), [Local]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then begin
    DelTree(Local + '\engine', True, True, True);
    DelTree(Local + '\books', True, True, True);
  end;
end;

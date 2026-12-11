; Standalone Windows Installer for Meu Karaoke (PyInstaller bundle + ffmpeg/deno/yt-dlp).
; Build via build_scripts\windows\build_windows.ps1.

#define AppName "Meu Karaoke"
#define AppPublisher "Meu Karaoke"
#define AppURL "https://github.com/asilvamaia/meu-karaoke"
#define AppExeName "MeuKaraoke.exe"

#ifndef AppVersion
  #define AppVersion "1.23.0"
#endif

#ifndef DistDir
  #define DistDir "..\..\dist\MeuKaraoke"
#endif

[Setup]
AppId={{7D51B3E2-4C8A-4B9E-9A14-8F2E6C1D9B40}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=..\..\dist
OutputBaseFilename=MeuKaraoke-{#AppVersion}-windows-setup
SetupIconFile=..\..\pikaraoke\static\icons\logo.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2/fast
SolidCompression=no
WizardStyle=modern
ChangesEnvironment=yes
CloseApplications=force
RestartApplications=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
brazilianportuguese.HeadlessTask=Criar atalho no modo servidor (headless) na Area de Trabalho
english.HeadlessTask=Create a headless (server only) desktop shortcut
brazilianportuguese.AddToPathTask=Adicionar Meu Karaoke ao PATH do usuario (usar 'MeuKaraoke' no terminal)
english.AddToPathTask=Add Meu Karaoke to user PATH (run 'MeuKaraoke' from terminal)
brazilianportuguese.UpdateShortcut=Atualizar Componentes do Meu Karaoke
english.UpdateShortcut=Update Meu Karaoke Components
brazilianportuguese.PwTitle=Senha de Administrador
english.PwTitle=Admin password
brazilianportuguese.PwSubtitle=Proteger o Meu Karaoke (recomendado)
english.PwSubtitle=Secure Meu Karaoke (recommended)
brazilianportuguese.PwDesc=Defina uma senha para restringir o controle administrativo. Deixe em branco para permitir controle aberto na rede.
english.PwDesc=Set a password to restrict admin control. Leave blank to allow open control on your network.
brazilianportuguese.PwField=Senha:
english.PwField=Password:
brazilianportuguese.PwConfirm=Confirmar senha:
english.PwConfirm=Confirm password:
brazilianportuguese.PwMismatch=As senhas nao conferem. Por favor, digite novamente.
english.PwMismatch=The passwords do not match. Please re-enter them.
brazilianportuguese.FirewallMsg=Configurando regra no Firewall do Windows para acesso via celular/QR Code...
english.FirewallMsg=Configuring Windows Firewall rule for phone/QR Code access...

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "headlessicon"; Description: "{cm:HeadlessTask}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "addtopath"; Description: "{cm:AddToPathTask}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"
Name: "{group}\{#AppName} (headless)"; Filename: "{app}\{#AppExeName}"; Parameters: "--headless"; WorkingDir: "{app}"
Name: "{group}\{cm:UpdateShortcut}"; Filename: "{app}\{#AppExeName}"; Parameters: "update-components all"; WorkingDir: "{app}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{autodesktop}\{#AppName} (headless)"; Filename: "{app}\{#AppExeName}"; Parameters: "--headless"; WorkingDir: "{app}"; Tasks: headlessicon

[Registry]
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Tasks: addtopath; Check: NeedsAddPath(ExpandConstant('{app}'))

[Run]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Meu Karaoke"""; Flags: runhidden; StatusMsg: "{cm:FirewallMsg}"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Meu Karaoke"" dir=in action=allow program=""{app}\{#AppExeName}"" enable=yes profile=private,public"; Flags: runhidden; StatusMsg: "{cm:FirewallMsg}"
Filename: "{app}\{#AppExeName}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Meu Karaoke"""; Flags: runhidden; RunOnceId: "RemoveMeuKaraokeFirewall"

[Code]
var
  PasswordPage: TInputQueryWizardPage;

procedure InitializeWizard;
begin
  PasswordPage := CreateInputQueryPage(wpSelectTasks,
    ExpandConstant('{cm:PwTitle}'),
    ExpandConstant('{cm:PwSubtitle}'),
    ExpandConstant('{cm:PwDesc}'));
  PasswordPage.Add(ExpandConstant('{cm:PwField}'), True);
  PasswordPage.Add(ExpandConstant('{cm:PwConfirm}'), True);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (PasswordPage <> nil) and (CurPageID = PasswordPage.ID) then
    if PasswordPage.Values[0] <> PasswordPage.Values[1] then
    begin
      MsgBox(ExpandConstant('{cm:PwMismatch}'), mbError, MB_OK);
      Result := False;
    end;
end;

function NeedsAddPath(Param: String): Boolean;
var
  OrigPath: String;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', OrigPath) then
  begin
    Result := True;
    exit;
  end;
  Result := Pos(';' + UpperCase(Param) + ';', ';' + UpperCase(OrigPath) + ';') = 0;
end;

procedure SetAdminPassword;
var
  Password, PwFile, ExePath: String;
  ResultCode: Integer;
begin
  Password := PasswordPage.Values[0];
  if Trim(Password) = '' then
    Exit;

  ExePath := ExpandConstant('{app}\{#AppExeName}');
  if not FileExists(ExePath) then
    Exit;

  PwFile := ExpandConstant('{tmp}\pk_pw.txt');
  if not SaveStringToFile(PwFile, Password, False) then
    Exit;
  try
    Exec(ExpandConstant('{cmd}'),
         '/c ""' + ExePath + '" set-admin-password < "' + PwFile + '""',
         '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  finally
    DeleteFile(PwFile);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssInstall then
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /T /IM {#AppExeName}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  if CurStep = ssPostInstall then
    SetAdminPassword;
end;

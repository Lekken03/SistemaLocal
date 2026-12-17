; Script de Instalación para Inno Setup 6
; Nova App ERP & POS - Instalador Comercial para Windows
; Generado automáticamente para empaquetar la distribución de PyInstaller

#define MyAppName "Nova App ERP & POS"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Nova App Technologies"
#define MyAppURL "https://novaapp.local"
#define MyAppExeName "NovaApp.exe"
#define MyIconName "app_icon.ico"

[Setup]
; Identificador de aplicación único (GUID)
AppId={{C8E284A5-36D4-4B29-9AE2-F6D83415AE99}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\NovaApp
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
; Pantalla obligatoria de Términos y Condiciones (EULA)
LicenseFile=eula.txt
; Ícono comercial para el instalador y desinstalador
SetupIconFile=app_icon.ico
UninstallDisplayIcon={app}\{#MyIconName}
OutputDir=installer_output
OutputBaseFilename=Setup_NovaApp
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=100
; Permisos requeridos para permitir escritura local de base de datos y licencias
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Dirs]
; Conceder permisos de lectura/escritura completos a los usuarios de Windows
; para que SQLite (database.db), config.json y license.key puedan persistir sin errores de UAC
Name: "{app}"; Permissions: users-full
Name: "{app}\backups"; Permissions: users-full
Name: "{app}\tickets"; Permissions: users-full

[Files]
; Todos los archivos generados por PyInstaller en dist\NovaApp (excluyendo datos locales/runtime de prueba)
Source: "dist\NovaApp\*"; DestDir: "{app}"; Excludes: "config.json,database.db*,license.key,backups\*,tickets\*"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "app_icon.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "eula.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Acceso directo en el Menú Inicio
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyIconName}"
; Acceso directo para desinstalar
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
; Acceso directo en el Escritorio
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyIconName}"; Tasks: desktopicon

[Run]
; Opción de ejecutar la aplicación al finalizar el asistente de instalación
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent

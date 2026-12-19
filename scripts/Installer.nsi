Unicode True
!include "MUI2.nsh"

Name "Local MCP Gateway ${APP_VERSION}"
OutFile "${OUTPUT_DIR}\mcp-gateway-setup.exe"
InstallDir "$LOCALAPPDATA\Programs\local-mcp-gateway"
InstallDirRegKey HKCU "Software\LocalMCPGateway" "InstallDir"
RequestExecutionLevel user

!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var ServiceInstalled

; Stopping a scheduled task returns before its process exits, and a running executable's files cannot be deleted.
; Wait until nothing runs from the install directory so the previous runtime is removed completely.
!macro RuntimeCheck ACTION
    InitPluginsDir
    File "/oname=$PLUGINSDIR\InstallerRuntime.ps1" "InstallerRuntime.ps1"
    nsExec::Exec 'powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$PLUGINSDIR\InstallerRuntime.ps1" -Action ${ACTION} -InstallDirectory "$INSTDIR"'
    Pop $0
!macroend

Section "Install"
    SetShellVarContext current
    StrCpy $ServiceInstalled 0
    IfFileExists "$INSTDIR\mcp-gateway.exe" 0 fresh
    !insertmacro RuntimeCheck ServiceInstalled
    StrCmp $0 2 stopManagement
    StrCmp $0 0 0 failed
    StrCpy $ServiceInstalled 1

    stopManagement:
    ReadRegStr $1 HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMCPGateway" "DisplayVersion"
    StrCmp $1 "0.1.0" stopGateway
    ClearErrors
    ExecWait '"$INSTDIR\mcp-gateway-background.exe" manage --stop' $0
    IfErrors failed
    StrCmp $0 0 0 failed

    stopGateway:
    ClearErrors
    ExecWait '"$INSTDIR\mcp-gateway-background.exe" service uninstall' $0
    IfErrors failed
    StrCmp $0 0 0 failed
    IfFileExists "$INSTDIR\providers\Cloudflare\Provider.json" 0 removeRuntime
    ClearErrors
    ExecWait '"$INSTDIR\mcp-gateway-background.exe" providers remove' $0
    IfErrors failed
    StrCmp $0 0 0 failed

    removeRuntime:
    !insertmacro RuntimeCheck WaitForExit
    StrCmp $0 0 0 failed
    RMDir /r "$INSTDIR\providers\Cloudflare"
    RMDir /r "$INSTDIR\_internal"
    IfFileExists "$INSTDIR\providers\Cloudflare\*.*" failed
    IfFileExists "$INSTDIR\_internal\*.*" failed

    fresh:
    SetOutPath "$INSTDIR"
    File /r "${PAYLOAD}\*"
    ClearErrors
    ExecWait '"$INSTDIR\mcp-gateway-background.exe" providers resume' $0
    IfErrors failed
    StrCmp $0 0 0 failed
    StrCmp $ServiceInstalled 1 0 shortcuts
    ClearErrors
    ExecWait '"$INSTDIR\mcp-gateway-background.exe" service install' $0
    IfErrors restoreFailed
    StrCmp $0 0 0 restoreFailed

    shortcuts:
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    CreateDirectory "$SMPROGRAMS\Local MCP Gateway"
    CreateShortCut "$SMPROGRAMS\Local MCP Gateway\Local MCP Gateway.lnk" "$INSTDIR\mcp-gateway-background.exe" "manage --open"
    CreateShortCut "$SMSTARTUP\Local MCP Gateway.lnk" "$INSTDIR\mcp-gateway-background.exe" "manage"
    IfSilent register
    Exec '"$INSTDIR\mcp-gateway-background.exe" manage --open'

    register:
    WriteRegStr HKCU "Software\LocalMCPGateway" "InstallDir" "$INSTDIR"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMCPGateway" "DisplayName" "Local MCP Gateway"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMCPGateway" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMCPGateway" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    Goto done

    failed:
    SetErrorLevel 1
    Abort "Could not stop the previous gateway runtime. Close Local MCP Gateway and run setup again."

    restoreFailed:
    SetErrorLevel 1
    Abort "The gateway was upgraded but its background service could not be restarted. Install it again from the management page."

    done:
SectionEnd

Section "Uninstall"
    SetShellVarContext current
    ClearErrors
    ExecWait '"$INSTDIR\mcp-gateway-background.exe" manage --stop' $0
    IfErrors failed
    StrCmp $0 0 0 failed
    ClearErrors
    ExecWait '"$INSTDIR\mcp-gateway-background.exe" service uninstall' $0
    IfErrors failed
    StrCmp $0 0 0 failed
    IfFileExists "$INSTDIR\providers\Cloudflare\Provider.json" 0 removeShortcuts
    ClearErrors
    ExecWait '"$INSTDIR\mcp-gateway-background.exe" providers remove' $0
    IfErrors failed
    StrCmp $0 0 0 failed

    removeShortcuts:
    !insertmacro RuntimeCheck WaitForExit
    StrCmp $0 0 0 failed
    RMDir /r "$INSTDIR\providers\Cloudflare"
    RMDir "$INSTDIR\providers"
    Delete "$SMSTARTUP\Local MCP Gateway.lnk"
    Delete "$SMPROGRAMS\Local MCP Gateway\Local MCP Gateway.lnk"
    RMDir "$SMPROGRAMS\Local MCP Gateway"
    Delete "$INSTDIR\mcp-gateway.exe"
    Delete "$INSTDIR\mcp-gateway-background.exe"
    Delete "$INSTDIR\LICENSE"
    RMDir /r "$INSTDIR\_internal"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir "$INSTDIR"
    DeleteRegKey HKCU "Software\LocalMCPGateway"
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMCPGateway"
    Goto done

    failed:
    SetErrorLevel 1
    Abort "Could not stop the gateway service."

    done:
SectionEnd

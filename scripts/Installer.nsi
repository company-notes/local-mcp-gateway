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

Section "Install"
    SetShellVarContext current
    IfFileExists "$INSTDIR\mcp-gateway.exe" 0 fresh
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
    RMDir /r "$INSTDIR\providers\Cloudflare"
    removeRuntime:
    RMDir /r "$INSTDIR\_internal"

    fresh:
    SetOutPath "$INSTDIR"
    File /r "${PAYLOAD}\*"
    ClearErrors
    ExecWait '"$INSTDIR\mcp-gateway-background.exe" providers resume' $0
    IfErrors failed
    StrCmp $0 0 0 failed
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    CreateDirectory "$SMPROGRAMS\Local MCP Gateway"
    CreateShortCut "$SMPROGRAMS\Local MCP Gateway\Local MCP Gateway.lnk" "$INSTDIR\mcp-gateway-background.exe" "manage --open"
    CreateShortCut "$SMSTARTUP\Local MCP Gateway.lnk" "$INSTDIR\mcp-gateway-background.exe" "manage"
    IfSilent skipOpen
    Exec '"$INSTDIR\mcp-gateway-background.exe" manage --open'
    skipOpen:
    WriteRegStr HKCU "Software\LocalMCPGateway" "InstallDir" "$INSTDIR"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMCPGateway" "DisplayName" "Local MCP Gateway"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMCPGateway" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMCPGateway" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    Goto done

    failed:
    SetErrorLevel 1
    Abort "Could not stop the previous gateway service."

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

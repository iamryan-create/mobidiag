; The installer. It needs no administrator: everything goes into the user's own folders.
Unicode true
!include "MUI2.nsh"

Name "mobidiag"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\mobidiag"
InstallDirRegKey HKCU "Software\mobidiag" "Folder"
RequestExecutionLevel user
SetCompressor /SOLID lzma
!define ENTRY "Software\Microsoft\Windows\CurrentVersion\Uninstall\mobidiag"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "mobidiag"
VIAddVersionKey "FileDescription" "mobidiag installer"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "TheOneThatExists, GPL-3.0-or-later"

!define MUI_ICON "${SOURCE}\mobidiag.ico"
!define MUI_UNICON "${SOURCE}\mobidiag.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\mobidiag.exe"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${SOURCE}\LICENSE.txt"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "mobidiag"
    ; An older version would leave modules behind that the new one does not have.
    RMDir /r "$INSTDIR\python"
    SetOutPath "$INSTDIR"
    File /r "${SOURCE}\*.*"
    CreateShortcut "$SMPROGRAMS\mobidiag.lnk" "$INSTDIR\mobidiag.exe" "" "$INSTDIR\mobidiag.ico"
    WriteUninstaller "$INSTDIR\uninstall.exe"
    WriteRegStr HKCU "Software\mobidiag" "Folder" "$INSTDIR"
    WriteRegStr HKCU "${ENTRY}" "DisplayName" "mobidiag"
    WriteRegStr HKCU "${ENTRY}" "DisplayVersion" "${VERSION}"
    WriteRegStr HKCU "${ENTRY}" "DisplayIcon" "$INSTDIR\mobidiag.ico"
    WriteRegStr HKCU "${ENTRY}" "Publisher" "TheOneThatExists"
    WriteRegStr HKCU "${ENTRY}" "URLInfoAbout" "https://github.com/iamryan-create/mobidiag"
    WriteRegStr HKCU "${ENTRY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
    WriteRegStr HKCU "${ENTRY}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
    WriteRegDWORD HKCU "${ENTRY}" "NoModify" 1
    WriteRegDWORD HKCU "${ENTRY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
    ; Only what the installer brought: backups, firmware and settings of the user stay.
    RMDir /r "$INSTDIR\python"
    Delete "$INSTDIR\mobidiag.exe"
    Delete "$INSTDIR\mobidiag-cli.exe"
    Delete "$INSTDIR\mobidiag.ico"
    Delete "$INSTDIR\LICENSE.txt"
    Delete "$INSTDIR\uninstall.exe"
    RMDir "$INSTDIR"
    Delete "$SMPROGRAMS\mobidiag.lnk"
    DeleteRegKey HKCU "${ENTRY}"
    DeleteRegKey HKCU "Software\mobidiag"
SectionEnd

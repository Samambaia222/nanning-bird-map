; 南宁城市观鸟地图 Windows 安装程序（NSIS 3）
; 编译命令见 build_installer.sh，或：
;   makensis -DSTAGE=<打包目录> -DOUTFILE=<输出文件> installer.nsi

Unicode true
SetCompressor /SOLID lzma
SetCompressorDictSize 32

!include "MUI2.nsh"
!include "FileFunc.nsh"

!define APPNAME "南宁城市观鸟地图"
!define APPVER "1.0.0"
!define PUBLISHER "南宁城市观鸟地图课程项目"
!define APPEXE "BirdMap.exe"
!define REGKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\NanningBirdMap"

Name "${APPNAME} ${APPVER}"
OutFile "${OUTFILE}"
InstallDir "$PROGRAMFILES64\NanningBirdMap"
InstallDirRegKey HKLM "Software\NanningBirdMap" "InstallDir"
RequestExecutionLevel admin
BrandingText "${APPNAME} ${APPVER}"

!define MUI_ICON "icon.ico"
!define MUI_UNICON "icon.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "欢迎安装${APPNAME}"
!define MUI_WELCOMEPAGE_TEXT "本向导将把${APPNAME} ${APPVER} 安装到您的电脑。$\r$\n$\r$\n该程序根据日期、地点与天气条件评估红耳鹎、池鹭、白鹡鸰在南宁市的相对出现风险，并给出观鸟月份建议。安装包已自带 Python 运行环境与模型文件，无需另外安装其他软件。$\r$\n$\r$\n点击“下一步”继续。"
!define MUI_DIRECTORYPAGE_TEXT_TOP "请选择安装位置。程序约占用 250 MB 磁盘空间，建议保留默认目录。"
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APPEXE}"
!define MUI_FINISHPAGE_RUN_TEXT "立即启动${APPNAME}"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\使用说明.txt"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "查看使用说明"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "SimpChinese"

Section "主程序与运行环境（必需）" SEC_MAIN
    SectionIn RO
    SetOutPath "$INSTDIR"
    File /r "${STAGE}\*.*"

    WriteRegStr HKLM "Software\NanningBirdMap" "InstallDir" "$INSTDIR"
    WriteRegStr HKLM "${REGKEY}" "DisplayName" "${APPNAME}"
    WriteRegStr HKLM "${REGKEY}" "DisplayVersion" "${APPVER}"
    WriteRegStr HKLM "${REGKEY}" "Publisher" "${PUBLISHER}"
    WriteRegStr HKLM "${REGKEY}" "DisplayIcon" "$INSTDIR\${APPEXE}"
    WriteRegStr HKLM "${REGKEY}" "UninstallString" "$INSTDIR\uninstall.exe"
    WriteRegDWORD HKLM "${REGKEY}" "NoModify" 1
    WriteRegDWORD HKLM "${REGKEY}" "NoRepair" 1

    ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
    IntFmt $0 "0x%08X" $0
    WriteRegDWORD HKLM "${REGKEY}" "EstimatedSize" "$0"

    WriteUninstaller "$INSTDIR\uninstall.exe"

    CreateDirectory "$SMPROGRAMS\${APPNAME}"
    CreateShortCut "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk" "$INSTDIR\${APPEXE}" "" "$INSTDIR\${APPEXE}" 0
    CreateShortCut "$SMPROGRAMS\${APPNAME}\卸载${APPNAME}.lnk" "$INSTDIR\uninstall.exe"
SectionEnd

Section "创建桌面快捷方式" SEC_DESKTOP
    CreateShortCut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\${APPEXE}" "" "$INSTDIR\${APPEXE}" 0
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
!insertmacro MUI_DESCRIPTION_TEXT ${SEC_MAIN} "安装主程序、Python 运行环境、模型文件和样例数据（必需）。"
!insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP} "在桌面创建启动快捷方式，可取消勾选。"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
    Delete "$DESKTOP\${APPNAME}.lnk"
    Delete "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk"
    Delete "$SMPROGRAMS\${APPNAME}\卸载${APPNAME}.lnk"
    RMDir "$SMPROGRAMS\${APPNAME}"

    RMDir /r "$INSTDIR\app"
    RMDir /r "$INSTDIR\python"
    Delete "$INSTDIR\${APPEXE}"
    Delete "$INSTDIR\使用说明.txt"
    Delete "$INSTDIR\uninstall.exe"
    RMDir "$INSTDIR"

    DeleteRegKey HKLM "${REGKEY}"
    DeleteRegKey HKLM "Software\NanningBirdMap"
SectionEnd

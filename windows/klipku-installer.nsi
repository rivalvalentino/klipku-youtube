Unicode True
RequestExecutionLevel user
Name "KlipKu"
OutFile "/home/hatch/workspace/your_files/KlipKu-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\KlipKu"
InstallDirRegKey HKCU "Software\KlipKu" "InstallDir"
Icon "klipku.ico"
UninstallIcon "klipku.ico"
VIProductVersion "1.1.0.0"
VIAddVersionKey "ProductName" "KlipKu"
VIAddVersionKey "FileDescription" "Installer KlipKu - Ambil Klip Video YouTube"
VIAddVersionKey "FileVersion" "1.1.0"
VIAddVersionKey "CompanyName" "KlipKu"

!include "MUI2.nsh"
!include "LogicLib.nsh"
!define MUI_ICON "klipku.ico"
!define MUI_UNICON "klipku.ico"
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\KlipKu.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Jalankan KlipKu sekarang"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Indonesian"
!insertmacro MUI_LANGUAGE "English"

Section "KlipKu" SecMain
  SetOutPath "$INSTDIR"
  File "/home/hatch/workspace/your_files/KlipKu-PC/app.py"
  File "/home/hatch/workspace/your_files/KlipKu-PC/editor.py"
  File "/home/hatch/workspace/your_files/KlipKu-PC/Jalankan-KlipKu.ps1"
  File "/home/hatch/workspace/your_files/KlipKu-PC/KlipKu.exe"
  File "/home/hatch/workspace/your_files/KlipKu-PC/klipku.ico"
  File "/home/hatch/workspace/your_files/KlipKu-PC/BACA-SAYA.txt"
  SetOutPath "$INSTDIR\templates"
  File "/home/hatch/workspace/your_files/KlipKu-PC/templates/index.html"
  SetOutPath "$INSTDIR\static"
  File "/home/hatch/workspace/your_files/KlipKu-PC/static/app.js"
  File "/home/hatch/workspace/your_files/KlipKu-PC/static/style.css"
  SetOutPath "$INSTDIR"

  DetailPrint "Menyiapkan Python, yt-dlp, dan FFmpeg (butuh internet, beberapa menit)..."
  DetailPrint "Jendela penyiapan akan terbuka. Tunggu sampai selesai."
  ExecWait 'cmd.exe /c start "Penyiapan KlipKu" /wait powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\Jalankan-KlipKu.ps1" -SetupOnly' $0
  ${If} $0 != 0
    MessageBox MB_ICONEXCLAMATION|MB_OK "Penyiapan komponen KlipKu belum berhasil (kode $0). File catatan error klipku-log.txt akan dibuka; kirim tangkapan layarnya atau file itu untuk dibantu."
    Exec 'notepad.exe "$INSTDIR\klipku-log.txt"' 
  ${EndIf}

  CreateDirectory "$SMPROGRAMS\KlipKu"
  CreateShortcut "$DESKTOP\KlipKu.lnk" "$INSTDIR\KlipKu.exe" "" "$INSTDIR\klipku.ico"
  CreateShortcut "$SMPROGRAMS\KlipKu\KlipKu.lnk" "$INSTDIR\KlipKu.exe" "" "$INSTDIR\klipku.ico"
  CreateShortcut "$SMPROGRAMS\KlipKu\Hapus KlipKu.lnk" "$INSTDIR\Uninstall.exe"

  WriteRegStr HKCU "Software\KlipKu" "InstallDir" "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KlipKu" "DisplayName" "KlipKu"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KlipKu" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KlipKu" "DisplayIcon" "$INSTDIR\klipku.ico"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KlipKu" "Publisher" "KlipKu"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KlipKu" "DisplayVersion" "1.1.0"
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KlipKu" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KlipKu" "NoRepair" 1
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\KlipKu.lnk"
  RMDir /r "$SMPROGRAMS\KlipKu"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\KlipKu"
  DeleteRegKey HKCU "Software\KlipKu"
SectionEnd

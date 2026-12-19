@echo off
chcp 65001 >nul
title ffpatch - Free Fire iOS bypass
echo ============================================
echo  ffpatch - vá anti-cheat Free Fire (khong dylib)
echo ============================================
echo.
if "%~1"=="" (
  echo Keo tha file .ipa vao file run.bat nay, hoac:
  echo    run.bat FreeFire.ipa
  echo.
  set /p IPA="Nhap duong dan IPA: "
) else (
  set IPA=%~1
)
echo.
python ffpatch.py info "%IPA%"
echo.
echo ------------------------------
echo 1 = vá mặc định
echo 2 = vá kèm phần check log/db
echo 3 = chỉ xem thông tin, thoát
echo ------------------------------
set /p CH="Chon [1/2/3]: "
if "%CH%"=="1" python ffpatch.py patch "%IPA%" -o FreeFire_bypass.ipa
if "%CH%"=="2" python ffpatch.py patch "%IPA%" -o FreeFire_bypass.ipa --include-opt-in
echo.
echo Xong. File ra: FreeFire_bypass.ipa
echo Nho ky lai bang ESign / Sideloadly roi moi cai duoc.
pause

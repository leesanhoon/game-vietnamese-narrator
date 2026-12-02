@echo off
rem ============================================================
rem  RDR2 Vietnamese Narrator - launcher
rem  Dat file nay cung thu muc voi narrator.py
rem ============================================================
title RDR2 Long Tieng (dang chay - dong cua so nay de tat)
cd /d "%~dp0"

rem --- Duong dan toi LunaTranslator (de lay oneocr) va TTS server ---
rem Sua 2 dong duoi cho dung may cua ban:
set LUNA_DIR=%USERPROFILE%\Apps\LunaTranslator_x64
set TTS_DIR=%USERPROFILE%\Apps\VieNeuTTS

rem --- Copy engine OCR cua Snipping Tool neu chua co ---
if not exist "%USERPROFILE%\.config\oneocr\oneocr.dll" (
  mkdir "%USERPROFILE%\.config\oneocr" 2>nul
  copy /y "%LUNA_DIR%\cache\SnippingTool\oneocr.dll" "%USERPROFILE%\.config\oneocr\" >nul
  copy /y "%LUNA_DIR%\cache\SnippingTool\oneocr.onemodel" "%USERPROFILE%\.config\oneocr\" >nul
  copy /y "%LUNA_DIR%\cache\SnippingTool\onnxruntime.dll" "%USERPROFILE%\.config\oneocr\" >nul
)

rem --- Giong VieNeu chay tren may: bat san neu chua chay ---
chcp 65001 >nul
curl -s -m 2 http://127.0.0.1:8731/health >nul 2>&1
if not errorlevel 1 goto ready

echo Dang bat giong VieNeu... lan dau cho khoang 15 giay.
start "VieNeu TTS - dung dong cua so nay" /min cmd /c "chcp 65001 >nul & set PYTHONIOENCODING=utf-8 & cd /d %TTS_DIR% & .venv\Scripts\python.exe tts_server.py"

set /a _n=0
:wait
set /a _n+=1
ping -n 3 127.0.0.1 >nul
curl -s -m 2 http://127.0.0.1:8731/health >nul 2>&1
if not errorlevel 1 goto ready
if %_n% LSS 40 goto wait
echo Khong bat duoc giong VieNeu - se dung giong du phong tren mang.
goto run

:ready
echo Giong VieNeu: san sang.

:run
.venv\Scripts\python.exe narrator.py
pause

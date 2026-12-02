@echo off
title Game Long Tieng (dang chay - dong cua so nay de tat)
cd /d C:\Users\nguye\Apps\RDR2Narrator
chcp 65001 >nul

if not exist "%USERPROFILE%\.config\oneocr\oneocr.dll" (
  mkdir "%USERPROFILE%\.config\oneocr" 2>nul
  copy /y "C:\Users\nguye\Apps\LunaTranslator_x64\cache\SnippingTool\oneocr.dll" "%USERPROFILE%\.config\oneocr\" >nul
  copy /y "C:\Users\nguye\Apps\LunaTranslator_x64\cache\SnippingTool\oneocr.onemodel" "%USERPROFILE%\.config\oneocr\" >nul
  copy /y "C:\Users\nguye\Apps\LunaTranslator_x64\cache\SnippingTool\onnxruntime.dll" "%USERPROFILE%\.config\oneocr\" >nul
)

rem --- Doc engine dang chon trong config.json ---
set ENGINE=vieneu
for /f "delims=" %%E in ('.venv\Scripts\python.exe -c "import json;print(json.load(open('config.json',encoding='utf-8')).get('engine','vieneu'))" 2^>nul') do set ENGINE=%%E
echo Giong dang chon: %ENGINE%

if /i "%ENGINE%"=="vifast" goto vifast
if /i "%ENGINE%"=="vieneu" goto vieneu
goto run

rem ============ ViFastTts (CPU, 1 giong nu, nhanh) ============
:vifast
curl -s -m 2 -o nul -X POST -H "Content-Type: application/json" --data "{\"text\":\"a\"}" http://127.0.0.1:8732/api/tts >nul 2>&1
if not errorlevel 1 goto ready
echo Dang bat giong ViFastTts (CPU)... cho vai giay.
start "ViFastTts (CPU) - dung dong cua so nay" /min cmd /c "cd /d C:\Users\nguye\Apps\ViFastTts & vifasttts.exe server --acoustic models\acoustic.onnx --vocoder models\vocoder.onnx --port 8732 --api-only"
set /a _n=0
:wv
set /a _n+=1
ping -n 2 127.0.0.1 >nul
curl -s -m 2 -o nul -X POST -H "Content-Type: application/json" --data "{\"text\":\"a\"}" http://127.0.0.1:8732/api/tts >nul 2>&1
if not errorlevel 1 goto ready
if %_n% LSS 20 goto wv
goto nofall

rem ============ VieNeu (GPU, nhieu giong, hay hon) ============
:vieneu
curl -s -m 2 http://127.0.0.1:8731/health >nul 2>&1
if not errorlevel 1 goto ready
echo Dang bat giong VieNeu (GPU)... lan dau cho khoang 15 giay.
start "VieNeu TTS (GPU) - dung dong cua so nay" /min cmd /c "chcp 65001 >nul & set PYTHONIOENCODING=utf-8 & cd /d C:\Users\nguye\Apps\VieNeuTTS & .venv\Scripts\python.exe tts_server.py"
set /a _n=0
:wn
set /a _n+=1
ping -n 3 127.0.0.1 >nul
curl -s -m 2 http://127.0.0.1:8731/health >nul 2>&1
if not errorlevel 1 goto ready
if %_n% LSS 40 goto wn
goto nofall

:nofall
echo Khong bat duoc giong tren may - se dung giong du phong tren mang.
goto run

:ready
echo Giong %ENGINE%: san sang.

:run
.venv\Scripts\python.exe narrator.py
pause

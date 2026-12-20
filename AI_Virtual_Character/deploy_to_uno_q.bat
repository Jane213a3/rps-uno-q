@echo off
rem =====================================================
rem  Push the UNO Q app to the board with adb and start it.
rem  Run this by double-clicking, from the project folder.
rem =====================================================

rem --- change this if your adb.exe is somewhere else ---
set ADB=C:\Users\88691\Downloads\platform-tools-latest-windows\platform-tools\adb.exe
set APP=/home/arduino/ArduinoApps/rps

pushd "%~dp0"

echo [1/6] Checking the board...
"%ADB%" devices

echo [2/6] Creating the app on the board if needed...
"%ADB%" shell "test -d %APP% || arduino-app-cli app new rps"

echo [3/6] Stopping the old run (ignore errors)...
"%ADB%" shell arduino-app-cli app stop %APP%

echo [4/6] Copying files...
"%ADB%" push uno_q_app\sketch\sketch.ino %APP%/sketch/sketch.ino
"%ADB%" push uno_q_app\python\main.py %APP%/python/main.py

echo [5/6] Forwarding the laptop port 5000 to the board (adb reverse)...
"%ADB%" reverse tcp:5000 tcp:5000

echo [6/6] Starting the app (the first compile can take a while)...
"%ADB%" shell arduino-app-cli app start %APP%

echo.
echo Done. If you see errors above, copy them and send them to Claude.
popd
pause

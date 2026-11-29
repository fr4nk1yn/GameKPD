@echo off
echo ========================================================
echo   QMK 17-Key Gamepad (Waveshare RP2040-Zero) Builder
echo ========================================================

set "QMK_MSYS=C:\QMK_MSYS\shell_connector.cmd"
if not exist "%QMK_MSYS%" (
    set "QMK_MSYS=%LOCALAPPDATA%\Programs\QMK_MSYS\shell_connector.cmd"
)

rem Keep the MSYS login shell in this folder so the relative paths below work.
cd /d "%~dp0"
set CHERE_INVOKING=1

if not exist "%QMK_MSYS%" (
    echo [!] QMK MSYS not found at C:\QMK_MSYS.
    echo     Install it from https://msys.qmk.fm/ or run in PowerShell:
    echo     winget install QMK.QMKMSYS
    pause
    exit /b 1
)

echo [1/3] Ensuring QMK firmware repository is initialized...
call "%QMK_MSYS%" -c "if [ ! -d ~/qmk_firmware/keyboards ]; then qmk setup -y; fi"

echo [2/3] Syncing gamepad17 keyboard files to QMK...
call "%QMK_MSYS%" -c "rm -rf ~/qmk_firmware/keyboards/gamepad17 && cp -r gamepad17 ~/qmk_firmware/keyboards/gamepad17"

echo [3/3] Compiling gamepad17 rev1 + rev2 + rev3 default firmware (.uf2)...
call "%QMK_MSYS%" -c "(cd ~/qmk_firmware && qmk compile -kb gamepad17/rev1 -km default && qmk compile -kb gamepad17/rev2 -km default && qmk compile -kb gamepad17/rev3 -km default) && cp ~/qmk_firmware/gamepad17_rev1_default.uf2 ~/qmk_firmware/gamepad17_rev2_default.uf2 ~/qmk_firmware/gamepad17_rev3_default.uf2 ."

if exist "%~dp0gamepad17_rev3_default.uf2" (
    echo.
    echo [SUCCESS] Built:
    echo   %~dp0gamepad17_rev1_default.uf2  ^(original board, GP9-13 columns^)
    echo   %~dp0gamepad17_rev2_default.uf2  ^(second board, GP4/5/15/7 rows^)
    echo   %~dp0gamepad17_rev3_default.uf2  ^(GameKPD v8 case: rev2 matrix + OLED + LED strip^)
    echo Enter the bootloader ^(hold the top-left key while plugging in, or double-tap RESET^),
    echo then drag the matching .uf2 onto the RPI-RP2 drive.
) else (
    echo.
    echo [ERROR] Build failed. Check the output above.
)
pause

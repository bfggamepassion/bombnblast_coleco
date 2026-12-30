@echo off
rem Lance Bomb'n blast (CPC 6128) dans Caprice32, pris dans le kit Amstrad CPC.
rem Autre emplacement du kit : definir la variable KIT.
setlocal
if "%KIT%"=="" set "KIT=C:\Coding\kit-amstrad-cpc"
set "EMUDIR=%KIT%\tools\caprice32\cap32-win64"
set "DSK=%~dp0build\bombnblast.dsk"

if not exist "%EMUDIR%\cap32.exe" (
  echo Emulateur introuvable : %EMUDIR%\cap32.exe
  pause
  exit /b 1
)
if not exist "%DSK%" (
  echo Disquette introuvable : %DSK%
  echo Construis-la d'abord avec : python tools\build.py
  pause
  exit /b 1
)

start "" /d "%EMUDIR%" "%EMUDIR%\cap32.exe" -O system.model=2 -O system.ram_size=128 -O system.boot_time=100 -O video.scr_fps=0 -a "run\"disc" "%DSK%" %*

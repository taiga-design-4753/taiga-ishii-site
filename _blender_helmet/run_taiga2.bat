@echo off
rem Renders the helmet turntables on Taiga2 (RTX 4060). Run from this folder.
set BL=blender
where blender >nul 2>nul || set BL="C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
%BL% -b -P "%~dp0render_helmet.py" -- orange "%~dp0out" 1000 256 72 webp
%BL% -b -P "%~dp0render_helmet.py" -- blue "%~dp0out" 1000 256 72 webp
echo DONE

@echo off
<<<<<<< HEAD
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed.
    echo Download from https://www.python.org/downloads
    pause
    exit /b 1
)

python setup_gui.py
=======
chcp 65001 > nul
echo.
echo =============================================
echo   TestRail 자동화 도구 설치 및 빌드
echo =============================================
echo.

cd /d "%~dp0"

:: ── STEP 1. .env 파일 확인 ──────────────────────
echo [1/4] .env 파일 확인 중...
if not exist .env (
    echo.
    echo   ❌ .env 파일이 없습니다.
    echo   .env 파일을 생성 후 본인 정보를 입력하고
    echo   setup.bat 을 다시 실행해 주세요.
    echo.
    pause
    exit /b 0
)
echo   ✅ .env 파일 확인 완료

:: ── STEP 2. Python 설치 확인 ────────────────────
echo.
echo [2/4] Python 설치 확인 중...
python --version > nul 2>&1
if errorlevel 1 (
    echo.
    echo   ❌ Python 이 설치되어 있지 않습니다.
    echo   https://www.python.org/downloads 에서
    echo   Python 3.x 설치 후 다시 실행해 주세요.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version 2^>^&1') do echo   ✅ %%v 확인 완료

:: ── STEP 3. 가상환경 및 라이브러리 설치 ─────────
echo.
echo [3/4] 라이브러리 설치 중...
if not exist venv python -m venv venv
call venv\Scripts\activate.bat
pip install requests python-dotenv pyinstaller --quiet
if errorlevel 1 (
    echo   ❌ 라이브러리 설치 실패
    pause
    exit /b 1
)
echo   ✅ 라이브러리 설치 완료

:: ── STEP 4. 현재 폴더에 exe 빌드 ────────────────
echo.
echo [4/4] create_plan.exe 빌드 중...

if exist create_plan.exe del /q create_plan.exe
if exist build rmdir /s /q build
if exist create_plan.spec del /q create_plan.spec

python -m PyInstaller --onefile --console ^
    --distpath . ^
    --hidden-import dotenv ^
    --hidden-import requests ^
    --hidden-import urllib3 ^
    create_plan.py > nul 2>&1

if not exist create_plan.exe (
    echo   ❌ 빌드 실패
    pause
    exit /b 1
)
echo   ✅ create_plan.exe 빌드 완료

:: ── 빌드 임시 파일 정리 ──────────────────────────
if exist build rmdir /s /q build
if exist create_plan.spec del /q create_plan.spec

:: ── 완료 ────────────────────────────────────────
echo.
echo =============================================
echo   🎉 완료!
echo.
echo   이 폴더의 create_plan.exe 를 실행하세요.
echo =============================================
echo.
pause
>>>>>>> 494fc3b111a406947e1d0b0155922c5b68c5d6ff

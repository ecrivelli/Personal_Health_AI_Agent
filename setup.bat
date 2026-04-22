@echo off
REM ============================================================
REM Eduardo Health Project — Environment Setup (Windows)
REM ============================================================
REM Run this once from the project root folder.
REM It creates a virtual environment and installs everything.
REM ============================================================

echo.
echo ============================================================
echo   Eduardo Health Project - Environment Setup
echo ============================================================
echo.

REM --- Step 1: Check Python ---
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found on PATH.
    echo.
    echo Please install Python 3.10 or newer:
    echo   https://www.python.org/downloads/
    echo.
    echo IMPORTANT: During installation, check the box that says
    echo   "Add Python to PATH"
    echo.
    pause
    exit /b 1
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo [OK] Python %PYVER% found

REM --- Step 2: Create virtual environment ---
if exist ".venv" (
    echo [OK] Virtual environment already exists at .venv
) else (
    echo [..] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo [OK] Virtual environment created at .venv
)

REM --- Step 3: Activate and install ---
echo [..] Activating virtual environment...
call .venv\Scripts\activate.bat

echo [..] Upgrading pip...
python -m pip install --upgrade pip --quiet

echo [..] Installing project dependencies...
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo [ERROR] Some packages failed to install. See errors above.
    echo         You may need to install Visual C++ Build Tools for some packages.
    echo         https://visualstudio.microsoft.com/visual-cpp-build-tools/
    pause
    exit /b 1
)

echo [OK] All dependencies installed

REM --- Step 4: Verify ---
echo.
echo [..] Running verification...
python -c "import yaml; print('  pyyaml:', yaml.__version__)"
python -c "import rdflib; print('  rdflib:', rdflib.__version__)"
python -c "import mcp; print('  mcp: OK')"
python -c "import dotenv; print('  python-dotenv: OK')"

echo.
echo [..] Running integration tests...
python 3_health_agent\tests\test_integration.py 2>&1 | findstr /C:"Ran " /C:"OK" /C:"FAILED"

echo.
echo ============================================================
echo   Setup complete!
echo ============================================================
echo.
echo To use this environment in VS Code:
echo   1. Open this folder in VS Code
echo   2. Press Ctrl+Shift+P, type "Python: Select Interpreter"
echo   3. Choose the one that shows ".venv"
echo.
echo To activate manually in a terminal:
echo   .venv\Scripts\activate
echo.
echo To run the agent:
echo   cd 3_health_agent\agent
echo   python standalone_agent.py
echo.
echo To run tests:
echo   python 3_health_agent\tests\test_integration.py -v
echo.
pause

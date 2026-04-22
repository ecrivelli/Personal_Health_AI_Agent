@echo off
REM Launch the Health Agent chat interface
REM Run this from the app/ directory

echo.
echo Starting Health Agent...
echo.

REM Activate venv if it exists at project root
if exist "..\..\..\.venv\Scripts\activate.bat" (
    call "..\..\..\.venv\Scripts\activate.bat"
)
if exist "..\..\.venv\Scripts\activate.bat" (
    call "..\..\.venv\Scripts\activate.bat"
)

streamlit run health_chat.py

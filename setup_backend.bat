@echo off
REM ─────────────────────────────────────────────────────────────
REM  ClothsTryOn – Backend Setup Script (Windows)
REM  Run this once from the project root to set up the Python env
REM ─────────────────────────────────────────────────────────────

echo ====================================================
echo  ClothsTryOn Backend Setup
echo ====================================================

REM Check Python
python --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Python not found. Install Python 3.9-3.11 from python.org
    exit /b 1
)

REM Create virtual environment
echo.
echo [1/4] Creating virtual environment in backend\venv ...
python -m venv backend\venv
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to create virtual environment
    exit /b 1
)

REM Activate and install
echo.
echo [2/4] Installing PyTorch (CPU version) ...
call backend\venv\Scripts\activate.bat
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu --quiet

echo.
echo [3/4] Installing remaining requirements ...
pip install -r backend\requirements.txt --quiet

echo.
echo [4/4] Setup complete!
echo.
echo ====================================================
echo  To start the backend:
echo    call backend\venv\Scripts\activate.bat
echo    python backend\app.py
echo.
echo  Then in another terminal, start Next.js:
echo    npm run dev
echo.
echo  Open: http://localhost:3000/tryon
echo ====================================================

@echo off
REM ==============================================
REM  Smart Home - Laptop Face Server Setup
REM ==============================================
REM  Creates venv and installs dependencies.
REM  Run this from the laptop/ directory:
REM    cd laptop
REM    setup.bat
REM ==============================================

echo.
echo [1/4] Creating virtual environment...
if not exist venv (
    python -m venv venv
    echo   venv created.
) else (
    echo   venv already exists, skipping.
)

echo.
echo [2/4] Activating venv and upgrading pip...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip setuptools wheel

echo.
echo [3/4] Installing face_recognition dependencies...
echo   dlib is needed for face_recognition. On Windows, install via conda-forge:
echo.
echo     conda activate ai_research                 (or your conda env)
echo     conda install -c conda-forge dlib
echo     pip install -r laptop\requirements.txt
echo.
echo   OR if you already have conda dlib installed, continue:

echo.
echo [4/4] Installing Python packages...
pip install -r requirements.txt

echo.
echo ==============================================
echo   Laptop setup complete.
echo.
echo   To start the server:
echo     venv\Scripts\activate
echo     python face_camsvr.py
echo.
echo   Place known face images in: laptop\known_faces\
echo     e.g. laptop\known_faces\John\photo1.jpg
echo ==============================================
pause

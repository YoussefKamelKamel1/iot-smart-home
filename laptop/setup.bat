@echo off
REM ==============================================
REM  Smart Home - Laptop Face Server Setup
REM ==============================================
REM  Uses the ai_research conda environment.
REM  Miniconda must be installed at C:\Dev\miniconda3\
REM
REM  Run from the laptop\ directory:
REM    cd laptop
REM    setup.bat
REM ==============================================

set CONDA_PYTHON=C:\Dev\miniconda3\envs\ai_research\python.exe
set CONDA_ENV=ai_research

echo.
echo Checking ai_research conda environment...
if not exist "%CONDA_PYTHON%" (
    echo ERROR: ai_research conda env not found at C:\Dev\miniconda3\envs\ai_research\
    echo        Create it first: conda create -n ai_research python=3.11
    pause
    exit /b 1
)

echo   Found: %CONDA_PYTHON%

echo.
echo [1/2] Installing dlib from conda-forge (pre-built binary, no compilation)...
REM pip install dlib fails: cmake hits "No CUDA toolset found" due to VS+CUDA mismatch.
REM conda-forge ships a pre-compiled binary that bypasses this entirely.
C:\Dev\miniconda3\Scripts\conda.exe install -n %CONDA_ENV% -c conda-forge dlib -y

echo.
echo [2/3] Installing face_recognition and flask via pip...
%CONDA_PYTHON% -m pip install "face_recognition>=1.3.0" flask python-dotenv

echo.
echo [2/2] Verifying imports...
%CONDA_PYTHON% -c "import face_recognition, cv2, flask, numpy, dotenv; print('All OK')"

echo.
echo ==============================================
echo   Laptop setup complete.
echo.
echo   Add known faces:
echo     laptop\known_faces\PersonName\photo.jpg
echo.
echo   To start the face server:
echo     conda activate %CONDA_ENV%
echo     python face_camsvr.py
echo.
echo   Face server listens on http://0.0.0.0:5001
echo ==============================================
pause

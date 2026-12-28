@echo off
setlocal
title Resume Checker

cd /d "%~dp0"

set "PYTHON_CMD="
py -3 --version >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py -3"
    goto :found_python
)
python --version >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=python"
    goto :found_python
)
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    goto :found_python
)

echo Python 3.10+ was not found on this computer.
echo Install it from https://www.python.org/downloads/ and check "Add Python to PATH".
pause
exit /b 1

:found_python
echo Using Python: %PYTHON_CMD%
%PYTHON_CMD% --version

set "VENV_DIR=%LOCALAPPDATA%\ai-resume-checker-venv"
if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo Creating venv at %VENV_DIR% ...
    %PYTHON_CMD% -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo Failed to create virtual environment.
        pause
        exit /b 1
    )
)

set "VENV_PY=%VENV_DIR%\Scripts\python.exe"

"%VENV_PY%" -c "import streamlit, pymupdf, onnxruntime, tokenizers, rapidocr_onnxruntime" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    "%VENV_PY%" -m pip install --upgrade pip
    "%VENV_PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Package installation failed. Check your internet connection.
        pause
        exit /b 1
    )
)

if not exist "models\all-MiniLM-L6-v2-onnx\model_quantized.onnx" (
    echo Downloading semantic model (~23 MB)...
    "%VENV_PY%" scripts\download_model.py
)

"%VENV_PY%" launcher.py
pause

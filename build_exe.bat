@echo off
setlocal
title Building Resume Checker EXE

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

echo Python 3.10+ not found. Install from https://www.python.org/downloads/
pause
exit /b 1

:found_python
set "VENV_DIR=%LOCALAPPDATA%\ai-resume-checker-venv"
if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo Creating venv...
    %PYTHON_CMD% -m venv "%VENV_DIR%"
    if errorlevel 1 exit /b 1
)
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"

echo Checking dependencies...
"%VENV_PY%" -c "import streamlit, pymupdf, onnxruntime, tokenizers, rapidocr_onnxruntime, PyInstaller" >nul 2>&1
if errorlevel 1 (
    "%VENV_PY%" -m pip install --upgrade pip
    "%VENV_PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Dependency install failed.
        pause
        exit /b 1
    )
)

"%VENV_PY%" scripts\make_icon.py
"%VENV_PY%" scripts\download_model.py

set "BUILD_ROOT=%LOCALAPPDATA%\ai-resume-checker-build"
if exist "%BUILD_ROOT%" rmdir /s /q "%BUILD_ROOT%"
mkdir "%BUILD_ROOT%"

echo Running PyInstaller...
"%VENV_PY%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --console ^
    --name "ResumeChecker" ^
    --icon "%~dp0assets\icon.ico" ^
    --workpath "%BUILD_ROOT%\work" ^
    --specpath "%BUILD_ROOT%" ^
    --distpath "%~dp0dist" ^
    --add-data "%~dp0app.py;." ^
    --add-data "%~dp0core;core" ^
    --add-data "%~dp0data;data" ^
    --add-data "%~dp0assets;assets" ^
    --add-data "%~dp0.streamlit;.streamlit" ^
    --add-data "%~dp0models\all-MiniLM-L6-v2-onnx;models\all-MiniLM-L6-v2-onnx" ^
    --exclude-module pytest ^
    --exclude-module onnxruntime.quantization ^
    --hidden-import streamlit ^
    --hidden-import streamlit.web.cli ^
    --hidden-import pymupdf ^
    --hidden-import fitz ^
    --hidden-import pdfplumber ^
    --hidden-import docx ^
    --hidden-import pptx ^
    --hidden-import striprtf.striprtf ^
    --hidden-import bs4 ^
    --hidden-import PIL ^
    --hidden-import numpy ^
    --hidden-import onnxruntime ^
    --hidden-import tokenizers ^
    --hidden-import rapidocr_onnxruntime ^
    --collect-all streamlit ^
    --collect-all rapidocr_onnxruntime ^
    --collect-all onnxruntime ^
    --collect-all tokenizers ^
    --collect-data docx ^
    --collect-data pptx ^
    --copy-metadata streamlit ^
    --copy-metadata altair ^
    --copy-metadata pillow ^
    "%~dp0launcher.py"

if errorlevel 1 (
    echo Build failed.
    pause
    exit /b 1
)

echo Done: dist\ResumeChecker.exe
pause

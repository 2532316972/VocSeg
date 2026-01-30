@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

REM Audio Vocal Cutter - Batch Startup Script
REM Automatically detect and use Python environment with CUDA PyTorch

echo ==========================================
echo     Audio Vocal Cutter - Startup Script
echo ==========================================
echo.

set "ScriptDir=%~dp0"
set "ProjectDir=%ScriptDir%"

REM Define Python environment paths (sorted by priority)
set "PythonCandidates[0].Path=G:\Projects\Dependencies\Mini_Conda\python.exe"
set "PythonCandidates[0].Name=Mini Conda"
set "PythonCandidates[1].Path=%ProjectDir%venv\Scripts\python.exe"
set "PythonCandidates[1].Name=Project venv"
set "PythonCandidates[2].Path=python"
set "PythonCandidates[2].Name=System Python"

echo [INFO] Scanning available Python environments... -ForegroundColor Yellow

set "AvailableCount=0"
set "SelectedEnv.Path="
set "SelectedEnv.Name="
set "SelectedEnv.HasCudaBuild=0"

REM Scan all candidate environments
for /l %%i in (0,1,2) do (
    if defined PythonCandidates[%%i].Path (
        call :TestPythonEnv "!PythonCandidates[%%i].Path!" "!PythonCandidates[%%i].Name!" %%i
    )
)

echo.

REM Check if any valid environment was found
if "%SelectedEnv.Path%"=="" (
    echo [ERROR] No valid Python environment found! -ForegroundColor Red
    echo Please install Python 3.8+ and dependencies -ForegroundColor Yellow
    echo Download: https://www.python.org/downloads/ -ForegroundColor Yellow
    pause
    exit /b 1
)

REM Display selected Python environment
echo [OK] Using Python environment: %SelectedEnv.Name% -ForegroundColor Green
echo      Python version: %SelectedEnv.Version% -ForegroundColor Gray
echo      PyTorch version: %SelectedEnv.TorchVersion% -ForegroundColor Gray

if %SelectedEnv.HasCudaBuild%==1 (
    if "%SelectedEnv.CudaAvailable%"=="True" (
        echo      CUDA status: Available - %SelectedEnv.GpuName% -ForegroundColor Green
    ) else (
        echo      CUDA status: Installed but GPU not available -ForegroundColor Yellow
    )
) else (
    echo      CUDA status: CPU version only -ForegroundColor Red
    echo      Tip: Install CUDA PyTorch for GPU acceleration -ForegroundColor Yellow
)

set "PythonExe=%SelectedEnv.Path%"

echo.
echo [INFO] Checking dependencies... -ForegroundColor Yellow

REM Check if all dependencies are installed
python -c "import PyQt5" 2>nul >nul
set "PyQt5Installed=%errorlevel%"

python -c "import demucs" 2>nul >nul
set "DemucsInstalled=%errorlevel%"

python -c "import soundfile" 2>nul >nul
set "SoundfileInstalled=%errorlevel%"

if %PyQt5Installed% equ 0 (
    if %DemucsInstalled% equ 0 (
        if %SoundfileInstalled% equ 0 (
            echo [OK] All dependencies are installed -ForegroundColor Green
            goto :LaunchApp
        )
    )
)

echo [INFO] Installing dependencies (may take a few minutes)... -ForegroundColor Yellow

REM Determine pip executable
set "PipExe="
if "%SelectedEnv.Name%"=="Mini Conda" (
    set "PipExe=G:\Projects\Dependencies\Mini_Conda\Scripts\pip.exe"
) else (
    set "PipExe=%PythonExe% -m pip"
)

REM Install dependencies using Tsinghua mirror
%PipExe% install -r "%ProjectDir%requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
if %errorlevel% equ 0 (
    echo [OK] Dependencies installed successfully -ForegroundColor Green
) else (
    echo [ERROR] Dependencies installation failed -ForegroundColor Red
    echo Please run manually: pip install -r requirements.txt -ForegroundColor Yellow
    pause
    exit /b 1
)

:LaunchApp
echo.
echo ==========================================
echo     Launching Application...
echo ==========================================
echo.

"%PythonExe%" "%ProjectDir%src\main.py"
set "exitCode=%errorlevel%"

echo.
if %exitCode% equ 0 (
    echo [OK] Application exited normally -ForegroundColor Green
) else (
    echo [ERROR] Application exited with error (code: %exitCode%) -ForegroundColor Red
)

echo.
pause
exit /b %exitCode%

REM Function to test Python environment
:TestPythonEnv
set "PyPath=%~1"
set "EnvName=%~2"
set "Index=%~3"

REM Check if Python exists
"%PyPath%" --version 2>nul >nul
if %errorlevel% neq 0 (
    exit /b 0
)

REM Check PyTorch and CUDA
set "TorchVersion=Not Installed"
set "CudaAvailable=False"
set "HasCudaBuild=False"
set "GpuName=None"

for /f "tokens=*" %%a in ('"%PyPath%" -c "import sys; import torch; v=torch.__version__; print(f'VERSION:{v}'); print(f'CUDA_AVAILABLE:{torch.cuda.is_available()}'); print(f'HAS_CUDA_BUILD:+cu' in v); sys.exit(0)" 2^>nul') do (
    set "line=%%a"
    if "!line:VERSION=!" neq "!line!" (
        for /f "tokens=2 delims=:" %%v in ("!line!") do set "TorchVersion=%%v"
    )
    if "!line:CUDA_AVAILABLE=!" neq "!line!" (
        for /f "tokens=2 delims=:" %%v in ("!line!") do set "CudaAvailable=%%v"
    )
    if "!line:HAS_CUDA_BUILD=!" neq "!line!" (
        for /f "tokens=2 delims=:" %%v in ("!line!") do set "HasCudaBuild=%%v"
    )
)

REM Get GPU name if CUDA is available
if "%CudaAvailable%"=="True" (
    for /f "tokens=*" %%a in ('"%PyPath%" -c "import torch; print(torch.cuda.get_device_name(0))" 2^>nul') do (
        set "GpuName=%%a"
    )
)

REM Display found environment
set "CudaStatus=[CPU]"
set "GpuInfo="
if "%HasCudaBuild%"=="True" set "CudaStatus=[CUDA]"
if "%CudaAvailable%"=="True" set "GpuInfo= - GPU: %GpuName%"

echo  Found %EnvName%: %CudaStatus%%GpuInfo%

REM Select this environment if it has CUDA
if "%HasCudaBuild%"=="True" (
    if "%SelectedEnv.Path%"=="" (
        set "SelectedEnv.Path=%PyPath%"
        set "SelectedEnv.Name=%EnvName%"
        set "SelectedEnv.HasCudaBuild=1"
        set "SelectedEnv.CudaAvailable=%CudaAvailable%"
        set "SelectedEnv.GpuName=%GpuName%"

        for /f "tokens=*" %%a in ('"%PyPath%" --version 2^>nul') do set "SelectedEnv.Version=%%a"
        set "SelectedEnv.TorchVersion=%TorchVersion%"
    )
)

REM If no CUDA environment selected yet, select the first available
if "%SelectedEnv.Path%"=="" (
    set "SelectedEnv.Path=%PyPath%"
    set "SelectedEnv.Name=%EnvName%"
    set "SelectedEnv.HasCudaBuild=%HasCudaBuild%"
    set "SelectedEnv.CudaAvailable=%CudaAvailable%"
    set "SelectedEnv.GpuName=%GpuName%"

    for /f "tokens=*" %%a in ('"%PyPath%" --version 2^>nul') do set "SelectedEnv.Version=%%a"
    set "SelectedEnv.TorchVersion=%TorchVersion%"
)

exit /b 0

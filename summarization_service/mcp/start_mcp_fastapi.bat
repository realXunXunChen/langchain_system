@echo off
REM Start Summarization MCP Service with fastapi-mcp

REM Change to the project directory
cd /d "G:\Application\my_script\work\qwen_code"

REM Check if conda is available
where conda >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo Conda is not installed or not in PATH. Please install Miniconda/Anaconda.
    pause
    exit /b 1
)

REM Activate the conda environment
call conda activate ai

REM Check if the environment activation was successful
if "%CONDA_DEFAULT_ENV%" NEQ "ai" (
    echo Failed to activate 'ai' conda environment. Make sure it exists.
    pause
    exit /b 1
)

REM Clear previous logs
echo Clearing previous logs...
del /q logs\summarization_mcp_fastapi.log >nul 2>&1

REM Install fastapi-mcp if not already installed
echo Checking for fastapi-mcp...
pip show fastapi-mcp >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo Installing fastapi-mcp...
    pip install fastapi-mcp
)

REM Start Summarization MCP Service
echo Starting Summarization MCP Service with fastapi-mcp...
python langchain_system\summarization_service\mcp_fastapi.py

pause
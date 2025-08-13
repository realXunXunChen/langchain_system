@echo off
REM Start Database QA Service (RabbitMQ version)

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
del /q logs\database_qa_service.log >nul 2>&1

REM Start Database QA Service
echo Starting Database QA Service (RabbitMQ version)...
python langchain_system\database_qa_service\main_updated.py

pause
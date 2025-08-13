@echo off
REM Start Celery Worker for Summarization Service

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

REM Clean Python bytecode cache
echo Cleaning Python bytecode cache...
python langchain_system\summarization_service\clean_cache.py

REM Create logs directory if it doesn't exist
mkdir logs 2>nul

REM Start Celery Worker with logging
echo Starting Celery Worker for Summarization Service...
celery -A langchain_system.summarization_service.celery_app.celery_app worker --loglevel=info --logfile=logs/celery_summarization_worker.log

pause
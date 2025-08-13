@echo off
REM Start API Interaction RabbitMQ Consumer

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

REM Create logs directory if it doesn't exist
mkdir logs 2>nul

REM Start API Interaction RabbitMQ Consumer with logging
echo Starting API Interaction RabbitMQ Consumer...
python langchain_system\api_interaction_service\api_interaction_consumer.py

pause
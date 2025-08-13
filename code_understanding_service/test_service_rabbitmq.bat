@echo off
REM Test Code Understanding Service (RabbitMQ version)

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

REM Install aiohttp if not already installed
python -c "import aiohttp" >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo Installing aiohttp...
    pip install aiohttp
)

REM Run the test script
echo Running Code Understanding Service Test (RabbitMQ version)...
python langchain_system\code_understanding_service\test_code_analysis_rabbitmq.py

pause
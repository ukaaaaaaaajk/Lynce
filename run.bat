@echo off
echo ── Lynce Scheduler ──────────────────────────────────────────
echo.
echo Step 1: Installing Python dependencies...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo pip failed. Make sure Python is installed and in your PATH.
    pause & exit /b 1
)

echo.
echo Step 2: Checking for Ollama (optional, for AI task analysis)...
ollama --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Ollama not found. The app will use keyword heuristics instead of AI.
    echo To enable AI analysis, install Ollama from https://ollama.com
    echo Then run:  ollama pull qwen2.5:1.5b
) else (
    echo Ollama found. Pulling Qwen 2.5 model if not already downloaded...
    ollama pull qwen2.5:1.5b
)

echo.
echo Step 3: Starting Lynce Scheduler...
streamlit run app.py
pause

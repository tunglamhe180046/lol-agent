@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
.venv\Scripts\python.exe -c "import mss, PIL, cv2, rapidocr, onnxruntime, rapidfuzz" 2>nul || .venv\Scripts\python.exe -m pip install -r requirements.txt || (pause & exit /b 1)
if not exist "data\game.db" .venv\Scripts\python.exe build_db.py || (pause & exit /b 1)
start "" .venv\Scripts\pythonw.exe viewer.py

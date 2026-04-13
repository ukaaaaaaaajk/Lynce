# Lynce Scheduler — BETA

AI-powered personal time-block planner using LightGBM trained on your own dataset.

---

## Project Structure

```
lynce_app/
├── app.py                  ← Streamlit frontend
├── scheduler.py            ← LightGBM backend + scheduling logic
├── Lynce_Dataset01.xlsx    ← Your training dataset (keep here)
├── requirements.txt
└── README.md
```

After first run, two cache files appear automatically:
- `lgbm_model.pkl`  — trained model
- `encoders.pkl`    — label encoders

---

## How to Run (Free, on Your PC)

### 1. Install Python
Download Python 3.11+ from https://python.org  
✅ Check "Add Python to PATH" during install.

### 2. Open a Terminal
- **Windows**: press `Win + R`, type `cmd`, hit Enter
- **Mac/Linux**: open Terminal

### 3. Navigate to the project folder
```bash
cd path/to/lynce_app
```
Example on Windows:
```
cd C:\Users\YourName\Downloads\lynce_app
```

### 4. (Recommended) Create a virtual environment
```bash
python -m venv venv

# Activate it:
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate
```

### 5. Install dependencies
```bash
pip install -r requirements.txt
```

### 6. Run the app
```bash
streamlit run app.py
```

Your browser opens automatically at **http://localhost:8501** 🎉

---

## First-Time Use

1. The sidebar will show **"Training LightGBM model…"** for ~10–30 seconds.
2. After that, the model is cached — subsequent launches are instant.
3. Add your **Planned Tasks** (fixed time blocks) in the left view.
4. Add **To-dos** (flexible tasks) in the right view.
5. Configure free windows in the sidebar.
6. In the To-dos view: select which to-dos to schedule, set overlap rules, hit **Run Scheduler**.

---

## Notes

- Dataset must stay at `lynce_app/Lynce_Dataset01.xlsx`
- If you retrain from scratch: delete `lgbm_model.pkl` and restart
- Duration auto-estimation uses rule-based heuristics (LLM integration planned)
- Scores: 0.0 = terrible fit · 1.0 = perfect fit

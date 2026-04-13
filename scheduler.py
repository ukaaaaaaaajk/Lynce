"""
scheduler.py  –  BETA
Core ML scheduling logic for Lynce.
Uses LightGBM trained on Lynce_Dataset01.xlsx to score (task, time_window) pairs.
"""

import numpy as np
import pandas as pd
import json, os, pickle, warnings
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
warnings.filterwarnings("ignore")

DATA_PATH = os.path.join(os.path.dirname(__file__), "Lynce_Dataset01.xlsx")
MODEL_PATH = os.path.join(os.path.dirname(__file__), "lgbm_model.pkl")
ENCODERS_PATH = os.path.join(os.path.dirname(__file__), "encoders.pkl")

# ── Feature columns used for training ──────────────────────────────────────
FEATURE_COLS = [
    "Task_Type", "Cog_Load", "Phys_Load", "Creat_Level", "Familiarity",
    "Social_Engagement", "Goal_Alignment", "Overlap", "Duration_in_Units",
    "Day_of_Week", "Is_Weekend", "Hour_of_Day", "Hours_Until_Deadline",
    "Deadline_Score", "Current_Energy_Level", "Hours_Since_Last_Break",
    "Energy_Velocity", "Circadian_Baseline_C", "Cumulative_Load_L",
    "Rest_Debt_D", "Multiplier_M", "Energy_Pattern",
]
TARGET = "Suitability"

# ── Human-readable energy context per hour ─────────────────────────────────
HOUR_CONTEXT = {
    (7,  9):  ("Morning ramp-up",           0.72),
    (9,  12): ("Peak cognitive window",      0.92),
    (12, 14): ("Pre-lunch plateau",          0.70),
    (14, 15): ("Post-lunch slump",           0.45),
    (15, 17): ("Afternoon recovery",         0.65),
    (17, 19): ("Early-evening wind-down",    0.55),
    (19, 21): ("Evening admin / light work", 0.48),
    (21, 23): ("Night – low performance",    0.30),
}

def _hour_baseline(hour: float) -> float:
    for (lo, hi), (_, b) in HOUR_CONTEXT.items():
        if lo <= hour < hi:
            return b
    return 0.40

def _hour_label(hour: float) -> str:
    for (lo, hi), (label, _) in HOUR_CONTEXT.items():
        if lo <= hour < hi:
            return label
    return "Late night"

# ── Model training ──────────────────────────────────────────────────────────
def train_model(force: bool = False):
    if os.path.exists(MODEL_PATH) and not force:
        return load_model()

    df = pd.read_excel(DATA_PATH)

    # Encode categoricals
    encoders = {}
    for col in ["Task_Type", "Energy_Velocity", "Energy_Pattern",
                "Transition_Type"]:
        if col in df.columns:
            le = LabelEncoder()
            df[col] = le.fit_transform(df[col].astype(str))
            encoders[col] = le

    df["Overlap"] = df["Overlap"].astype(int)
    df["Is_Weekend"] = df["Is_Weekend"].astype(int)

    X = df[FEATURE_COLS].copy()
    y = df[TARGET]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.15, random_state=42
    )

    model = HistGradientBoostingRegressor(
        max_iter=400,
        learning_rate=0.05,
        max_leaf_nodes=63,
        random_state=42,
    )
    model.fit(X_train, y_train)

    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)
    with open(ENCODERS_PATH, "wb") as f:
        pickle.dump(encoders, f)

    return model, encoders


def load_model():
    try:
        with open(MODEL_PATH, "rb") as f:
            model = pickle.load(f)
        if not isinstance(model, HistGradientBoostingRegressor):
            raise TypeError("Stale model — retraining")
        with open(ENCODERS_PATH, "rb") as f:
            encoders = pickle.load(f)
        return model, encoders
    except Exception:
        return train_model(force=True)


# ── Feature vector builder ──────────────────────────────────────────────────
def _build_feature_row(task: dict, window_hour: float,
                       encoders: dict, day_of_week: int = 1,
                       is_weekend: bool = False) -> pd.DataFrame:
    """Turn a task dict + candidate hour into a single feature row."""
    task_type_str = task.get("task_type", "admin")
    energy_vel    = task.get("energy_velocity", "stable")
    energy_pat    = task.get("energy_pattern", "morning")

    # Encode using fitted encoders
    def _enc(col, val):
        le = encoders.get(col)
        if le is None:
            return 0
        val = str(val)
        if val not in le.classes_:
            return 0
        return int(le.transform([val])[0])

    circadian = _hour_baseline(window_hour)
    overlap_val = 1 if task.get("can_overlap", False) else 0
    duration    = task.get("duration_units", 2)  # default 2 units (30 min)

    row = {
        "Task_Type":               _enc("Task_Type", task_type_str),
        "Cog_Load":                float(task.get("cog_load", 3.0)),
        "Phys_Load":               float(task.get("phys_load", 1.0)),
        "Creat_Level":             float(task.get("creat_level", 2.0)),
        "Familiarity":             float(task.get("familiarity", 3.0)),
        "Social_Engagement":       float(task.get("social_engagement", 2.0)),
        "Goal_Alignment":          float(task.get("goal_alignment", 5.0)),
        "Overlap":                 overlap_val,
        "Duration_in_Units":       int(duration),
        "Day_of_Week":             day_of_week,
        "Is_Weekend":              int(is_weekend),
        "Hour_of_Day":             window_hour,
        "Hours_Until_Deadline":    float(task.get("hours_until_deadline", 24.0)),
        "Deadline_Score":          float(task.get("deadline_score", 0.5)),
        "Current_Energy_Level":    circadian * 10,
        "Hours_Since_Last_Break":  1.5,
        "Energy_Velocity":         _enc("Energy_Velocity", energy_vel),
        "Circadian_Baseline_C":    circadian,
        "Cumulative_Load_L":       float(task.get("cumulative_load", 2.0)),
        "Rest_Debt_D":             0.2,
        "Multiplier_M":            1,
        "Energy_Pattern":          _enc("Energy_Pattern", energy_pat),
    }
    return pd.DataFrame([row])


# ── Main scheduling function ────────────────────────────────────────────────
def schedule_tasks(
    planned_tasks: list[dict],
    todos: list[dict],
    selected_todo_ids: list[str],
    free_windows: list[dict],          # [{"start": 9.0, "end": 11.0}, ...]
    day_of_week: int = 1,
    is_weekend: bool = False,
) -> list[dict]:
    """
    For each selected to-do, find the best free window using LightGBM.
    Returns a list of placement dicts with scores and context labels.
    """
    model, encoders = load_model()

    selected_todos = [t for t in todos if t["id"] in selected_todo_ids]
    results = []

    for todo in selected_todos:
        best_score   = -1.0
        best_window  = None
        best_label   = ""
        all_windows  = []

        for win in free_windows:
            win_hour = float(win["start"])
            row      = _build_feature_row(todo, win_hour, encoders,
                                          day_of_week, is_weekend)
            score    = float(model.predict(row)[0])
            score    = max(0.0, min(1.0, score))

            # Compute textual quality label
            if score >= 0.85:
                quality = "✅ Perfect"
            elif score >= 0.65:
                quality = "🟢 Good"
            elif score >= 0.45:
                quality = "🟡 Acceptable"
            elif score >= 0.25:
                quality = "🟠 Suboptimal"
            else:
                quality = "🔴 Terrible"

            ctx_label = _hour_label(win_hour)
            duration_min = todo.get("duration_units", 2) * 15

            verdict = (
                f"{quality} — {score:.2f} | "
                f"{ctx_label} ({win_hour:.1f}h) for "
                f"{duration_min}-min {todo.get('task_type','task')}"
            )

            all_windows.append({
                "window":  win,
                "score":   round(score, 4),
                "label":   ctx_label,
                "verdict": verdict,
            })

            if score > best_score:
                best_score  = score
                best_window = win
                best_label  = ctx_label

        results.append({
            "todo":         todo,
            "best_window":  best_window,
            "best_score":   round(best_score, 4),
            "best_label":   best_label,
            "all_windows":  sorted(all_windows, key=lambda x: -x["score"]),
        })

    # Sort todos by their best achievable score (highest priority first)
    results.sort(key=lambda x: -x["best_score"])
    return results


# ── LLM task analysis via Ollama ────────────────────────────────────────────
OLLAMA_URL = "http://localhost:11434"

_ANALYZE_PROMPT = (
    "You are a task classifier. Return ONLY a JSON object with these fields:\n"
    "task_type (one of: deep_work/learning/creative/meeting/communication/admin/physical/maintenance), "
    "cog_load (float 1-10), phys_load (float 1-10), creat_level (float 1-10), "
    "goal_alignment (float 1-10), duration_units (int 1-16, each unit=15 min).\n"
    "Task: \"{task}\"\nJSON:"
)


def llm_analyze_task(task_name: str, model: str = "qwen2.5:1.5b") -> dict:
    """
    Use a local Ollama model (Qwen 2.5 by default) to infer task parameters.
    Falls back to keyword heuristics if Ollama is not running or errors out.
    """
    try:
        import requests
        resp = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model":  model,
                "prompt": _ANALYZE_PROMPT.format(task=task_name),
                "stream": False,
                "format": "json",
            },
            timeout=30,
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "{}")
        return json.loads(raw)
    except Exception:
        return _heuristic_params(task_name)


def check_ollama(model: str = "qwen2.5:1.5b") -> bool:
    """Return True if Ollama is reachable and the requested model is pulled."""
    try:
        import requests
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2)
        if r.status_code != 200:
            return False
        pulled = [m["name"] for m in r.json().get("models", [])]
        base   = model.split(":")[0]
        return any(base in m for m in pulled)
    except Exception:
        return False


def _heuristic_params(task_name: str) -> dict:
    n = task_name.lower()
    if any(k in n for k in ["meet", "call", "sync", "standup", "interview"]):
        return {"task_type": "meeting",       "cog_load": 4.0, "phys_load": 1.0,
                "creat_level": 2.0, "goal_alignment": 6.0, "duration_units": 4}
    if any(k in n for k in ["code", "build", "implement", "design", "write",
                              "research", "develop", "architecture"]):
        return {"task_type": "deep_work",     "cog_load": 8.0, "phys_load": 1.0,
                "creat_level": 6.0, "goal_alignment": 8.0, "duration_units": 8}
    if any(k in n for k in ["gym", "run", "workout", "walk", "exercise", "sport"]):
        return {"task_type": "physical",      "cog_load": 2.0, "phys_load": 8.0,
                "creat_level": 1.0, "goal_alignment": 7.0, "duration_units": 4}
    if any(k in n for k in ["email", "slack", "message", "reply", "chat"]):
        return {"task_type": "communication", "cog_load": 3.0, "phys_load": 1.0,
                "creat_level": 2.0, "goal_alignment": 4.0, "duration_units": 2}
    if any(k in n for k in ["learn", "study", "read", "course", "book", "tutorial"]):
        return {"task_type": "learning",      "cog_load": 7.0, "phys_load": 1.0,
                "creat_level": 3.0, "goal_alignment": 8.0, "duration_units": 6}
    if any(k in n for k in ["draw", "paint", "create", "art", "music", "brainstorm"]):
        return {"task_type": "creative",      "cog_load": 6.0, "phys_load": 1.0,
                "creat_level": 9.0, "goal_alignment": 7.0, "duration_units": 6}
    return {"task_type": "admin",             "cog_load": 4.0, "phys_load": 1.0,
            "creat_level": 2.0, "goal_alignment": 5.0, "duration_units": 4}


# ── Free window computation ──────────────────────────────────────────────────
def compute_free_windows(wake_hour: float, sleep_hour: float,
                         planned_tasks: list) -> list:
    """
    Return free time slots between wake_hour and sleep_hour,
    excluding all planned task blocks.
    """
    occupied = sorted([(t["start"], t["end"]) for t in planned_tasks])
    merged: list[list] = []
    for s, e in occupied:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])

    free = []
    cur = wake_hour
    for s, e in merged:
        if s > cur + 0.25:
            free.append({"start": cur, "end": s})
        cur = max(cur, e)
    if sleep_hour > cur + 0.25:
        free.append({"start": cur, "end": sleep_hour})
    return free

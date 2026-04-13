"""
scheduler.py  –  BETA
Core ML scheduling logic for Lynce.
Uses LightGBM trained on Lynce_Dataset01.xlsx to score (task, time_window) pairs.
"""

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
import pickle, os, warnings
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

    model = lgb.LGBMRegressor(
        n_estimators=400,
        learning_rate=0.05,
        num_leaves=63,
        random_state=42,
        n_jobs=-1,
        verbosity=-1,
    )
    model.fit(X_train, y_train)

    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)
    with open(ENCODERS_PATH, "wb") as f:
        pickle.dump(encoders, f)

    return model, encoders


def load_model():
    with open(MODEL_PATH, "rb") as f:
        model = pickle.load(f)
    with open(ENCODERS_PATH, "rb") as f:
        encoders = pickle.load(f)
    return model, encoders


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


# ── LLM fallback for duration estimate ─────────────────────────────────────
def estimate_duration_units(task_name: str, task_type: str) -> int:
    """
    Simple rule-based fallback (replace with LLM call if API key available).
    Returns duration in 15-min units.
    """
    name_lower = task_name.lower()
    heuristics = {
        "deep_work":     8,   # 2 h
        "learning":      6,   # 1.5 h
        "meeting":       4,   # 1 h
        "creative":      6,
        "communication": 2,   # 30 min
        "admin":         2,
        "physical":      4,
        "maintenance":   2,
    }
    base = heuristics.get(task_type, 4)
    if any(kw in name_lower for kw in ["quick", "brief", "short", "check"]):
        base = max(1, base // 2)
    elif any(kw in name_lower for kw in ["deep", "long", "full", "review", "plan"]):
        base = base + 2
    return base

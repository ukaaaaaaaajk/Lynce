"""
app.py  –  BETA
Lynce Scheduler — Streamlit frontend.
Run: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import uuid, json
from scheduler import train_model, schedule_tasks, estimate_duration_units

# ══════════════════════════════════════════════════════════════
#  PAGE CONFIG
# ══════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="Lynce Scheduler",
    page_icon="🗓️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Inline CSS ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* General */
body { font-family: 'Inter', sans-serif; }
.stButton > button {
    border-radius: 8px;
    font-weight: 600;
}
/* Nav pills */
.nav-pill {
    display: inline-block;
    padding: 8px 22px;
    border-radius: 20px;
    cursor: pointer;
    font-weight: 600;
    font-size: 15px;
    margin-right: 8px;
    transition: all .2s;
}
.nav-active   { background: #4F6AF5; color: white; }
.nav-inactive { background: #f0f2f6; color: #555; }
/* Cards */
.task-card {
    border: 1px solid #e0e0e0;
    border-radius: 10px;
    padding: 12px 16px;
    margin-bottom: 8px;
    background: white;
}
.result-card {
    border-left: 4px solid #4F6AF5;
    border-radius: 8px;
    padding: 14px;
    margin-bottom: 10px;
    background: #f8f9ff;
}
.score-badge {
    font-size: 22px;
    font-weight: 700;
    color: #4F6AF5;
}
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════
#  SESSION STATE  (initialise once)
# ══════════════════════════════════════════════════════════════
def _init_state():
    defaults = {
        "view":           "planned",        # "planned" | "todos"
        "planned_tasks":  [],
        "todos":          [],
        "model_ready":    False,
        "schedule_result": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()


# ══════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════
TASK_TYPES = ["deep_work","learning","creative","meeting",
              "communication","admin","physical","maintenance"]

def _uid(): return str(uuid.uuid4())[:8]

def _score_color(s: float) -> str:
    if s >= 0.85: return "#22c55e"
    if s >= 0.65: return "#84cc16"
    if s >= 0.45: return "#eab308"
    if s >= 0.25: return "#f97316"
    return "#ef4444"

def _score_emoji(s: float) -> str:
    if s >= 0.85: return "✅"
    if s >= 0.65: return "🟢"
    if s >= 0.45: return "🟡"
    if s >= 0.25: return "🟠"
    return "🔴"


# ══════════════════════════════════════════════════════════════
#  SIDEBAR — Model & Day settings
# ══════════════════════════════════════════════════════════════
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/planner.png", width=60)
    st.title("Lynce Scheduler")
    st.caption("BETA · AI-powered time-block planner")
    st.divider()

    # Train model
    if not st.session_state.model_ready:
        with st.spinner("Training LightGBM model on your dataset…"):
            train_model(force=False)
            st.session_state.model_ready = True
        st.success("Model ready!", icon="🤖")
    else:
        st.success("Model ready!", icon="🤖")

    st.divider()
    st.subheader("📅 Day Settings")
    day_map = {"Mon":0,"Tue":1,"Wed":2,"Thu":3,"Fri":4,"Sat":5,"Sun":6}
    day_sel = st.selectbox("Day of week", list(day_map.keys()), index=1)
    day_of_week = day_map[day_sel]
    is_weekend = day_of_week >= 5

    st.divider()
    st.subheader("🕐 Free Windows")
    st.caption("Define your available time slots")

    if "free_windows" not in st.session_state:
        st.session_state.free_windows = [
            {"id": _uid(), "start": 9.0,  "end": 11.0},
            {"id": _uid(), "start": 14.0, "end": 16.0},
            {"id": _uid(), "start": 19.0, "end": 20.0},
        ]

    to_del_win = None
    for i, w in enumerate(st.session_state.free_windows):
        c1, c2, c3 = st.columns([2, 2, 1])
        w["start"] = c1.number_input("Start", 7.0, 23.0, float(w["start"]),
                                     0.5, key=f"ws_{w['id']}")
        w["end"]   = c2.number_input("End",   7.5, 23.5, float(w["end"]),
                                     0.5, key=f"we_{w['id']}")
        if c3.button("✕", key=f"wdel_{w['id']}"):
            to_del_win = w["id"]
    if to_del_win:
        st.session_state.free_windows = [
            w for w in st.session_state.free_windows if w["id"] != to_del_win
        ]
        st.rerun()

    if st.button("＋ Add window"):
        st.session_state.free_windows.append(
            {"id": _uid(), "start": 10.0, "end": 11.0}
        )
        st.rerun()


# ══════════════════════════════════════════════════════════════
#  TOP NAV
# ══════════════════════════════════════════════════════════════
col_n1, col_n2, col_n3 = st.columns([2, 2, 8])
if col_n1.button("📋  Planned Tasks",
                 type="primary" if st.session_state.view=="planned" else "secondary",
                 use_container_width=True):
    st.session_state.view = "planned"
    st.rerun()
if col_n2.button("✅  To-dos",
                 type="primary" if st.session_state.view=="todos" else "secondary",
                 use_container_width=True):
    st.session_state.view = "todos"
    st.rerun()

st.divider()


# ══════════════════════════════════════════════════════════════
#  VIEW: PLANNED TASKS
# ══════════════════════════════════════════════════════════════
if st.session_state.view == "planned":
    st.header("📋 Planned Tasks")
    st.caption("Tasks with fixed time slots — already on your calendar.")

    # ── Add form ──────────────────────────────────────────────
    with st.expander("➕ Add a Planned Task", expanded=len(st.session_state.planned_tasks)==0):
        with st.form("add_planned", clear_on_submit=True):
            pc1, pc2 = st.columns(2)
            p_name   = pc1.text_input("Task name *")
            p_type   = pc2.selectbox("Task type", TASK_TYPES)
            pc3, pc4, pc5 = st.columns(3)
            p_start  = pc3.number_input("Start hour", 7.0, 23.0, 9.0, 0.5)
            p_end    = pc4.number_input("End hour",   7.5, 23.5, 10.0, 0.5)
            p_goal   = pc5.slider("Goal alignment", 1.0, 10.0, 5.0, 0.5)
            submitted = st.form_submit_button("Add Task", type="primary")
            if submitted and p_name.strip():
                st.session_state.planned_tasks.append({
                    "id":         _uid(),
                    "name":       p_name.strip(),
                    "task_type":  p_type,
                    "start":      p_start,
                    "end":        p_end,
                    "goal_alignment": p_goal,
                })
                st.rerun()

    # ── List ──────────────────────────────────────────────────
    if not st.session_state.planned_tasks:
        st.info("No planned tasks yet. Use the form above to add some.")
    else:
        to_del = None
        for t in st.session_state.planned_tasks:
            with st.container():
                lc, rc = st.columns([10, 1])
                with lc:
                    st.markdown(f"""
                    <div class="task-card">
                        <b>{t['name']}</b> &nbsp;
                        <span style="color:#6366f1;font-size:13px">#{t['task_type']}</span><br>
                        🕐 {t['start']:.1f}h – {t['end']:.1f}h &nbsp;|&nbsp;
                        🎯 Goal alignment: {t['goal_alignment']}
                    </div>
                    """, unsafe_allow_html=True)
                if rc.button("🗑", key=f"del_p_{t['id']}"):
                    to_del = t["id"]
        if to_del:
            st.session_state.planned_tasks = [
                t for t in st.session_state.planned_tasks if t["id"] != to_del
            ]
            st.rerun()


# ══════════════════════════════════════════════════════════════
#  VIEW: TO-DOS
# ══════════════════════════════════════════════════════════════
else:
    st.header("✅ To-dos")
    st.caption("Flexible tasks — let Lynce find the best time slot for each.")

    # ── Add form ──────────────────────────────────────────────
    with st.expander("➕ Add a To-do", expanded=len(st.session_state.todos)==0):
        with st.form("add_todo", clear_on_submit=True):
            tc1, tc2 = st.columns(2)
            t_name  = tc1.text_input("Task name *")
            t_type  = tc2.selectbox("Task type", TASK_TYPES, key="todo_type")
            tc3, tc4 = st.columns(2)
            t_goal  = tc3.slider("Goal alignment", 1.0, 10.0, 5.0, 0.5,
                                 key="todo_goal")
            t_deadline = tc4.number_input("Hours until deadline", 1, 168, 24,
                                          key="todo_deadline")

            tc5, tc6 = st.columns(2)
            t_cog   = tc5.slider("Cognitive load", 1.0, 10.0, 4.0, 0.5,
                                 key="todo_cog")
            t_phys  = tc6.slider("Physical load", 1.0, 10.0, 1.0, 0.5,
                                 key="todo_phys")

            use_custom_dur = st.checkbox("Set custom duration (otherwise AI decides)")
            t_dur = 0
            if use_custom_dur:
                t_dur = st.number_input("Duration (15-min units, 1=15 min)",
                                        1, 16, 4)

            submitted_t = st.form_submit_button("Add To-do", type="primary")
            if submitted_t and t_name.strip():
                dur = t_dur if use_custom_dur else estimate_duration_units(
                    t_name.strip(), t_type
                )
                st.session_state.todos.append({
                    "id":                 _uid(),
                    "name":               t_name.strip(),
                    "task_type":          t_type,
                    "goal_alignment":     t_goal,
                    "hours_until_deadline": float(t_deadline),
                    "deadline_score":     max(0.1, 1.0 - t_deadline/168),
                    "cog_load":           t_cog,
                    "phys_load":          t_phys,
                    "creat_level":        3.0,
                    "familiarity":        3.0,
                    "social_engagement":  2.0,
                    "duration_units":     dur,
                    "can_overlap":        False,
                    "overlap_with":       [],
                    "selected":           True,
                })
                st.rerun()

    # ── List + per-task settings ──────────────────────────────
    if not st.session_state.todos:
        st.info("No to-dos yet. Use the form above to add some.")
    else:
        planned_names = [t["name"] for t in st.session_state.planned_tasks]

        to_del_t = None
        for todo in st.session_state.todos:
            with st.expander(
                f"{'✅' if todo['selected'] else '⬜'} {todo['name']} "
                f"— {todo['task_type']} · {todo['duration_units']*15} min",
                expanded=False,
            ):
                col_sel, col_del = st.columns([9, 1])
                todo["selected"] = col_sel.checkbox(
                    "Include in schedule",
                    value=todo["selected"],
                    key=f"sel_{todo['id']}",
                )
                if col_del.button("🗑", key=f"del_t_{todo['id']}"):
                    to_del_t = todo["id"]
                    continue

                oc1, oc2 = st.columns(2)
                todo["can_overlap"] = oc1.checkbox(
                    "Allow overlapping other tasks?",
                    value=todo["can_overlap"],
                    key=f"ov_{todo['id']}",
                )
                if todo["can_overlap"] and planned_names:
                    todo["overlap_with"] = oc2.multiselect(
                        "Can overlap with (planned tasks):",
                        options=planned_names,
                        default=todo.get("overlap_with", []),
                        key=f"owith_{todo['id']}",
                    )

                dc1, dc2 = st.columns(2)
                todo["duration_units"] = dc1.number_input(
                    "Duration (15-min units)",
                    1, 16, int(todo["duration_units"]),
                    key=f"dur_{todo['id']}",
                )
                st.caption(f"≈ {todo['duration_units']*15} minutes")

        if to_del_t:
            st.session_state.todos = [
                t for t in st.session_state.todos if t["id"] != to_del_t
            ]
            st.rerun()

        # ── RUN SCHEDULER ────────────────────────────────────
        st.divider()
        run_col, _ = st.columns([3, 7])
        if run_col.button("🚀  Run Scheduler", type="primary",
                          use_container_width=True):
            selected_ids = [t["id"] for t in st.session_state.todos
                            if t["selected"]]
            if not selected_ids:
                st.warning("Select at least one to-do to schedule.")
            elif not st.session_state.free_windows:
                st.warning("Add free windows in the sidebar.")
            else:
                with st.spinner("LightGBM is scoring time windows…"):
                    results = schedule_tasks(
                        planned_tasks    = st.session_state.planned_tasks,
                        todos            = st.session_state.todos,
                        selected_todo_ids= selected_ids,
                        free_windows     = st.session_state.free_windows,
                        day_of_week      = day_of_week,
                        is_weekend       = is_weekend,
                    )
                    st.session_state.schedule_result = results
                st.rerun()

        # ── RESULTS ──────────────────────────────────────────
        if st.session_state.schedule_result:
            st.divider()
            st.subheader("🗓️ Scheduling Results")

            for rank, res in enumerate(st.session_state.schedule_result, 1):
                todo   = res["todo"]
                bw     = res["best_window"]
                bs     = res["best_score"]
                color  = _score_color(bs)
                emoji  = _score_emoji(bs)

                with st.container():
                    st.markdown(f"""
                    <div class="result-card">
                        <b>#{rank} &nbsp; {todo['name']}</b>
                        <span style="color:#888;font-size:13px"> — {todo['task_type']}</span>
                        <br>
                        <span class="score-badge" style="color:{color}">
                            {emoji} {bs:.2f}
                        </span>
                        &nbsp; best at
                        <b>{bw['start']:.1f}h – {bw['start'] + todo['duration_units']*0.25:.1f}h</b>
                        &nbsp;|&nbsp; {res['best_label']}
                    </div>
                    """, unsafe_allow_html=True)

                    if st.checkbox(f"Show all window scores for '{todo['name']}'",
                                   key=f"show_all_{todo['id']}"):
                        rows = []
                        for w in res["all_windows"]:
                            rows.append({
                                "Window": f"{w['window']['start']:.1f}h",
                                "Score": w["score"],
                                "Context": w["label"],
                                "Verdict": w["verdict"],
                            })
                        df_w = pd.DataFrame(rows)
                        st.dataframe(df_w, use_container_width=True,
                                     hide_index=True,
                                     column_config={
                                         "Score": st.column_config.ProgressColumn(
                                             "Score", min_value=0, max_value=1
                                         )
                                     })

            # Summary table
            st.divider()
            st.subheader("📊 Summary")
            summary_rows = []
            for res in st.session_state.schedule_result:
                bw = res["best_window"]
                dur_h = res["todo"]["duration_units"] * 0.25
                summary_rows.append({
                    "Task":       res["todo"]["name"],
                    "Type":       res["todo"]["task_type"],
                    "Best start": f"{bw['start']:.1f}h",
                    "End":        f"{bw['start']+dur_h:.1f}h",
                    "Duration":   f"{int(res['todo']['duration_units']*15)} min",
                    "Score":      res["best_score"],
                    "Window":     res["best_label"],
                })
            st.dataframe(
                pd.DataFrame(summary_rows),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Score": st.column_config.ProgressColumn(
                        "Score", min_value=0, max_value=1
                    )
                },
            )

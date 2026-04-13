"""
app.py – Lynce Scheduler
Run: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import uuid
from scheduler import (
    train_model, schedule_tasks,
    llm_analyze_task, compute_free_windows, check_ollama,
)

st.set_page_config(page_title="Lynce", layout="wide", initial_sidebar_state="expanded")


def _init_state():
    defaults = {
        "view":            "planned",
        "planned_tasks":   [],
        "todos":           [],
        "model_ready":     False,
        "schedule_result": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_state()


def _uid():
    return str(uuid.uuid4())[:8]


def _score_color(s):
    if s >= 0.85: return "#22c55e"
    if s >= 0.65: return "#84cc16"
    if s >= 0.45: return "#eab308"
    if s >= 0.25: return "#f97316"
    return "#ef4444"


# ── Sidebar ────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("Lynce")

    if not st.session_state.model_ready:
        with st.spinner("Loading model…"):
            train_model(force=False)
            st.session_state.model_ready = True

    model_name = st.text_input("Qwen model", value="qwen2.5:1.5b", key="ollama_model")
    if check_ollama(model_name):
        st.caption("Ollama connected — AI analysis on")
    else:
        st.caption("Ollama not found — using heuristics")

    st.write("**Schedule**")
    dc1, dc2, dc3 = st.columns(3)
    day_map  = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
    day_sel  = dc1.selectbox("Day", list(day_map.keys()), index=1, label_visibility="collapsed")
    wake_hour  = dc2.number_input("Wake",  4.0, 14.0, 7.0, 0.5, label_visibility="collapsed",
                                  help="Wake-up time", key="wake_hour")
    sleep_hour = dc3.number_input("Sleep", 18.0, 26.0, 23.0, 0.5, label_visibility="collapsed",
                                  help="Sleep time", key="sleep_hour")
    st.caption(f"{day_sel}  ·  wake {wake_hour:.0f}:00  ·  sleep {sleep_hour:.0f}:00")

    day_of_week = day_map[day_sel]
    is_weekend  = day_of_week >= 5

    free_windows = compute_free_windows(
        wake_hour, sleep_hour, st.session_state.planned_tasks
    )
    if free_windows:
        st.write("**Free windows**")
        for w in free_windows:
            h = w["end"] - w["start"]
            st.caption(f"{w['start']:.1f} – {w['end']:.1f}h  ({h:.1f}h free)")


# ── Top nav ────────────────────────────────────────────────────────────────
c1, c2, _ = st.columns([2, 2, 8])
if c1.button("Planned",
             type="primary" if st.session_state.view == "planned" else "secondary",
             use_container_width=True):
    st.session_state.view = "planned"
    st.rerun()
if c2.button("To-dos",
             type="primary" if st.session_state.view == "todos" else "secondary",
             use_container_width=True):
    st.session_state.view = "todos"
    st.rerun()

st.divider()


# ══════════════════════════════════════════════════════════════════════════════
#  PLANNED TASKS
# ══════════════════════════════════════════════════════════════════════════════
if st.session_state.view == "planned":
    with st.expander("Add task", expanded=len(st.session_state.planned_tasks) == 0):
        with st.form("add_planned", clear_on_submit=True):
            pc1, pc2, pc3 = st.columns(3)
            p_name  = pc1.text_input("Name")
            p_start = pc2.number_input("Start", 4.0, 26.0, 9.0,  0.5)
            p_end   = pc3.number_input("End",   4.5, 26.0, 10.0, 0.5)
            if st.form_submit_button("Add", type="primary") and p_name.strip():
                st.session_state.planned_tasks.append({
                    "id":    _uid(),
                    "name":  p_name.strip(),
                    "start": p_start,
                    "end":   p_end,
                })
                st.rerun()

    to_del = None
    for t in st.session_state.planned_tasks:
        lc, rc = st.columns([10, 1])
        lc.write(f"**{t['name']}** · {t['start']:.1f}–{t['end']:.1f}h")
        if rc.button("✕", key=f"del_p_{t['id']}"):
            to_del = t["id"]
    if to_del:
        st.session_state.planned_tasks = [
            t for t in st.session_state.planned_tasks if t["id"] != to_del
        ]
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
#  TO-DOS
# ══════════════════════════════════════════════════════════════════════════════
else:
    # ── Add form ──────────────────────────────────────────────────────────────
    submitted_t = False
    t_name, t_deadline, use_custom, t_dur = "", 24, False, 4

    with st.expander("Add to-do", expanded=len(st.session_state.todos) == 0):
        with st.form("add_todo", clear_on_submit=True):
            t_name = st.text_input("Name")
            fc1, fc2, fc3 = st.columns(3)
            t_deadline = fc1.number_input("Deadline (hours)", 1, 168, 24)
            use_custom = fc2.checkbox("Custom duration")
            t_dur      = fc3.number_input("Duration (15-min units)", 1, 16, 4)
            submitted_t = st.form_submit_button("Add", type="primary")

    if submitted_t and t_name.strip():
        with st.spinner("Analyzing task…"):
            params = llm_analyze_task(t_name.strip(), st.session_state.get("ollama_model", "qwen2.5:1.5b"))
        dur = int(t_dur) if use_custom else int(params.get("duration_units", 4))
        st.session_state.todos.append({
            "id":                   _uid(),
            "name":                 t_name.strip(),
            "task_type":            str(params.get("task_type", "admin")),
            "goal_alignment":       float(params.get("goal_alignment", 5.0)),
            "hours_until_deadline": float(t_deadline),
            "deadline_score":       max(0.1, 1.0 - t_deadline / 168),
            "cog_load":             float(params.get("cog_load", 4.0)),
            "phys_load":            float(params.get("phys_load", 1.0)),
            "creat_level":          float(params.get("creat_level", 3.0)),
            "familiarity":          3.0,
            "social_engagement":    2.0,
            "duration_units":       dur,
            "can_overlap":          False,
            "overlap_with":         [],
            "selected":             True,
        })
        st.rerun()

    # ── Task list ─────────────────────────────────────────────────────────────
    planned_names = [t["name"] for t in st.session_state.planned_tasks]
    to_del_t = None

    for todo in st.session_state.todos:
        label = (f"{'☑' if todo['selected'] else '☐'} {todo['name']} "
                 f"· {todo['duration_units'] * 15} min")
        with st.expander(label, expanded=False):
            col_sel, col_del = st.columns([9, 1])
            todo["selected"] = col_sel.checkbox(
                "Include", value=todo["selected"], key=f"sel_{todo['id']}"
            )
            if col_del.button("✕", key=f"del_t_{todo['id']}"):
                to_del_t = todo["id"]
                continue

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Type",      todo.get("task_type", "—"))
            m2.metric("Cog load",  f"{todo['cog_load']:.0f}/10")
            m3.metric("Phys load", f"{todo['phys_load']:.0f}/10")
            m4.metric("Goal",      f"{todo['goal_alignment']:.0f}/10")

            oc1, oc2 = st.columns(2)
            todo["can_overlap"] = oc1.checkbox(
                "Allow overlap", value=todo["can_overlap"], key=f"ov_{todo['id']}"
            )
            if todo["can_overlap"] and planned_names:
                todo["overlap_with"] = oc2.multiselect(
                    "Overlap with", options=planned_names,
                    default=todo.get("overlap_with", []), key=f"owith_{todo['id']}"
                )
            todo["duration_units"] = st.number_input(
                "Duration (units)", 1, 16, int(todo["duration_units"]),
                key=f"dur_{todo['id']}"
            )

    if to_del_t:
        st.session_state.todos = [
            t for t in st.session_state.todos if t["id"] != to_del_t
        ]
        st.rerun()

    # ── Run scheduler ─────────────────────────────────────────────────────────
    if st.session_state.todos:
        st.divider()
        run_col, _ = st.columns([3, 7])
        if run_col.button("Run Scheduler", type="primary", use_container_width=True):
            selected_ids = [t["id"] for t in st.session_state.todos if t["selected"]]
            fw = compute_free_windows(
                wake_hour, sleep_hour, st.session_state.planned_tasks
            )
            if not selected_ids:
                st.warning("Select at least one to-do.")
            elif not fw:
                st.warning("No free windows — check sleep schedule and planned tasks.")
            else:
                with st.spinner("Scoring…"):
                    results = schedule_tasks(
                        planned_tasks     = st.session_state.planned_tasks,
                        todos             = st.session_state.todos,
                        selected_todo_ids = selected_ids,
                        free_windows      = fw,
                        day_of_week       = day_of_week,
                        is_weekend        = is_weekend,
                    )
                    st.session_state.schedule_result = results
                st.rerun()

    # ── Results ───────────────────────────────────────────────────────────────
    if st.session_state.schedule_result:
        st.divider()
        for rank, res in enumerate(st.session_state.schedule_result, 1):
            todo  = res["todo"]
            bw    = res["best_window"]
            bs    = res["best_score"]
            color = _score_color(bs)
            end_h = bw["start"] + todo["duration_units"] * 0.25
            st.markdown(
                f"**{rank}. {todo['name']}** &nbsp;"
                f"<span style='color:{color};font-weight:700'>{bs:.2f}</span>"
                f" &nbsp; {bw['start']:.1f}–{end_h:.1f}h · {res['best_label']}",
                unsafe_allow_html=True,
            )

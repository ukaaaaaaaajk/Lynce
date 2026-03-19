import streamlit as st
import pandas as pd

# Настройка страницы
st.set_page_config(page_title="Lynce", page_icon="🐸", layout="centered")

### ДОБАВЛЕНО: Стиль для "скрытой" кнопки-шапки ###
st.markdown("""
<style>
    /* Превращаем кнопку в прозрачную шапку поверх названия */
    .stButton>button {
        background-color: transparent;
        border: none;
        box-shadow: none;
        width: 100%;
        text-align: left;
        padding: 0;
        margin-top: -10px; /* Немного поднимаем */
    }
    .stButton>button:hover {
        background-color: #f0f2f6; /* Легкий фон при наведении */
    }
    .stButton>button:focus:not(:active) {
        border: none;
        box-shadow: none;
    }
</style>
""", unsafe_allow_html=True)

### ДОБАВЛЕНО: Логика для боковой панели в Session State ###
# Инициализируем состояние боковой панели (закрыта)
if 'sidebar_state' not in st.session_state:
    st.session_state.sidebar_state = "collapsed" # Можно "expanded" или "collapsed"

# Функция для открытия/закрытия панели
def toggle_sidebar():
    if st.session_state.sidebar_state == "collapsed":
        st.session_state.sidebar_state = "expanded"
    else:
        st.session_state.sidebar_state = "collapsed"

# --- ШАПКА КАК КНОПКА ---
# Создаем контейнер, чтобы название и иконка были в одной строке
header_container = st.container()
with header_container:
    col1, col2 = st.columns([5, 1])
    
    # Делаем всю шапку кнопкой
    with col1:
        # Название приложения
        app_title = "<h1 style='color: #4A5B4D; margin: 0; padding: 0;'>Lynce</h1>"
    with col2:
        # Иконка профиля
        profile_icon = "<h1 style='margin: 0; padding: 0;'>👤</h1>"

    # Создаем кнопку, которая выглядит как шапка. При клике вызывается функция toggle_sidebar
    if st.button(f"{app_title}{profile_icon}", on_click=toggle_sidebar, key="header_button", use_container_width=True):
        pass # Streamlit сам все перерисует

# Устанавливаем состояние боковой панели на основе session_state
st.set_option('deprecation.showPyplotGlobalUse', False)
if st.session_state.sidebar_state == "expanded":
     st.sidebar.markdown(f"## 👤 Профиль")
     st.sidebar.markdown("---")чч
     # Меню из твоего макета (image_2.png)
     st.sidebar.button("Профиль", use_container_width=True)
     st.sidebar.button("Помодоро таймер", use_container_width=True)
     st.sidebar.button("ИИ чат бот", use_container_width=True)
     st.sidebar.button("Calendar", use_container_width=True)
     st.sidebar.button("Опрос самочувствия", use_container_width=True)
     st.sidebar.button("Контакты", use_container_width=True)
     
     st.sidebar.markdown("<br><br><br>", unsafe_allow_html=True)
     st.sidebar.button("Настройки", type="secondary", use_container_width=True)

# Скрываем стандартную кнопку открытия сайдбара, чтобы она не мешала
st.markdown("""
<style>
    [data-testid="stSidebarCollapseButton"] {
        display: none;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("---")

# --- ИНИЦИАЛИЗАЦИЯ ДАННЫХ (Сессии) ---
if 'schedule_data' not in st.session_state:
    st.session_state.schedule_data = pd.DataFrame({
        'Время': ['07.00', '08.00-15.30', '16.30-17.00', '17.00-17.30', '17.30-19.00', '19.00-20.00', '22.30'],
        'Задача': ['подъем', 'школа', 'погладить кота', 'уборка', 'дз', 'прогулка', 'спать'],
        'Готово': [True, True, True, True, True, True, True]
    })

if 'todo_data' not in st.session_state:
    st.session_state.todo_data = pd.DataFrame({
        'Задача': ['Купить корм коту', 'Подготовиться к тесту', 'Полить цветы'],
        'Готово': [False, False, True]
    })

# --- ВКЛАДКИ (Tabs) ---
tab1, tab2 = st.tabs(["Расписание", "To-do list"])

# --- ВКЛАДКА 1: РАСПИСАНИЕ ---
with tab1:
    edit_mode = st.toggle("Режим редактирования (изменить расписание)")

    if edit_mode:
        st.info("💡 Здесь ты можешь менять текст, время, а также добавлять и удалять строки.")
        st.session_state.schedule_data = st.data_editor(
            st.session_state.schedule_data,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True
        )
    else:
        st.write("")
        for index, row in st.session_state.schedule_data.iterrows():
            c1, c2, c3 = st.columns([2, 4, 1])
            with c1:
                st.write(f"**{row['Время']}**")
            with c2:
                st.write(row['Задача'])
            with c3:
                is_done = st.toggle("", value=row['Готово'], key=f"sched_{index}")
                if is_done != row['Готово']:
                    st.session_state.schedule_data.at[index, 'Готово'] = is_done

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("+ Добавить задачу", type="primary", use_container_width=True):
            st.warning("Чтобы добавить задачу, включи 'Режим редактирования' выше 👆")

# --- ВКЛАДКА 2: TO-DO LIST ---
with tab2:
    edit_mode_todo = st.toggle("Режим редактирования (изменить To-Do)")

    if edit_mode_todo:
        st.session_state.todo_data = st.data_editor(
            st.session_state.todo_data,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True
        )
    else:
        for index, row in st.session_state.todo_data.iterrows():
            c1, c2 = st.columns([5, 1])
            with c1:
                st.write(row['Задача'])
            with c2:
                is_done = st.checkbox("", value=row['Готово'], key=f"todo_{index}")
                if is_done != row['Готово']:
                    st.session_state.todo_data.at[index, 'Готово'] = is_done

# --- НИЖНЯЯ ПАНЕЛЬ (Статистика) ---
st.markdown("---")
st.subheader("Статистика 📊")
col_stat1, col_stat2 = st.columns(2)
with col_stat1:
    st.button("Статистика", use_container_width=True)
    chart_data = pd.DataFrame([20, 50, 80, 40, 90], columns=["Прогресс"])
    st.bar_chart(chart_data, height=150)
    
with col_stat2:
    st.button("Помодоро", use_container_width=True)
    st.markdown("<h1 style='text-align: center;'>🐸</h1>", unsafe_allow_html=True)
import streamlit as st
import pandas as pd

# Настройка страницы (чтобы выглядело более похоже на мобильное приложение)
st.set_page_config(page_title="Lynce", page_icon="🐸", layout="centered")

# --- ИНИЦИАЛИЗАЦИЯ ДАННЫХ (Сессии) ---
# Сохраняем данные в session_state, чтобы они не пропадали при обновлении страницы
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

# --- ШАПКА САЙТА ---
col1, col2 = st.columns([5, 1])
with col1:
    st.markdown("<h1 style='color: #4A5B4D;'>Lynce</h1>", unsafe_allow_html=True)
with col2:
    # Заглушка для иконки профиля
    st.markdown("<h1>👤</h1>", unsafe_allow_html=True)

st.markdown("---")

# --- ВКЛАДКИ (Tabs) ---
tab1, tab2 = st.tabs(["Расписание", "To-do list"])

# --- ВКЛАДКА 1: РАСПИСАНИЕ ---
with tab1:
    # Переключатель режима редактирования
    edit_mode = st.toggle("Режим редактирования (изменить расписание)")

    if edit_mode:
        st.info("💡 Здесь ты можешь менять текст, время, а также добавлять и удалять строки.")
        # Интерактивная таблица для изменения данных
        st.session_state.schedule_data = st.data_editor(
            st.session_state.schedule_data,
            num_rows="dynamic", # Позволяет добавлять новые задачи
            use_container_width=True,
            hide_index=True
        )
    else:
        # Режим просмотра (как на твоем скриншоте)
        st.write("") # Небольшой отступ
        for index, row in st.session_state.schedule_data.iterrows():
            c1, c2, c3 = st.columns([2, 4, 1])
            with c1:
                st.write(f"**{row['Время']}**")
            with c2:
                st.write(row['Задача'])
            with c3:
                # Переключатель (toggle) для каждой задачи
                is_done = st.toggle("", value=row['Готово'], key=f"sched_{index}")
                if is_done != row['Готово']:
                    st.session_state.schedule_data.at[index, 'Готово'] = is_done

        st.markdown("<br>", unsafe_allow_html=True)
        # Кнопка добавления задачи (пока просто включает режим редактирования для удобства)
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

# --- НИЖНЯЯ ПАНЕЛЬ (Статистика - Заглушка) ---
st.markdown("---")
st.subheader("Статистика 📊")
col_stat1, col_stat2 = st.columns(2)
with col_stat1:
    st.button("Статистика", use_container_width=True)
    # Пример простого графика-заглушки средствами Streamlit
    chart_data = pd.DataFrame([20, 50, 80, 40, 90], columns=["Прогресс"])
    st.bar_chart(chart_data, height=150)
    
with col_stat2:
    st.button("Помодоро", use_container_width=True)
    st.markdown("<h1 style='text-align: center;'>🐸</h1>", unsafe_allow_html=True)
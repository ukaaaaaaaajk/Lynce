import pandas as pd
import random
import os

print("🏗️ Сборка финального датасета Lynce v3.1...")

# Читаем базу (1000 юзеров из ATUS для реалистичности демографии)
try:
    df_base = pd.read_csv(r"C:\Users\User\Downloads\archive\atussum.csv", nrows=1000)
except FileNotFoundError:
    print("❌ Файл не найден! Проверь путь к atussum.csv")
    exit()

ml_data = []

for index, row in df_base.iterrows():
    user_id = row['tucaseid']
    # Индивидуальные параметры выносливости (User Endurance)
    cog_endurance = random.uniform(0.7, 1.3)
    chronotype = random.choice([0, 1, 2]) # 0-Жаворонок, 1-Голубь, 2-Сова

    for _ in range(15): 
        hour = random.randint(8, 23)
        
        # --- TASK FEATURES ---
        cog_load = random.randint(1, 10)
        phys_load = random.randint(1, 10)
        creat_level = random.randint(1, 10)
        goal_alignment = random.uniform(0.1, 1.0)
        
        # --- TEMPORAL FEATURES (Тот самый нюанс) ---
        # Сколько часов осталось до сдачи (от 1 часа до 3 суток)
        hours_until_deadline = random.randint(1, 72)
        # Переводим это в вес для формулы: чем меньше часов, тем выше вес (от 0.1 до 1.0)
        # Если осталось 1-5 часов, вес близок к 1.0
        deadline_weight = max(0.1, 1 - (hours_until_deadline / 100))
        
        duration = random.choice([15, 30, 45, 60, 90, 120])
        
        # --- USER STATE ---
        hours_since_break = random.uniform(0, 6)
        cum_load_3h = random.uniform(0, 20) # Накопленная нагрузка
        
        # Базовая энергия (Circadian Baseline)
        energy_base = 5.0
        if chronotype == 0 and 8 <= hour <= 12: energy_base = 9.0
        elif chronotype == 2 and 19 <= hour <= 23: energy_base = 9.0
        
        # --- ФОРМУЛА SCORE (Твоя оригинальная + логика дедлайна) ---
        # Score = (Goal * 0.5) + (Deadline_Weight * 0.3) + (Energy * 0.2)
        score = (goal_alignment * 0.5) + (deadline_weight * 0.3) + ((energy_base/10) * 0.2)
        
        # --- ДОПОЛНИТЕЛЬНЫЕ ШТРАФЫ (Логика Winner Window) ---
        suitability = score
        
        # Если задача длинная (90+ мин), а до дедлайна мало времени — это стресс (снижаем пригодность)
        if duration >= 90 and hours_until_deadline < 5:
            suitability *= 0.8 
            
        # Если юзер перегружен (Cumulative Load), когнитивные задачи идут тяжелее
        if cum_load_3h > 15 and cog_load > 6:
            suitability *= 0.7 * cog_endurance
            
        ml_data.append({
            'User_ID': user_id,
            'Hour': hour,
            'Duration_Min': duration,
            'Hours_Until_Deadline': hours_until_deadline, # НОВЫЙ КРИТЕРИЙ
            'Cog_Load': cog_load,
            'Phys_Load': phys_load,
            'Creat_Level': creat_level,
            'Goal_Alignment': round(goal_alignment, 2),
            'Deadline_Weight': round(deadline_weight, 2),
            'Hours_Since_Break': round(hours_since_break, 1),
            'Cumulative_Load_3h': round(cum_load_3h, 1),
            'Current_Energy': round(energy_base, 1),
            'Suitability_Score': round(max(0, min(1, suitability)), 3)
        })

final_df = pd.DataFrame(ml_data)
os.makedirs('data', exist_ok=True)
final_df.to_csv('data/ml_ready_dataset_v3.csv', index=False)

print(f"✅ Готово! Сгенерировано {len(final_df)} строк.")
print("📊 Теперь модель видит прямую связь между временем до дедлайна и приоритетом.")
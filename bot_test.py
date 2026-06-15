import json
import random
import itertools
import os

DB_FILE = 'coffee_db.json'

if os.path.exists(DB_FILE):
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        db = json.load(f)
else:
    print(f"Ошибка: Файл {DB_FILE} не найден!")
    exit()

def get_pair_key(u1, u2):
    return "--".join(sorted([u1, u2]))

def get_trio_key(u1, u2, u3):
    return "--".join(sorted([u1, u2, u3]))

def match_logic(active_players, db_data):
    players = active_players.copy()
    history = db_data.get('history', {})
    trio_history = db_data.get('trio_history', {})
    participants_info = db_data.get('participants', {})
    
    random.shuffle(players)
    final_pairs = []
    trio = []

    # 1. Smart trio selection
    if len(players) % 2 != 0 and len(players) >= 3:
        all_possible_trios = list(itertools.combinations(players, 3))
        min_count = float('inf')
        best_trios = []
        
        for t in all_possible_trios:
            key = get_trio_key(t[0], t[1], t[2])
            count = trio_history.get(key, 0)
            
            if count < min_count:
                min_count = count
                best_trios = [t]
            elif count == min_count:
                best_trios.append(t)
        
        selected_trio = random.choice(best_trios)
        trio = list(selected_trio)
        
        for p in trio:
            players.remove(p)
            
        trio_key = get_trio_key(trio[0], trio[1], trio[2])
        trio_history[trio_key] = trio_history.get(trio_key, 0) + 1

    # 2. Greedy pair selection (Кросс-командный)
    while len(players) > 1:
        u1 = players.pop(0)
        u1_team = participants_info[u1]
        
        u2 = min(players, key=lambda x: (
            0 if participants_info[x] != u1_team else 1, 
            history.get(get_pair_key(u1, x), 0)
        ))
        
        players.remove(u2)
        final_pairs.append((u1, u2))
        
        key = get_pair_key(u1, u2)
        history[key] = history.get(key, 0) + 1

    db_data['history'] = history
    db_data['trio_history'] = trio_history
    return final_pairs, trio, db_data

# --- ПОШАГОВЫЙ ЗАПРОС УЧАСТНИКОВ ---
while True:
    active_this_week = []
    inactive_this_week = []
    
    print("\n=== Отметьте участников этой недели ===")
    for user in db["participants"].keys():
        while True:
            ans = input(f"Участвует ли {user}? [y/n/q]: ").strip().lower()
            if ans == 'y':
                active_this_week.append(user)
                break
            elif ans == 'n':
                inactive_this_week.append(user)
                break
            elif ans == 'q':
                print("Запуск отменен.")
                exit()
            else:
                print("Пожалуйста, введите 'y' (да), 'n' (нет) или 'q' (выход).")
                
    print("\n--- ПРОБНЫЕ СПИСКИ ---")
    print(f"✅ Участвуют ({len(active_this_week)}): {', '.join(active_this_week) if active_this_week else 'Никто'}")
    print(f"❌ Пропускают ({len(inactive_this_week)}): {', '.join(inactive_this_week) if inactive_this_week else 'Никто'}")
    
    while True:
        confirm = input("\nВсе верно? (y - сгенерировать пары / n - начать опрос заново): ").strip().lower()
        if confirm in ['y', 'n']:
            break
        print("Пожалуйста, введите 'y' или 'n'.")
        
    if confirm == 'y':
        if len(active_this_week) < 2:
            print("\n❌ Ошибка: для матчинга нужно минимум 2 человека. Запуск отменен.")
            exit()
        break
    else:
        print("\n🔄 Сбрасываем списки. Начинаем опрос заново...\n")

# --- ГЕНЕРАЦИЯ И СОХРАНЕНИЕ ---
pairs, trio, updated_db = match_logic(active_this_week, db)

with open(DB_FILE, 'w', encoding='utf-8') as f:
    json.dump(updated_db, f, indent=4, ensure_ascii=False)

# --- ВЫВОД ДЛЯ MATTERMOST ---
print("\n" + "="*40 + "\n")
print("☕ **Пары на Random Coffee сгенерированы!** Ищите себя:\n")

for u1, u2 in pairs:
    leader, member = random.sample([u1, u2], 2)
    print(f"🔹 {leader}, ты организатор! Напиши {member} и предложи время.")
    
if trio:
    leader, member1, member2 = random.sample(trio, 3)
    print(f"🔸 ТРОЙКА! {leader}, ты организатор! Напиши {member1} и {member2}.")

print("\nВсем отличного кофе и хорошей недели! 🚀")
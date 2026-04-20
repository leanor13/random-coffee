import json
import random
import itertools
import os

DB_FILE = 'coffee_db.json'

if os.path.exists(DB_FILE):
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        db = json.load(f)
else:
    db = {
        "participants": [
            "@1", 
            "@2", 
            "@3", 
            "@4", 
            "@5", 
            "@6"
        ],
        "history": {},
        "trio_history": {} 
    }

def get_pair_key(u1, u2):
    return "--".join(sorted([u1, u2]))

def get_trio_key(u1, u2, u3):
    return "--".join(sorted([u1, u2, u3]))

def match_logic(db_data):
    players = db_data['participants'].copy()
    history = db_data.get('history', {})
    trio_history = db_data.get('trio_history', {})
    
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

    # 2. Greedy pair selection
    while len(players) > 1:
        u1 = players.pop(0)
        u2 = min(players, key=lambda x: history.get(get_pair_key(u1, x), 0))
        players.remove(u2)
        
        final_pairs.append((u1, u2))
        
        key = get_pair_key(u1, u2)
        history[key] = history.get(key, 0) + 1

    db_data['history'] = history
    db_data['trio_history'] = trio_history
    return final_pairs, trio, db_data

# pair generation for a week
pairs, trio, updated_db = match_logic(db)

# saving history
with open(DB_FILE, 'w', encoding='utf-8') as f:
    json.dump(updated_db, f, indent=4, ensure_ascii=False)

# text for mattermost
print("☕ **Пары на Random Coffee сгенерированы!** Ищите себя:\n")

for u1, u2 in pairs:
    leader, member = random.sample([u1, u2], 2)
    print(f"🔹 {leader}, ты организатор! Напиши {member} и предложи время.")
    
if trio:
    leader, member1, member2 = random.sample(trio, 3)
    print(f"🔸 ТРОЙКА! {leader}, ты организатор! Напиши {member1} и {member2}.")

print("\nВсем отличного кофе и хорошей недели! 🚀")
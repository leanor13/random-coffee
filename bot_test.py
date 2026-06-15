import json
import random
import itertools
import os

DB_FILE = 'coffee_db.json'

# Pair-matching weights. The hierarchy must hold:
# repeat (REPEAT_PENALTY) >> same team (SAME_TEAM_PENALTY) >> randomness (TIE_BREAK_JITTER).
# So the bot first avoids repeats, then prefers cross-team pairs, then shuffles ties evenly.
REPEAT_PENALTY = 1000
SAME_TEAM_PENALTY = 10
TIE_BREAK_JITTER = 0.1

if os.path.exists(DB_FILE):
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        db = json.load(f)
else:
    print(f"Error: file {DB_FILE} not found!")
    exit()

def get_pair_key(u1, u2):
    return "--".join(sorted([u1, u2]))

def get_trio_key(u1, u2, u3):
    return "--".join(sorted([u1, u2, u3]))

def optimal_matching(players, cost_of):
    """Minimum total-cost perfect matching for an even-sized list of people.

    Exact bitmask DP: O(2^n * n). For team-sized groups (tens of people) it runs
    instantly and always finds the global optimum, unlike greedy matching.
    Returns (total_cost, list_of_pairs).
    """
    n = len(players)
    # Compute every pair cost once (incl. the random jitter) so the DP sees a stable matrix.
    cost = [[0.0] * n for _ in range(n)]
    for i, j in itertools.combinations(range(n), 2):
        cost[i][j] = cost[j][i] = cost_of(players[i], players[j])

    full_mask = (1 << n) - 1
    memo = {}

    def solve(mask):
        if mask == full_mask:
            return 0.0, []
        if mask in memo:
            return memo[mask]
        # Take the first free person and try every partner for them.
        i = 0
        while mask & (1 << i):
            i += 1
        best_cost = float('inf')
        best_pairs = []
        for j in range(i + 1, n):
            if mask & (1 << j):
                continue
            sub_cost, sub_pairs = solve(mask | (1 << i) | (1 << j))
            total = cost[i][j] + sub_cost
            if total < best_cost:
                best_cost = total
                best_pairs = [(players[i], players[j])] + sub_pairs
        memo[mask] = (best_cost, best_pairs)
        return memo[mask]

    return solve(0)

def match_logic(active_players, db_data):
    players = active_players.copy()
    history = db_data.get('history', {})
    trio_history = db_data.get('trio_history', {})
    participants_info = db_data.get('participants', {})

    def pair_cost(u1, u2):
        # Priority ladder: avoid repeats first (squared, so repeats spread evenly
        # across people), then prefer cross-team pairs, then randomness for variety.
        met = history.get(get_pair_key(u1, u2), 0)
        same_team = participants_info.get(u1) == participants_info.get(u2)
        return (met * met * REPEAT_PENALTY
                + (SAME_TEAM_PENALTY if same_team else 0)
                + random.random() * TIE_BREAK_JITTER)

    trio = []

    # Odd number of participants: jointly pick the trio AND the optimal matching of
    # the rest by trying every possible trio. The trio is scored by the same rules:
    # how many times these three already gathered + how many times they met pairwise.
    if len(players) % 2 != 0 and len(players) >= 3:
        best_total = float('inf')
        best_trio = None
        best_pairs = []
        for candidate in itertools.combinations(players, 3):
            rest = [p for p in players if p not in candidate]
            trio_key = get_trio_key(*candidate)
            trio_cost = trio_history.get(trio_key, 0) * REPEAT_PENALTY
            trio_cost += sum(
                history.get(get_pair_key(a, b), 0) * REPEAT_PENALTY
                for a, b in itertools.combinations(candidate, 2)
            )
            trio_cost += random.random() * TIE_BREAK_JITTER
            rest_cost, rest_pairs = optimal_matching(rest, pair_cost)
            total = trio_cost + rest_cost
            if total < best_total:
                best_total = total
                best_trio = list(candidate)
                best_pairs = rest_pairs
        trio = best_trio
        final_pairs = best_pairs
        trio_key = get_trio_key(*trio)
        trio_history[trio_key] = trio_history.get(trio_key, 0) + 1
    else:
        _, final_pairs = optimal_matching(players, pair_cost)

    for u1, u2 in final_pairs:
        key = get_pair_key(u1, u2)
        history[key] = history.get(key, 0) + 1

    db_data['history'] = history
    db_data['trio_history'] = trio_history
    return final_pairs, trio, db_data

# --- STEP-BY-STEP PARTICIPANT SURVEY ---
while True:
    active_this_week = []
    inactive_this_week = []

    print("\n=== Mark this week's participants ===")
    for user in db["participants"].keys():
        while True:
            ans = input(f"Is {user} joining? [y/n/q]: ").strip().lower()
            if ans == 'y':
                active_this_week.append(user)
                break
            elif ans == 'n':
                inactive_this_week.append(user)
                break
            elif ans == 'q':
                print("Run cancelled.")
                exit()
            else:
                print("Please enter 'y' (yes), 'n' (no) or 'q' (quit).")

    print("\n--- DRAFT LISTS ---")
    print(f"✅ Joining ({len(active_this_week)}): {', '.join(active_this_week) if active_this_week else 'Nobody'}")
    print(f"❌ Skipping ({len(inactive_this_week)}): {', '.join(inactive_this_week) if inactive_this_week else 'Nobody'}")

    while True:
        confirm = input("\nAll correct? (y - generate pairs / n - restart survey): ").strip().lower()
        if confirm in ['y', 'n']:
            break
        print("Please enter 'y' or 'n'.")

    if confirm == 'y':
        if len(active_this_week) < 2:
            print("\n❌ Error: matching needs at least 2 people. Run cancelled.")
            exit()
        break
    else:
        print("\n🔄 Resetting lists. Restarting the survey...\n")

# --- GENERATION AND SAVING ---
pairs, trio, updated_db = match_logic(active_this_week, db)

with open(DB_FILE, 'w', encoding='utf-8') as f:
    json.dump(updated_db, f, indent=4, ensure_ascii=False)

# --- MATTERMOST OUTPUT ---
print("\n" + "="*40 + "\n")
print("☕ **Random Coffee pairs are generated!** Find yourself:\n")

for u1, u2 in pairs:
    leader, member = random.sample([u1, u2], 2)
    print(f"🔹 {leader}, you're the organizer! Message {member} and suggest a time.")

if trio:
    leader, member1, member2 = random.sample(trio, 3)
    print(f"🔸 TRIO! {leader}, you're the organizer! Message {member1} and {member2}.")

print("\nHave a great coffee and a great week, everyone! 🚀")
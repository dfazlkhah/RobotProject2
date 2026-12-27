import heapq
import time
import random
import os
import statistics
import math
from algorithms import NEIGHBORS, in_bounds, rebuild_path, heuristic
def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])
def cell_risk(cell, walls, radius=2):
    risk = 0

    for wall in walls:
        d = manhattan(cell, wall)

        if 0 < d <= radius:
            risk += 1 / d

    return risk
def build_risk_map(risky_walls, grid_size, radius=2):

    risk_map = {}

    for x in range(grid_size):
        for z in range(grid_size):

            risk = cell_risk((x, z), risky_walls, radius)

            risk_map[(x, z)] = risk

    return risk_map
#هزینه ورود به هر خانه
def entry_cost(cell, weights, risk_map, lam):
    return weights.get(cell, 1) + lam * risk_map[cell]
def risk_astar(start, goal, obstacles, grid_size, weights=None,
               risky_walls=None, lam=1.0, radius=2):

    t0 = time.perf_counter()

    w = weights if weights is not None else {}

    if risky_walls is None:
        risky_walls = obstacles

    risk_map = build_risk_map(risky_walls, grid_size, radius)

    heap = [(heuristic(start, goal), 0, start)]
    came_from = {start: None}
    cost_so_far = {start: 0}
    visited_order = []
    closed = set()

    while heap:
        f, cost, current = heapq.heappop(heap)

        # 1) اگر خانه قبلاً بررسی شده بود، رد شو
        if current in closed:
            continue

        # 2) خانه را به مجموعه بسته و ترتیب بازدید اضافه کن
        closed.add(current)
        visited_order.append(current)

        # 3) اگر به مقصد رسیدیم، حلقه را متوقف کن
        if current == goal:
            break

        # 4) بررسی همسایه‌ها
        for dx, dz in NEIGHBORS:
            nxt = (current[0] + dx, current[1] + dz)

            # بررسی محدوده شبکه و موانع
            if not (0 <= nxt[0] < grid_size and
                    0 <= nxt[1] < grid_size):
                continue

            if nxt in obstacles:
                continue

            # محاسبه هزینه حرکت به خانه همسایه
            new_cost = cost + entry_cost(nxt, w, risk_map, lam)

            # اگر مسیر جدید بهتر بود
            if nxt not in cost_so_far or new_cost < cost_so_far[nxt]:

                cost_so_far[nxt] = new_cost
                came_from[nxt] = current

                priority = new_cost + heuristic(nxt, goal)

                heapq.heappush(heap, (priority, new_cost, nxt))

    elapsed = time.perf_counter() - t0

    return {
        "path": rebuild_path(came_from, goal),
        "visited": visited_order,
        "time": elapsed
    }
#ریسک کل مسیر
def path_risk(path, risk_map):
    total_risk = 0

    for cell in path:
        total_risk += risk_map[cell]

    return total_risk
#ازمایش روی چند نقشه
def random_walls(grid_size, density, start, goal):
    walls = set()
#برسی تمام خانه های شبکه
    for x in range(grid_size):
        for z in range(grid_size):

            cell = (x, z)
#جلوگیری از دیوار شدن شروع و مقصد
            if cell == start or cell == goal:
                continue
#انتخاب تصادفی دیوار
            if random.random() < density:
                walls.add(cell)
    return walls
#ساختن تعدادی نقشه های تصادفی
def collect_maps(n_maps, grid_size, density ,max_tries=1000):
#نقطه شروع شروع و مقصد
    start, goal = (0, 0), (grid_size - 1, grid_size - 1)

    maps = []
    tries=0
    while len(maps) < n_maps and tries < max_tries:
        tries+=1
#تولید یک نقشه تصادفی جدید
        walls = random_walls(grid_size, density, start, goal)
#ایا از شروع تا مقصد مسیر وجود دارد
        r = risk_astar(
            start,
            goal,
            walls,
            grid_size,
            risky_walls=walls,
            lam=0
        )
#اگر مسیر پیدا شده باشد و شرط درست باشد نقشه های معتبر اضافه میشوند
        if r["path"]:
            maps.append(walls)
    if len(maps) < n_maps:
        print(f"Warning: only {len(maps)} maps found.")
    return maps

def experiment(lams, n_maps=30, grid_size=15, density=0.2):

    start, goal = (0, 0), (grid_size - 1, grid_size - 1)

    maps = collect_maps(n_maps, grid_size, density)

    rows = []

    for lam in lams:
        total_steps = 0
        total_risk = 0

        for walls in maps:

            risk_map = build_risk_map(walls, grid_size)

            r = risk_astar(
                start, goal, walls, grid_size,
                risky_walls=walls, lam=lam
            )

            path = r["path"]

            steps = len(path) - 1
            total_steps += steps

            total_risk += path_risk(path, risk_map)

        avg_steps = total_steps / len(maps)
        avg_risk = total_risk / len(maps)

       #print("lam =", lam,
              #"avg steps =", round(avg_steps, 2),
              #"avg risk =", round(avg_risk, 2))

        rows.append((lam, avg_steps, avg_risk))

    return rows
def save_csv(rows, filename):
    folder = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(folder, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write("lam,avg_steps,avg_risk\n")
        for lam, s, r in rows:
            f.write(f"{lam},{s:.4f},{r:.4f}\n")
def multi_seed(lams, seeds, n_maps=30, grid_size=15, density=0.2):
    risks = {lam: [] for lam in lams}
    steps = {lam: [] for lam in lams}

    for seed in seeds:
        random.seed(seed)
        rows = experiment(lams, n_maps, grid_size, density)
        for lam, s, r in rows:
            # s را به steps[lam] و r را به risks[lam] اضافه کن
            steps[lam].append(s)
            risks[lam].append(r)
    for lam in lams:
        print("lam =", lam,
              "steps =", round(statistics.mean(steps[lam]), 2),
              "risk =", round(statistics.mean(risks[lam]), 2),
              "+-", round(statistics.stdev(risks[lam]), 2))
def wall_distance(cell, walls):
    # فاصله مستقیم (اقلیدسی) خانه تا نزدیک‌ترین دیوار
    if not walls:
        return float("inf")
    return min(math.hypot(cell[0] - w[0], cell[1] - w[1]) for w in walls)


def path_clearance(path, walls, cap=5):
    # فاصله هر خانه‌ی مسیر تا نزدیک‌ترین دیوار (حداکثر cap)
    dists = [min(wall_distance(c, walls), cap) for c in path]
    return min(dists), sum(dists) / len(dists)


def close_calls(path, walls, limit=1.5):
    # تعداد خانه‌های مسیر که تقریباً چسبیده به دیوار هستند
    return sum(1 for c in path if wall_distance(c, walls) <= limit)


def safety_experiment(lams, n_maps=30, grid_size=15, density=0.2):
    start, goal = (0, 0), (grid_size - 1, grid_size - 1)
    maps = collect_maps(n_maps, grid_size, density)
    rows = []
    for lam in lams:
        steps = risk = min_c = mean_c = calls = 0
        for walls in maps:
            risk_map = build_risk_map(walls, grid_size)
            r = risk_astar(start, goal, walls, grid_size,
                           risky_walls=walls, lam=lam)
            path = r["path"]
            lo, avg = path_clearance(path, walls)
            steps += len(path) - 1
            risk += path_risk(path, risk_map)
            min_c += lo
            mean_c += avg
            calls += close_calls(path, walls)
        n = len(maps)
        rows.append((lam, steps / n, risk / n, min_c / n, mean_c / n, calls / n))
    return rows


def multi_safety(lams, seeds, n_maps=30, grid_size=15, density=0.2):
    data = {lam: {"min": [], "mean": [], "calls": []} for lam in lams}
    for seed in seeds:
        random.seed(seed)
        for lam, s, r, lo, avg, calls in safety_experiment(lams, n_maps, grid_size, density):
            data[lam]["min"].append(lo)
            data[lam]["mean"].append(avg)
            data[lam]["calls"].append(calls)
    for lam in lams:
        d = data[lam]
        print("lam =", lam,
              "| min clearance =", round(statistics.mean(d["min"]), 2),
              "+-", round(statistics.stdev(d["min"]), 2),
              "| mean clearance =", round(statistics.mean(d["mean"]), 2),
              "| close calls =", round(statistics.mean(d["calls"]), 2),
              "+-", round(statistics.stdev(d["calls"]), 2))
if __name__ == "__main__":
    walls = {(5, 5)}
    print(cell_risk((5, 6), walls))   # باید 1.0 باشد
    print(cell_risk((5, 7), walls))   # باید 0.5 باشد
    print(cell_risk((5, 8), walls))   # باید 0 باشد
    print(cell_risk((0, 0), walls))   # باید 0 باشد
    rmap = build_risk_map({(5, 5)}, 10)
    print(len(rmap))        # باید 100 باشد
    print(rmap[(5, 6)])     # باید 1.0 باشد
    print(rmap[(4, 4)])     # باید 0.5 باشد
    print(rmap[(9, 9)])     # باید 0 باشد
    rmap2 = build_risk_map({(5, 5)}, 10)
    mud = {(5, 6): 5}
    print(entry_cost((5, 6), mud, rmap2, 2))   # پایه 5 + 2*1.0
    print(entry_cost((5, 7), mud, rmap2, 2))   # پایه 1 + 2*0.5
    print(entry_cost((9, 9), mud, rmap2, 2))   # پایه 1 + 2*0
    print(entry_cost((5, 7), mud, rmap2, 0))   # lam = 0
    walls = {(2, 1), (2, 2), (2, 3)}
    for lam in (0, 5):
        r = risk_astar((0, 2), (4, 2), walls, 6, risky_walls=walls, lam=lam)
        print("lam =", lam, "path =", r["path"])
    walls = {(3, 2), (3, 3), (3, 4)}
    for lam in (0, 5):
        r = risk_astar((0, 3), (6, 3), walls, 7, risky_walls=walls, lam=lam)
        print("lam =", lam, "steps =", len(r["path"]) - 1, "path =", r["path"])
    walls = {(3, 2), (3, 3), (3, 4)}
    rmap3 = build_risk_map(walls, 7)
    for lam in (0, 1, 2, 5, 10):
        r = risk_astar((0, 3), (6, 3), walls, 7, risky_walls=walls, lam=lam)
        print("lam =", lam, "steps =", len(r["path"]) - 1,
              "risk =", round(path_risk(r["path"], rmap3), 2))
    random.seed(1)
    maps = collect_maps(5, 15, 0.6, max_tries=200)
    print(len(maps))        # باید 5 باشد
    rows = experiment([0, 1, 2, 5, 10], n_maps=30, grid_size=15, density=0.2)
    save_csv(rows, "pareto.csv")
    #print("saved pareto.csv")
    #multi_seed([0, 1, 2, 5, 10], seeds=range(1, 11))
    for d in (0.1, 0.2, 0.3):
        print("density =", d)
        multi_seed([0, 1, 2, 5], seeds=range(1, 11), density=d)
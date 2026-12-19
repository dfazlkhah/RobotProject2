"""
algorithms.py
الگوریتم‌های مسیریابی روی شبکه دوبعدی (BFS, Dijkstra, A*)
این فایل به Ursina و گرافیک وابسته نیست و جداگانه قابل تست است.

هر الگوریتم یک دیکشنری برمی‌گرداند:
  path    : لیست خانه‌های مسیر از شروع تا هدف (خالی اگر مسیری نباشد)
  visited : ترتیب خانه‌های بررسی‌شده
  time    : زمان اجرای خود الگوریتم (ثانیه)
  cost    : هزینه واقعی مسیر با احتساب وزن خانه‌ها (None اگر مسیری نباشد)
  steps   : تعداد گام‌های مسیر (None اگر مسیری نباشد)

weights: دیکشنری {خانه: هزینه ورود به آن خانه}. خانه‌ای که در آن نباشد هزینه 1 دارد.
"""
from collections import deque
import heapq
import time

NEIGHBORS = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def rebuild_path(came_from, goal):
    path = []
    if goal in came_from:
        node = goal
        while node is not None:
            path.append(node)
            node = came_from[node]
        path.reverse()
    return path


def in_bounds(cell, grid_size):
    return 0 <= cell[0] < grid_size and 0 <= cell[1] < grid_size


def path_cost(path, weights):
    """هزینه واقعی مسیر: مجموع هزینه ورود به همه خانه‌ها (به‌جز شروع)."""
    if not path:
        return None
    if weights is None:
        weights = {}
    return sum(weights.get(cell, 1) for cell in path[1:])


def _result(path, visited, elapsed, weights):
    return {
        "path": path,
        "visited": visited,
        "time": elapsed,
        "cost": path_cost(path, weights),
        "steps": (len(path) - 1) if path else None,
    }


def bfs(start, goal, obstacles, grid_size, weights=None):
    """BFS: وزن خانه‌ها را نادیده می‌گیرد (فقط تعداد گام را کم می‌کند)."""
    t0 = time.perf_counter()
    queue = deque([start])
    came_from = {start: None}
    visited_order = []

    while queue:
        current = queue.popleft()
        visited_order.append(current)
        if current == goal:
            break
        cx, cz = current
        for dx, dz in NEIGHBORS:
            nxt = (cx + dx, cz + dz)
            if not in_bounds(nxt, grid_size):
                continue
            if nxt in obstacles or nxt in came_from:
                continue
            came_from[nxt] = current
            queue.append(nxt)

    elapsed = time.perf_counter() - t0
    return _result(rebuild_path(came_from, goal), visited_order, elapsed, weights)


def dijkstra(start, goal, obstacles, grid_size, weights=None):
    t0 = time.perf_counter()
    w = weights if weights is not None else {}
    heap = [(0, start)]
    came_from = {start: None}
    cost_so_far = {start: 0}
    visited_order = []
    closed = set()

    while heap:
        cost, current = heapq.heappop(heap)
        if current in closed:
            continue
        closed.add(current)
        visited_order.append(current)
        if current == goal:
            break
        cx, cz = current
        for dx, dz in NEIGHBORS:
            nxt = (cx + dx, cz + dz)
            if not in_bounds(nxt, grid_size) or nxt in obstacles:
                continue
            new_cost = cost + w.get(nxt, 1)
            if nxt not in cost_so_far or new_cost < cost_so_far[nxt]:
                cost_so_far[nxt] = new_cost
                came_from[nxt] = current
                heapq.heappush(heap, (new_cost, nxt))

    elapsed = time.perf_counter() - t0
    return _result(rebuild_path(came_from, goal), visited_order, elapsed, weights)


def heuristic(a, b):
    """فاصله منهتن (مجاز است چون حداقل هزینه هر خانه 1 است)"""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(start, goal, obstacles, grid_size, weights=None):
    t0 = time.perf_counter()
    w = weights if weights is not None else {}
    heap = [(heuristic(start, goal), 0, start)]
    came_from = {start: None}
    cost_so_far = {start: 0}
    visited_order = []
    closed = set()

    while heap:
        f, cost, current = heapq.heappop(heap)
        if current in closed:
            continue
        closed.add(current)
        visited_order.append(current)
        if current == goal:
            break
        cx, cz = current
        for dx, dz in NEIGHBORS:
            nxt = (cx + dx, cz + dz)
            if not in_bounds(nxt, grid_size) or nxt in obstacles:
                continue
            new_cost = cost + w.get(nxt, 1)
            if nxt not in cost_so_far or new_cost < cost_so_far[nxt]:
                cost_so_far[nxt] = new_cost
                came_from[nxt] = current
                heapq.heappush(heap, (new_cost + heuristic(nxt, goal), new_cost, nxt))

    elapsed = time.perf_counter() - t0
    return _result(rebuild_path(came_from, goal), visited_order, elapsed, weights)


ALGORITHMS = {"BFS": bfs, "Dijkstra": dijkstra, "A*": astar}


# ---------- تست مستقل (فقط وقتی همین فایل مستقیم اجرا شود) ----------
if __name__ == "__main__":
    ok = True

    # تست ۱: شبکه بدون وزن (باید هر سه هزینه 18 بدهند)
    size = 10
    start, goal = (0, 0), (9, 9)
    obstacles = {
        (2, 0), (2, 1), (2, 2), (2, 3),
        (4, 5), (4, 6), (4, 7), (4, 8), (4, 9),
        (5, 2), (6, 2), (7, 2),
        (7, 5), (7, 6), (7, 7),
        (1, 6), (2, 6),
    }
    print("--- Test 1: unweighted grid ---")
    costs = []
    for name, func in ALGORITHMS.items():
        r = func(start, goal, obstacles, size)
        costs.append(r["cost"])
        print(f"{name:<10} cost={r['cost']}  steps={r['steps']}  visited={len(r['visited'])}")
    if len(set(costs)) == 1 and costs[0] == 18:
        print("OK: all three algorithms give cost 18")
    else:
        print("FAIL: unweighted costs differ or are not 18")
        ok = False

    # تست ۲: شبکه وزن‌دار (راهروی کوتاه پر از گل‌ولای و راهروی بلندتر آزاد)
    # شبکه 5x5: ردیف z=0 همه گل‌ولای (هزینه 5)، بقیه آزاد
    print("--- Test 2: weighted grid (mud on the short route) ---")
    size2 = 5
    start2, goal2 = (0, 0), (4, 0)
    weights2 = {(x, 0): 5 for x in range(1, 5)}   # مسیر مستقیم: 5+5+5+5 = 20
    obstacles2 = set()
    results = {}
    for name, func in ALGORITHMS.items():
        r = func(start2, goal2, obstacles2, size2, weights2)
        results[name] = r
        print(f"{name:<10} cost={r['cost']}  steps={r['steps']}  visited={len(r['visited'])}")

    # مسیر بهینه: بالا رفتن به z=1، رفتن در x تا 4، پایین آمدن: 1+1+1+1+1+5 = 10 (4 گام افقی هزینه 1 + یک گام نزول به گل‌ولای 5 + یک گام صعود 1)
    if results["Dijkstra"]["cost"] == results["A*"]["cost"] == 10:
        print("OK: Dijkstra and A* find the optimal weighted cost 10")
    else:
        print("FAIL: Dijkstra/A* should both give cost 10")
        ok = False

    if results["BFS"]["cost"] > results["Dijkstra"]["cost"]:
        print("OK: BFS is NOT optimal on weighted grid "
              f"(BFS cost {results['BFS']['cost']} > {results['Dijkstra']['cost']})")
    else:
        print("FAIL: BFS should be worse than Dijkstra on the weighted grid")
        ok = False

    print("ALL TESTS PASSED" if ok else "SOME TESTS FAILED")
from risk_astar import wall_distance, path_clearance, close_calls, multi_safety

walls = {(5, 5)}
print(wall_distance((5, 8), walls))
print(wall_distance((7, 9), walls))
print(wall_distance((6, 6), walls))
print(wall_distance((0, 0), set()))

path = [(5, 8), (5, 7), (5, 6)]
print(path_clearance(path, walls))
print(close_calls(path, walls))

for d in (0.1, 0.2, 0.3):
    print("density", d)
    multi_safety([0, 1, 2, 5], seeds=range(1, 11), density=d)
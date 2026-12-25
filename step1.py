from ursina import *
from ursina.prefabs.dropdown_menu import DropdownMenu, DropdownMenuButton
import os
import time
import math
import random
from datetime import datetime

from algorithms import ALGORITHMS, bfs
from risk_astar import risk_astar, build_risk_map, path_risk

print("TEST VERSION 15 - UI layout fix")

app = Ursina()

window.color = color.hsv(28, 0.18, 0.30)
window.fps_counter.enabled = False
window.entity_counter.enabled = False
window.collider_counter.enabled = False

GRID_SIZE = 20
START = (0, 0)
GOAL = (GRID_SIZE - 1, GRID_SIZE - 1)
CENTER = Vec3((GRID_SIZE - 1) / 2, 0, (GRID_SIZE - 1) / 2)
MUD_COST = 5
ALGO_NAMES = list(ALGORITHMS.keys()) + ["Risk-A*"]

# ---------- موانع پیش‌فرض ----------
DEFAULT_OBSTACLES = set()
for z in range(0, 16):
    DEFAULT_OBSTACLES.add((3, z))
for z in range(4, 20):
    DEFAULT_OBSTACLES.add((7, z))
for z in range(0, 16):
    DEFAULT_OBSTACLES.add((11, z))
for z in range(4, 20):
    DEFAULT_OBSTACLES.add((15, z))
for x in range(8, 11):
    DEFAULT_OBSTACLES.add((x, 10))
for x in range(4, 7):
    DEFAULT_OBSTACLES.add((x, 8))
for x in range(12, 15):
    DEFAULT_OBSTACLES.add((x, 6))
for x in range(16, 19):
    DEFAULT_OBSTACLES.add((x, 12))

# دیوارهای ناپایدار پیش‌فرض: ستون 7 و 15
DEFAULT_UNSTABLE = {c for c in DEFAULT_OBSTACLES if c[0] in (7, 15)}

OBSTACLES = set(DEFAULT_OBSTACLES)   # همه موانع (محکم + ناپایدار)
UNSTABLE = set(DEFAULT_UNSTABLE)     # زیرمجموعه ناپایدار
MUD = set()

def weights_dict():
    return {cell: MUD_COST for cell in MUD}

# ---------- نقشه ریسک (با حافظه موقت) ----------
_risk_cache = {"map": None}
show_risk = False

def invalidate_risk():
    _risk_cache["map"] = None

def get_risk_map():
    if _risk_cache["map"] is None:
        _risk_cache["map"] = build_risk_map(UNSTABLE, GRID_SIZE)
    return _risk_cache["map"]

# ---------- رنگ‌ها ----------
COLOR_START = color.hsv(130, 0.7, 0.7)
COLOR_GOAL = color.hsv(130, 0.8, 0.75)
COLOR_VISITED = color.hsv(205, 0.45, 0.85)
COLOR_PATH = color.hsv(50, 0.9, 1.0)
COLOR_WALL = color.hsv(20, 0.15, 0.20)
COLOR_WALL_TOP = color.hsv(25, 0.15, 0.30)
COLOR_UNSTABLE = color.hsv(10, 0.75, 0.55)
COLOR_UNSTABLE_TOP = color.hsv(25, 0.9, 0.95)
COLOR_DOT = color.hsv(50, 0.6, 1.0)
COLOR_MUD = color.hsv(25, 0.65, 0.32)
COLOR_MUD_VISITED = color.hsv(28, 0.5, 0.55)
RACE_COLORS = {
    "BFS": color.hsv(215, 0.85, 1.0),
    "Dijkstra": color.hsv(130, 0.8, 0.8),
    "A*": color.hsv(28, 0.9, 1.0),
    "Risk-A*": color.hsv(290, 0.75, 0.95),
}
LIGHT_COLORS = {
    "BFS": color.hsv(215, 0.45, 1.0),
    "Dijkstra": color.hsv(130, 0.45, 1.0),
    "A*": color.hsv(28, 0.5, 1.0),
    "Risk-A*": color.hsv(290, 0.4, 1.0),
}

def base_color(cell):
    x, z = cell
    if cell == START:
        return COLOR_START
    if cell == GOAL:
        return COLOR_GOAL
    if cell in MUD:
        return COLOR_MUD
    if show_risk:
        risk = get_risk_map().get(cell, 0)
        if risk > 0:
            return color.hsv(8, min(0.85, 0.25 + 0.2 * risk), 0.85)
    if (x + z) % 2 == 0:
        return color.hsv(35, 0.1, 0.55)
    return color.hsv(35, 0.1, 0.50)
# ---------- زمین ----------
span = GRID_SIZE + 1.4
base_plate = Entity(model='cube', color=color.hsv(30, 0.2, 0.25),
                    position=(CENTER.x, -0.25, CENTER.z), scale=(span, 0.3, span))

tiles = {}
for x in range(GRID_SIZE):
    for z in range(GRID_SIZE):
        tiles[(x, z)] = Entity(
            model='cube',
            color=base_color((x, z)),
            position=(x, 0, z),
            scale=(1, 0.2, 1),
            collider='box'
        )

border_parts = []
def add_border(pos, scl):
    border_parts.append(Entity(model='cube', color=COLOR_WALL, position=pos, scale=scl))
    top_pos = (pos[0], pos[1] + scl[1] / 2, pos[2])
    top_scl = (scl[0], 0.04, scl[2])
    border_parts.append(Entity(model='cube', color=COLOR_WALL_TOP, position=top_pos, scale=top_scl))

add_border((CENTER.x, 0.3, -0.75), (span, 0.6, 0.5))
add_border((CENTER.x, 0.3, GRID_SIZE - 0.25), (span, 0.6, 0.5))
add_border((-0.75, 0.3, CENTER.z), (0.5, 0.6, span))
add_border((GRID_SIZE - 0.25, 0.3, CENTER.z), (0.5, 0.6, span))

# ---------- دیوارها ----------
wall_entities = {}

def add_wall_entity(cell):
    if cell in wall_entities:
        return
    x, z = cell
    if cell in UNSTABLE:
        body_col, top_col = COLOR_UNSTABLE, COLOR_UNSTABLE_TOP
    else:
        body_col, top_col = COLOR_WALL, COLOR_WALL_TOP
    body_e = Entity(model='cube', color=body_col,
                    position=(x, 0.6, z), scale=(0.96, 1.0, 0.96))
    top_e = Entity(model='cube', color=top_col,
                   position=(x, 1.12, z), scale=(0.96, 0.05, 0.96))
    wall_entities[cell] = (body_e, top_e)

def remove_wall_entity(cell):
    if cell in wall_entities:
        for e in wall_entities[cell]:
            destroy(e)
        del wall_entities[cell]

def rebuild_walls():
    for cell in list(wall_entities.keys()):
        remove_wall_entity(cell)
    for cell in OBSTACLES:
        add_wall_entity(cell)

rebuild_walls()

# ---------- پد شروع و مارکر هدف ----------
start_pad = Entity(model='cube', color=color.hsv(130, 0.5, 1.0),
                   position=(START[0], 0.12, START[1]), scale=(0.8, 0.04, 0.8))
goal_pad = Entity(model='cube', color=color.hsv(130, 0.5, 1.0),
                  position=(GOAL[0], 0.12, GOAL[1]), scale=(0.8, 0.04, 0.8))

goal_marker = Entity(position=(GOAL[0], 0.0, GOAL[1]))
pin_head = Entity(parent=goal_marker, model='sphere', color=color.hsv(130, 0.9, 0.75),
                  position=(0, 1.3, 0), scale=0.45)
pin_dot = Entity(parent=goal_marker, model='sphere', color=color.white,
                 position=(0, 1.3, -0.14), scale=0.16)
pin_tail = Entity(parent=goal_marker, model='cube', color=color.hsv(130, 0.9, 0.75),
                  position=(0, 0.95, 0), scale=(0.12, 0.35, 0.12))

# ---------- ساخت ربات (مدل سه‌بعدی) ----------
from panda3d.core import ColorScaleAttrib, MaterialAttrib
from ursina.shaders import basic_lighting_shader

ROBOT_SCALE = 1    # اگر ربات بزرگ یا کوچک بود، این عدد را عوض کن
ROBOT_YAW = 180        # اگر ربات رو به عقب راه می‌رفت، این را 180 کن

R_BLACK = color.hsv(0, 0, 0.10)
R_DARK = color.hsv(220, 0.3, 0.22)
R_TEAL = color.hsv(165, 0.8, 0.75)
R_CYAN = color.hsv(185, 0.5, 0.95)

def tint_robot(m):
    for n in m.model.find_all_matches('**/hip_*_mesh'):
        n.set_color_scale(R_BLACK)
    for n in m.model.find_all_matches('**/shin_*_mesh'):
        n.set_color_scale(R_DARK)
    table = {'glass': R_BLACK, 'lens': R_BLACK,
             'lidar_emissive': R_TEAL, 'status_emissive': R_CYAN}
    for n in m.model.find_all_matches('**/+GeomNode'):
        gn = n.node()
        for i in range(gn.get_num_geoms()):
            st = gn.get_geom_state(i)
            attr = st.get_attrib(MaterialAttrib.get_class_slot())
            if attr is None or attr.get_material() is None:
                continue
            name = attr.get_material().get_name()
            if name in table:
                gn.set_geom_state(i, st.set_attrib(ColorScaleAttrib.make(table[name])))
                LEG_SWING = 22     # زاویه‌ی تاب خوردن ران (درجه)
KNEE_BEND = 30     # زاویه‌ی خم شدن زانو (درجه)
LEG_SWING = 22     # زاویه‌ی تاب خوردن ران (درجه)
KNEE_BEND = 30     # زاویه‌ی خم شدن زانو (درجه)

def setup_legs(m, r):
    r.legs = []
    for name, ph in (('FL', 0.0), ('RR', 0.0), ('FR', math.pi), ('RL', math.pi)):
        thigh = m.model.find('**/thigh_' + name)
        shin = m.model.find('**/shin_' + name)
        if not thigh.is_empty() and not shin.is_empty():
            r.legs.append((thigh, shin, ph))
    r.walk_phase = 0.0
    r.walk_amp = 0.0
    r.last_pos = Vec3(r.x, r.y, r.z)
    print("legs found:", len(r.legs))

def animate_legs(r):
    if not hasattr(r, 'legs'):
        return
    pos = Vec3(r.x, r.y, r.z)
    moved = (pos - r.last_pos).length()
    r.last_pos = pos
    moving = moved > 0.0005
    r.walk_amp += ((1.0 if moving else 0.0) - r.walk_amp) * min(1.0, time.dt * 10)
    if moving:
        r.walk_phase += moved * 8
    for thigh, shin, ph in r.legs:
        s = math.sin(r.walk_phase + ph)
        thigh.set_p(LEG_SWING * r.walk_amp * s)
        shin.set_p(-KNEE_BEND * r.walk_amp * max(0.0, math.cos(r.walk_phase + ph)))

def make_robot(led_color, start_cell):
    r = Entity(position=(start_cell[0], 0.1, start_cell[1]))
    root = Entity(parent=r)
    m = Entity(parent=root, model='robot.glb', scale=ROBOT_SCALE, rotation_y=ROBOT_YAW)
    cube = m.model.find('**/Cube')
    if not cube.is_empty():
        cube.remove_node()
    m.shader = basic_lighting_shader
    tint_robot(m)
    setup_legs(m, r)
    # یک چراغ کوچک رنگی روی ربات، برای تشخیص ربات‌ها در حالت Race
    Entity(parent=root, model='sphere', color=led_color,
           position=(0, 0.5, -0.1), scale=0.1)
    lid = Entity(parent=root)
    return r, root, lid

robot, model_root, lidar = make_robot(color.hsv(190, 0.8, 1.0), START)
# ---------- دوربین مداری ----------
cam_yaw = 0.0
cam_pitch = 55.0
cam_dist = 38.0
cam_target = Vec3(CENTER.x, CENTER.y, CENTER.z)
DEFAULT_CAM = (0.0, 55.0, 38.0, Vec3(CENTER.x, CENTER.y, CENTER.z))

def update_camera():
    yaw = math.radians(cam_yaw)
    pitch = math.radians(cam_pitch)
    offset = Vec3(
        math.sin(yaw) * math.cos(pitch),
        math.sin(pitch),
        -math.cos(yaw) * math.cos(pitch),
    ) * cam_dist
    camera.position = cam_target + offset
    camera.look_at(cam_target)

update_camera()

# =====================================================
#                    رابط کاربری
# =====================================================
UI_BG = color.hsv(225, 0.6, 0.18, 0.88)
BTN_COLOR = color.hsv(215, 0.7, 0.55)
BTN_HI = color.hsv(190, 0.8, 0.9)
BTN_ACTIVE = color.hsv(130, 0.7, 0.75)
LABEL_COLOR = color.hsv(190, 0.4, 1.0)

# ---- نوار بالا ----
top_bar = Entity(parent=camera.ui, model='quad', color=UI_BG,
                 scale=(2.6, 0.13), position=(0, 0.435), z=1)

info_text = Text(text="Select an algorithm and press Run, or press Race",
                 position=(-0.86, 0.405), scale=0.9, color=color.white)

selected_algo = "Risk-A*"

algo_label = Text(text="Algorithm:", position=(-0.86, 0.463), scale=0.8, color=LABEL_COLOR)

algo_buttons = {}
def select_algo(name):
    global selected_algo
    selected_algo = name
    for n, b in algo_buttons.items():
        b.color = BTN_ACTIVE if n == name else BTN_COLOR

for i, n in enumerate(ALGO_NAMES):
    b = Button(text=n, parent=camera.ui, color=BTN_COLOR, highlight_color=BTN_HI,
               scale=(0.11, 0.04), position=(-0.70 + i * 0.12, 0.45))
    b.on_click = (lambda nm=n: select_algo(nm))
    algo_buttons[n] = b
select_algo(selected_algo)

btn_run = Button(text="Run", parent=camera.ui, color=color.hsv(130, 0.7, 0.6),
                 highlight_color=color.hsv(130, 0.7, 0.9),
                 scale=(0.10, 0.04), position=(-0.21, 0.45))
btn_race = Button(text="Race", parent=camera.ui, color=color.hsv(28, 0.85, 0.85),
                  highlight_color=color.hsv(28, 0.85, 1.0),
                  scale=(0.10, 0.04), position=(-0.10, 0.45))
btn_stop = Button(text="Stop", parent=camera.ui, color=color.hsv(0, 0.7, 0.65),
                  highlight_color=color.hsv(0, 0.7, 0.95),
                  scale=(0.10, 0.04), position=(0.01, 0.45))
btn_reset = Button(text="Reset", parent=camera.ui, color=BTN_COLOR, highlight_color=BTN_HI,
                   scale=(0.10, 0.04), position=(0.12, 0.45))

speed_slider = Slider(min=0.25, max=8, default=1, step=0.25,
                      text='Speed', dynamic=False,
                      position=(0.28, 0.45), scale=0.4, parent=camera.ui)

lam_slider = Slider(min=0, max=10, default=2, step=0.5,
                    text='Lambda', dynamic=False,
                    position=(0.60, 0.45), scale=0.4, parent=camera.ui)


# ---- نوار ابزار چپ ----
tool_bg = Entity(parent=camera.ui, model='quad', color=UI_BG,
                 scale=(0.14, 0.40), position=(-0.80, 0.12), z=1)
tool_title = Text(text="Tools", position=(-0.86, 0.32), scale=0.9, color=LABEL_COLOR)

current_tool = "wall"
tool_buttons = {}

def select_tool(name):
    global current_tool
    current_tool = name
    for n, b in tool_buttons.items():
        b.color = BTN_ACTIVE if n == name else BTN_COLOR

TOOLS = [("wall", "Wall"), ("unstable", "Unstable"), ("mud", "Mud (x5)")]
for i, (key, label) in enumerate(TOOLS):
    b = Button(text=label, parent=camera.ui, color=BTN_COLOR, highlight_color=BTN_HI,
               scale=(0.12, 0.04), position=(-0.80, 0.27 - i * 0.055))
    b.on_click = (lambda k=key: select_tool(k))
    tool_buttons[key] = b
select_tool("wall")

btn_risk = Button(text="Risk map", parent=camera.ui, color=BTN_COLOR, highlight_color=BTN_HI,
                  scale=(0.12, 0.04), position=(-0.80, 0.09))

Text(text="Click: add / remove\nDrag: paint many", position=(-0.86, 0.04), scale=0.65,
     color=color.hsv(190, 0.3, 1.0))

# ---- پنل جدول مقایسه ----
CMP_X = [-0.87, -0.73, -0.66, -0.58, -0.49, -0.39]
CMP_HEADS = ["Algorithm", "Cost", "Steps", "Visited", "Risk", "Avg ms"]

cmp_bg = Entity(parent=camera.ui, model='quad', color=UI_BG,
                scale=(0.62, 0.25), position=(-0.59, -0.385), z=1)
cmp_title = Text(text="Comparison", position=(-0.87, -0.275), scale=0.85, color=LABEL_COLOR)
for x, h in zip(CMP_X, CMP_HEADS):
    Text(text=h, position=(x, -0.30), scale=0.7, color=color.hsv(190, 0.3, 1.0))

cmp_rows = {}
for idx, name in enumerate(ALGO_NAMES):
    cells = []
    for c, x in enumerate(CMP_X):
        col = LIGHT_COLORS[name] if c == 0 else color.white
        cells.append(Text(text=name if c == 0 else "-", position=(x, -0.327 - idx * 0.026),
                          scale=0.75, color=col))
    cmp_rows[name] = cells

btn_all = Button(text="Run all", parent=camera.ui, color=BTN_COLOR, highlight_color=BTN_HI,
                 scale=(0.11, 0.035), position=(-0.80, -0.465))
btn_csv = Button(text="Save CSV", parent=camera.ui, color=BTN_COLOR, highlight_color=BTN_HI,
                 scale=(0.11, 0.035), position=(-0.68, -0.465))

# ---- تابلوی نتیجه مسابقه (پایین-راست) ----
RACE_X = [0.29, 0.45, 0.56, 0.69]
race_panel = Entity(parent=camera.ui, model='quad', color=color.hsv(225, 0.6, 0.12, 0.95),
                    scale=(0.62, 0.27), position=(0.58, -0.355), z=1, enabled=False)
race_title = Text(text="Race results", position=(0.29, -0.245), scale=1.0,
                  color=LABEL_COLOR, enabled=False)
race_cells = []
for i in range(4):
    row = []
    for x in RACE_X:
        row.append(Text(text="", position=(x, -0.285 - i * 0.035), scale=0.8,
                        color=color.white, enabled=False))
    race_cells.append(row)
race_note = Text(text="", position=(0.29, -0.45), scale=0.7,
                 color=color.white, enabled=False)
race_close = Button(text="Close", parent=camera.ui, color=BTN_COLOR, highlight_color=BTN_HI,
                    scale=(0.08, 0.03), position=(0.83, -0.25), enabled=False)

def hide_race_panel():
    race_panel.enabled = False
    race_title.enabled = False
    race_note.enabled = False
    race_close.enabled = False
    for row in race_cells:
        for t in row:
            t.enabled = False

race_close.on_click = hide_race_panel

# ---- برچسب منوی محیط ----
env_label = Text(text="Environment:", position=(0.50, 0.365), scale=0.8, color=LABEL_COLOR)

# =====================================================
#                  جدول و اندازه‌گیری
# =====================================================
RESULTS = {}
TIMING_RUNS = 20
table_lam = None

def set_table_title():
    if table_lam is None:
        cmp_title.text = "Comparison"
    else:
        cmp_title.text = f"Comparison   (Risk-A* lambda = {table_lam})"

def refresh_table():
    for name in ALGO_NAMES:
        r = RESULTS.get(name)
        cells = cmp_rows[name]
        if r is None:
            vals = ["-"] * 5
        elif r == "NO PATH":
            vals = ["none", "-", "-", "-", "-"]
        else:
            cost, steps, vis, risk, ms = r
            vals = [str(cost), str(steps), str(vis), f"{risk:.1f}", f"{ms:.3f}"]
        for c in range(5):
            cells[c + 1].text = vals[c]
    set_table_title()

def clear_table():
    global table_lam
    RESULTS.clear()
    table_lam = None
    refresh_table()

def run_algo(name):
    """الگوریتم را یک بار اجرا می‌کند (برای همه چهار الگوریتم)."""
    w = weights_dict()
    if name == "Risk-A*":
        return risk_astar(START, GOAL, OBSTACLES, GRID_SIZE, w,
                          risky_walls=UNSTABLE, lam=lam_slider.value)
    return ALGORITHMS[name](START, GOAL, OBSTACLES, GRID_SIZE, w)

def describe(path):
    """(هزینه پایه با گل‌ولای، تعداد گام، ریسک مسیر) یا None"""
    if not path:
        return None
    steps = len(path) - 1
    cost = sum(MUD_COST if c in MUD else 1 for c in path[1:])
    risk = path_risk(path, get_risk_map())
    return cost, steps, risk

def measure(name):
    global table_lam
    first = run_algo(name)
    d = describe(first["path"])
    if d is None:
        RESULTS[name] = "NO PATH"
        return first
    total = 0.0
    for _ in range(TIMING_RUNS):
        total += run_algo(name)["time"]
    cost, steps, risk = d
    RESULTS[name] = (cost, steps, len(first["visited"]), risk,
                     total / TIMING_RUNS * 1000)
    if name == "Risk-A*":
        table_lam = lam_slider.value
    return first

refresh_table()
# =====================================================
#                    کنترل اجرا
# =====================================================
STEP_TIME = 0.25
SEARCH_TIME = 0.015

run_id = 0
dots = {}
race_robots = []
race_dots = []

def get_speed():
    return max(0.25, speed_slider.value)

def clear_dots():
    for lst in dots.values():
        for d in lst:
            destroy(d)
    dots.clear()

def clear_race():
    for r in race_robots:
        destroy(r)
    race_robots.clear()
    for d in race_dots:
        destroy(d)
    race_dots.clear()
    hide_race_panel()
    robot.enabled = True

def reset_scene():
    for cell, tile in tiles.items():
        tile.color = base_color(cell)
        tile.scale_y = 0.2
    robot.position = (START[0], 0.1, START[1])
    robot.rotation_y = 0
    clear_dots()
    clear_race()

def stop_run():
    global run_id
    run_id += 1
    reset_scene()

def mark_visited(cell, rid):
    if rid != run_id:
        return
    if cell != START and cell != GOAL:
        tiles[cell].color = COLOR_MUD_VISITED if cell in MUD else COLOR_VISITED
        tiles[cell].scale_y = 0.4
        tiles[cell].animate_scale_y(0.2, duration=0.4)

def mark_path(cell, rid):
    if rid != run_id:
        return
    if cell != START and cell != GOAL:
        tiles[cell].color = COLOR_PATH

def show_dots(path, rid):
    if rid != run_id:
        return
    for i in range(1, len(path)):
        px, pz = path[i - 1]
        x, z = path[i]
        lst = []
        for k in range(3):
            t = k / 3.0
            d = Entity(model='sphere', color=COLOR_DOT,
                       position=(px + (x - px) * t, 0.18, pz + (z - pz) * t),
                       scale=0.12)
            lst.append(d)
        dots[i] = lst

def face_direction(ent, px, pz, x, z):
    if x > px:
        ent.rotation_y = 90
    elif x < px:
        ent.rotation_y = -90
    elif z > pz:
        ent.rotation_y = 0
    elif z < pz:
        ent.rotation_y = 180

def move_step(path, i, rid, step_time):
    if rid != run_id or i >= len(path):
        return
    px, pz = path[i - 1]
    x, z = path[i]
    face_direction(robot, px, pz, x, z)

    this_time = step_time * (2.0 if (x, z) in MUD else 1.0)
    robot.animate_position((x, 0.1, z), duration=this_time, curve=curve.linear)

    def after_step():
        if rid != run_id:
            return
        mark_path(path[i], rid)
        if i in dots:
            for d in dots[i]:
                destroy(d)
            del dots[i]
        if i == len(path) - 1:
            info_text.text += "   |   GOAL REACHED"
        move_step(path, i + 1, rid, step_time)

    invoke(after_step, delay=this_time)

def run_algorithm(name):
    global run_id
    run_id += 1
    rid = run_id
    reset_scene()

    speed = get_speed()
    step_time = STEP_TIME / speed
    search_time = SEARCH_TIME / speed

    res = measure(name)
    refresh_table()

    if res["path"]:
        cost, steps, vis, risk, ms = RESULTS[name]
        lam_part = f" (lam {lam_slider.value})" if name == "Risk-A*" else ""
        info_text.text = (f"{name}{lam_part}  |  cost: {cost}  |  steps: {steps}  |  "
                          f"risk: {risk:.1f}  |  visited: {vis}  |  {ms:.3f} ms")
    else:
        info_text.text = f"{name}  |  NO PATH  |  visited: {len(res['visited'])}"
        for i, cell in enumerate(res["visited"]):
            invoke(mark_visited, cell, rid, delay=i * search_time)
        return

    for i, cell in enumerate(res["visited"]):
        invoke(mark_visited, cell, rid, delay=i * search_time)
    search_duration = len(res["visited"]) * search_time

    invoke(show_dots, res["path"], rid, delay=search_duration + 0.2)
    invoke(move_step, res["path"], 1, rid, step_time, delay=search_duration + 1.0)

def run_selected():
    run_algorithm(selected_algo)

# =====================================================
#                    حالت مسابقه
# =====================================================
race_finish = {}
race_info = {}     # نام -> (هزینه، ریسک)
race_start_time = 0.0

def race_step(name, rob, path, i, rid, step_time):
    if rid != run_id:
        return
    if i >= len(path):
        race_finish[name] = time.time() - race_start_time
        show_race_board()
        return
    px, pz = path[i - 1]
    x, z = path[i]
    face_direction(rob, px, pz, x, z)
    this_time = step_time * (2.0 if (x, z) in MUD else 1.0)
    rob.animate_position((x, 0.1, z), duration=this_time, curve=curve.linear)
    invoke(race_step, name, rob, path, i + 1, rid, step_time, delay=this_time)

def show_race_board():
    done = sorted(race_finish.items(), key=lambda kv: kv[1])
    race_panel.enabled = True
    race_title.enabled = True
    race_close.enabled = True
    race_note.enabled = True
    for i, row in enumerate(race_cells):
        if i < len(done):
            name, secs = done[i]
            cost, risk = race_info[name]
            row[0].text = f"{i + 1}. {name}"
            row[1].text = f"cost {cost}"
            row[2].text = f"risk {risk:.1f}"
            row[3].text = f"{secs:.2f} s"
            for t in row:
                t.color = LIGHT_COLORS[name]
                t.enabled = True
        else:
            for t in row:
                t.enabled = False

    if len(done) == len(race_info):
        costs = {v[0] for v in race_info.values()}
        safest = min(race_info.items(), key=lambda kv: kv[1][1])[0]
        if len(costs) == 1:
            c = next(iter(costs))
            race_note.text = f"TIE in cost ({c}). Safest path: {safest}"
            info_text.text = f"Race finished  |  TIE in cost  |  safest: {safest}"
        else:
            race_note.text = f"Fastest: {done[0][0]}.  Safest path: {safest}"
            info_text.text = f"Race finished  |  fastest: {done[0][0]}  |  safest: {safest}"
    else:
        race_note.text = "Racing..."

def run_race():
    global run_id, race_start_time
    run_id += 1
    rid = run_id
    reset_scene()
    race_finish.clear()
    race_info.clear()

    speed = get_speed()
    step_time = STEP_TIME / speed

    robot.enabled = False

    offsets = {"BFS": -0.24, "Dijkstra": -0.08, "A*": 0.08, "Risk-A*": 0.24}
    paths = {}
    robots_by_name = {}

    for name in ALGO_NAMES:
        res = run_algo(name)
        d = describe(res["path"])
        if d is None:
            continue
        race_info[name] = (d[0], d[2])
        paths[name] = res["path"]
        rob, root, lid = make_robot(RACE_COLORS[name], START)
        race_robots.append(rob)
        robots_by_name[name] = rob

        for i in range(1, len(res["path"])):
            px, pz = res["path"][i - 1]
            x, z = res["path"][i]
            dd = Entity(model='sphere', color=RACE_COLORS[name],
                        position=((px + x) / 2 + offsets[name] * 0.5, 0.2,
                                  (pz + z) / 2 + offsets[name] * 0.5),
                        scale=0.12)
            race_dots.append(dd)

    if not paths:
        robot.enabled = True
        info_text.text = "Race: NO PATH"
        return

    info_text.text = "Race: BFS blue | Dijkstra green | A* orange | Risk-A* purple"
    race_start_time = time.time()

    for name in paths:
        invoke(race_step, name, robots_by_name[name], paths[name], 1, rid,
               step_time, delay=0.5)

btn_race.on_click = run_race

# =====================================================
#                    سایر دکمه‌ها
# =====================================================
def run_all_tests():
    stop_run()
    for name in ALGO_NAMES:
        measure(name)
    refresh_table()
    info_text.text = (f"Run all done  |  walls: {len(OBSTACLES)}  |  "
                      f"unstable: {len(UNSTABLE)}  |  mud: {len(MUD)}")

def export_csv():
    if not RESULTS:
        info_text.text = "Table is empty: press Run all first"
        return
    folder = os.path.dirname(os.path.abspath(file))
    fname = datetime.now().strftime("results_%Y-%m-%d_%H-%M-%S.csv")
    path = os.path.join(folder, fname)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write("algorithm,cost,steps,visited,risk,avg_time_ms,lambda,"
                    "walls,unstable,mud,grid\n")
            for name in ALGO_NAMES:
                r = RESULTS.get(name)
                if r is None:
                    continue
                lam_val = table_lam if name == "Risk-A*" else ""
                tail = f"{len(OBSTACLES)},{len(UNSTABLE)},{len(MUD)},{GRID_SIZE}"
                if r == "NO PATH":
                    f.write(f"{name},NO_PATH,,,,,{lam_val},{tail}\n")
                else:
                    f.write(f"{name},{r[0]},{r[1]},{r[2]},{r[3]:.4f},{r[4]:.6f},"
                            f"{lam_val},{tail}\n")
        info_text.text = f"Saved {fname}"
    except OSError as e:
        info_text.text = f"Could not save CSV: {e}"

def toggle_risk():
    global show_risk
    show_risk = not show_risk
    btn_risk.color = BTN_ACTIVE if show_risk else BTN_COLOR
    stop_run()

btn_run.on_click = run_selected
btn_stop.on_click = lambda: (stop_run(), setattr(info_text, 'text', "Stopped"))
btn_reset.on_click = lambda: (stop_run(), setattr(info_text, 'text', "Scene reset"))
btn_all.on_click = run_all_tests
btn_csv.on_click = export_csv
btn_risk.on_click = toggle_risk

# =====================================================
#                    ویرایش محیط
# =====================================================
def paint_cell(cell):
    if cell == START or cell == GOAL:
        return
    changed = False
    if current_tool == "wall":
        if cell not in OBSTACLES or cell in UNSTABLE:
            UNSTABLE.discard(cell)
            MUD.discard(cell)
            OBSTACLES.add(cell)
            remove_wall_entity(cell)
            add_wall_entity(cell)
            changed = True
    elif current_tool == "unstable":
        if cell not in UNSTABLE:
            OBSTACLES.add(cell)
            UNSTABLE.add(cell)
            MUD.discard(cell)
            remove_wall_entity(cell)
            add_wall_entity(cell)
            changed = True
    elif current_tool == "mud":
        if cell not in MUD or cell in OBSTACLES:
            if cell in OBSTACLES:
                OBSTACLES.discard(cell)
                UNSTABLE.discard(cell)
                remove_wall_entity(cell)
            MUD.add(cell)
            changed = True
    elif current_tool == "erase":
        if cell in OBSTACLES:
            OBSTACLES.discard(cell)
            UNSTABLE.discard(cell)
            remove_wall_entity(cell)
            changed = True
        if cell in MUD:
            MUD.discard(cell)
            changed = True
    if changed:
        invalidate_risk()
        stop_run()
        clear_table()
        info_text.text = (f"Walls: {len(OBSTACLES)}  |  unstable: {len(UNSTABLE)}  |  "
                          f"mud: {len(MUD)}")

def set_environment(new_obstacles, new_unstable, new_mud):
    OBSTACLES.clear()
    OBSTACLES.update(new_obstacles)
    OBSTACLES.discard(START)
    OBSTACLES.discard(GOAL)
    UNSTABLE.clear()
    UNSTABLE.update(c for c in new_unstable if c in OBSTACLES)
    MUD.clear()
    MUD.update(c for c in new_mud if c not in OBSTACLES and c not in (START, GOAL))
    invalidate_risk()
    rebuild_walls()
    stop_run()
    clear_table()
    info_text.text = (f"Walls: {len(OBSTACLES)}  |  unstable: {len(UNSTABLE)}  |  "
                      f"mud: {len(MUD)}")

def random_environment():
    for _ in range(200):
        walls = set()
        unstable = set()
        mud = set()
        for x in range(GRID_SIZE):
            for z in range(GRID_SIZE):
                if (x, z) in (START, GOAL):
                    continue
                r = random.random()
                if r < 0.25:
                    walls.add((x, z))
                    if random.random() < 0.4:
                        unstable.add((x, z))
                elif r < 0.37:
                    mud.add((x, z))
        if bfs(START, GOAL, walls, GRID_SIZE)["path"]:
            return walls, unstable, mud
    return set(), set(), set()

def env_default():
    set_environment(DEFAULT_OBSTACLES, DEFAULT_UNSTABLE, set())

def env_random():
    w, u, m = random_environment()
    set_environment(w, u, m)

def env_clear():
    set_environment(set(), set(), set())

env_menu = DropdownMenu('Environment', buttons=(
    DropdownMenuButton('Default maze', on_click=env_default),
    DropdownMenuButton('Random maze', on_click=env_random),
    DropdownMenuButton('Clear all', on_click=env_clear),
), position=(0.62, 0.375), parent=camera.ui)

# ---------- ورودی‌ها ----------
dragging = False
drag_mode = "add"
last_painted = None

def cell_under_mouse():
    hit = mouse.hovered_entity
    if hit is None:
        return None
    x = int(round(hit.x))
    z = int(round(hit.z))
    if (x, z) in tiles and tiles[(x, z)] is hit:
        return (x, z)
    return None

def input(key):
    global cam_dist, cam_yaw, cam_pitch, cam_target
    global dragging, last_painted, drag_mode
    if in_intro:
        return

    if key == 'left mouse down':
        cell = cell_under_mouse()
        if cell is not None:
            dragging = True
            last_painted = cell
            drag_mode = "remove" if has_tool_item(cell) else "add"
            paint_cell(cell, drag_mode)
    elif key == 'left mouse up':
        dragging = False
        last_painted = None
    elif key == '1':
        select_algo("BFS")
    elif key == '2':
        select_algo("Dijkstra")
    elif key == '3':
        select_algo("A*")
    elif key == '4':
        select_algo("Risk-A*")
    elif key == 'space':
        run_selected()
    elif key == 'scroll up':
        cam_dist = max(5.0, cam_dist - 1.5)
        update_camera()
    elif key == 'scroll down':
        cam_dist = min(60.0, cam_dist + 1.5)
        update_camera()
    elif key == 'c':
        cam_yaw, cam_pitch, cam_dist, cam_target = (
            DEFAULT_CAM[0], DEFAULT_CAM[1], DEFAULT_CAM[2],
            Vec3(DEFAULT_CAM[3].x, DEFAULT_CAM[3].y, DEFAULT_CAM[3].z))
        update_camera()
def has_tool_item(cell):
    """آیا روی این خانه همان چیزی هست که ابزار فعلی می‌سازد؟"""
    if current_tool == "wall":
        return cell in OBSTACLES and cell not in UNSTABLE
    if current_tool == "unstable":
        return cell in UNSTABLE
    if current_tool == "mud":
        return cell in MUD
    return False

def paint_cell(cell, mode):
    if cell == START or cell == GOAL:
        return
    changed = False
    if mode == "remove":
        if has_tool_item(cell):
            OBSTACLES.discard(cell)
            UNSTABLE.discard(cell)
            MUD.discard(cell)
            remove_wall_entity(cell)
            changed = True
    else:
        if not has_tool_item(cell):
            if current_tool == "wall":
                UNSTABLE.discard(cell)
                MUD.discard(cell)
                OBSTACLES.add(cell)
                remove_wall_entity(cell)
                add_wall_entity(cell)
            elif current_tool == "unstable":
                OBSTACLES.add(cell)
                UNSTABLE.add(cell)
                MUD.discard(cell)
                remove_wall_entity(cell)
                add_wall_entity(cell)
            elif current_tool == "mud":
                if cell in OBSTACLES:
                    OBSTACLES.discard(cell)
                    UNSTABLE.discard(cell)
                    remove_wall_entity(cell)
                MUD.add(cell)
            changed = True
    if changed:
        invalidate_risk()
        stop_run()
        clear_table()
        info_text.text = (f"Walls: {len(OBSTACLES)}  |  unstable: {len(UNSTABLE)}  |  "
                          f"mud: {len(MUD)}")
        # ---------- آوار روی خانه‌های گل و لای ----------
RUBBLE_SCALE = 0.17
R_CONCRETE = color.hsv(28, 0.15, 0.50)
rubble_entities = {}

def make_rubble(cell):
    rnd = random.Random(cell[0] * 100 + cell[1])
    s = RUBBLE_SCALE * rnd.uniform(0.85, 1.2)
    pivot = Entity(position=(cell[0], 0.1, cell[1]), rotation_y=rnd.uniform(0, 360))
    m = Entity(parent=pivot, model='rubble.glb', scale=s, x=0.3136 * s)
    cube = m.model.find('**/Cube')
    if not cube.is_empty():
        cube.remove_node()
    for n in m.model.find_all_matches('**/heap_medium_mesh'):
        n.set_color_scale(R_CONCRETE)
    m.shader = basic_lighting_shader
    return pivot

def sync_rubble():
    for cell in list(rubble_entities.keys()):
        if cell not in MUD:
            destroy(rubble_entities.pop(cell))
    for cell in list(MUD):
        if cell not in rubble_entities:
            rubble_entities[cell] = make_rubble(cell)

# ---------- حلقه به‌روزرسانی ----------
def update():
    global cam_yaw, cam_pitch, cam_target, last_painted
    if in_intro:
        cam_yaw += 6 * time.dt
        update_camera()

    if dragging and held_keys['left mouse']:
        cell = cell_under_mouse()
        if cell is not None and cell != last_painted:
            last_painted = cell
            paint_cell(cell, drag_mode)

    if held_keys['right mouse']:
        cam_yaw += mouse.velocity[0] * 150
        cam_pitch = clamp(cam_pitch - mouse.velocity[1] * 100, 10, 88)
        update_camera()

    if held_keys['middle mouse']:
        yaw = math.radians(cam_yaw)
        right = Vec3(math.cos(yaw), 0, math.sin(yaw))
        forward = Vec3(-math.sin(yaw), 0, math.cos(yaw))
        cam_target -= right * mouse.velocity[0] * cam_dist * 1.2
        cam_target -= forward * mouse.velocity[1] * cam_dist * 1.2
        update_camera()

    t = time.time()
    goal_marker.y = 0.12 * math.sin(t * 2)
    goal_marker.rotation_y += 40 * time.dt
    lidar.rotation_y += 200 * time.dt
    model_root.y = math.sin(t * 3) * 0.015
    sync_rubble()
    animate_legs(robot)
    for rr in race_robots:
        animate_legs(rr)
        
    # سقف دیوارهای ناپایدار چشمک می‌زند
    glow = 0.8 + 0.2 * math.sin(t * 4)
    for cell in UNSTABLE:
        ent = wall_entities.get(cell)
        if ent:
            ent[1].color = color.hsv(35, 0.9, glow)
# =====================================================
#                    صفحه آغاز و راهنما
# =====================================================
btn_help = Button(text="Help", parent=camera.ui, color=BTN_COLOR, highlight_color=BTN_HI,
                  scale=(0.09, 0.035), position=(0.46, 0.375))

# همه اجزای صفحه اصلی را یادداشت می‌کنیم (دکمه خروج Ursina بماند)
_exit_btn = getattr(window, 'exit_button', None)
MAIN_UI = [e for e in camera.ui.children if e is not _exit_btn]
saved_ui = []
in_intro = False

PAGES = [
    ("What is this?", "\n".join([
        "This is a 3D simulator for robot path planning.",
        "A rescue robot must travel from the START pad to the GOAL pin",
        "inside a collapsed building.",
        "",
        "Gray walls are obstacles. Mud is slow ground (cost x5).",
        "Orange walls are UNSTABLE: the closer the robot passes,",
        "the higher the risk.",
        "",
        "The project compares four algorithms on the same map:",
        "BFS, Dijkstra, A*, and our own Risk-Aware A* (Risk-A*).",
    ])),
    ("How to use", "\n".join([
        "1. Pick an algorithm at the top, then press Run.",
        "2. Press Race to run all four robots at the same time.",
        "3. Build your own map with the Tools panel on the left:",
        "    click a cell to add, click again to remove, drag to paint.",
        "4. Environment menu: default maze, random maze, clear all.",
        "5. Speed slider changes the animation speed.",
        "6. Lambda slider sets how much Risk-A* fears unstable walls.",
        "7. Risk map shows the danger zones around orange walls.",
        "8. Run all fills the table. Save CSV exports it for the report.",
    ])),
    ("Camera and algorithms", "\n".join([
        "Camera: right mouse = rotate, middle mouse = pan,",
        "wheel = zoom, C = reset. Keys 1-4 pick an algorithm, Space runs.",
        "",
        "BFS: fewest steps, but ignores mud and risk.",
        "Dijkstra: lowest real cost (mud included).",
        "A*: like Dijkstra, guided by distance to the goal.",
        "Risk-A*: A* with cost = base cost + lambda x risk.",
        "    lambda 0 behaves exactly like A*.",
        "    A bigger lambda gives a safer but longer path.",
    ])),
]

intro_items = []

def _intro(e):
    intro_items.append(e)
    return e

intro_bg = _intro(Entity(parent=camera.ui, model='quad',
                         color=color.hsv(225, 0.7, 0.10, 0.92),
                         scale=(1.5, 0.88), position=(0, -0.02), z=1))
intro_bar = _intro(Entity(parent=camera.ui, model='quad',
                          color=color.hsv(290, 0.75, 0.95),
                          scale=(1.5, 0.012), position=(0, 0.42), z=0.5))
intro_title = _intro(Text(text="RESCUE ROBOT PATH PLANNER", origin=(0, 0),
                          position=(0, 0.35), scale=2.2,
                          color=color.hsv(190, 0.5, 1.0)))
intro_sub = _intro(Text(text="BFS  |  Dijkstra  |  A*  |  Risk-Aware A*", origin=(0, 0),
                        position=(0, 0.29), scale=1.1,
                        color=color.hsv(290, 0.4, 1.0)))
intro_heading = _intro(Text(text="", position=(-0.68, 0.22), scale=1.5,
                            color=color.hsv(50, 0.6, 1.0)))
intro_body = _intro(Text(text="", position=(-0.68, 0.16), scale=1.0,
                         color=color.white))
intro_counter = _intro(Text(text="", origin=(0, 0), position=(0, -0.30), scale=0.9,
                            color=color.hsv(190, 0.3, 1.0)))

intro_page = 0

def show_page(i):
    global intro_page
    intro_page = i % len(PAGES)
    heading, body = PAGES[intro_page]
    intro_heading.text = heading
    intro_body.text = body
    intro_counter.text = f"{intro_page + 1} / {len(PAGES)}"

def enter_intro():
    global in_intro, saved_ui
    stop_run()
    saved_ui = [e for e in MAIN_UI if e.enabled]
    for e in saved_ui:
        e.enabled = False
    for e in intro_items:
        e.enabled = True
    in_intro = True
    show_page(0)

def leave_intro():
    global in_intro, cam_yaw, cam_pitch, cam_dist, cam_target
    for e in intro_items:
        e.enabled = False
    for e in saved_ui:
        e.enabled = True
    in_intro = False
    cam_yaw, cam_pitch, cam_dist = DEFAULT_CAM[0], DEFAULT_CAM[1], DEFAULT_CAM[2]
    cam_target = Vec3(DEFAULT_CAM[3].x, DEFAULT_CAM[3].y, DEFAULT_CAM[3].z)
    update_camera()
    info_text.text = "Select an algorithm and press Run, or press Race"

btn_back = _intro(Button(text="Back", parent=camera.ui, color=BTN_COLOR,
                         highlight_color=BTN_HI, scale=(0.14, 0.045),
                         position=(-0.35, -0.37)))
btn_next = _intro(Button(text="Next", parent=camera.ui, color=BTN_COLOR,
                         highlight_color=BTN_HI, scale=(0.14, 0.045),
                         position=(0.35, -0.37)))
btn_start = _intro(Button(text="START", parent=camera.ui,
                          color=color.hsv(130, 0.7, 0.6),
                          highlight_color=color.hsv(130, 0.7, 0.9),
                          scale=(0.30, 0.06), position=(0, -0.37)))

btn_back.on_click = lambda: show_page(intro_page - 1)
btn_next.on_click = lambda: show_page(intro_page + 1)
btn_start.on_click = leave_intro
btn_help.on_click = enter_intro

enter_intro()

app.run()
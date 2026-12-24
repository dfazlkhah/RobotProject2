from ursina import *

app = Ursina()
window.color = color.hsv(28, 0.18, 0.30)
window.fps_counter.enabled = False
window.entity_counter.enabled = False
window.collider_counter.enabled = False

def show(name, x, view_scale):
    e = Entity(model=name, position=(x, 0, 0), scale=view_scale)
    print("=====", name)
    e.model.ls()
    cube = e.model.find('**/Cube')
    if not cube.is_empty():
        cube.remove_node()
        print("removed the extra Cube")
    lo, hi = e.model.get_tight_bounds()
    print("size:", hi - lo)
    return e
robot = show('robot.glb', -3, 3)
rubble = show('rubble.glb', 3, 0.5)

from panda3d.core import ColorScaleAttrib, MaterialAttrib

WHITE = color.hsv(0, 0, 0.95)
BLACK = color.hsv(0, 0, 0.10)
DARK = color.hsv(220, 0.3, 0.22)
TEAL = color.hsv(165, 0.8, 0.75)
CYAN = color.hsv(185, 0.5, 0.95)
CONCRETE = color.hsv(28, 0.15, 0.50)

def tint(e, pattern, col):
    for n in e.model.find_all_matches(pattern):
        n.set_color_scale(col)

def tint_by_material(e, table):
    found = set()
    for n in e.model.find_all_matches('**/+GeomNode'):
        gn = n.node()
        for i in range(gn.get_num_geoms()):
            st = gn.get_geom_state(i)
            attr = st.get_attrib(MaterialAttrib.get_class_slot())
            if attr is None or attr.get_material() is None:
                continue
            name = attr.get_material().get_name()
            found.add(name)
            if name in table:
                gn.set_geom_state(i, st.set_attrib(ColorScaleAttrib.make(table[name])))
    print("materials found:", found)

# ربات: بدنه و سر سفید، موتورهای مفصل مشکی، ساق‌ها تیره
tint(robot, '**/hip_*_mesh', BLACK)
tint(robot, '**/shin_*_mesh', DARK)
tint_by_material(robot, {
    'glass': BLACK,
    'lens': BLACK,
    'lidar_emissive': TEAL,
    'status_emissive': CYAN,
})

# آوار: بتن خاکی
tint(rubble, '**/heap_medium_mesh', CONCRETE)

# با کلید L نورپردازی را روشن و خاموش کن
from ursina.shaders import basic_lighting_shader, unlit_shader
lit = False
def input(key):
    global lit
    if key == 'l':
        lit = not lit
        for e in (robot, rubble):
            e.shader = basic_lighting_shader if lit else unlit_shader
        print("lighting:", lit)

EditorCamera()
app.run()
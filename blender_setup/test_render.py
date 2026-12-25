import bpy
import os

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

scene = bpy.context.scene

# Configure TikTok 9:16 vertical format (1080x1920 @ 30fps)
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = 50  # 540x960 for fast verification test
scene.render.fps = 30
scene.render.image_settings.file_format = 'PNG'

# Use EEVEE Next / EEVEE for fast rendering
for engine in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE', 'CYCLES'):
    try:
        scene.render.engine = engine
        break
    except Exception:
        continue

# Add Camera
bpy.ops.object.camera_add(location=(0, -6, 2), rotation=(1.3, 0, 0))
camera = bpy.context.active_object
scene.camera = camera

# Add Sun Light
bpy.ops.object.light_add(type='SUN', location=(4, -4, 6))
light = bpy.context.active_object
light.data.energy = 3.0

# Add a simple test mesh (stylized cube)
bpy.ops.mesh.primitive_cube_add(size=1.5, location=(0, 0, 0.75))
cube = bpy.context.active_object
mat = bpy.data.materials.new(name="GoldAccent")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.85, 0.65, 0.15, 1.0)
cube.data.materials.append(mat)

# Render test frame
out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
os.makedirs(out_dir, exist_ok=True)
out_path = os.path.join(out_dir, "test_frame.png")
scene.render.filepath = out_path
bpy.ops.render.render(write_still=True)

print(f"SUCCESS: Rendered {out_path} using engine={scene.render.engine}")

"""
Blender 5.1 Headless 2.5D Dark Diorama Renderer (ref2 / @surutsejenak style — v2 Overhaul)
- 8 distinct cinematic camera angles (close-up, low-angle, orbit, over-shoulder, high-angle, duality, dolly, pull-back)
- Animated 2.5D characters, props, sweeping spotlights, and pop-in kinetic typography
- Mood lighting palettes: 'mystery' (amber/dark), 'danger' (crimson/dark), 'forensic' (cold blue/dark)
"""

import bpy
import sys
import os
import json
import math
import argparse


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser()
    parser.add_argument("--storyboard", required=True)
    parser.add_argument("--scene", type=int, default=-1)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--still", action="store_true")
    return parser.parse_args(argv)


def make_material(name, color, roughness=0.7, emission_color=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        if emission_color and emission_strength > 0:
            bsdf.inputs["Emission Color"].default_value = (*emission_color, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def add_box(name, location, scale, material, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(material)
    return obj


def add_silhouette_figure(name, x, y, z, scale=1.0, body_mat=None, accent_mat=None, slide_from=None, total_frames=60):
    parent = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(parent)
    parent.location = (x, y, z)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.78 * scale))
    torso = bpy.context.active_object
    torso.scale = (0.48 * scale, 0.08 * scale, 0.68 * scale)
    torso.data.materials.append(body_mat)
    torso.parent = parent

    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.25 * scale, depth=0.08 * scale,
                                        location=(0, 0, 1.35 * scale), rotation=(math.pi / 2, 0, 0))
    head = bpy.context.active_object
    head.data.materials.append(body_mat)
    head.parent = parent

    if accent_mat:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.01, 1.56 * scale))
        peci = bpy.context.active_object
        peci.scale = (0.42 * scale, 0.10 * scale, 0.16 * scale)
        peci.data.materials.append(accent_mat)
        peci.parent = parent

    for side in (-0.12, 0.12):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * scale, 0, 0.22 * scale))
        leg = bpy.context.active_object
        leg.scale = (0.14 * scale, 0.08 * scale, 0.45 * scale)
        leg.data.materials.append(body_mat)
        leg.parent = parent

    # Animate entrance + subtle documentary bob
    if slide_from:
        parent.location = slide_from
        parent.keyframe_insert(data_path="location", frame=1)
        parent.location = (x, y, z)
        parent.keyframe_insert(data_path="location", frame=min(18, total_frames))
    else:
        parent.keyframe_insert(data_path="location", frame=1)
    parent.location = (x, y, z + 0.06)
    parent.keyframe_insert(data_path="location", frame=max(2, total_frames // 2))
    parent.location = (x, y, z)
    parent.keyframe_insert(data_path="location", frame=total_frames)
    return parent


def add_historical_prop(prop_type, mat_stone, mat_gold, mat_wood, mat_red, mat_blue):
    if prop_type == "dual_graves":
        # Two contrasting graves (Jawa vs Sumatera)
        for gx, label in ((-1.15, "Jawa"), (1.15, "Sumbar")):
            add_box(f"GraveBase_{label}", (gx, 0.7, 0.12), (1.1, 0.55, 0.24), mat_stone)
            add_box(f"NisanL_{label}", (gx - 0.28, 0.7, 0.52), (0.15, 0.10, 0.60), mat_stone)
            add_box(f"NisanR_{label}", (gx + 0.28, 0.7, 0.52), (0.15, 0.10, 0.60), mat_stone)
        add_box("GoldPlaqueJawa", (-1.15, 0.41, 0.15), (0.42, 0.04, 0.12), mat_gold)
        add_box("RedMarkSumbar", (1.15, 0.41, 0.15), (0.42, 0.04, 0.12), mat_red)
    elif prop_type == "tombstone":
        add_box("GraveBase", (0, 0.7, 0.14), (1.35, 0.65, 0.28), mat_stone)
        add_box("NisanLeft", (-0.35, 0.7, 0.58), (0.18, 0.12, 0.68), mat_stone)
        add_box("NisanRight", (0.35, 0.7, 0.58), (0.18, 0.12, 0.68), mat_stone)
        add_box("GoldPlaque", (0, 0.36, 0.16), (0.48, 0.04, 0.12), mat_gold)
    elif prop_type == "forensic":
        # Forensic evidence table + glowing folder + magnifying marker
        add_box("ForensicTable", (0, 0.7, 0.42), (1.8, 0.8, 0.08), mat_stone)
        add_box("Dossier", (-0.25, 0.65, 0.50), (0.55, 0.42, 0.06), mat_gold, rotation=(0, 0, 0.12))
        add_box("EvidenceMarker", (0.38, 0.65, 0.56), (0.20, 0.18, 0.20), mat_blue, rotation=(0, 0, -0.2))
    elif prop_type == "military":
        # Barricade / dramatic red warning pillars
        add_box("Barricade1", (-0.8, 0.8, 0.45), (1.2, 0.15, 0.18), mat_red, rotation=(0, 0.2, 0))
        add_box("Barricade2", (0.8, 0.8, 0.45), (1.2, 0.15, 0.18), mat_red, rotation=(0, -0.2, 0))
        add_box("RedBeacon", (0, 0.9, 1.35), (0.35, 0.10, 0.35), mat_red)
    elif prop_type == "medal":
        # National Hero Golden Star / Pedestal
        add_box("HeroPedestal", (0, 0.8, 0.45), (0.85, 0.55, 0.90), mat_stone)
        add_box("HeroStar", (0, 0.75, 1.25), (0.52, 0.10, 0.52), mat_gold, rotation=(0, math.pi / 4, 0))
    else:
        add_box("Pedestal", (0, 0.8, 0.45), (0.8, 0.5, 0.9), mat_stone)
        add_box("ArchiveEmblem", (0, 0.8, 1.1), (0.45, 0.08, 0.45), mat_gold)


def add_3d_text(name, text, location, size, material, total_frames=60):
    bpy.ops.object.text_add(location=location, rotation=(math.pi / 2, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.data.body = text
    obj.data.size = size
    obj.data.align_x = 'CENTER'
    obj.data.align_y = 'CENTER'
    obj.data.extrude = 0.015
    obj.data.materials.append(material)

    # Kinetic pop-in animation
    obj.scale = (0.01, 0.01, 0.01)
    obj.keyframe_insert(data_path="scale", frame=1)
    obj.scale = (1.0, 1.0, 1.0)
    obj.keyframe_insert(data_path="scale", frame=min(10, total_frames))
    return obj


def setup_camera(scene, shot, total_frames):
    bpy.ops.object.camera_add(location=(0, -6.2, 2.2), rotation=(math.radians(88), 0, 0))
    cam = bpy.context.active_object
    scene.camera = cam

    # Track-to target empty so angled/orbit shots stay locked on the diorama!
    target = bpy.data.objects.new("CamTarget", None)
    bpy.context.collection.objects.link(target)
    target.location = (0, 0.8, 1.85)
    track = cam.constraints.new(type='TRACK_TO')
    track.target = target
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    if shot == "dramatic_closeup":
        cam.data.lens = 58
        target.location = (0, 0.7, 1.65)
        cam.location = (-0.6, -4.6, 1.1)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (0.4, -3.5, 1.5)
        cam.keyframe_insert(data_path="location", frame=total_frames)
    elif shot == "low_angle_hero":
        cam.data.lens = 38
        target.location = (0, 0.8, 2.2)
        cam.location = (0.2, -5.2, 0.55)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (-0.2, -4.1, 0.85)
        cam.keyframe_insert(data_path="location", frame=total_frames)
    elif shot == "orbit_reveal":
        cam.data.lens = 44
        target.location = (0, 0.8, 1.85)
        cam.location = (-2.2, -5.0, 1.8)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (0.0, -4.8, 2.1)
        cam.keyframe_insert(data_path="location", frame=max(2, total_frames // 2))
        cam.location = (2.0, -5.0, 1.8)
        cam.keyframe_insert(data_path="location", frame=total_frames)
    elif shot == "high_angle_forensic":
        cam.data.lens = 45
        target.location = (0, 0.7, 1.45)
        cam.location = (0.8, -4.8, 3.8)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (-0.5, -3.8, 3.1)
        cam.keyframe_insert(data_path="location", frame=total_frames)
    elif shot == "over_shoulder":
        cam.data.lens = 50
        target.location = (0.2, 1.0, 1.9)
        cam.location = (-2.0, -4.4, 1.55)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (-1.1, -3.8, 1.75)
        cam.keyframe_insert(data_path="location", frame=total_frames)
    elif shot == "split_duality":
        cam.data.lens = 40
        target.location = (0, 0.7, 1.9)
        cam.location = (0, -6.5, 2.0)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (0, -5.1, 1.8)
        cam.keyframe_insert(data_path="location", frame=total_frames)
    elif shot == "pull_back_outro":
        cam.data.lens = 42
        target.location = (0, 0.8, 1.9)
        cam.location = (0, -4.0, 1.7)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (0, -6.6, 2.3)
        cam.keyframe_insert(data_path="location", frame=total_frames)
    else:  # dolly_zoom_in
        cam.data.lens = 42
        target.location = (0, 0.8, 1.9)
        cam.location = (0, -6.2, 2.1)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (0, -4.5, 1.9)
        cam.keyframe_insert(data_path="location", frame=total_frames)


def build_scene(scene_data, output_path, preview=False, still=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 50 if preview else 100
    scene.render.fps = 12 if preview else 30

    duration_sec = float(scene_data.get("duration_sec", 6.0))
    total_frames = max(12, int(round(duration_sec * scene.render.fps)))
    scene.frame_start = 1
    scene.frame_end = total_frames

    for engine in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE', 'CYCLES'):
        try:
            scene.render.engine = engine
            break
        except Exception:
            continue

    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 8 if preview else 16

    mood = scene_data.get("mood", "mystery")
    world = bpy.data.worlds.new("DioramaWorld")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg_color = (0.025, 0.008, 0.010, 1.0) if mood == "danger" else (0.008, 0.015, 0.030, 1.0) if mood == "forensic" else (0.012, 0.014, 0.022, 1.0)
        bg.inputs["Color"].default_value = bg_color
        bg.inputs["Strength"].default_value = 0.35

    mat_floor = make_material("Floor", (0.025, 0.03, 0.04), roughness=0.35)
    mat_wall = make_material("BackWall", (0.055, 0.06, 0.075), roughness=0.85)
    mat_pillar = make_material("Pillar", (0.58, 0.52, 0.43), roughness=0.7)
    mat_stone = make_material("Stone", (0.34, 0.32, 0.30), roughness=0.8)
    mat_wood = make_material("Wood", (0.28, 0.16, 0.09), roughness=0.75)
    mat_gold = make_material("AccentGold", (0.90, 0.70, 0.25), roughness=0.3,
                             emission_color=(0.90, 0.68, 0.22), emission_strength=0.6)
    mat_blue = make_material("ForensicBlue", (0.20, 0.65, 0.95), roughness=0.3,
                             emission_color=(0.25, 0.70, 1.0), emission_strength=1.2)
    mat_window_glow = make_material("WindowGlow", (0.95, 0.80, 0.50), roughness=0.2,
                                    emission_color=(1.0, 0.82, 0.48), emission_strength=2.2)
    mat_silhouette = make_material("Silhouette", (0.015, 0.015, 0.02), roughness=0.9)
    mat_fg_tan = make_material("ForegroundCutout", (0.54, 0.45, 0.35), roughness=0.8)
    mat_text_white = make_material("TextWhite", (0.96, 0.96, 0.96), roughness=0.2,
                                   emission_color=(1.0, 1.0, 1.0), emission_strength=1.6)
    mat_text_red = make_material("TextRed", (0.90, 0.12, 0.10), roughness=0.2,
                                 emission_color=(0.98, 0.15, 0.10), emission_strength=2.0)

    # Stage
    add_box("StageFloor", (0, 0, -0.05), (16, 12, 0.1), mat_floor)
    add_box("BackWall", (0, 2.5, 3.0), (14, 0.2, 7.5), mat_wall)
    add_box("PillarLeft", (-1.75, 2.2, 2.0), (0.28, 0.28, 4.4), mat_pillar)
    add_box("PillarRight", (1.75, 2.2, 2.0), (0.28, 0.28, 4.4), mat_pillar)
    add_box("DoorFrame", (0, 2.35, 1.25), (1.7, 0.15, 2.5), mat_silhouette)
    add_box("WindowLeft", (-2.6, 2.35, 1.65), (1.1, 0.06, 1.35), mat_window_glow)
    add_box("WindowRight", (2.6, 2.35, 1.65), (1.1, 0.06, 1.35), mat_window_glow)

    # Centerpiece historical prop
    add_historical_prop(scene_data.get("prop_type", "archive"), mat_stone, mat_gold, mat_wood, mat_text_red, mat_blue)

    # Animated 2.5D cutout figures
    num_figures = scene_data.get("figures", 2)
    if num_figures >= 1:
        add_silhouette_figure("FigBackL", -2.4, 2.15, 0.72, scale=0.72, body_mat=mat_silhouette, total_frames=total_frames)
    if num_figures >= 2:
        add_silhouette_figure("FigMidR", 1.25, 1.25, 0.0, scale=0.92, body_mat=mat_fg_tan, accent_mat=mat_silhouette,
                              slide_from=(2.6, 1.25, 0.0), total_frames=total_frames)
    if num_figures >= 3:
        add_silhouette_figure("FigMidL", -1.25, 1.35, 0.0, scale=0.88, body_mat=mat_fg_tan,
                              slide_from=(-2.6, 1.35, 0.0), total_frames=total_frames)

    # Kinetic 3D Typography (upper third safe zone)
    subheadline = scene_data.get("subheadline", "")
    headline = scene_data.get("headline", "")
    year_badge = scene_data.get("year", "")

    if year_badge:
        add_3d_text("YearBadge", str(year_badge), (0, 0.6, 3.85), 0.26, mat_text_red, total_frames)
    if subheadline:
        add_3d_text("Subheadline", subheadline.upper(), (0, 0.6, 3.45), 0.18, mat_text_white, total_frames)
    if headline:
        h_mat = mat_text_red if scene_data.get("headline_red", False) else mat_text_white
        add_3d_text("Headline", headline.upper(), (0, 0.6, 2.98), 0.40, h_mat, total_frames)
    add_box("RedBar", (0, 0.6, 2.68), (2.0, 0.03, 0.045), mat_text_red)

    # Dynamic Sweeping Spotlight
    bpy.ops.object.light_add(type='SPOT', location=(-0.8, -1.5, 6.0), rotation=(0.42, -0.15, 0))
    spot = bpy.context.active_object
    spot.data.energy = 950.0
    spot.data.spot_size = math.radians(52)
    spot.data.spot_blend = 0.55
    spot.data.color = (1.0, 0.35, 0.30) if mood == "danger" else (0.55, 0.80, 1.0) if mood == "forensic" else (1.0, 0.90, 0.72)
    spot.keyframe_insert(data_path="location", frame=1)
    spot.location = (0.8, -1.5, 6.0)
    spot.keyframe_insert(data_path="location", frame=total_frames)

    bpy.ops.object.light_add(type='AREA', location=(-3.0, -2.0, 2.5), rotation=(1.2, 0, -0.8))
    fill = bpy.context.active_object
    fill.data.energy = 75.0
    fill.data.color = (0.45, 0.60, 0.95)

    # Distinct cinematic camera shot
    setup_camera(scene, scene_data.get("camera_shot", "dolly_zoom_in"), total_frames)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    scene.render.image_settings.file_format = 'PNG'
    if still:
        scene.frame_set(max(1, total_frames // 2))
        scene.render.filepath = output_path
        bpy.ops.render.render(write_still=True)
    else:
        frames_dir = os.path.splitext(output_path)[0] + "_frames"
        os.makedirs(frames_dir, exist_ok=True)
        scene.render.filepath = os.path.join(frames_dir, "frame_")
        bpy.ops.render.render(animation=True)

    print(f"RENDERED: {output_path}")


def main():
    args = parse_args()
    with open(args.storyboard, "r", encoding="utf-8") as f:
        story = json.load(f)

    out_dir = args.output_dir or os.path.join(os.path.dirname(os.path.abspath(args.storyboard)), "output")
    scenes = story.get("scenes", [])
    indices = range(len(scenes)) if args.scene < 0 else [args.scene]

    for idx in indices:
        ext = "png" if args.still else "mp4"
        out_path = os.path.join(out_dir, f"scene_{idx:02d}.{ext}")
        build_scene(scenes[idx], out_path, preview=args.preview, still=args.still)


if __name__ == "__main__":
    main()

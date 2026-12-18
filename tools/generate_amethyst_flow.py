import math
from pathlib import Path

import bpy
from mathutils import Euler, Quaternion, Vector


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets" / "models" / "amethyst-flow.glb"
SOURCE_BLEND = ROOT / "assets" / "models" / "amethyst-flow.blend"
SEGMENTS = 240
SIDES = 16
FRAME_START = 1
FRAME_END = 193
FPS = 24


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for action in bpy.data.actions:
        bpy.data.actions.remove(action)


def set_socket(node, names, value):
    for name in names:
        socket = node.inputs.get(name)
        if socket is not None:
            socket.default_value = value
            return


def make_material(name, color):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    set_socket(shader, ("Base Color",), (*color, 1.0))
    set_socket(shader, ("Metallic",), 0.08)
    set_socket(shader, ("Roughness",), 0.12)
    set_socket(shader, ("IOR",), 1.47)
    set_socket(shader, ("Transmission", "Transmission Weight"), 0.82)
    set_socket(shader, ("Coat Weight", "Clearcoat"), 0.72)
    set_socket(shader, ("Coat Roughness", "Clearcoat Roughness"), 0.08)
    return material


def band_path(index, t):
    phase = (0.31, 1.08, 2.17, 0.62)[index]
    if index == 0:
        point = Vector(
            (
                0.73 * math.cos(t) + 0.22 * math.cos(2 * t + 0.3),
                0.36 * math.sin(2 * t + 0.7) + 0.1 * math.cos(3 * t),
                1.18 * math.sin(t) + 0.12 * math.sin(3 * t + 0.4),
            )
        )
    elif index == 1:
        point = Vector(
            (
                1.18 * math.cos(t + 0.55) + 0.15 * math.sin(3 * t + 0.4),
                0.62 * math.sin(2 * t + 1.2) + 0.14 * math.sin(3 * t),
                0.72 * math.sin(t + 0.55) + 0.18 * math.cos(2 * t + 0.1),
            )
        )
    elif index == 2:
        point = Vector(
            (
                0.93 * math.sin(t + 1.0) + 0.24 * math.cos(2 * t + 0.8),
                0.54 * math.cos(2 * t + 0.35) + 0.17 * math.sin(3 * t + 0.2),
                1.02 * math.cos(t + 0.35) + 0.12 * math.sin(3 * t + 0.4),
            )
        )
    else:
        point = Vector(
            (
                1.24 * math.cos(t + 0.24) + 0.17 * math.sin(2 * t + 1.0),
                -0.56 * math.sin(2 * t + 0.2) + 0.16 * math.cos(3 * t + 0.9),
                0.53 * math.sin(t + 0.24) + 0.2 * math.cos(3 * t + 0.3),
            )
        )

    tilts = (
        (0.15, -0.13, 0.05),
        (-0.38, 0.26, -0.3),
        (0.42, 0.34, 0.5),
        (-0.18, 0.64, -0.42),
    )
    point.rotate(Euler(tilts[index], "XYZ"))
    point.x += (-0.16, 0.12, -0.05, 0.08)[index]
    point.z += (0.02, -0.06, 0.05, -0.02)[index]
    return point, phase


def make_frames(points):
    count = len(points)
    tangents = [
        (points[(i + 1) % count] - points[(i - 1) % count]).normalized()
        for i in range(count)
    ]

    axis = Vector((0, 0, 1))
    if abs(tangents[0].dot(axis)) > 0.92:
        axis = Vector((0, 1, 0))
    normals = [tangents[0].cross(axis).normalized()]

    for i in range(1, count):
        rotation = tangents[i - 1].rotation_difference(tangents[i])
        normal = rotation @ normals[-1]
        normal -= tangents[i] * normal.dot(tangents[i])
        normals.append(normal.normalized())

    closing_rotation = tangents[-1].rotation_difference(tangents[0])
    closing_normal = closing_rotation @ normals[-1]
    twist = math.atan2(
        tangents[0].dot(closing_normal.cross(normals[0])),
        closing_normal.dot(normals[0]),
    )

    binormals = []
    for i in range(count):
        correction = Quaternion(tangents[i], twist * i / count)
        normals[i] = (correction @ normals[i]).normalized()
        binormals.append(tangents[i].cross(normals[i]).normalized())
    return normals, binormals


def flow_offset(t, phase, channel):
    if channel == 0:
        return Vector(
            (
                0.024 * math.sin(2 * t + phase),
                0.022 * math.cos(3 * t - phase),
                0.032 * math.sin(2 * t + phase + 0.7),
            )
        )
    return Vector(
        (
            0.021 * math.cos(3 * t + phase + 0.4),
            0.028 * math.sin(2 * t - phase),
            0.025 * math.cos(3 * t + phase),
        )
    )


def add_flow_animation(obj, phase):
    key_data = obj.data.shape_keys
    key_data.animation_data_create()
    action = bpy.data.actions.new(f"{obj.name}_Flow")
    key_data.animation_data.action = action

    keys = [key_data.key_blocks[name] for name in (
        "flow_a_positive",
        "flow_a_negative",
        "flow_b_positive",
        "flow_b_negative",
    )]

    for frame in range(FRAME_START, FRAME_END + 1):
        angle = math.tau * (frame - FRAME_START) / (FRAME_END - FRAME_START) + phase
        values = (
            0.5 + 0.5 * math.sin(angle),
            0.5 - 0.5 * math.sin(angle),
            0.5 + 0.5 * math.cos(angle),
            0.5 - 0.5 * math.cos(angle),
        )
        for key, value in zip(keys, values):
            key.value = value
            key.keyframe_insert(data_path="value", frame=frame, group="Organic Flow")

    for fcurve in action.fcurves:
        for keyframe in fcurve.keyframe_points:
            keyframe.interpolation = "LINEAR"

    track = key_data.animation_data.nla_tracks.new()
    track.name = action.name
    track.strips.new(action.name, FRAME_START, action)
    key_data.animation_data.action = None


def create_band(index, root, material):
    name = f"Amethyst Band {index + 1}"
    points = []
    phases = []
    for i in range(SEGMENTS):
        point, phase = band_path(index, math.tau * i / SEGMENTS)
        points.append(point)
        phases.append(phase)

    normals, binormals = make_frames(points)
    width_radius = (0.125, 0.112, 0.118, 0.108)[index]
    depth_radius = (0.083, 0.078, 0.08, 0.074)[index]
    vertices = []
    faces = []

    for i, point in enumerate(points):
        for side in range(SIDES):
            angle = math.tau * side / SIDES
            offset = (
                normals[i] * (math.cos(angle) * width_radius)
                + binormals[i] * (math.sin(angle) * depth_radius)
            )
            vertices.append(point + offset)

    for i in range(SEGMENTS):
        next_i = (i + 1) % SEGMENTS
        for side in range(SIDES):
            next_side = (side + 1) % SIDES
            a = i * SIDES + side
            b = next_i * SIDES + side
            c = next_i * SIDES + next_side
            d = i * SIDES + next_side
            faces.append((a, b, d))
            faces.append((b, c, d))

    mesh = bpy.data.meshes.new(f"{name} Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = root
    obj.data.materials.append(material)

    for polygon in mesh.polygons:
        polygon.use_smooth = True

    basis = obj.shape_key_add(name="Basis")
    flow_keys = [
        obj.shape_key_add(name="flow_a_positive"),
        obj.shape_key_add(name="flow_a_negative"),
        obj.shape_key_add(name="flow_b_positive"),
        obj.shape_key_add(name="flow_b_negative"),
    ]
    for vertex_index, vertex in enumerate(basis.data):
        point_index = vertex_index // SIDES
        t = math.tau * point_index / SEGMENTS
        _, phase = band_path(index, t)
        displacement_a = flow_offset(t, phase, 0)
        displacement_b = flow_offset(t, phase, 1)
        flow_keys[0].data[vertex_index].co = vertex.co + displacement_a
        flow_keys[1].data[vertex_index].co = vertex.co - displacement_a
        flow_keys[2].data[vertex_index].co = vertex.co + displacement_b
        flow_keys[3].data[vertex_index].co = vertex.co - displacement_b

    add_flow_animation(obj, phases[0])
    return obj


def main():
    clear_scene()
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = FRAME_START
    scene.frame_end = FRAME_END
    scene.render.image_settings.file_format = "PNG"
    scene.world.color = (0.015, 0.008, 0.03)

    root = bpy.data.objects.new("Original Amethyst Flow", None)
    bpy.context.collection.objects.link(root)
    root.empty_display_type = "SPHERE"
    root.empty_display_size = 0.15

    palette = (
        (0.28, 0.085, 0.53),
        (0.38, 0.13, 0.65),
        (0.22, 0.055, 0.45),
        (0.48, 0.16, 0.7),
    )
    materials = [
        make_material(f"Amethyst Glass {index + 1}", color)
        for index, color in enumerate(palette)
    ]

    bands = [
        create_band(index, root, materials[index])
        for index in range(len(materials))
    ]

    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for band in bands:
        band.select_set(True)
    bpy.context.view_layer.objects.active = root

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND))
    bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT),
        export_format="GLB",
        use_selection=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        export_frame_range=True,
        export_frame_step=1,
        export_force_sampling=True,
        export_morph=True,
        export_morph_animation=True,
        export_yup=True,
        export_apply=True,
        export_draco_mesh_compression_enable=False,
    )
    print(f"Exported {len(bands)} independent bands to {OUTPUT}")


if __name__ == "__main__":
    main()

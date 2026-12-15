"""Blender 4.3 Headless 3D Anime Character Generator & Skeletal Animator.

Üretir:
  - godot3d/assets/models/hero_renji.glb
  - godot3d/assets/models/boss_rogue.glb
  - godot3d/assets/models/boss_curse.glb
  - godot3d/assets/models/boss_sukuna.glb

Her karakterde:
  - Stilize 3D anime anatomisi, katmanlı saç, pelerin/atkı/şapka/zırh/silah detayları
  - 19 kemikli tam insansı iskelet (Armature) + pelerin/atkı ikincil hareket kemikleri
  - 7 adet NLA animasyonu: Idle, SealWeave, DashAttack, CastBeam, HitReact, DomainPose, ChargeAura
"""

from __future__ import annotations

import math
import os
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

OUT_DIR = Path("/home/abk/Masaüstü/shinobi-seals/godot3d/assets/models")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(
    name: str,
    color: tuple[float, float, float],
    roughness: float = 0.55,
    metallic: float = 0.0,
    emission: tuple[float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emission is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = (emission[0], emission[1], emission[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def set_smooth(obj: bpy.types.Object) -> None:
    mesh = obj.data
    if hasattr(mesh, "polygons"):
        for p in mesh.polygons:
            p.use_smooth = True


def add_part_capsule(
    name: str,
    p0: Vector,
    p1: Vector,
    r0: float,
    r1: float,
    mat: bpy.types.Material,
    segs: int = 16,
    scale_xy: tuple[float, float] = (1.0, 1.0),
) -> bpy.types.Object:
    """İki nokta arasında pürüzsüz konik/organik uzuv kapsülü oluşturur."""
    bm = bmesh.new()
    vec = p1 - p0
    length = max(vec.length, 0.001)
    # 5 halka + yuvarlak uç kapaklar (organik silüet!)
    rings = [
        (0.0, r0 * 0.55),
        (0.08, r0 * 0.96),
        (0.35, r0 * 0.72 + r1 * 0.28),
        (0.68, r0 * 0.32 + r1 * 0.68),
        (0.92, r1 * 0.96),
        (1.0, r1 * 0.55),
    ]
    ring_verts = []
    for t, rad in rings:
        z = t * length
        rv = []
        for i in range(segs):
            a = (i / segs) * math.tau
            vx = math.cos(a) * rad * scale_xy[0]
            vy = math.sin(a) * rad * scale_xy[1]
            rv.append(bm.verts.new((vx, vy, z)))
        ring_verts.append(rv)

    for r_idx in range(len(ring_verts) - 1):
        rA = ring_verts[r_idx]
        rB = ring_verts[r_idx + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rA[i], rA[ni], rB[ni], rB[i]))

    # Kapaklar
    bm.faces.new(list(reversed(ring_verts[0])))
    bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)

    rot = Vector((0, 0, 1)).rotation_difference(vec.normalized())
    obj.matrix_world = Matrix.Translation(p0) @ rot.to_matrix().to_4x4()
    set_smooth(obj)
    return obj


def add_part_sphere(
    name: str,
    center: Vector,
    radii: tuple[float, float, float],
    mat: bpy.types.Material,
    rot_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
    segs: int = 18,
    rings: int = 12,
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    for v in bm.verts:
        v.co.x *= radii[0]
        v.co.y *= radii[1]
        v.co.z *= radii[2]
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj.location = center
    obj.rotation_euler = Euler(rot_euler, "XYZ")
    set_smooth(obj)
    return obj


def add_part_cone(
    name: str,
    base: Vector,
    tip_dir: Vector,
    length: float,
    r_base: float,
    r_tip: float,
    mat: bpy.types.Material,
    segs: int = 8,
    curve_bend: Vector | None = None,
) -> bpy.types.Object:
    """Anime saç tutamı, boynuz, pelerin ucu veya kılıç/kunai için kavisli konik parça."""
    bm = bmesh.new()
    steps = 5
    ring_verts = []
    for s in range(steps + 1):
        t = s / steps
        rad = r_base * (1.0 - t) + r_tip * t
        if s == steps and r_tip <= 0.002:
            rad = 0.003
        bend = (curve_bend * (t * t)) if curve_bend is not None else Vector((0, 0, 0))
        z = t * length
        rv = []
        for i in range(segs):
            a = (i / segs) * math.tau
            vx = math.cos(a) * rad + bend.x
            vy = math.sin(a) * rad * 0.65 + bend.y
            rv.append(bm.verts.new((vx, vy, z + bend.z)))
        ring_verts.append(rv)

    for r_idx in range(steps):
        rA = ring_verts[r_idx]
        rB = ring_verts[r_idx + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((rA[i], rA[ni], rB[ni], rB[i]))
    bm.faces.new(list(reversed(ring_verts[0])))
    bm.faces.new(ring_verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    rot = Vector((0, 0, 1)).rotation_difference(tip_dir.normalized())
    obj.matrix_world = Matrix.Translation(base) @ rot.to_matrix().to_4x4()
    set_smooth(obj)
    return obj


def add_cloth_ribbon(
    name: str,
    points: list[Vector],
    widths: list[float],
    thickness: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Dalgalanan anime atkı, pelerin veya etek şeridi oluşturur."""
    bm = bmesh.new()
    rings = []
    for p, w in zip(points, widths):
        v0 = bm.verts.new((p.x - w * 0.5, p.y - thickness * 0.5, p.z))
        v1 = bm.verts.new((p.x + w * 0.5, p.y - thickness * 0.5, p.z))
        v2 = bm.verts.new((p.x + w * 0.5, p.y + thickness * 0.5, p.z))
        v3 = bm.verts.new((p.x - w * 0.5, p.y + thickness * 0.5, p.z))
        rings.append((v0, v1, v2, v3))

    for i in range(len(rings) - 1):
        a = rings[i]
        b = rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            bm.faces.new((a[k], a[nk], b[nk], b[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


def build_armature(name: str, scale: float = 1.0) -> bpy.types.Object:
    """19 kemikli temiz insansı dövüş iskeleti (+Z yukarı, -Y ileri yüz yönü)."""
    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def _b(bname: str, head: tuple[float, float, float], tail: tuple[float, float, float], parent: str | None = None):
        b = eb.new(bname)
        b.head = Vector(head) * scale
        b.tail = Vector(tail) * scale
        if parent is not None:
            b.parent = eb[parent]
        return b

    # Ana omurga
    _b("Root", (0, 0, 0), (0, 0, 0.25))
    _b("Pelvis", (0, 0, 0.96), (0, 0, 1.12), "Root")
    _b("Spine", (0, 0, 1.12), (0, 0, 1.32), "Pelvis")
    _b("Chest", (0, 0, 1.32), (0, 0, 1.54), "Spine")
    _b("Neck", (0, 0, 1.54), (0, 0, 1.63), "Chest")
    _b("Head", (0, 0, 1.63), (0, 0, 1.88), "Neck")

    # Sol ve Sağ Kollar
    for side, s in (("L", 1.0), ("R", -1.0)):
        _b(f"UpperArm_{side}", (s * 0.21, 0, 1.49), (s * 0.45, 0, 1.30), "Chest")
        _b(f"Forearm_{side}", (s * 0.45, 0, 1.30), (s * 0.65, -0.05, 1.14), f"UpperArm_{side}")
        _b(f"Hand_{side}", (s * 0.65, -0.05, 1.14), (s * 0.75, -0.07, 1.09), f"Forearm_{side}")

    # Sol ve Sağ Bacaklar
    for side, s in (("L", 1.0), ("R", -1.0)):
        _b(f"Thigh_{side}", (s * 0.12, 0, 0.96), (s * 0.15, -0.02, 0.52), "Pelvis")
        _b(f"Shin_{side}", (s * 0.15, -0.02, 0.52), (s * 0.16, 0.02, 0.10), f"Thigh_{side}")
        _b(f"Foot_{side}", (s * 0.16, 0.02, 0.10), (s * 0.16, -0.18, 0.03), f"Shin_{side}")

    # İkincil hareket kemikleri (atkı / pelerin dalgalanması!)
    _b("Cloak_L", (0.12, 0.12, 1.38), (0.28, 0.55, 0.85), "Chest")
    _b("Cloak_R", (-0.12, 0.12, 1.38), (-0.28, 0.55, 0.85), "Chest")

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def bind_parts_to_armature(arm_obj: bpy.types.Object, bone_parts: list[tuple[bpy.types.Object, str]]) -> bpy.types.Object:
    """Tüm vücut parçalarını tek bir temiz SkinnedMesh halinde birleştirir ve kemiklere bağlar."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj, bone_name in bone_parts:
        vg = obj.vertex_groups.new(name=bone_name)
        all_idx = [v.index for v in obj.data.vertices]
        vg.add(all_idx, 1.0, "REPLACE")
        obj.select_set(True)

    main_mesh = bone_parts[0][0]
    bpy.context.view_layer.objects.active = main_mesh
    if len(bone_parts) > 1:
        bpy.ops.object.join()
    main_mesh.name = f"{arm_obj.name}_Mesh"

    # Hafif bevel/clean normals
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    main_mesh.parent = arm_obj
    mod = main_mesh.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    return main_mesh


def add_anime_hair(
    parts: list[tuple[bpy.types.Object, str]],
    head_center: Vector,
    hair_mat: bpy.types.Material,
    scale: float = 1.0,
    style: str = "spiky_hero",
) -> None:
    """Stilize çok tutamlı 3D anime saçı oluşturur."""
    # Saç kubbesi
    parts.append((add_part_sphere("HairCap", head_center + Vector((0, 0.015, 0.03)) * scale, (0.135 * scale, 0.142 * scale, 0.132 * scale), hair_mat), "Head"))

    if style == "spiky_hero":
        # 18 dinamik dikenli anime saç tutamı (Sasuke / Gojo / Naruto tarzı!)
        spikes = [
            # Ön kaküller (-Y yüz yönü)
            ((-0.07, -0.10, 0.08), (-0.3, -0.9, -0.55), 0.16, 0.036),
            ((0.0, -0.11, 0.09), (0.05, -0.95, -0.45), 0.17, 0.038),
            ((0.07, -0.10, 0.08), (0.3, -0.9, -0.55), 0.16, 0.036),
            # Tepe dikenleri
            ((0.0, 0.0, 0.13), (0.0, 0.35, 1.0), 0.19, 0.048),
            ((-0.06, 0.02, 0.12), (-0.55, 0.4, 0.85), 0.21, 0.046),
            ((0.06, 0.02, 0.12), (0.55, 0.4, 0.85), 0.21, 0.046),
            ((-0.10, -0.01, 0.08), (-0.9, 0.25, 0.45), 0.18, 0.042),
            ((0.10, -0.01, 0.08), (0.9, 0.25, 0.45), 0.18, 0.042),
            # Arka rüzgarlı tutamlar (+Y)
            ((0.0, 0.10, 0.09), (0.0, 1.0, 0.45), 0.24, 0.055),
            ((-0.07, 0.09, 0.07), (-0.45, 0.95, 0.25), 0.23, 0.050),
            ((0.07, 0.09, 0.07), (0.45, 0.95, 0.25), 0.23, 0.050),
            ((-0.08, 0.08, 0.0), (-0.45, 0.9, -0.35), 0.20, 0.046),
            ((0.08, 0.08, 0.0), (0.45, 0.9, -0.35), 0.20, 0.046),
            ((0.0, 0.10, -0.02), (0.0, 0.9, -0.5), 0.19, 0.052),
        ]
    else:  # Sukuna geriye taranmış keskin pembe saçlar
        spikes = [
            ((-0.07, -0.09, 0.10), (-0.3, 0.55, 0.95), 0.19, 0.042),
            ((0.0, -0.10, 0.11), (0.0, 0.50, 1.0), 0.21, 0.048),
            ((0.07, -0.09, 0.10), (0.3, 0.55, 0.95), 0.19, 0.042),
            ((-0.10, -0.02, 0.09), (-0.75, 0.55, 0.65), 0.20, 0.044),
            ((0.10, -0.02, 0.09), (0.75, 0.55, 0.65), 0.20, 0.044),
            ((-0.06, 0.05, 0.12), (-0.4, 0.85, 0.65), 0.22, 0.048),
            ((0.06, 0.05, 0.12), (0.4, 0.85, 0.65), 0.22, 0.048),
            ((0.0, 0.09, 0.10), (0.0, 1.0, 0.45), 0.22, 0.052),
            ((-0.08, 0.09, 0.02), (-0.4, 0.95, -0.1), 0.18, 0.044),
            ((0.08, 0.09, 0.02), (0.4, 0.95, -0.1), 0.18, 0.044),
        ]

    for idx, (off, d, ln, r) in enumerate(spikes):
        base = head_center + Vector(off) * scale
        parts.append((add_part_cone(f"HairSpike_{idx}", base, Vector(d), ln * scale, r * scale, 0.003, hair_mat, segs=7, curve_bend=Vector((0, 0.02, -0.02)) * scale), "Head"))


def add_common_body(
    parts: list[tuple[bpy.types.Object, str]],
    scale: float,
    skin_mat: bpy.types.Material,
    torso_mat: bpy.types.Material,
    pants_mat: bpy.types.Material,
    boot_mat: bpy.types.Material,
    wrap_mat: bpy.types.Material,
    eye_mat: bpy.types.Material,
    bulky: float = 1.0,
    four_eyes: bool = False,
) -> Vector:
    """Temel atletik anime gövde + baş + parlayan gözler + uzuvları ekler; baş merkezini döndürür."""
    s = scale
    # Pelvis & Bel
    parts.append((add_part_capsule("Pelvis", Vector((0, 0, 0.92)) * s, Vector((0, 0, 1.12)) * s, 0.14 * s * bulky, 0.13 * s * bulky, pants_mat, scale_xy=(1.15, 0.85)), "Pelvis"))
    # Gövde (V-şekilli atletik anime göğüs)
    parts.append((add_part_capsule("Spine", Vector((0, 0, 1.10)) * s, Vector((0, 0, 1.34)) * s, 0.13 * s * bulky, 0.165 * s * bulky, torso_mat, scale_xy=(1.18, 0.82)), "Spine"))
    parts.append((add_part_capsule("Chest", Vector((0, 0, 1.30)) * s, Vector((0, 0, 1.55)) * s, 0.165 * s * bulky, 0.195 * s * bulky, torso_mat, scale_xy=(1.22, 0.82)), "Chest"))
    # Boyun
    parts.append((add_part_capsule("Neck", Vector((0, 0, 1.52)) * s, Vector((0, 0, 1.64)) * s, 0.062 * s, 0.056 * s, skin_mat), "Neck"))

    # Baş (hafif çene daralmalı anime kafa)
    head_c = Vector((0, -0.01, 1.74)) * s
    parts.append((add_part_sphere("HeadCranium", head_c, (0.118 * s, 0.126 * s, 0.132 * s), skin_mat), "Head"))
    parts.append((add_part_sphere("HeadJaw", head_c + Vector((0, -0.025, -0.075)) * s, (0.082 * s, 0.085 * s, 0.068 * s), skin_mat), "Head"))

    # Parlayan anime gözleri (-Y ön yüz!)
    for sx in (-1.0, 1.0):
        parts.append((add_part_sphere(f"Eye_{sx}", head_c + Vector((sx * 0.044, -0.112, 0.008)) * s, (0.024 * s, 0.012 * s, 0.014 * s), eye_mat, segs=10, rings=8), "Head"))
        if four_eyes:
            parts.append((add_part_sphere(f"EyeLower_{sx}", head_c + Vector((sx * 0.048, -0.108, -0.026)) * s, (0.020 * s, 0.010 * s, 0.010 * s), eye_mat, segs=10, rings=8), "Head"))

    # Kollar & Eller
    for side, sg in (("L", 1.0), ("R", -1.0)):
        p_sh = Vector((sg * 0.21, 0, 1.49)) * s
        p_el = Vector((sg * 0.45, 0, 1.30)) * s
        p_wr = Vector((sg * 0.65, -0.05, 1.14)) * s
        p_hd = Vector((sg * 0.74, -0.07, 1.09)) * s
        parts.append((add_part_sphere(f"Shoulder_{side}", p_sh, (0.082 * s * bulky, 0.076 * s * bulky, 0.078 * s * bulky), torso_mat), f"UpperArm_{side}"))
        parts.append((add_part_capsule(f"UpperArm_{side}", p_sh, p_el, 0.064 * s * bulky, 0.054 * s * bulky, torso_mat), f"UpperArm_{side}"))
        parts.append((add_part_capsule(f"Forearm_{side}", p_el, p_wr, 0.054 * s * bulky, 0.044 * s * bulky, wrap_mat), f"Forearm_{side}"))
        parts.append((add_part_sphere(f"Hand_{side}", p_hd, (0.048 * s, 0.042 * s, 0.054 * s), skin_mat), f"Hand_{side}"))

    # Bacaklar & Ayaklar
    for side, sg in (("L", 1.0), ("R", -1.0)):
        p_hip = Vector((sg * 0.12, 0, 0.96)) * s
        p_kn = Vector((sg * 0.15, -0.02, 0.52)) * s
        p_an = Vector((sg * 0.16, 0.02, 0.10)) * s
        p_ft = Vector((sg * 0.16, -0.15, 0.045)) * s
        parts.append((add_part_capsule(f"Thigh_{side}", p_hip, p_kn, 0.095 * s * bulky, 0.072 * s * bulky, pants_mat), f"Thigh_{side}"))
        parts.append((add_part_capsule(f"Shin_{side}", p_kn, p_an, 0.068 * s * bulky, 0.052 * s * bulky, wrap_mat), f"Shin_{side}"))
        parts.append((add_part_capsule(f"Foot_{side}", p_an + Vector((0, 0.04, -0.03)) * s, p_ft, 0.052 * s, 0.044 * s, boot_mat, scale_xy=(1.05, 0.65)), f"Foot_{side}"))

    return head_c


def add_combat_animations(arm_obj: bpy.types.Object) -> None:
    """Her karaktere 7 akıcı 3D dövüş animasyonu (NLA track olarak) gömer."""
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()

    def _pose_reset() -> None:
        for b in pb:
            b.location = Vector((0, 0, 0))
            b.rotation_euler = Euler((0, 0, 0), "XYZ")

    def _set_rot(bname: str, deg: tuple[float, float, float]) -> None:
        if bname in pb:
            pb[bname].rotation_euler = Euler(tuple(math.radians(d) for d in deg), "XYZ")

    def _key_all(frame: int) -> None:
        for b in pb:
            b.keyframe_insert(data_path="rotation_euler", frame=frame)
            if b.name in ("Root", "Pelvis"):
                b.keyframe_insert(data_path="location", frame=frame)

    def _make_action(name: str, keyframes: list[tuple[int, callable]]) -> None:
        act = bpy.data.actions.new(name=name)
        arm_obj.animation_data.action = act
        for frame, pose_fn in keyframes:
            _pose_reset()
            pose_fn()
            _key_all(frame)
        # NLA şeridine aktar ki GLB dışa aktarımı TÜM 7 animasyonu saklasın!
        track = arm_obj.animation_data.nla_tracks.new()
        track.name = name
        strip = track.strips.new(name, int(keyframes[0][0]), act)
        strip.action_frame_start = keyframes[0][0]
        strip.action_frame_end = keyframes[-1][0]
        arm_obj.animation_data.action = None

    # 1. IDLE (Gerçekçi alçak dövüş duruşu — eller göğüs önünde gardda, dizler kırık, pelerin doğal sarkık!)
    def idle_a():
        pb["Pelvis"].location = Vector((0, 0, -0.08))
        _set_rot("Spine", (12, 0, -10))
        _set_rot("Chest", (6, 0, 10))
        _set_rot("Head", (-10, 0, 4))
        # Kollar omuzdan aşağı-öne gard pozisyonunda (yukarı havaya değil!)
        _set_rot("UpperArm_L", (-18, 22, 34))
        _set_rot("Forearm_L", (-42, 0, 48))
        _set_rot("UpperArm_R", (-24, -22, -30))
        _set_rot("Forearm_R", (-48, 0, -44))
        # Atletik bacak duruşu
        _set_rot("Thigh_L", (-22, 0, 10))
        _set_rot("Shin_L", (28, 0, 0))
        _set_rot("Thigh_R", (14, 0, -10))
        _set_rot("Shin_R", (16, 0, 0))
        # Pelerin / atkı arkada doğal aşağı salınım
        _set_rot("Cloak_L", (-14, 0, 4))
        _set_rot("Cloak_R", (-18, 0, -4))

    def idle_b():
        idle_a()
        pb["Pelvis"].location = Vector((0, 0, -0.12))
        _set_rot("Chest", (10, 0, 12))
        _set_rot("Forearm_L", (-48, 0, 52))
        _set_rot("Forearm_R", (-54, 0, -48))
        _set_rot("Cloak_L", (-8, 0, 8))
        _set_rot("Cloak_R", (-10, 0, -8))

    _make_action("Idle", [(1, idle_a), (24, idle_b), (48, idle_a)])

    # 2. SEALWEAVE (İki el göğüs önünde hızlı el mührü örme!)
    def seal_1():
        idle_a()
        _set_rot("Spine", (14, 0, 0))
        _set_rot("UpperArm_L", (-36, 18, 52))
        _set_rot("Forearm_L", (-55, 0, 68))
        _set_rot("UpperArm_R", (-36, -18, -52))
        _set_rot("Forearm_R", (-55, 0, -68))
        _set_rot("Cloak_L", (-4, 0, 8))
        _set_rot("Cloak_R", (-4, 0, -8))

    def seal_2():
        seal_1()
        _set_rot("Chest", (10, 0, 6))
        _set_rot("Forearm_L", (-62, 12, 62))
        _set_rot("Forearm_R", (-48, -12, -72))

    _make_action("SealWeave", [(1, seal_1), (10, seal_2), (20, seal_1)])

    # 3. DASHATTACK (Chidori / Black Flash alçak şimşek atılımı!)
    def dash_windup():
        idle_a()
        pb["Pelvis"].location = Vector((0, 0.10, -0.18))
        _set_rot("Spine", (24, 0, 20))
        _set_rot("UpperArm_R", (25, 0, -25))
        _set_rot("Forearm_R", (-35, 0, -20))
        _set_rot("UpperArm_L", (-35, 0, 35))

    def dash_strike():
        idle_a()
        pb["Pelvis"].location = Vector((0, -0.18, -0.16))
        _set_rot("Spine", (28, 0, -24))
        _set_rot("UpperArm_R", (-68, 0, -10))
        _set_rot("Forearm_R", (-14, 0, -6))
        _set_rot("UpperArm_L", (24, 0, 24))
        _set_rot("Cloak_L", (16, 0, 10))
        _set_rot("Cloak_R", (16, 0, -10))

    _make_action("DashAttack", [(1, dash_windup), (10, dash_strike), (22, dash_strike), (30, idle_a)])

    # 4. CASTBEAM (Katon / Rasengan / Hollow Purple eller öne uzatılmış fırlatma!)
    def cast_push():
        idle_a()
        pb["Pelvis"].location = Vector((0, -0.06, -0.12))
        _set_rot("Spine", (16, 0, 0))
        _set_rot("UpperArm_L", (-64, 0, 14))
        _set_rot("Forearm_L", (-16, 0, 10))
        _set_rot("UpperArm_R", (-64, 0, -14))
        _set_rot("Forearm_R", (-16, 0, -10))
        _set_rot("Cloak_L", (10, 0, 8))
        _set_rot("Cloak_R", (10, 0, -8))

    _make_action("CastBeam", [(1, seal_1), (9, cast_push), (22, cast_push), (30, idle_a)])

    # 5. HITREACT (Darbe savrulması)
    def hit_snap():
        idle_a()
        pb["Pelvis"].location = Vector((0, 0.20, -0.05))
        _set_rot("Spine", (-22, 0, 12))
        _set_rot("Head", (-28, 0, 16))
        _set_rot("UpperArm_L", (-10, 0, 15))
        _set_rot("UpperArm_R", (-10, 0, -15))

    _make_action("HitReact", [(1, idle_a), (6, hit_snap), (16, hit_snap), (24, idle_a)])

    # 6. DOMAINPOSE (Gojo / Sukuna Alan Açılımı duruşu!)
    def domain_pose():
        pb["Pelvis"].location = Vector((0, 0, 0.06))
        _set_rot("Spine", (-6, 0, 0))
        _set_rot("Head", (-8, 0, 0))
        _set_rot("UpperArm_R", (-52, 0, -32))
        _set_rot("Forearm_R", (-62, 0, -38))
        _set_rot("UpperArm_L", (-12, 0, 22))
        _set_rot("Forearm_L", (-24, 0, 16))
        _set_rot("Cloak_L", (4, 0, 12))
        _set_rot("Cloak_R", (4, 0, -12))

    _make_action("DomainPose", [(1, idle_a), (14, domain_pose), (36, domain_pose)])

    # 7. CHARGEAURA (Boss şarj kükremesi!)
    def charge_pose():
        idle_a()
        pb["Pelvis"].location = Vector((0, 0.04, -0.18))
        _set_rot("Spine", (16, 0, 0))
        _set_rot("Head", (-18, 0, 0))
        _set_rot("UpperArm_L", (14, 0, 38))
        _set_rot("Forearm_L", (-44, 0, 24))
        _set_rot("UpperArm_R", (14, 0, -38))
        _set_rot("Forearm_R", (-44, 0, -24))
        _set_rot("Cloak_L", (14, 0, 14))
        _set_rot("Cloak_R", (14, 0, -14))

    _make_action("ChargeAura", [(1, charge_pose), (16, charge_pose)])
    bpy.ops.object.mode_set(mode="OBJECT")


def export_glb(path: Path) -> None:
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        export_animations=True,
        export_nla_strips=True,
        export_nla_strips_merged_animation_name="",
        export_force_sampling=True,
        export_def_bones=True,
    )
    print(f"[BLENDER] Exported: {path.name} ({path.stat().st_size / 1024:.1f} KB)")


# ------------------------------------------------------------------ 4 KARAKTER İNŞASI
def build_hero_renji() -> None:
    clear_scene()
    s = 1.0
    arm = build_armature("Hero_Renji", scale=s)
    parts: list[tuple[bpy.types.Object, str]] = []

    skin = make_mat("MAT_Skin", (0.92, 0.75, 0.64), roughness=0.5)
    navy = make_mat("MAT_NavyCoat", (0.09, 0.12, 0.21), roughness=0.65)
    dark = make_mat("MAT_DarkPants", (0.07, 0.08, 0.13), roughness=0.7)
    scarf = make_mat("MAT_CrimsonScarf", (0.76, 0.10, 0.15), roughness=0.55)
    metal = make_mat("MAT_HeadbandMetal", (0.78, 0.84, 0.90), roughness=0.25, metallic=0.85)
    hair = make_mat("MAT_HeroHair", (0.07, 0.09, 0.16), roughness=0.45)
    eye = make_mat("MAT_EyeGlow_Cyan", (0.25, 0.88, 1.0), emission=(0.25, 0.90, 1.0), emission_strength=4.5)
    wrap = make_mat("MAT_Bandage", (0.14, 0.15, 0.20), roughness=0.72)

    head_c = add_common_body(parts, s, skin, navy, dark, dark, wrap, eye, bulky=0.98)
    add_anime_hair(parts, head_c, hair, s, style="spiky_hero")

    # Metal shinobi alın bandı (Hitai-ate) + plaka
    parts.append((add_part_capsule("Headband", head_c + Vector((0, 0.01, 0.055)), head_c + Vector((0, 0.01, 0.088)), 0.126, 0.126, dark), "Head"))
    parts.append((add_part_sphere("HeadbandPlate", head_c + Vector((0, -0.12, 0.070)), (0.058, 0.016, 0.024), metal), "Head"))

    # Yüksek kızıl atkı halkası + 2 dalgalanan atkı kuyruğu
    parts.append((add_part_sphere("ScarfCollar", Vector((0, -0.01, 1.54)), (0.165, 0.155, 0.072), scarf), "Chest"))
    parts.append((add_cloth_ribbon("ScarfTail_L", [Vector((0.06, 0.10, 1.52)), Vector((0.20, 0.36, 1.46)), Vector((0.36, 0.68, 1.32))], [0.11, 0.14, 0.06], 0.02, scarf), "Cloak_L"))
    parts.append((add_cloth_ribbon("ScarfTail_R", [Vector((-0.05, 0.11, 1.50)), Vector((-0.14, 0.34, 1.38)), Vector((-0.24, 0.58, 1.18))], [0.09, 0.11, 0.05], 0.02, scarf), "Cloak_R"))

    # Uzun açılan shinobi palto etekleri (aşağı doğal sarkan!)
    parts.append((add_cloth_ribbon("CoatTail_L", [Vector((0.14, 0.08, 1.06)), Vector((0.20, 0.16, 0.68)), Vector((0.24, 0.24, 0.32))], [0.24, 0.30, 0.36], 0.032, navy), "Cloak_L"))
    parts.append((add_cloth_ribbon("CoatTail_R", [Vector((-0.14, 0.08, 1.06)), Vector((-0.20, 0.16, 0.68)), Vector((-0.24, 0.24, 0.32))], [0.24, 0.30, 0.36], 0.032, navy), "Cloak_R"))

    bind_parts_to_armature(arm, parts)
    add_combat_animations(arm)
    export_glb(OUT_DIR / "hero_renji.glb")


def build_boss_rogue() -> None:
    clear_scene()
    s = 1.03
    arm = build_armature("Boss_Rogue", scale=s)
    parts: list[tuple[bpy.types.Object, str]] = []

    skin = make_mat("MAT_Skin", (0.86, 0.70, 0.60), roughness=0.52)
    cloak = make_mat("MAT_AkatsukiCloak", (0.06, 0.06, 0.09), roughness=0.68)
    crimson = make_mat("MAT_CrimsonCloud", (0.82, 0.08, 0.14), roughness=0.45, emission=(0.55, 0.04, 0.08), emission_strength=0.6)
    straw = make_mat("MAT_KasaHat", (0.72, 0.58, 0.35), roughness=0.78)
    metal = make_mat("MAT_KunaiBlade", (0.82, 0.86, 0.92), roughness=0.18, metallic=0.92)
    eye = make_mat("MAT_EyeGlow_Sharingan", (1.0, 0.10, 0.14), emission=(1.0, 0.08, 0.12), emission_strength=5.5)

    head_c = add_common_body(parts, s, skin, cloak, cloak, cloak, cloak, eye, bulky=1.04)

    # Geniş hasır Kasa şapkası + yüksek yaka maskesi
    parts.append((add_part_cone("KasaHat", head_c + Vector((0, 0, 0.07)) * s, Vector((0, 0, 1)), 0.22 * s, 0.38 * s, 0.02 * s, straw, segs=18), "Head"))
    parts.append((add_part_sphere("HighCollar", Vector((0, 0, 1.58)) * s, (0.19 * s, 0.17 * s, 0.12 * s), cloak), "Chest"))
    parts.append((add_part_sphere("CollarRim", Vector((0, 0, 1.66)) * s, (0.185 * s, 0.165 * s, 0.022 * s), crimson), "Chest"))

    # Kızıl bulut amblemleri (göğüs ve pelerin)
    parts.append((add_part_sphere("CloudChest", Vector((0.06, -0.165, 1.34)) * s, (0.075 * s, 0.025 * s, 0.048 * s), crimson), "Chest"))
    parts.append((add_part_sphere("CloudBack", Vector((0, 0.17, 1.36)) * s, (0.095 * s, 0.025 * s, 0.062 * s), crimson), "Chest"))

    # Uzun geniş Akatsuki pelerini (aşağı doğal sarkan!)
    parts.append((add_cloth_ribbon("Cloak_L", [Vector((0.15, 0.08, 1.10)) * s, Vector((0.22, 0.16, 0.64)) * s, Vector((0.28, 0.24, 0.22)) * s], [0.28 * s, 0.38 * s, 0.46 * s], 0.034 * s, cloak), "Cloak_L"))
    parts.append((add_cloth_ribbon("Cloak_R", [Vector((-0.15, 0.08, 1.10)) * s, Vector((-0.22, 0.16, 0.64)) * s, Vector((-0.28, 0.24, 0.22)) * s], [0.28 * s, 0.38 * s, 0.46 * s], 0.034 * s, cloak), "Cloak_R"))

    # Sağ elde keskin metalik Kunai!
    kunai_base = Vector((-0.75, -0.10, 1.09)) * s
    parts.append((add_part_cone("KunaiBlade", kunai_base, Vector((0, -1, 0.1)), 0.36 * s, 0.042 * s, 0.002, metal, segs=4), "Hand_R"))
    parts.append((add_part_capsule("KunaiHandle", kunai_base + Vector((0, 0.12, 0)) * s, kunai_base, 0.018 * s, 0.018 * s, crimson), "Hand_R"))

    bind_parts_to_armature(arm, parts)
    add_combat_animations(arm)
    export_glb(OUT_DIR / "boss_rogue.glb")


def build_boss_curse() -> None:
    clear_scene()
    s = 1.14  # Daha heybetli Özel Derece Lanet!
    arm = build_armature("Boss_Curse", scale=s)
    parts: list[tuple[bpy.types.Object, str]] = []

    obsidian = make_mat("MAT_CurseSkin", (0.11, 0.09, 0.18), roughness=0.42)
    bone = make_mat("MAT_DemonBone", (0.84, 0.79, 0.68), roughness=0.52)
    violet = make_mat("MAT_CurseRobe", (0.24, 0.11, 0.34), roughness=0.65)
    eye = make_mat("MAT_EyeGlow_Violet", (0.85, 0.25, 1.0), emission=(0.90, 0.22, 1.0), emission_strength=6.5)

    head_c = add_common_body(parts, s, bone, obsidian, violet, obsidian, bone, eye, bulky=1.18)

    # Çift kıvrık şeytani kemik boynuzları
    for sx in (-1.0, 1.0):
        parts.append((add_part_cone(f"Horn_{sx}", head_c + Vector((sx * 0.08, 0.01, 0.09)) * s, Vector((sx * 0.55, 0.25, 0.85)), 0.32 * s, 0.042 * s, 0.004, bone, segs=8, curve_bend=Vector((-sx * 0.06, -0.05, 0.04)) * s), "Head"))
        # Dikenli kemik omuzluklar
        parts.append((add_part_sphere(f"BonePauldron_{sx}", Vector((sx * 0.24, 0, 1.54)) * s, (0.125 * s, 0.11 * s, 0.095 * s), bone), f"UpperArm_{'L' if sx > 0 else 'R'}"))
        parts.append((add_part_cone(f"PauldronSpike_{sx}", Vector((sx * 0.28, 0, 1.58)) * s, Vector((sx * 0.7, 0.1, 0.8)), 0.22 * s, 0.042 * s, 0.004, bone, segs=6), f"UpperArm_{'L' if sx > 0 else 'R'}"))

    # Kemik kaburga göğüs zırhı (4 çift kaburga)
    for k in range(4):
        z = (1.22 + k * 0.08) * s
        w = (0.17 + k * 0.015) * s
        parts.append((add_part_sphere(f"Rib_{k}", Vector((0, -0.06, z)), (w, 0.13 * s, 0.026 * s), bone), "Chest"))

    # Yırtık mor lanet kuşakları
    parts.append((add_cloth_ribbon("CurseTatter_L", [Vector((0.14, 0.08, 1.02)) * s, Vector((0.32, 0.32, 0.62)) * s, Vector((0.46, 0.56, 0.28)) * s], [0.22 * s, 0.28 * s, 0.14 * s], 0.025 * s, violet), "Cloak_L"))
    parts.append((add_cloth_ribbon("CurseTatter_R", [Vector((-0.14, 0.08, 1.02)) * s, Vector((-0.32, 0.32, 0.62)) * s, Vector((-0.46, 0.56, 0.28)) * s], [0.22 * s, 0.28 * s, 0.14 * s], 0.025 * s, violet), "Cloak_R"))

    bind_parts_to_armature(arm, parts)
    add_combat_animations(arm)
    export_glb(OUT_DIR / "boss_curse.glb")


def build_boss_sukuna() -> None:
    clear_scene()
    s = 1.08
    arm = build_armature("Boss_Sukuna", scale=s)
    parts: list[tuple[bpy.types.Object, str]] = []

    skin = make_mat("MAT_SukunaSkin", (0.93, 0.79, 0.70), roughness=0.46)
    kimono = make_mat("MAT_WhiteKimono", (0.90, 0.88, 0.84), roughness=0.62)
    hakama = make_mat("MAT_DarkHakama", (0.09, 0.09, 0.13), roughness=0.68)
    obi = make_mat("MAT_CrimsonObi", (0.72, 0.08, 0.14), roughness=0.52)
    tattoo = make_mat("MAT_CurseTattoo", (0.04, 0.04, 0.06), roughness=0.35)
    hair = make_mat("MAT_SukunaHair", (0.86, 0.44, 0.48), roughness=0.45)
    eye = make_mat("MAT_EyeGlow_Sukuna", (1.0, 0.10, 0.18), emission=(1.0, 0.08, 0.16), emission_strength=6.0)

    # Açık göğüslü kaslı gövde + 4 kızıl göz!
    head_c = add_common_body(parts, s, skin, skin, hakama, hakama, skin, eye, bulky=1.14, four_eyes=True)
    add_anime_hair(parts, head_c, hair, s, style="sukuna")

    # Sukuna'nın siyah lanet dövmeleri (alın, göğüs şeritleri, bilek halkaları)
    parts.append((add_part_sphere("TattooForehead", head_c + Vector((0, -0.118, 0.048)) * s, (0.046 * s, 0.012 * s, 0.014 * s), tattoo), "Head"))
    for sx in (-1.0, 1.0):
        parts.append((add_part_capsule(f"TattooChest_{sx}", Vector((sx * 0.13, -0.145, 1.48)) * s, Vector((sx * 0.08, -0.155, 1.24)) * s, 0.022 * s, 0.016 * s, tattoo), "Chest"))
        parts.append((add_part_sphere(f"TattooWrist_{sx}", Vector((sx * 0.62, -0.04, 1.16)) * s, (0.052 * s, 0.052 * s, 0.022 * s), tattoo), f"Forearm_{'L' if sx > 0 else 'R'}"))

    # Açık yakalı yırtık beyaz kimono kanatları + geniş kollar
    for side, sx in (("L", 1.0), ("R", -1.0)):
        parts.append((add_part_capsule(f"KimonoSide_{side}", Vector((sx * 0.16, 0.02, 1.12)) * s, Vector((sx * 0.21, 0.01, 1.54)) * s, 0.095 * s, 0.105 * s, kimono), "Chest"))
        parts.append((add_part_capsule(f"KimonoSleeve_{side}", Vector((sx * 0.22, 0, 1.49)) * s, Vector((sx * 0.48, -0.02, 1.26)) * s, 0.105 * s, 0.125 * s, kimono), f"UpperArm_{side}"))

    # Kızıl-siyah Obi bel kuşağı + dalgalanan kimono etekleri
    parts.append((add_part_capsule("ObiBelt", Vector((0, 0, 1.04)) * s, Vector((0, 0, 1.16)) * s, 0.168 * s, 0.162 * s, obi, scale_xy=(1.2, 0.88)), "Pelvis"))
    parts.append((add_cloth_ribbon("KimonoHem_L", [Vector((0.14, 0.08, 1.06)) * s, Vector((0.28, 0.24, 0.72)) * s, Vector((0.36, 0.36, 0.48)) * s], [0.24 * s, 0.30 * s, 0.28 * s], 0.026 * s, kimono), "Cloak_L"))
    parts.append((add_cloth_ribbon("KimonoHem_R", [Vector((-0.14, 0.08, 1.06)) * s, Vector((-0.28, 0.24, 0.72)) * s, Vector((-0.36, 0.36, 0.48)) * s], [0.24 * s, 0.30 * s, 0.28 * s], 0.026 * s, kimono), "Cloak_R"))

    bind_parts_to_armature(arm, parts)
    add_combat_animations(arm)
    export_glb(OUT_DIR / "boss_sukuna.glb")


if __name__ == "__main__":
    build_hero_renji()
    build_boss_rogue()
    build_boss_curse()
    build_boss_sukuna()
    print("[BLENDER] ALL 4 RIGGED & ANIMATED 3D CHARACTERS EXPORTED SUCCESSFULLY!")

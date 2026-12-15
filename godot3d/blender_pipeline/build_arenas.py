"""Blender 4.3 Headless 3D Arena Builder.

Üretir:
  - godot3d/assets/models/arena_valley.glb   (Gölge Vadisi: oyma taş tapınak, Torii kapıları, fenerler, kayalıklar, şelaleler, dev dolunay)
  - godot3d/assets/models/arena_shibuya.glb  (Lanetli Shibuya: yıkık gökdelenler, parlayan neon tabelalar, ıslak asfalt, enkaz & sokak lambaları)
  - godot3d/assets/models/arena_shrine.glb   (Malevolent Shrine 3D: dev boynuzlu kafatası tapınağı, kızıl torii sıraları, kan aynası zemin)
  - godot3d/assets/models/arena_void.glb     (Infinite Void 3D: kozmik kara delik, akresyon diski, yıldız akışı halkaları)
"""

from __future__ import annotations

import math
import random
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
    roughness: float = 0.65,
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
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emission is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def add_box(
    name: str,
    loc: tuple[float, float, float],
    size: tuple[float, float, float],
    mat: bpy.types.Material,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj.location = loc
    obj.rotation_euler = Euler(rot, "XYZ")
    return obj


def add_cyl(
    name: str,
    loc: tuple[float, float, float],
    r1: float,
    r2: float,
    depth: float,
    mat: bpy.types.Material,
    segs: int = 24,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj.location = loc
    obj.rotation_euler = Euler(rot, "XYZ")
    for p in mesh.polygons:
        p.use_smooth = True
    return obj


def add_sphere(
    name: str,
    loc: tuple[float, float, float],
    radii: tuple[float, float, float],
    mat: bpy.types.Material,
    segs: int = 24,
    rings: int = 16,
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
    obj.location = loc
    for p in mesh.polygons:
        p.use_smooth = True
    return obj


def add_torii(
    prefix: str,
    center: tuple[float, float, float],
    scale: float,
    rot_z: float,
    pillar_mat: bpy.types.Material,
    accent_mat: bpy.types.Material,
) -> None:
    """Klasik 3D Japon Torii kapısı."""
    cx, cy, cz = center
    rot_m = Matrix.Rotation(rot_z, 4, "Z")

    def _p(dx: float, dy: float, dz: float) -> tuple[float, float, float]:
        v = rot_m @ Vector((dx * scale, dy * scale, dz * scale))
        return (cx + v.x, cy + v.y, cz + v.z)

    for idx, sx in enumerate((-1.8, 1.8)):
        add_cyl(f"{prefix}_Pillar_{idx}", _p(sx, 0, 2.3), 0.24 * scale, 0.20 * scale, 4.6 * scale, pillar_mat, segs=12)
        add_cyl(f"{prefix}_Base_{idx}", _p(sx, 0, 0.25), 0.34 * scale, 0.30 * scale, 0.5 * scale, accent_mat, segs=12)
    # Üst kavisli kiriş (Kasagi) & alt kiriş (Nuki)
    add_box(f"{prefix}_TopBeam", _p(0, 0, 4.55), (5.2 * scale, 0.45 * scale, 0.36 * scale), pillar_mat, rot=(0, 0, rot_z))
    add_box(f"{prefix}_TopCap", _p(0, 0, 4.80), (5.6 * scale, 0.56 * scale, 0.20 * scale), accent_mat, rot=(0, 0, rot_z))
    add_box(f"{prefix}_MidBeam", _p(0, 0, 3.65), (4.4 * scale, 0.30 * scale, 0.28 * scale), pillar_mat, rot=(0, 0, rot_z))
    add_box(f"{prefix}_CenterStrut", _p(0, 0, 4.10), (0.34 * scale, 0.28 * scale, 0.85 * scale), accent_mat, rot=(0, 0, rot_z))


def add_lantern(prefix: str, loc: tuple[float, float, float], stone_mat: bpy.types.Material, glow_mat: bpy.types.Material) -> None:
    x, y, z = loc
    add_cyl(f"{prefix}_Base", (x, y, z + 0.22), 0.42, 0.30, 0.44, stone_mat, segs=6)
    add_cyl(f"{prefix}_Stem", (x, y, z + 0.90), 0.16, 0.14, 0.96, stone_mat, segs=8)
    add_box(f"{prefix}_FireBox", (x, y, z + 1.56), (0.42, 0.42, 0.46), glow_mat)
    add_cyl(f"{prefix}_Roof", (x, y, z + 1.98), 0.62, 0.08, 0.38, stone_mat, segs=6)


def export_glb(path: Path) -> None:
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB")
    print(f"[BLENDER] Arena exported: {path.name} ({path.stat().st_size / 1024:.1f} KB)")


# ------------------------------------------------------------------ 1. GÖLGE VADİSİ ARENASI
def build_arena_valley() -> None:
    clear_scene()
    stone = make_mat("MAT_TempleStone", (0.11, 0.13, 0.19), roughness=0.80)
    stone_dark = make_mat("MAT_TempleDark", (0.06, 0.08, 0.12), roughness=0.88)
    torii_red = make_mat("MAT_ToriiCrimson", (0.55, 0.08, 0.11), roughness=0.60)
    cliff = make_mat("MAT_ValleyCliff", (0.07, 0.10, 0.16), roughness=0.90)
    water = make_mat("MAT_WaterfallGlow", (0.28, 0.58, 0.85), roughness=0.22, emission=(0.18, 0.42, 0.72), emission_strength=0.9)
    lantern_glow = make_mat("MAT_LanternGlow", (1.0, 0.68, 0.24), emission=(1.0, 0.65, 0.20), emission_strength=2.2)
    moon_mat = make_mat("MAT_FullMoon", (0.94, 0.96, 1.0), emission=(0.86, 0.90, 1.0), emission_strength=1.8)
    rune_ring = make_mat("MAT_ArenaRune", (0.22, 0.52, 0.78), emission=(0.18, 0.46, 0.72), emission_strength=0.65)

    # Geniş dairesel oyma taş dövüş platformu (z=0 üst yüzeyi!)
    add_cyl("ArenaFloor", (0, 0, -0.35), 11.5, 11.2, 0.70, stone, segs=36)
    add_cyl("ArenaOuterRim", (0, 0, -0.45), 12.4, 12.1, 0.65, stone_dark, segs=36)
    add_cyl("ArenaCenterDisc", (0, 0, -0.015), 4.6, 4.6, 0.05, stone_dark, segs=32)
    add_cyl("ArenaGlowRing", (0, 0, -0.008), 4.82, 4.82, 0.03, rune_ring, segs=32)

    # Çevredeki 8 taş fener
    for i in range(8):
        ang = (i / 8.0) * math.tau + 0.35
        lx, ly = math.cos(ang) * 9.8, math.sin(ang) * 9.8
        add_lantern(f"Lantern_{i}", (lx, ly, 0.0), stone_dark, lantern_glow)

    # Arka ve yan Torii kapıları
    add_torii("Torii_Back", (0, 10.2, 0), 1.35, 0.0, torii_red, stone_dark)
    add_torii("Torii_Left", (-10.4, 3.2, 0), 1.05, math.radians(-68), torii_red, stone_dark)
    add_torii("Torii_Right", (10.4, 3.2, 0), 1.05, math.radians(68), torii_red, stone_dark)

    # Etrafı saran dramatik vadi kayalıkları & parlayan şelale şeritleri
    rng = random.Random(101)
    for i in range(18):
        ang = math.radians(-15 + i * (210.0 / 17.0))  # Arka yarım dairede (+Y yönü)
        dist = rng.uniform(17.5, 25.0)
        h = rng.uniform(11.0, 22.0)
        w = rng.uniform(4.5, 8.5)
        cx, cy = math.cos(ang) * dist, math.sin(ang) * dist
        add_cyl(f"Cliff_{i}", (cx, cy, h * 0.4 - 3.0), w * 0.72, w * 0.38, h, cliff, segs=7)

    # 2 şelale sütunu
    add_box("Waterfall_L", (-9.5, 19.5, 5.5), (2.4, 0.5, 16.0), water, rot=(0, 0, math.radians(-22)))
    add_box("Waterfall_R", (10.2, 19.8, 5.5), (2.2, 0.5, 16.0), water, rot=(0, 0, math.radians(22)))

    # Gökyüzünde tam Torii üzerinde görünen devasa Dolunay
    add_sphere("FullMoon", (3.2, 26.0, 8.8), (4.6, 4.6, 4.6), moon_mat, segs=24, rings=16)

    # Alt vadi göl aynası
    add_cyl("ValleyLake", (0, 6.0, -3.5), 42.0, 42.0, 0.2, make_mat("MAT_DarkLake", (0.04, 0.08, 0.14), roughness=0.12), segs=28)

    export_glb(OUT_DIR / "arena_valley.glb")


# ------------------------------------------------------------------ 2. LANETLİ SHIBUYA ARENASI
def build_arena_shibuya() -> None:
    clear_scene()
    asphalt = make_mat("MAT_WetAsphalt", (0.04, 0.05, 0.07), roughness=0.28, metallic=0.12)
    stripe = make_mat("MAT_RoadStripe", (0.42, 0.44, 0.48), roughness=0.55)
    concrete = make_mat("MAT_RuinedConcrete", (0.11, 0.11, 0.15), roughness=0.85)
    building_dark = make_mat("MAT_Skyscraper", (0.06, 0.06, 0.10), roughness=0.80)
    window_red = make_mat("MAT_WinRed", (0.85, 0.18, 0.24), emission=(0.90, 0.16, 0.22), emission_strength=1.3)
    neon_pink = make_mat("MAT_NeonCrimson", (1.0, 0.18, 0.30), emission=(1.0, 0.15, 0.26), emission_strength=2.1)
    neon_cyan = make_mat("MAT_NeonCyan", (0.16, 0.82, 1.0), emission=(0.15, 0.80, 1.0), emission_strength=2.1)
    lamp_glow = make_mat("MAT_StreetLamp", (1.0, 0.82, 0.50), emission=(1.0, 0.80, 0.42), emission_strength=2.4)
    metal = make_mat("MAT_Guardrail", (0.38, 0.40, 0.46), roughness=0.38, metallic=0.75)

    # Islak yansıtıcı Shibuya ana caddesi (z=0)
    add_box("RoadSurface", (0, 2.0, -0.25), (34.0, 32.0, 0.50), asphalt)
    # Yaya geçidi / şerit çizgileri
    for i in range(-4, 5):
        add_box(f"Stripe_{i}", (i * 2.6, 0.0, 0.008), (1.3, 0.22, 0.02), stripe)
    for k in range(-3, 4):
        add_box(f"Crosswalk_{k}", (k * 1.1, 6.2, 0.008), (0.55, 2.4, 0.02), stripe)

    # Kaldırım ve çarpılmış bariyerler
    add_box("Sidewalk_Back", (0, 8.8, 0.15), (34.0, 2.4, 0.30), concrete)
    add_box("Guardrail_L", (-5.2, 7.6, 0.72), (5.2, 0.16, 0.32), metal, rot=(0, 0.06, 0.08))
    add_box("Guardrail_R", (5.4, 7.6, 0.68), (5.0, 0.16, 0.32), metal, rot=(0, -0.09, -0.05))

    # Yıkık Shibuya Gökdelenleri + Parlayan Neon Tabelalar (Sol, Sağ ve Arka Ufuk)
    buildings = [
        (-13.5, 4.0, 7.0, 8.0, 20.0, neon_pink),
        (-13.0, 13.0, 6.5, 7.5, 25.0, neon_cyan),
        (-7.5, 19.0, 6.0, 6.5, 28.0, neon_pink),
        (7.5, 19.0, 6.0, 6.5, 26.0, neon_cyan),
        (13.0, 13.0, 6.5, 7.5, 24.0, neon_pink),
        (13.5, 4.0, 7.0, 8.0, 21.0, neon_cyan),
        (-1.8, 25.0, 5.5, 5.5, 22.0, window_red),
        (3.8, 26.5, 6.0, 5.5, 19.0, window_red),
    ]
    for idx, (bx, by, bw, bd, bh, nmat) in enumerate(buildings):
        add_box(f"Bldg_{idx}", (bx, by, bh * 0.5), (bw, bd, bh), building_dark)
        # Dikey neon tabela
        sign_x = bx + (bw * 0.52 if bx < 0 else -bw * 0.52)
        add_box(f"NeonSign_{idx}", (sign_x, by - bd * 0.2, min(bh - 3.0, 8.5)), (0.32, 1.3, 4.4), nmat)
        # Parlayan pencere şeritleri
        for floor in range(2, min(8, int(bh // 3))):
            add_box(f"Win_{idx}_{floor}", (bx, by - bd * 0.51, floor * 2.7), (bw * 0.68, 0.08, 0.45), window_red if (floor + idx) % 2 == 0 else neon_cyan)

    # Sokak lambaları & beton enkaz blokları
    for sx in (-8.2, 8.2):
        add_cyl(f"LampPole_{sx}", (sx, 7.9, 3.2), 0.10, 0.08, 6.4, metal, segs=8)
        add_box(f"LampHead_{sx}", (sx + (-0.6 if sx > 0 else 0.6), 7.9, 6.3), (1.2, 0.25, 0.16), lamp_glow)

    rng = random.Random(202)
    for r_i in range(14):
        rx = rng.uniform(-10.5, 10.5)
        ry = rng.uniform(7.2, 11.5)
        add_box(f"Rubble_{r_i}", (rx, ry, rng.uniform(0.2, 0.55)), (rng.uniform(0.5, 1.4), rng.uniform(0.5, 1.2), rng.uniform(0.35, 0.85)), concrete, rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 3.14)))

    export_glb(OUT_DIR / "arena_shibuya.glb")


# ------------------------------------------------------------------ 3. MALEVOLENT SHRINE 3D DOMAIN
def build_arena_shrine() -> None:
    clear_scene()
    blood_floor = make_mat("MAT_BloodMirror", (0.07, 0.01, 0.02), roughness=0.14, metallic=0.22)
    shrine_dark = make_mat("MAT_ShrineWood", (0.07, 0.03, 0.04), roughness=0.75)
    shrine_red = make_mat("MAT_ShrineCrimson", (0.48, 0.04, 0.07), roughness=0.52, emission=(0.42, 0.02, 0.04), emission_strength=0.65)
    bone = make_mat("MAT_ShrineBone", (0.76, 0.70, 0.62), roughness=0.60)
    ember_glow = make_mat("MAT_ShrineGlow", (0.95, 0.10, 0.15), emission=(0.95, 0.08, 0.14), emission_strength=1.9)

    # Kan aynası zemin + dairesel taş sunak
    add_cyl("BloodMirror", (0, 0, -0.15), 34.0, 34.0, 0.30, blood_floor, segs=36)
    add_cyl("AltarRing", (0, 0, -0.02), 9.6, 9.6, 0.05, shrine_dark, segs=32)

    # Arka planda devasa Kötücül Tapınak (Malevolent Shrine!)
    add_box("ShrinePlatform", (0, 12.5, 0.8), (11.0, 8.0, 1.6), shrine_dark)
    add_box("ShrineCore", (0, 12.5, 4.4), (7.6, 5.8, 5.8), shrine_dark)
    add_box("ShrineMawGlow", (0, 9.5, 3.6), (4.2, 0.4, 3.6), ember_glow)
    # Kıvrık boynuzlu tapınak çatısı (2 kat)
    add_box("ShrineRoof1", (0, 12.5, 7.6), (12.4, 8.8, 0.9), shrine_red)
    add_box("ShrineRoof2", (0, 12.5, 9.8), (9.2, 6.6, 0.85), shrine_red)
    # Dev kafatası boynuzları
    for sx in (-1.0, 1.0):
        add_cyl(f"ShrineHorn_{sx}", (sx * 5.8, 11.2, 9.4), 0.55, 0.08, 4.2, bone, segs=10, rot=(0, sx * -0.45, 0))
        add_sphere(f"ShrineSkull_{sx}", (sx * 3.8, 9.3, 4.8), (1.1, 0.95, 1.2), bone, segs=12, rings=10)

    # Çevrede kızıl Torii geçitleri
    for i, ang_deg in enumerate((-62, -32, 32, 62)):
        rad = math.radians(ang_deg)
        tx, ty = math.sin(rad) * 12.5, math.cos(rad) * 12.5
        add_torii(f"ShrineTorii_{i}", (tx, ty, 0.0), 1.15, -rad, shrine_red, bone)

    export_glb(OUT_DIR / "arena_shrine.glb")


def add_torus_ring(
    name: str,
    loc: tuple[float, float, float],
    major_r: float,
    minor_r: float,
    mat: bpy.types.Material,
    major_segs: int = 48,
    minor_segs: int = 12,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """İçi boş zarif 3D enerji halkası (akresyon diski / zemin çemberi)."""
    bm = bmesh.new()
    rings = []
    for i in range(major_segs):
        a = (i / major_segs) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        rv = []
        for j in range(minor_segs):
            b = (j / minor_segs) * math.tau
            r = major_r + math.cos(b) * minor_r
            vx = ca * r
            vy = sa * r
            vz = math.sin(b) * minor_r
            rv.append(bm.verts.new((vx, vy, vz)))
        rings.append(rv)
    for i in range(major_segs):
        ni = (i + 1) % major_segs
        for j in range(minor_segs):
            nj = (j + 1) % minor_segs
            bm.faces.new((rings[i][j], rings[ni][j], rings[ni][nj], rings[i][nj]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj.location = loc
    obj.rotation_euler = Euler(rot, "XYZ")
    for p in mesh.polygons:
        p.use_smooth = True
    return obj


# ------------------------------------------------------------------ 4. INFINITE VOID 3D DOMAIN
def build_arena_void() -> None:
    clear_scene()
    void_floor = make_mat("MAT_VoidFloor", (0.015, 0.025, 0.055), roughness=0.20, metallic=0.25)
    black_hole = make_mat("MAT_BlackHole", (0.0, 0.0, 0.0), roughness=1.0)
    horizon_glow = make_mat("MAT_EventHorizon", (0.35, 0.85, 1.0), emission=(0.35, 0.85, 1.0), emission_strength=2.2)
    cosmic_violet = make_mat("MAT_CosmicViolet", (0.48, 0.24, 0.95), emission=(0.45, 0.22, 0.95), emission_strength=1.6)
    star_white = make_mat("MAT_StarStreak", (0.82, 0.92, 1.0), emission=(0.82, 0.92, 1.0), emission_strength=1.8)

    # Derin kozmik ayna zemin + ince parlayan içi boş zemin halkası
    add_cyl("VoidArenaFloor", (0, 0, -0.15), 28.0, 28.0, 0.30, void_floor, segs=36)
    add_torus_ring("VoidFloorRing", (0, 0, 0.03), 6.2, 0.07, horizon_glow, major_segs=56, minor_segs=10)
    add_torus_ring("VoidFloorRingOuter", (0, 0, 0.03), 10.5, 0.06, cosmic_violet, major_segs=56, minor_segs=10)

    # Dev Kara Delik + İçi Boş Parlayan Olay Ufku Halkası + 2 İnce Eğimli Akresyon Halkası!
    add_sphere("BlackHoleCore", (0, 22.0, 6.0), (4.6, 4.6, 4.6), black_hole, segs=28, rings=20)
    add_torus_ring("EventHorizonRing", (0, 22.0, 6.0), 4.95, 0.22, horizon_glow, major_segs=56, minor_segs=12, rot=(math.radians(90), 0, 0))
    add_torus_ring("AccretionRing1", (0, 22.0, 6.0), 8.2, 0.18, horizon_glow, major_segs=64, minor_segs=12, rot=(math.radians(72), math.radians(18), 0))
    add_torus_ring("AccretionRing2", (0, 22.0, 6.0), 11.4, 0.15, cosmic_violet, major_segs=64, minor_segs=12, rot=(math.radians(76), math.radians(-14), 0))
    add_torus_ring("AccretionRing3", (0, 22.0, 6.0), 14.5, 0.10, star_white, major_segs=64, minor_segs=10, rot=(math.radians(82), math.radians(8), 0))

    # Kozmik ışık çizgileri (sonsuz bilgi akışı!)
    rng = random.Random(404)
    for i in range(36):
        ang = rng.uniform(0, math.tau)
        dist = rng.uniform(11.0, 22.0)
        z = rng.uniform(1.5, 14.5)
        add_box(f"StarStreak_{i}", (math.cos(ang) * dist, math.sin(ang) * dist + 6.0, z), (0.08, rng.uniform(2.5, 6.5), 0.08), star_white if i % 2 == 0 else cosmic_violet, rot=(0, 0, ang))

    export_glb(OUT_DIR / "arena_void.glb")


if __name__ == "__main__":
    build_arena_valley()
    build_arena_shibuya()
    build_arena_shrine()
    build_arena_void()
    print("[BLENDER] ALL 4 3D ARENAS EXPORTED SUCCESSFULLY!")

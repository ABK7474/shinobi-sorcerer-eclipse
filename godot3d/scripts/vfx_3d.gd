class_name VFX3D
extends Node3D

var projectiles: Array[Dictionary] = []
var clones: Array[Dictionary] = []
var temp_nodes: Array[Dictionary] = []

var _orb_shader: Shader
var _ring_shader: Shader
var _hero_scene: PackedScene


func _ready() -> void:
	_orb_shader = load("res://shaders/energy_orb.gdshader")
	_ring_shader = load("res://shaders/shockwave_ring.gdshader")
	_hero_scene = load("res://assets/models/hero_renji.glb")


func clear_all() -> void:
	for p in projectiles:
		if is_instance_valid(p["node"]):
			p["node"].queue_free()
	projectiles.clear()
	for c in clones:
		if is_instance_valid(c["node"]):
			c["node"].queue_free()
	clones.clear()
	for t in temp_nodes:
		if is_instance_valid(t["node"]):
			t["node"].queue_free()
	temp_nodes.clear()


func spawn_energy_projectile(
	owner: String,
	kind: String,
	pos: Vector3,
	vel: Vector3,
	radius: float,
	damage: float,
	col_core: Color,
	col_mid: Color,
	col_edge: Color,
	opts: Dictionary = {},
) -> Dictionary:
	var root := Node3D.new()
	root.position = pos
	add_child(root)

	if kind == "suiton":
		# Kıvrılan 3D Su Ejderhası (8 segmentli parlayan su ejderhası!)
		var dir_s := 1.0 if vel.x >= 0.0 else -1.0
		for seg in range(8):
			var mi := MeshInstance3D.new()
			var sp := SphereMesh.new()
			sp.radius = radius * (1.0 - seg * 0.08)
			sp.height = sp.radius * 2.0
			mi.mesh = sp
			mi.position = Vector3(-dir_s * seg * 0.42, 0.0, 0.0)
			var sm := ShaderMaterial.new()
			sm.shader = _orb_shader
			sm.set_shader_parameter("core_color", col_core)
			sm.set_shader_parameter("mid_color", col_mid)
			sm.set_shader_parameter("edge_color", col_edge)
			sm.set_shader_parameter("intensity", 2.8)
			mi.material_override = sm
			root.add_child(mi)
	elif kind == "kunai":
		var mi := MeshInstance3D.new()
		var cone := CylinderMesh.new()
		cone.top_radius = 0.01
		cone.bottom_radius = 0.11
		cone.height = 0.72
		mi.mesh = cone
		mi.rotation.z = -PI * 0.5 if vel.x >= 0 else PI * 0.5
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color(0.88, 0.92, 1.0)
		mat.metallic = 0.9
		mat.roughness = 0.2
		mat.emission_enabled = true
		mat.emission = col_mid
		mat.emission_energy_multiplier = 2.6
		mi.material_override = mat
		root.add_child(mi)
	elif kind == "fuga_arrow":
		var mi := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.04
		cyl.bottom_radius = 0.28
		cyl.height = 2.6
		mi.mesh = cyl
		mi.rotation.z = PI * 0.5
		var sm := ShaderMaterial.new()
		sm.shader = _orb_shader
		sm.set_shader_parameter("core_color", Color(1.0, 0.96, 0.85))
		sm.set_shader_parameter("mid_color", Color(1.0, 0.50, 0.12))
		sm.set_shader_parameter("edge_color", Color(1.0, 0.14, 0.05))
		sm.set_shader_parameter("intensity", 4.2)
		mi.material_override = sm
		root.add_child(mi)
	elif kind == "dismantle":
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(0.14, 1.85, 0.45)
		mi.mesh = bm
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = col_core
		mat.emission_enabled = true
		mat.emission = col_mid
		mat.emission_energy_multiplier = 5.5
		mi.material_override = mat
		root.add_child(mi)
	else:
		# Hacimsel 3D Enerji Küresi (Katon / Rasengan / Hollow Purple / Lanet Küresi)
		var mi := MeshInstance3D.new()
		var sp := SphereMesh.new()
		sp.radius = radius
		sp.height = radius * 2.0
		sp.radial_segments = 24
		sp.rings = 16
		mi.mesh = sp
		var sm := ShaderMaterial.new()
		sm.shader = _orb_shader
		sm.set_shader_parameter("core_color", col_core)
		sm.set_shader_parameter("mid_color", col_mid)
		sm.set_shader_parameter("edge_color", col_edge)
		sm.set_shader_parameter("intensity", float(opts.get("intensity", 3.4)))
		sm.set_shader_parameter("speed", float(opts.get("speed", 5.5)))
		mi.material_override = sm
		root.add_child(mi)

	# Dinamik 3D ışık (mermi geçerken arenanın ıslak zeminini ve karakterleri aydınlatır!)
	var light := OmniLight3D.new()
	light.light_color = col_mid
	light.light_energy = clampf(radius * 5.2, 1.8, 7.0)
	light.omni_range = clampf(radius * 9.0, 4.0, 12.0)
	root.add_child(light)

	var p := {
		"owner": owner,
		"kind": kind,
		"node": root,
		"vel": vel,
		"radius": radius,
		"damage": damage,
		"color": col_mid,
		"piercing": bool(opts.get("piercing", false)),
		"extinguishes_fire": bool(opts.get("extinguishes_fire", false)),
		"stun": float(opts.get("stun", 0.0)),
		"knockback": float(opts.get("knockback", 0.0)),
		"reflected": false,
		"age": 0.0,
		"max_age": 3.8,
		"hit_boss": false,
	}
	projectiles.append(p)
	return p


func spawn_burst(pos: Vector3, col: Color, count: int = 18, speed: float = 5.5, scale_sz: float = 0.14, dur: float = 0.55) -> void:
	var gp := GPUParticles3D.new()
	gp.position = pos
	gp.one_shot = true
	gp.explosiveness = 0.92
	gp.amount = count
	gp.lifetime = dur

	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 180.0
	pm.initial_velocity_min = speed * 0.45
	pm.initial_velocity_max = speed
	pm.gravity = Vector3(0, -4.5, 0)
	pm.scale_min = 0.6
	pm.scale_max = 1.4
	pm.color = col
	gp.process_material = pm

	var sm := SphereMesh.new()
	sm.radius = scale_sz
	sm.height = scale_sz * 2.0
	sm.radial_segments = 6
	sm.rings = 4
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.albedo_color = col
	mat.emission_enabled = true
	mat.emission = col
	mat.emission_energy_multiplier = 4.2
	sm.material = mat
	gp.draw_pass_1 = sm

	add_child(gp)
	gp.emitting = true
	temp_nodes.append({"node": gp, "kind": "particle", "t": 0.0, "dur": dur + 0.35})


func spawn_shockwave_dome(pos: Vector3, col: Color, max_radius: float = 7.5, dur: float = 0.55) -> void:
	var mi := MeshInstance3D.new()
	mi.position = pos
	var sp := SphereMesh.new()
	sp.radius = 1.0
	sp.height = 2.0
	mi.mesh = sp
	var sm := ShaderMaterial.new()
	sm.shader = _ring_shader
	sm.set_shader_parameter("ring_color", col)
	sm.set_shader_parameter("progress", 0.0)
	sm.set_shader_parameter("intensity", 4.0)
	mi.material_override = sm
	mi.scale = Vector3.ONE * 0.3
	add_child(mi)
	temp_nodes.append({"node": mi, "kind": "shockwave", "t": 0.0, "dur": dur, "max_r": max_radius})


func spawn_lightning_arc(p0: Vector3, p1: Vector3, col: Color, core_col: Color = Color.WHITE, dur: float = 0.22, jitter: float = 0.38) -> void:
	var root := Node3D.new()
	add_child(root)
	var segs := 8
	var pts: Array[Vector3] = [p0]
	for i in range(1, segs):
		var frac := float(i) / float(segs)
		var pt := p0.lerp(p1, frac) + Vector3(randf_range(-jitter, jitter), randf_range(-jitter, jitter), randf_range(-jitter, jitter))
		pts.append(pt)
	pts.append(p1)

	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = core_col
	mat.emission_enabled = true
	mat.emission = col
	mat.emission_energy_multiplier = 6.5

	for i in range(pts.size() - 1):
		var a := pts[i]
		var b := pts[i + 1]
		var dist := a.distance_to(b)
		if dist < 0.01:
			continue
		var mi := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.045
		cyl.bottom_radius = 0.045
		cyl.height = dist
		mi.mesh = cyl
		mi.material_override = mat
		mi.position = (a + b) * 0.5
		root.add_child(mi)
		mi.look_at(b, Vector3.UP if absf((b - a).normalized().y) < 0.95 else Vector3.RIGHT)
		mi.rotate_object_local(Vector3.RIGHT, PI * 0.5)

	var l := OmniLight3D.new()
	l.position = (p0 + p1) * 0.5
	l.light_color = col
	l.light_energy = 5.0
	l.omni_range = 7.0
	root.add_child(l)
	temp_nodes.append({"node": root, "kind": "fade", "t": 0.0, "dur": dur})


func spawn_slash_arc(center: Vector3, col: Color, length: float = 2.6, dur: float = 0.22) -> void:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(length, 0.09, 0.09)
	mi.mesh = bm
	mi.position = center + Vector3(randf_range(-0.5, 0.5), randf_range(-0.5, 0.5), randf_range(-0.4, 0.4))
	mi.rotation = Vector3(randf_range(-1.2, 1.2), randf_range(-0.8, 0.8), randf_range(-PI, PI))
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color.WHITE
	mat.emission_enabled = true
	mat.emission = col
	mat.emission_energy_multiplier = 6.5
	mi.material_override = mat
	add_child(mi)
	temp_nodes.append({"node": mi, "kind": "slash", "t": 0.0, "dur": dur})


func spawn_shadow_clones(hero_pos: Vector3) -> void:
	for c in clones:
		if is_instance_valid(c["node"]):
			c["node"].queue_free()
	clones.clear()
	if _hero_scene == null:
		return
	var clone_mat := StandardMaterial3D.new()
	clone_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	clone_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	clone_mat.albedo_color = Color(0.35, 0.88, 1.0, 0.58)
	clone_mat.emission_enabled = true
	clone_mat.emission = Color(0.30, 0.85, 1.0)
	clone_mat.emission_energy_multiplier = 1.8

	for idx in range(2):
		var inst := _hero_scene.instantiate() as Node3D
		inst.position = hero_pos + Vector3(1.15 + idx * 0.95, 0.0, (-0.55 if idx == 0 else 0.55))
		inst.rotation.y = PI * 0.5
		_tint_recursive(inst, clone_mat)
		add_child(inst)
		spawn_burst(inst.position + Vector3(0, 1.0, 0), Color(0.85, 0.94, 1.0), 14, 3.8, 0.16, 0.4)
		clones.append({"node": inst, "hp": 1, "life": 5.5, "cd": 0.4 + idx * 0.25, "speed": 4.4 + idx * 0.6})


func _tint_recursive(n: Node, mat: Material) -> void:
	if n is MeshInstance3D:
		n.material_override = mat
	for c in n.get_children():
		_tint_recursive(c, mat)


func spawn_kage_mane(start_pos: Vector3, end_pos: Vector3, dur: float = 3.5) -> void:
	var root := Node3D.new()
	add_child(root)
	var dist := start_pos.distance_to(end_pos)
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(dist, 0.04, 0.42)
	mi.mesh = bm
	mi.position = (start_pos + end_pos) * 0.5 + Vector3(0, 0.05, 0)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(0.05, 0.03, 0.10)
	mat.emission_enabled = true
	mat.emission = Color(0.55, 0.30, 0.95)
	mat.emission_energy_multiplier = 1.6
	mi.material_override = mat
	root.add_child(mi)
	temp_nodes.append({"node": root, "kind": "fade", "t": 0.0, "dur": dur})


func spawn_kawarimi_log(pos: Vector3) -> void:
	var mi := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.22
	cyl.bottom_radius = 0.22
	cyl.height = 0.92
	mi.mesh = cyl
	mi.position = pos + Vector3(0, 0.75, 0)
	mi.rotation.z = 0.45
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.46, 0.28, 0.14)
	mat.roughness = 0.85
	mi.material_override = mat
	add_child(mi)
	spawn_burst(pos + Vector3(0, 1.0, 0), Color(0.92, 0.94, 0.98), 22, 4.2, 0.20, 0.5)
	temp_nodes.append({"node": mi, "kind": "log", "t": 0.0, "dur": 1.25})


func spawn_gamabunta_summon(pos: Vector3) -> void:
	var root := Node3D.new()
	root.position = Vector3(pos.x, 0.06, pos.z)
	add_child(root)

	# Altın-kızıl dönen çağrı çemberi + gökyüzü ışık sütunu
	var ring := MeshInstance3D.new()
	var t := TorusMesh.new()
	t.inner_radius = 2.6
	t.outer_radius = 2.9
	ring.mesh = t
	var rmat := StandardMaterial3D.new()
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rmat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	rmat.albedo_color = Color(1.0, 0.76, 0.22)
	rmat.emission_enabled = true
	rmat.emission = Color(1.0, 0.65, 0.15)
	rmat.emission_energy_multiplier = 4.5
	ring.material_override = rmat
	root.add_child(ring)

	var pillar := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 1.6
	cyl.bottom_radius = 2.4
	cyl.height = 14.0
	pillar.mesh = cyl
	pillar.position.y = 7.0
	var pmat := rmat.duplicate() as StandardMaterial3D
	pmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	pmat.albedo_color = Color(1.0, 0.78, 0.28, 0.35)
	pillar.material_override = pmat
	root.add_child(pillar)

	var l := OmniLight3D.new()
	l.position.y = 2.5
	l.light_color = Color(1.0, 0.75, 0.25)
	l.light_energy = 8.0
	l.omni_range = 14.0
	root.add_child(l)
	temp_nodes.append({"node": root, "kind": "summon", "t": 0.0, "dur": 1.35})


func tick_temps(dt: float) -> void:
	var alive: Array[Dictionary] = []
	for item in temp_nodes:
		item["t"] += dt
		var p: float = item["t"] / maxf(0.01, float(item["dur"]))
		var node: Node3D = item["node"]
		if p >= 1.0 or not is_instance_valid(node):
			if is_instance_valid(node):
				node.queue_free()
			continue
		match item["kind"]:
			"shockwave":
				var r := lerpf(0.35, float(item["max_r"]), p)
				node.scale = Vector3.ONE * r
				var sm := (node as MeshInstance3D).material_override as ShaderMaterial
				sm.set_shader_parameter("progress", p)
			"slash":
				node.scale = Vector3(1.0 + p * 0.6, maxf(0.05, 1.0 - p), 1.0)
			"log":
				node.position.y = maxf(0.24, node.position.y - dt * 2.2)
				node.rotation.x += dt * 7.5
				node.rotation.z += dt * 4.5
			"summon":
				node.rotation.y += dt * 3.8
				node.scale = Vector3(1.0, maxf(0.05, 1.0 - p * 0.8), 1.0)
		alive.append(item)
	temp_nodes = alive

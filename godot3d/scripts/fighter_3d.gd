class_name Fighter3D
extends Node3D

var model_root: Node3D = null
var anim_player: AnimationPlayer = null
var toon_materials: Array[ShaderMaterial] = []
var ground_aura: MeshInstance3D = null
var status_ring: MeshInstance3D = null
var hand_orb: MeshInstance3D = null
var hand_light: OmniLight3D = null

var fighter_key: String = "hero"
var fighter_name: String = "RENJI"
var home_pos: Vector3 = Vector3(-4.2, 0.0, 0.0)
var facing_dir: float = 1.0

var hp: float = 100.0
var max_hp: float = 100.0
var display_hp: float = 100.0
var chakra: float = 100.0
var max_chakra: float = 100.0
var ultimate: float = 35.0

var vel := Vector3.ZERO
var hit_flash: float = 0.0
var invuln_timer: float = 0.0
var stun_timer: float = 0.0
var bind_timer: float = 0.0
var aura_timer: float = 0.0
var aura_color := Color(0.3, 0.85, 1.0)
var hand_orb_timer: float = 0.0

var dash_timer: float = 0.0
var dash_target := Vector3.ZERO
var dash_kind: String = ""
var dash_hit_done: bool = false

# Boss AI durumları
var ai_timer: float = 1.7
var charge_timer: float = 0.0
var charge_max: float = 1.6
var charge_attack: String = ""
var domain_clash_used: bool = false

var _anim_lock_timer: float = 0.0
var _cur_anim: String = ""
var _t: float = 0.0

static var _toon_shader: Shader = null
static var _outline_shader: Shader = null
static var _orb_shader: Shader = null


func setup(key: String, disp_name: String, glb_path: String, start_pos: Vector3, face_right: bool, hp_val: float, rim_col: Color) -> void:
	fighter_key = key
	fighter_name = disp_name
	home_pos = start_pos
	position = start_pos
	facing_dir = 1.0 if face_right else -1.0
	hp = hp_val
	max_hp = hp_val
	display_hp = hp_val
	chakra = 100.0
	ultimate = 35.0

	if _toon_shader == null:
		_toon_shader = load("res://shaders/anime_toon.gdshader")
		_outline_shader = load("res://shaders/anime_outline.gdshader")
		_orb_shader = load("res://shaders/energy_orb.gdshader")

	# Eski modeli temizle
	if model_root != null:
		model_root.queue_free()
	toon_materials.clear()

	var scene: PackedScene = load(glb_path)
	if scene != null:
		model_root = scene.instantiate()
		# Blender +Z yukarı, -Y yüz -> Godot +Y yukarı, -Z yüz (glTF otomatik dönüştürür);
		# sağa bakan kahraman +X'e, sola bakan boss -X'e dönük olmalı!
		model_root.rotation.y = PI * 0.5 if face_right else -PI * 0.5
		add_child(model_root)
		_upgrade_materials(model_root, rim_col)
		anim_player = _find_anim_player(model_root)
		play_anim("Idle", true)

	_build_fx_attachments(rim_col)


func _find_anim_player(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node
	for c in node.get_children():
		var found := _find_anim_player(c)
		if found != null:
			return found
	return null


func _upgrade_materials(node: Node, rim_col: Color) -> void:
	if node is MeshInstance3D and node.mesh != null:
		var mesh_inst: MeshInstance3D = node
		var surf_count := mesh_inst.mesh.get_surface_count()
		for i in range(surf_count):
			var orig: Material = mesh_inst.mesh.surface_get_material(i)
			if orig == null:
				continue
			var mname := orig.resource_name
			# Parlayan gözleri HDR StandardMaterial3D olarak bırak ki Bloom ile parlasın!
			if "EyeGlow" in mname or "KunaiBlade" in mname:
				if orig is StandardMaterial3D:
					var em := orig.duplicate() as StandardMaterial3D
					if "EyeGlow" in mname:
						em.emission_enabled = true
						em.emission_energy_multiplier = 4.5
					mesh_inst.set_surface_override_material(i, em)
				continue

			var col := Color(0.5, 0.5, 0.5)
			if orig is StandardMaterial3D:
				col = orig.albedo_color

			var toon := ShaderMaterial.new()
			toon.shader = _toon_shader
			toon.set_shader_parameter("albedo_color", col)
			toon.set_shader_parameter("shadow_tint", Color(col.r * 0.42 + 0.04, col.g * 0.38 + 0.03, col.b * 0.55 + 0.08, 1.0))
			toon.set_shader_parameter("rim_color", rim_col)
			toon.set_shader_parameter("rim_strength", 0.30)

			var outline := ShaderMaterial.new()
			outline.shader = _outline_shader
			outline.set_shader_parameter("outline_color", Color(0.02, 0.02, 0.05, 1.0))
			outline.set_shader_parameter("outline_width", 0.011)
			toon.next_pass = outline

			mesh_inst.set_surface_override_material(i, toon)
			toon_materials.append(toon)

	for c in node.get_children():
		_upgrade_materials(c, rim_col)


func _build_fx_attachments(rim_col: Color) -> void:
	if ground_aura != null:
		ground_aura.queue_free()
	if status_ring != null:
		status_ring.queue_free()
	if hand_orb != null:
		hand_orb.queue_free()

	# Zemin çakra enerji halkası (ince zarif şeffaf halka!)
	ground_aura = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.92
	torus.outer_radius = 0.97
	ground_aura.mesh = torus
	ground_aura.position = Vector3(0, 0.05, 0)
	var amat := StandardMaterial3D.new()
	amat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	amat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	amat.albedo_color = Color(rim_col.r, rim_col.g, rim_col.b, 0.72)
	amat.emission_enabled = true
	amat.emission = rim_col
	amat.emission_energy_multiplier = 1.4
	ground_aura.material_override = amat
	ground_aura.visible = false
	add_child(ground_aura)

	# Donma / Gölge Bağı 3D durum halkası
	status_ring = MeshInstance3D.new()
	var st := TorusMesh.new()
	st.inner_radius = 0.78
	st.outer_radius = 0.88
	status_ring.mesh = st
	status_ring.position = Vector3(0, 1.05, 0)
	var smat := amat.duplicate() as StandardMaterial3D
	status_ring.material_override = smat
	status_ring.visible = false
	add_child(status_ring)

	# Elde tutulan teknik küresi (Chidori / Rasengan)
	hand_orb = MeshInstance3D.new()
	var sp := SphereMesh.new()
	sp.radius = 0.34
	sp.height = 0.68
	hand_orb.mesh = sp
	hand_orb.position = Vector3(facing_dir * 0.78, 1.25, 0.15)
	var omat := ShaderMaterial.new()
	omat.shader = _orb_shader
	hand_orb.material_override = omat
	hand_orb.visible = false
	add_child(hand_orb)

	hand_light = OmniLight3D.new()
	hand_light.omni_range = 4.5
	hand_light.light_energy = 2.5
	hand_orb.add_child(hand_light)


func play_anim(anim_name: String, force_loop: bool = false, lock_sec: float = 0.0) -> void:
	if anim_player == null:
		return
	if not anim_player.has_animation(anim_name):
		return
	if _cur_anim == anim_name and anim_player.is_playing():
		return
	var anim := anim_player.get_animation(anim_name)
	if anim != null:
		anim.loop_mode = Animation.LOOP_LINEAR if force_loop else Animation.LOOP_NONE
	anim_player.play(anim_name, 0.12)
	_cur_anim = anim_name
	if lock_sec > 0.0:
		_anim_lock_timer = lock_sec


func show_hand_orb(col_mid: Color, col_edge: Color, dur: float) -> void:
	hand_orb_timer = dur
	if hand_orb != null:
		var sm := hand_orb.material_override as ShaderMaterial
		sm.set_shader_parameter("mid_color", col_mid)
		sm.set_shader_parameter("edge_color", col_edge)
		sm.set_shader_parameter("intensity", 3.6)
		hand_light.light_color = col_mid
		hand_orb.visible = true


func set_aura(col: Color, dur: float) -> void:
	aura_color = col
	aura_timer = maxf(aura_timer, dur)


func tick(dt: float, in_void: bool = false) -> void:
	_t += dt
	hit_flash = maxf(0.0, hit_flash - dt * 5.0)
	invuln_timer = maxf(0.0, invuln_timer - dt)
	stun_timer = maxf(0.0, stun_timer - dt)
	bind_timer = maxf(0.0, bind_timer - dt)
	aura_timer = maxf(0.0, aura_timer - dt)
	hand_orb_timer = maxf(0.0, hand_orb_timer - dt)

	if display_hp > hp:
		display_hp = maxf(hp, display_hp - max_hp * 0.42 * dt)
	else:
		display_hp = hp

	if _anim_lock_timer > 0.0:
		_anim_lock_timer = maxf(0.0, _anim_lock_timer - dt)
		if _anim_lock_timer == 0.0 and charge_timer <= 0.0:
			play_anim("Idle", true)

	# Shader hit-flash & aura güncelle
	var active_aura := aura_timer > 0.0 or charge_timer > 0.0
	var acol := Color(1.0, 0.16, 0.28) if charge_timer > 0.0 else aura_color
	var astr := (0.45 + 0.20 * sin(_t * 14.0)) if active_aura else 0.0
	for tm in toon_materials:
		tm.set_shader_parameter("hit_flash", clampf(hit_flash, 0.0, 1.0))
		tm.set_shader_parameter("aura_tint", acol)
		tm.set_shader_parameter("aura_strength", astr)

	if ground_aura != null:
		ground_aura.visible = active_aura
		if active_aura:
			var sc := 1.0 + 0.12 * sin(_t * 12.0)
			ground_aura.scale = Vector3(sc, 1.0, sc)
			ground_aura.rotation.y += dt * 3.5
			var gm := ground_aura.material_override as StandardMaterial3D
			gm.albedo_color = Color(acol.r, acol.g, acol.b, 0.85)
			gm.emission = acol

	if status_ring != null:
		var show_st := stun_timer > 0.0 or bind_timer > 0.0 or in_void
		status_ring.visible = show_st
		if show_st:
			var scol := Color(0.42, 0.90, 1.0) if in_void else (Color(0.66, 0.42, 1.0) if bind_timer > 0.0 else Color(1.0, 0.85, 0.25))
			var sm := status_ring.material_override as StandardMaterial3D
			sm.albedo_color = scol
			sm.emission = scol
			status_ring.position.y = 0.22 if bind_timer > 0.0 else 1.15
			status_ring.rotation.y -= dt * 4.2

	if hand_orb != null:
		hand_orb.visible = hand_orb_timer > 0.0
		if hand_orb.visible:
			hand_orb.rotation.y += dt * 9.0
			hand_orb.rotation.x += dt * 6.0

	# Dikey sıçrama / yerçekimi
	position.y += vel.y * dt
	if position.y > 0.0:
		vel.y -= 18.0 * dt
	else:
		position.y = 0.0
		vel.y = 0.0

	# Yatay atılım veya geri itme / eve dönüş
	if dash_timer > 0.0:
		dash_timer = maxf(0.0, dash_timer - dt)
		position.x = lerpf(position.x, dash_target.x, clampf(dt * 16.0, 0.0, 1.0))
	else:
		position.x += vel.x * dt
		vel.x *= exp(-dt * 7.5)
		if bind_timer <= 0.0:
			position.x = lerpf(position.x, home_pos.x, clampf(dt * 3.2, 0.0, 1.0))
		position.x = clampf(position.x, -7.8, 7.8)

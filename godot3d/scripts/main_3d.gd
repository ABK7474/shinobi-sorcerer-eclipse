extends Node3D

const ARENA_PATHS := {
	"valley": "res://assets/models/arena_valley.glb",
	"shibuya": "res://assets/models/arena_shibuya.glb",
	"void": "res://assets/models/arena_void.glb",
	"shrine": "res://assets/models/arena_shrine.glb",
}

const PORTRAIT_PATHS := {
	"hero": "res://assets/ui/hero_portrait.png",
	"boss_rogue": "res://assets/ui/boss_rogue_portrait.png",
	"boss_curse": "res://assets/ui/boss_curse_portrait.png",
	"boss_sukuna": "res://assets/ui/boss_sukuna_portrait.png",
}

const CUTIN_PATHS := {
	"hero": "res://assets/ui/hero_cutin.png",
	"boss_rogue": "res://assets/ui/boss_rogue_cutin.png",
	"boss_curse": "res://assets/ui/boss_curse_cutin.png",
	"boss_sukuna": "res://assets/ui/boss_sukuna_cutin.png",
}

# 3D Sahne Düğümleri
var world_env: WorldEnvironment
var key_light: DirectionalLight3D
var rim_light: DirectionalLight3D
var camera: Camera3D
var arena_holder: Node3D
var arenas: Dictionary = {}
var current_arena_key: String = ""

var hero: Fighter3D
var boss: Fighter3D
var vfx: VFX3D
var audio: AudioManager
var vision: VisionClient

# 3D Domain Clash Işın Düğümleri
var clash_root: Node3D
var clash_beam_l: MeshInstance3D
var clash_beam_r: MeshInstance3D
var clash_core: MeshInstance3D
var clash_light: OmniLight3D

# Kamera Rig
var cam_target_pos := Vector3(0.0, 2.55, 8.8)
var cam_target_look := Vector3(0.0, 1.35, 0.0)
var cam_shake: float = 0.0
var cam_cutin_timer: float = 0.0
var cam_cutin_focus: Fighter3D = null

# Durum Makinesi
# "TITLE" | "CUTSCENE" | "FIGHTING" | "DOMAIN_CLASH" | "STAGE_CLEAR" | "VICTORY" | "GAME_OVER" | "GRIMOIRE"
var state: String = "TITLE"
var prev_state_grimoire: String = "TITLE"
var is_training: bool = false
var chapter_idx: int = 0
var training_boss_idx: int = 0
var active_chapter: Dictionary = GameData.CHAPTERS[0]
var global_t: float = 0.0
var hitstop_timer: float = 0.0

# Aktif Alan / Katon
var active_domain: String = ""
var domain_timer: float = 0.0
var shrine_tick: float = 0.0
var katon_breath_window: float = 0.0
var katon_supercharged: bool = false
var _last_seen_seal: String = ""

# Stil Derecesi & İstatistik
var style_score: float = 0.0
var style_peak: float = 0.0
var combo_hits: int = 0
var combo_timer: float = 0.0
var recent_techs: Array[String] = []
var stat_jutsus: int = 0
var stat_breaks: int = 0
var stat_reflects: int = 0
var stat_max_combo: int = 0
var stat_peak_sps: float = 0.0

# Diyalog
var cutscene_lines: Array = []
var cutscene_idx: int = 0
var cutscene_chars: float = 0.0
var cutscene_after: String = "FIGHTING"

# Domain Clash
var clash_meter: float = 0.48
var clash_timer: float = 0.0
var clash_max_time: float = 7.0

# Font & UI Referansları
var font_bold: Font
var font_reg: Font
var ui_layer: CanvasLayer
var ui_title: Control
var ui_cutscene: Control
var ui_hud: Control
var ui_cutin: Control
var ui_clash: Control
var ui_grimoire: Control
var ui_result: Control
var ui_quick_drawer: Control
var ui_touch_pad: Control
var floating_layer: Control
var touch_enabled: bool = false

# HUD Dinamik Widget'ları
var title_btns: Array[Button] = []
var title_menu_idx: int = 0
var title_status_lbl: Label

var dlg_portrait: TextureRect
var dlg_name: Label
var dlg_role: Label
var dlg_text: Label
var dlg_hint: Label
var dlg_chap_title: Label
var dlg_chap_sub: Label

var hero_hp_bar: ProgressBar
var hero_hp_lbl: Label
var hero_ck_bar: ProgressBar
var hero_ult_bar: ProgressBar
var hero_ult_lbl: Label
var hero_buff_lbl: Label

var boss_portrait_hud: TextureRect
var boss_name_lbl: Label
var boss_sub_lbl: Label
var boss_hp_bar: ProgressBar
var boss_hp_lbl: Label
var boss_status_lbl: Label
var boss_charge_box: Control
var boss_charge_bar: ProgressBar

var pip_rect: TextureRect
var pip_placeholder: Label
var pip_seal_lbl: Label

var style_rank_lbl: Label
var style_sub_lbl: Label
var style_combo_lbl: Label

var cutin_tex: TextureRect
var cutin_kanji: Label
var cutin_title: Label
var cutin_ribbon: ColorRect
var cutin_timer: float = 0.0
var cutin_dur: float = 0.62

var clash_bar_l: ColorRect
var clash_bar_r: ColorRect
var clash_prompt: Label

var res_title: Label
var res_sub: Label
var res_grade: Label
var res_stats: Label
var res_btn_hint: Label
var res_primary_btn: Button
var res_menu_btn: Button
var touch_boss_btn: Button

var floating_texts: Array[Dictionary] = []
var portraits: Dictionary = {}
var cutins: Dictionary = {}

# Otomatik Vulkan 3D Ekran Görüntüsü Denetimi
var audit_mode: bool = false
var audit_step: int = 0
var audit_wait: int = 0
var audit_dir: String = "/home/abk/.gemini/antigravity-cli/brain/a45a89ac-e834-4e47-aea7-03680b7fec4d/scratch"


func _ready() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg == "--screenshot-audit":
			audit_mode = true
	touch_enabled = OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios") or OS.has_feature("web")

	_setup_fonts()
	_load_ui_textures()
	_setup_world_and_camera()
	_setup_arenas()
	_setup_clash_3d()

	audio = AudioManager.new()
	add_child(audio)

	vision = VisionClient.new()
	vision.jutsu_triggered.connect(_on_vision_jutsu)
	add_child(vision)

	vfx = VFX3D.new()
	add_child(vfx)

	hero = Fighter3D.new()
	add_child(hero)
	boss = Fighter3D.new()
	add_child(boss)

	_build_ui()
	_enter_title()


func _load_font_res(path: String) -> FontFile:
	var loaded := ResourceLoader.load(path)
	if loaded is FontFile:
		return loaded.duplicate() as FontFile
	var f := FontFile.new()
	f.load_dynamic_font(path)
	return f


func _setup_fonts() -> void:
	var f_bold := _load_font_res("res://assets/fonts/NotoSans-Bold.ttf")
	var f_reg := _load_font_res("res://assets/fonts/NotoSans-Regular.ttf")
	var f_sym := _load_font_res("res://assets/fonts/DejaVuSans-Bold.ttf")
	var f_cjk := _load_font_res("res://assets/fonts/NotoSerifJP-Subset.otf")

	f_bold.fallbacks = [f_sym, f_cjk]
	f_reg.fallbacks = [f_sym, f_cjk]
	font_bold = f_bold
	font_reg = f_reg


func _load_tex_res(path: String) -> Texture2D:
	var loaded := ResourceLoader.load(path)
	if loaded is Texture2D:
		return loaded
	var img := Image.load_from_file(ProjectSettings.globalize_path(path))
	if img != null:
		return ImageTexture.create_from_image(img)
	return null


func _load_ui_textures() -> void:
	for k in PORTRAIT_PATHS:
		var t := _load_tex_res(PORTRAIT_PATHS[k])
		if t != null:
			portraits[k] = t
	for k in CUTIN_PATHS:
		var t := _load_tex_res(CUTIN_PATHS[k])
		if t != null:
			cutins[k] = t


func _setup_world_and_camera() -> void:
	world_env = WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.03, 0.05, 0.12)
	sky_mat.sky_horizon_color = Color(0.14, 0.18, 0.30)
	sky_mat.ground_bottom_color = Color(0.02, 0.03, 0.06)
	sky_mat.ground_horizon_color = Color(0.08, 0.10, 0.16)
	sky.sky_material = sky_mat
	env.sky = sky
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.glow_enabled = true
	env.glow_intensity = 0.42
	env.glow_bloom = 0.06
	env.glow_hdr_threshold = 1.18
	env.fog_enabled = true
	env.fog_light_color = Color(0.06, 0.09, 0.18)
	env.fog_density = 0.011
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.24, 0.28, 0.42)
	env.ambient_light_energy = 0.48
	world_env.environment = env
	add_child(world_env)

	# Ana yönlü anime ışığı + gölge
	key_light = DirectionalLight3D.new()
	key_light.rotation_degrees = Vector3(-42, 28, 0)
	key_light.light_energy = 1.25
	key_light.shadow_enabled = true
	add_child(key_light)

	# Arka kenar (Rim) dramatik anime ışığı
	rim_light = DirectionalLight3D.new()
	rim_light.rotation_degrees = Vector3(-22, -150, 0)
	rim_light.light_color = Color(0.45, 0.82, 1.0)
	rim_light.light_energy = 0.72
	add_child(rim_light)

	camera = Camera3D.new()
	camera.fov = 44.0
	camera.position = cam_target_pos
	camera.current = true
	add_child(camera)


func _setup_arenas() -> void:
	arena_holder = Node3D.new()
	add_child(arena_holder)
	for k in ARENA_PATHS:
		var ps: PackedScene = load(ARENA_PATHS[k])
		if ps != null:
			var inst := ps.instantiate() as Node3D
			# Blender +Y arka -> Godot -Z arka olması için glTF'de +Y zaten -Z olur, tam kameranın karşısı!
			inst.visible = false
			arena_holder.add_child(inst)
			arenas[k] = inst


func _set_arena(key: String) -> void:
	current_arena_key = key
	for k in arenas:
		arenas[k].visible = (k == key)

	var env := world_env.environment
	var sky_mat := env.sky.sky_material as ProceduralSkyMaterial
	match key:
		"valley":
			sky_mat.sky_top_color = Color(0.02, 0.04, 0.11)
			sky_mat.sky_horizon_color = Color(0.11, 0.19, 0.34)
			env.fog_light_color = Color(0.08, 0.14, 0.25)
			env.fog_density = 0.012
			env.ambient_light_color = Color(0.32, 0.40, 0.58)
			key_light.light_color = Color(0.84, 0.90, 1.0)
			rim_light.light_color = Color(0.38, 0.80, 1.0)
		"shibuya":
			sky_mat.sky_top_color = Color(0.05, 0.02, 0.06)
			sky_mat.sky_horizon_color = Color(0.42, 0.09, 0.13)
			env.fog_light_color = Color(0.24, 0.06, 0.10)
			env.fog_density = 0.015
			env.ambient_light_color = Color(0.45, 0.24, 0.30)
			key_light.light_color = Color(1.0, 0.78, 0.72)
			rim_light.light_color = Color(1.0, 0.24, 0.36)
		"void":
			sky_mat.sky_top_color = Color(0.01, 0.01, 0.03)
			sky_mat.sky_horizon_color = Color(0.05, 0.12, 0.26)
			env.fog_light_color = Color(0.04, 0.09, 0.22)
			env.fog_density = 0.008
			env.ambient_light_color = Color(0.26, 0.48, 0.85)
			key_light.light_color = Color(0.75, 0.92, 1.0)
			rim_light.light_color = Color(0.48, 0.90, 1.0)
		"shrine":
			sky_mat.sky_top_color = Color(0.08, 0.01, 0.02)
			sky_mat.sky_horizon_color = Color(0.50, 0.05, 0.08)
			env.fog_light_color = Color(0.32, 0.03, 0.05)
			env.fog_density = 0.016
			env.ambient_light_color = Color(0.52, 0.14, 0.18)
			key_light.light_color = Color(1.0, 0.55, 0.55)
			rim_light.light_color = Color(1.0, 0.15, 0.24)


func _setup_clash_3d() -> void:
	clash_root = Node3D.new()
	clash_root.visible = false
	add_child(clash_root)

	var orb_sh: Shader = load("res://shaders/energy_orb.gdshader")
	clash_beam_l = MeshInstance3D.new()
	var cl := CylinderMesh.new()
	cl.top_radius = 0.36
	cl.bottom_radius = 0.36
	cl.height = 1.0
	clash_beam_l.mesh = cl
	clash_beam_l.rotation.z = PI * 0.5
	var ml := ShaderMaterial.new()
	ml.shader = orb_sh
	ml.set_shader_parameter("mid_color", Color(0.18, 0.78, 1.0))
	ml.set_shader_parameter("edge_color", Color(0.06, 0.32, 0.95))
	ml.set_shader_parameter("intensity", 1.55)
	clash_beam_l.material_override = ml
	clash_root.add_child(clash_beam_l)

	clash_beam_r = MeshInstance3D.new()
	clash_beam_r.mesh = cl.duplicate()
	clash_beam_r.rotation.z = PI * 0.5
	var mr := ShaderMaterial.new()
	mr.shader = orb_sh
	mr.set_shader_parameter("mid_color", Color(1.0, 0.12, 0.24))
	mr.set_shader_parameter("edge_color", Color(0.68, 0.03, 0.10))
	mr.set_shader_parameter("intensity", 1.55)
	clash_beam_r.material_override = mr
	clash_root.add_child(clash_beam_r)

	clash_core = MeshInstance3D.new()
	var sp := SphereMesh.new()
	sp.radius = 0.72
	sp.height = 1.44
	clash_core.mesh = sp
	var mc := ShaderMaterial.new()
	mc.shader = orb_sh
	mc.set_shader_parameter("core_color", Color(1, 0.96, 0.88))
	mc.set_shader_parameter("mid_color", Color(1.0, 0.75, 0.30))
	mc.set_shader_parameter("edge_color", Color(0.80, 0.25, 0.95))
	mc.set_shader_parameter("intensity", 1.75)
	clash_core.material_override = mc
	clash_root.add_child(clash_core)

	clash_light = OmniLight3D.new()
	clash_light.light_color = Color(0.95, 0.75, 1.0)
	clash_light.light_energy = 4.2
	clash_light.omni_range = 12.0
	clash_root.add_child(clash_light)


# ------------------------------------------------------------------ DURUM GEÇİŞLERİ
func _clear_floating_texts() -> void:
	for item in floating_texts:
		if is_instance_valid(item["node"]):
			item["node"].queue_free()
	floating_texts.clear()


func _enter_title() -> void:
	state = "TITLE"
	vfx.clear_all()
	_clear_floating_texts()
	clash_root.visible = false
	_set_arena("shibuya")
	hero.setup("hero", "RENJI", "res://assets/models/hero_renji.glb", Vector3(-3.2, 0, 0), true, 100.0, Color(0.35, 0.88, 1.0))
	boss.setup("boss_sukuna", "RYOMEN SUKUNA", "res://assets/models/boss_sukuna.glb", Vector3(3.2, 0, 0), false, 940.0, Color(1.0, 0.20, 0.32))
	audio.play_bgm("menu")
	_sync_ui_visibility()


func start_story() -> void:
	is_training = false
	chapter_idx = 0
	stat_jutsus = 0
	stat_breaks = 0
	stat_reflects = 0
	stat_max_combo = 0
	stat_peak_sps = 0.0
	_start_cutscene(0, false)


func start_training() -> void:
	is_training = true
	training_boss_idx = 0
	_begin_fight(GameData.CHAPTERS[0])


func _start_cutscene(idx: int, is_outro: bool) -> void:
	chapter_idx = idx
	active_chapter = GameData.CHAPTERS[idx]
	state = "CUTSCENE"
	vfx.clear_all()
	_clear_floating_texts()
	clash_root.visible = false
	_set_arena(active_chapter["arena"])
	hero.setup("hero", "RENJI", "res://assets/models/hero_renji.glb", Vector3(-3.3, 0, 0), true, 100.0, Color(0.35, 0.88, 1.0))
	boss.setup(active_chapter["boss_key"], active_chapter["boss_name"], active_chapter["boss_model"], Vector3(3.3, 0, 0), false, active_chapter["boss_hp"], active_chapter["accent"])

	cutscene_lines = active_chapter["outro"] if is_outro else active_chapter["intro"]
	cutscene_idx = 0
	cutscene_chars = 0.0
	cutscene_after = ("VICTORY" if idx >= GameData.CHAPTERS.size() - 1 else "STAGE_CLEAR") if is_outro else "FIGHTING"
	dlg_chap_title.text = active_chapter["title"]
	dlg_chap_sub.text = "%s  •  %s" % [active_chapter["subtitle"], active_chapter["boss_kanji"]]
	audio.play_bgm("menu")
	_refresh_cutscene_line()
	_sync_ui_visibility()


func _begin_fight(ch: Dictionary) -> void:
	active_chapter = ch
	state = "FIGHTING"
	vfx.clear_all()
	_clear_floating_texts()
	clash_root.visible = false
	active_domain = ""
	domain_timer = 0.0
	katon_breath_window = 0.0
	katon_supercharged = false
	style_score = 0.0
	style_peak = 0.0
	combo_hits = 0
	combo_timer = 0.0
	recent_techs.clear()

	_set_arena(ch["arena"])
	hero.setup("hero", "RENJI", "res://assets/models/hero_renji.glb", Vector3(-4.0, 0, 0), true, 100.0, Color(0.35, 0.88, 1.0))
	if is_training:
		hero.ultimate = 100.0
	boss.setup(ch["boss_key"], ch["boss_name"], ch["boss_model"], Vector3(4.0, 0, 0), false, ch["boss_hp"], ch["accent"])
	boss.ai_timer = 1.8

	boss_portrait_hud.texture = portraits.get(ch["boss_key"], null)
	boss_name_lbl.text = ch["boss_name"]
	boss_sub_lbl.text = "%s  •  %s" % [ch["boss_kanji"], ch["boss_title"]]
	audio.play_bgm(ch["bgm"])
	audio.play_sfx("cutin_boom", -3.0)
	_spawn_floating_2d(Vector2(640, 230), "BAŞLA!  戦闘開始", Color(1.0, 0.88, 0.36), 44, 1.2)
	_sync_ui_visibility()


func start_domain_clash() -> void:
	boss.domain_clash_used = true
	boss.charge_timer = 0.0
	boss.charge_attack = ""
	boss.stun_timer = 0.0
	boss.bind_timer = 0.0
	vfx.clear_all()
	_clear_floating_texts()
	state = "DOMAIN_CLASH"
	clash_meter = 0.48
	clash_timer = 0.0
	_set_arena("shrine")
	hero.position = Vector3(-4.4, 0, 0)
	boss.position = Vector3(4.4, 0, 0)
	hero.play_anim("CastBeam", true)
	boss.play_anim("DomainPose", true)
	clash_root.visible = true
	_trigger_cutin("boss_sukuna", "Malevolent Shrine!", "領域展開・伏魔御廚子", Color(1.0, 0.16, 0.28), boss)
	audio.play_sfx("shrine_open", 0.0)
	cam_shake = 0.45
	_sync_ui_visibility()


# ------------------------------------------------------------------ 14 TEKNİK (TAM 3D!)
func _on_vision_jutsu(jname: String, sps: float) -> void:
	trigger_jutsu(jname, sps)


func trigger_jutsu(jname: String, sps: float = 2.0) -> void:
	var spec := GameData.get_tech(jname)
	if spec.is_empty():
		return

	if state == "DOMAIN_CLASH":
		var boost := 0.24 if bool(spec["domain"]) else 0.14
		clash_meter = minf(1.0, clash_meter + boost)
		audio.play_sfx("seal_snap", 0.0)
		cam_shake = maxf(cam_shake, 0.22)
		_spawn_floating_2d(Vector2(540, 290), "+%d%% ALAN GÜCÜ!" % int(boost * 100), spec["accent"], 28, 0.7)
		return

	if state != "FIGHTING":
		return

	if not is_training:
		if bool(spec["domain"]) and hero.ultimate < 99.5:
			_spawn_floating_2d(Vector2(360, 260), "ALAN BARI %100 OLMALI!", Color(1.0, 0.42, 0.45), 24, 0.9)
			audio.play_sfx("block", -3.0)
			return
		if hero.chakra < float(spec["cost"]):
			_spawn_floating_2d(Vector2(360, 260), "YETERSİZ ÇAKRA! (Kage Bunshin / Kawarimi)", Color(1.0, 0.65, 0.30), 22, 0.95)
			audio.play_sfx("block", -3.0)
			return
		hero.chakra = maxf(0.0, hero.chakra - float(spec["cost"]))
		if bool(spec["domain"]):
			hero.ultimate = 0.0

	stat_jutsus += 1
	stat_peak_sps = maxf(stat_peak_sps, sps)
	var spd_mult := 1.0 + clampf((sps - 1.4) * 0.16, 0.0, 0.45)
	var dom_mult := 1.50 if active_domain == "void" else 1.0
	var dmg_mult := spd_mult * dom_mult

	hero.set_aura(spec["accent"], 0.65)
	audio.play_sfx("seal_snap", -4.0)
	var cast_pos := hero.position + Vector3(1.05, 1.32, 0.0)

	match jname:
		"Kage Bunshin no Jutsu":
			hero.play_anim("SealWeave", false, 0.45)
			audio.play_sfx("poof", -1.0)
			hero.chakra = minf(100.0, hero.chakra + 16.0)
			hero.ultimate = minf(100.0, hero.ultimate + 8.0)
			vfx.spawn_shadow_clones(hero.position)
			_spawn_world_text(hero.position + Vector3(0, 2.3, 0), "KAGE BUNSHIN! +16 ÇAKRA", spec["accent"], 24)
			_register_style(jname, 12.0)

		"Katon: Housenka":
			hero.play_anim("CastBeam", false, 0.45)
			audio.play_sfx("fire_whoosh", -2.0)
			for dy in [-0.45, 0.0, 0.45]:
				vfx.spawn_energy_projectile("player", "katon_small", cast_pos + Vector3(0.2, dy * 0.4, dy * 0.3), Vector3(11.5, dy * 0.4, -dy * 0.3), 0.34, 21.0 * dmg_mult, Color(1, 0.96, 0.78), Color(1, 0.50, 0.14), Color(1, 0.18, 0.04))
			vfx.spawn_burst(cast_pos, Color(1, 0.55, 0.15), 14, 4.5)
			_register_style(jname, 14.0)

		"Chidori":
			hero.play_anim("DashAttack", false, 0.55)
			audio.play_sfx("chidori", 0.0)
			audio.play_sfx("cutin_boom", -3.0)
			_trigger_cutin("hero", "Chidori!", spec["kanji"], spec["accent"], hero)
			hero.show_hand_orb(Color(0.32, 0.88, 1.0), Color(0.10, 0.42, 1.0), 0.65)
			hero.dash_timer = 0.44
			hero.dash_target = Vector3(boss.position.x - 1.55, 0, 0)
			hero.dash_kind = "chidori"
			hero.dash_hit_done = false
			hero.invuln_timer = maxf(hero.invuln_timer, 0.60)
			vfx.spawn_lightning_arc(cast_pos, boss.position + Vector3(0, 1.3, 0), Color(0.35, 0.88, 1.0))
			_register_style(jname, 22.0)

		"Rasengan":
			hero.play_anim("CastBeam", false, 0.52)
			audio.play_sfx("rasengan_boom", 0.0)
			_trigger_cutin("hero", "Rasengan!", spec["kanji"], spec["accent"], hero)
			hero.show_hand_orb(Color(0.28, 0.82, 1.0), Color(0.08, 0.36, 0.98), 0.45)
			vfx.spawn_energy_projectile("player", "rasengan", cast_pos + Vector3(0.35, 0, 0), Vector3(10.8, 0, 0), 0.62, 70.0 * dmg_mult, Color(0.95, 0.98, 1.0), Color(0.28, 0.82, 1.0), Color(0.08, 0.36, 0.98), {"stun": 1.3, "knockback": 4.2})
			_register_style(jname, 20.0)

		"Katon: Goukakyuu no Jutsu":
			hero.play_anim("CastBeam", false, 0.65)
			audio.play_sfx("fire_whoosh", 0.0)
			audio.play_sfx("cutin_boom", -2.0)
			_trigger_cutin("hero", "Katon: Goukakyuu!", spec["kanji"], spec["accent"], hero)
			katon_breath_window = 1.65
			katon_supercharged = vision.breath_blowing
			var bonus := 1.65 if katon_supercharged else 1.0
			var rad := 1.18 if katon_supercharged else 0.86
			vfx.spawn_energy_projectile("player", "katon_big", cast_pos + Vector3(0.55, 0.1, 0), Vector3(8.8, 0, 0), rad, 98.0 * dmg_mult * bonus, Color(1.0, 0.96, 0.72), Color(1.0, 0.42, 0.08), Color(0.95, 0.10, 0.02), {"knockback": 4.0, "intensity": 4.2})
			if katon_supercharged:
				_spawn_world_text(hero.position + Vector3(0.8, 2.5, 0), "ÜFLEME SÜPER ATEŞ x1.65!", Color(1.0, 0.88, 0.25), 28)
			else:
				_spawn_world_text(hero.position + Vector3(0.8, 2.5, 0), "MİKROFONA ÜFLE = SÜPER ATEŞ!", Color(1.0, 0.72, 0.35), 21)
			_register_style(jname, 26.0)

		"Infinite Void":
			hero.play_anim("DomainPose", false, 0.85)
			audio.play_sfx("void_open", 0.0)
			audio.play_sfx("cutin_boom", 0.0)
			_trigger_cutin("hero", "Infinite Void", spec["kanji"], spec["accent"], hero)
			active_domain = "void"
			domain_timer = 6.2
			_set_arena("void")
			vfx.spawn_shockwave_dome(hero.position + Vector3(0, 1.2, 0), Color(0.42, 0.90, 1.0), 16.0, 0.75)
			boss.stun_timer = maxf(boss.stun_timer, 6.2)
			boss.charge_timer = 0.0
			boss.charge_attack = ""
			_spawn_floating_2d(Vector2(640, 210), "ALAN AÇILIMI: SONSUZ BOŞLUK!", Color(0.52, 0.92, 1.0), 34, 1.5)
			_register_style(jname, 34.0)

		"Malevolent Shrine":
			hero.play_anim("DomainPose", false, 0.85)
			audio.play_sfx("shrine_open", 0.0)
			audio.play_sfx("cutin_boom", 0.0)
			_trigger_cutin("hero", "Malevolent Shrine", spec["kanji"], spec["accent"], hero)
			active_domain = "shrine"
			domain_timer = 6.2
			shrine_tick = 0.12
			_set_arena("shrine")
			vfx.spawn_shockwave_dome(hero.position + Vector3(0, 1.2, 0), Color(1.0, 0.16, 0.28), 16.0, 0.75)
			_spawn_floating_2d(Vector2(640, 210), "ALAN AÇILIMI: KÖTÜCÜL TAPINAK!", Color(1.0, 0.28, 0.38), 34, 1.5)
			_register_style(jname, 34.0)

		"Hollow Purple":
			hero.play_anim("CastBeam", false, 0.65)
			audio.play_sfx("hollow_purple", 0.0)
			audio.play_sfx("cutin_boom", -1.0)
			_trigger_cutin("hero", "Hollow Purple!", spec["kanji"], spec["accent"], hero)
			vfx.spawn_energy_projectile("player", "hollow_purple", cast_pos + Vector3(0.65, 0.15, 0), Vector3(9.6, 0, 0), 1.05, 128.0 * dmg_mult, Color(0.98, 0.88, 1.0), Color(0.76, 0.26, 1.0), Color(0.36, 0.06, 0.90), {"piercing": true, "stun": 1.1, "knockback": 5.2, "intensity": 4.4})
			cam_shake = maxf(cam_shake, 0.32)
			_register_style(jname, 28.0)

		"Black Flash":
			hero.play_anim("DashAttack", false, 0.55)
			audio.play_sfx("black_flash", 0.0)
			_trigger_cutin("hero", "Black Flash!", spec["kanji"], spec["accent"], hero)
			hero.dash_timer = 0.36
			hero.dash_target = Vector3(boss.position.x - 1.45, 0, 0)
			hero.dash_kind = "black_flash"
			hero.dash_hit_done = false
			hero.invuln_timer = maxf(hero.invuln_timer, 0.60)
			_register_style(jname, 28.0)

		"Shinra Tensei":
			hero.play_anim("CastBeam", false, 0.50)
			audio.play_sfx("shinra", 0.0)
			cam_shake = maxf(cam_shake, 0.30)
			vfx.spawn_shockwave_dome(hero.position + Vector3(0, 1.2, 0), Color(0.72, 0.94, 1.0), 9.0, 0.55)
			var reflected := 0
			for p in vfx.projectiles:
				if p["owner"] == "boss":
					p["owner"] = "player"
					p["vel"] = Vector3(absf(p["vel"].x) * 1.65 + 4.0, -p["vel"].y * 0.4, 0)
					p["damage"] = maxf(46.0, float(p["damage"]) * 2.5)
					p["reflected"] = true
					p["hit_boss"] = false
					reflected += 1
					vfx.spawn_burst(p["node"].position, Color(0.55, 0.95, 1.0), 14, 5.5)
			if reflected > 0:
				stat_reflects += reflected
				hero.ultimate = minf(100.0, hero.ultimate + 18.0 * reflected)
				_spawn_world_text(hero.position + Vector3(1.2, 2.5, 0), "YANSITMA x%d! (2.5x HASAR)" % reflected, Color(0.50, 0.96, 1.0), 30)
				_register_style(jname, 24.0 + reflected * 8.0)
			else:
				_damage_boss(36.0 * dmg_mult, 5.5, 0.75, "SHINRA TENSEI!", spec["accent"], false)
				_register_style(jname, 14.0)

		"Kage Mane no Jutsu":
			hero.play_anim("SealWeave", false, 0.50)
			audio.play_sfx("kage_mane", -1.0)
			boss.bind_timer = 3.6
			boss.charge_timer = 0.0
			boss.charge_attack = ""
			vfx.spawn_kage_mane(hero.position, boss.position, 3.6)
			_spawn_world_text(boss.position + Vector3(0, 2.5, 0), "GÖLGE BAĞI! (3.6 sn)", Color(0.74, 0.58, 1.0), 28)
			hero.ultimate = minf(100.0, hero.ultimate + 12.0)
			_register_style(jname, 16.0)

		"Kawarimi no Jutsu":
			hero.play_anim("SealWeave", false, 0.35)
			audio.play_sfx("kawarimi", 0.0)
			audio.play_sfx("poof", -2.0)
			vfx.spawn_kawarimi_log(hero.position)
			hero.invuln_timer = 2.6
			hero.vel.y = 7.2
			hero.position.x = maxf(-6.8, hero.position.x - 1.4)
			hero.chakra = minf(100.0, hero.chakra + 22.0)
			hero.ultimate = minf(100.0, hero.ultimate + 10.0)
			_spawn_world_text(hero.position + Vector3(0, 2.4, 0), "KAWARIMI! DOKUNULMAZ +22 ÇK", Color(0.96, 0.84, 0.50), 24)
			_register_style(jname, 14.0)

		"Suiton: Suiryuudan no Jutsu":
			hero.play_anim("CastBeam", false, 0.55)
			audio.play_sfx("suiton", 0.0)
			vfx.spawn_energy_projectile("player", "suiton", cast_pos + Vector3(0.4, 0, 0), Vector3(10.0, 0, 0), 0.58, 80.0 * dmg_mult, Color(0.88, 0.98, 1.0), Color(0.20, 0.72, 1.0), Color(0.05, 0.35, 0.85), {"extinguishes_fire": true, "stun": 0.85, "knockback": 4.8})
			_register_style(jname, 20.0)

		"Kuchiyose no Jutsu":
			hero.play_anim("CastBeam", false, 0.65)
			audio.play_sfx("gamabunta", 0.0)
			_trigger_cutin("hero", "Kuchiyose: Gamabunta!", spec["kanji"], spec["accent"], hero)
			cam_shake = maxf(cam_shake, 0.40)
			vfx.spawn_gamabunta_summon(boss.position)
			hero.hp = minf(hero.max_hp, hero.hp + 26.0)
			hero.chakra = minf(100.0, hero.chakra + 30.0)
			_damage_boss(84.0 * dmg_mult, 4.5, 1.5, "GAMABUNTA ŞOKU!", Color(1.0, 0.80, 0.30), false)
			_spawn_world_text(hero.position + Vector3(0, 2.4, 0), "+26 CAN  +30 ÇAKRA!", Color(0.45, 1.0, 0.65), 25)
			_register_style(jname, 24.0)


func _trigger_cutin(char_key: String, title_txt: String, kanji_txt: String, accent: Color, focus_fighter: Fighter3D) -> void:
	cutin_timer = cutin_dur
	cam_cutin_timer = cutin_dur
	cam_cutin_focus = focus_fighter
	cutin_tex.texture = cutins.get(char_key, null)
	cutin_kanji.text = kanji_txt
	cutin_title.text = title_txt.to_upper()
	cutin_title.add_theme_color_override("font_color", accent)
	cutin_ribbon.color = Color(accent.r, accent.g, accent.b, 0.32)
	ui_cutin.visible = true


func _damage_boss(amount: float, knockback: float, stun: float, label: String, col: Color, can_counter: bool) -> void:
	var is_counter := false
	if can_counter and boss.charge_timer > 0.0:
		is_counter = true
		amount += 65.0
		stun = maxf(stun, 2.3)
		knockback = maxf(knockback, 5.5)
		boss.charge_timer = 0.0
		boss.charge_attack = ""
		stat_breaks += 1
		hero.ultimate = minf(100.0, hero.ultimate + 34.0)
		audio.play_sfx("counter_break", 0.0)
		cam_shake = 0.45
		hitstop_timer = 0.095
		_spawn_world_text(boss.position + Vector3(0, 3.0, 0), "COUNTER BREAK!!", Color(1.0, 0.92, 0.30), 38)
		_register_style("COUNTER_BREAK", 32.0)

	var dmg := maxf(1.0, amount)
	boss.hp = maxf(0.0, boss.hp - dmg)
	boss.hit_flash = 1.0
	boss.play_anim("HitReact", false, 0.38)
	if stun > 0.0:
		boss.stun_timer = maxf(boss.stun_timer, stun)
	if knockback > 0.0 and boss.bind_timer <= 0.0:
		boss.vel.x = maxf(boss.vel.x, knockback)
	hero.ultimate = minf(100.0, hero.ultimate + minf(18.0, dmg * 0.16))

	if not is_counter:
		audio.play_sfx("hit_heavy" if dmg >= 55.0 else "hit_light", -2.0)
		cam_shake = maxf(cam_shake, clampf(0.12 + dmg * 0.0025, 0.12, 0.38))
		hitstop_timer = maxf(hitstop_timer, 0.055 if dmg >= 65.0 else 0.024)

	var txt := "-%d" % int(round(dmg)) if label == "" else "%s -%d" % [label, int(round(dmg))]
	_spawn_world_text(boss.position + Vector3(randf_range(-0.4, 0.4), 2.35, 0), txt, col, 32 if dmg >= 70.0 else 26)
	vfx.spawn_burst(boss.position + Vector3(-0.3, 1.35, 0), col, 20 if dmg >= 55.0 else 12, 6.0)

	if is_training and boss.hp <= 1.0:
		boss.hp = boss.max_hp
		_spawn_world_text(boss.position + Vector3(0, 2.8, 0), "ANTRENMAN CANI YENİLENDİ!", Color(0.45, 1.0, 0.68), 24)
		return

	if not is_training and bool(active_chapter["domain_clash"]) and not boss.domain_clash_used and boss.hp > 0.0 and boss.hp <= boss.max_hp * 0.56:
		start_domain_clash()
		return

	if boss.hp <= 0.0 and not is_training:
		audio.play_sfx("victory", 0.0)
		vfx.spawn_burst(boss.position + Vector3(0, 1.3, 0), Color(1.0, 0.85, 0.35), 40, 8.0, 0.22, 0.8)
		_start_cutscene(chapter_idx, true)


func _damage_hero(amount: float, label: String = "HASAR") -> void:
	if hero.invuln_timer > 0.0:
		_spawn_world_text(hero.position + Vector3(0, 2.4, 0), "SIYRILDI!", Color(0.48, 0.96, 1.0), 26)
		audio.play_sfx("block", -2.0)
		return
	if is_training:
		amount *= 0.25
	hero.hp = maxf(1.0 if is_training else 0.0, hero.hp - amount)
	hero.hit_flash = 1.0
	hero.vel.x = -3.8
	hero.play_anim("HitReact", false, 0.36)
	style_score = maxf(0.0, style_score - 24.0)
	combo_hits = 0
	audio.play_sfx("hit_heavy", -1.0)
	cam_shake = maxf(cam_shake, 0.28)
	_spawn_world_text(hero.position + Vector3(0, 2.3, 0), "%s -%d" % [label, int(round(amount))], Color(1.0, 0.30, 0.38), 28)
	vfx.spawn_burst(hero.position + Vector3(0.3, 1.3, 0), Color(1.0, 0.25, 0.35), 16, 5.2)

	if hero.hp <= 0.0 and not is_training:
		audio.play_sfx("defeat", 0.0)
		state = "GAME_OVER"
		_show_result()


func _register_style(tech: String, pts: float) -> void:
	var rep := 0
	for i in range(maxi(0, recent_techs.size() - 3), recent_techs.size()):
		if recent_techs[i] == tech:
			rep += 1
	var mult := maxf(0.35, 1.0 - 0.28 * rep)
	style_score = minf(150.0, style_score + pts * mult)
	style_peak = maxf(style_peak, style_score)
	combo_hits += 1
	stat_max_combo = maxi(stat_max_combo, combo_hits)
	combo_timer = 4.2
	recent_techs.append(tech)
	if recent_techs.size() > 8:
		recent_techs.pop_front()


func _get_rank_info(sc: float) -> Array:
	var ranks := [
		[0.0, "D", "DULL", Color(0.65, 0.70, 0.78)],
		[16.0, "C", "CHAKRA", Color(0.38, 0.80, 1.0)],
		[34.0, "B", "BLAZING", Color(0.32, 0.94, 0.62)],
		[54.0, "A", "AWAKENED", Color(1.0, 0.80, 0.28)],
		[76.0, "S", "SHINOBI", Color(1.0, 0.45, 0.22)],
		[100.0, "SS", "SORCERER", Color(0.84, 0.34, 1.0)],
		[128.0, "S++", "SPECIAL GRADE", Color(1.0, 0.18, 0.38)],
	]
	var chosen: Array = ranks[0]
	for r in ranks:
		if sc >= float(r[0]):
			chosen = r
	return chosen


# ------------------------------------------------------------------ ANA DÖNGÜ
func _process(delta: float) -> void:
	var dt := minf(delta, 0.05)
	global_t += dt

	if audit_mode:
		_step_screenshot_audit()

	# Yeni mühür sesi & Domain Clash itişi
	if vision.current_seal != "" and vision.current_seal != _last_seen_seal:
		if state == "DOMAIN_CLASH":
			clash_meter = minf(1.0, clash_meter + 0.11)
			audio.play_sfx("seal_snap", -1.0)
	_last_seen_seal = vision.current_seal

	if cutin_timer > 0.0:
		cutin_timer = maxf(0.0, cutin_timer - dt)
		ui_hud.visible = false
		if cutin_timer == 0.0:
			ui_cutin.visible = false
			_sync_ui_visibility()

	vfx.tick_temps(dt)
	_update_floating_texts(dt)

	match state:
		"TITLE":
			hero.tick(dt)
			boss.tick(dt)
			var cam_ang := sin(global_t * 0.30) * 0.28
			cam_target_pos = Vector3(sin(cam_ang) * 9.4, 2.35, cos(cam_ang) * 9.4)
			cam_target_look = Vector3(0.0, 1.55, -2.0)
			title_status_lbl.text = (
				"● KAMERA + RTX GPU AKTİF (%.0f FPS)    |    MÜZİK: %s [M]    |    [↑/↓ + ENTER veya TIKLA]" % [vision.cam_fps, "KAPALI" if audio.bgm_muted else "AÇIK"]
				if vision.camera_ok
				else "● KLAVYE & UDP SENSÖR HAZIR (1-0 / Q-R)    |    MÜZİK: %s [M]    |    [↑/↓ + ENTER veya TIKLA]" % ["KAPALI" if audio.bgm_muted else "AÇIK"]
			)

		"CUTSCENE":
			hero.tick(dt)
			boss.tick(dt)
			if cutscene_idx < cutscene_lines.size():
				var line: Dictionary = cutscene_lines[cutscene_idx]
				var full_txt: String = line["text"]
				if cutscene_chars < full_txt.length():
					cutscene_chars = minf(float(full_txt.length()), cutscene_chars + dt * 52.0)
					dlg_text.text = full_txt.substr(0, int(cutscene_chars))
				if line["side"] == "left":
					cam_target_pos = Vector3(-1.4, 2.05, 5.2)
					cam_target_look = Vector3(-3.0, 1.45, 0.0)
				else:
					cam_target_pos = Vector3(1.4, 2.05, 5.2)
					cam_target_look = Vector3(3.0, 1.45, 0.0)

		"FIGHTING":
			_tick_fighting(dt)

		"DOMAIN_CLASH":
			_tick_domain_clash(dt)

	_update_camera(dt)
	if state == "FIGHTING":
		_update_hud()


func _tick_fighting(dt: float) -> void:
	var sim_dt := dt * 0.14 if cutin_timer > 0.0 else dt
	if hitstop_timer > 0.0:
		hitstop_timer = maxf(0.0, hitstop_timer - dt)
		return

	if combo_timer > 0.0:
		combo_timer = maxf(0.0, combo_timer - sim_dt)
		if combo_timer == 0.0:
			combo_hits = 0
	style_score = maxf(0.0, style_score - (3.0 if combo_timer <= 0.0 else 0.85) * sim_dt)

	if is_training:
		hero.chakra = 100.0
		hero.ultimate = 100.0
	else:
		hero.chakra = minf(100.0, hero.chakra + 7.5 * sim_dt)

	# Katon üfleme süper şarjı
	if katon_breath_window > 0.0:
		katon_breath_window = maxf(0.0, katon_breath_window - sim_dt)
		if vision.breath_blowing and not katon_supercharged:
			katon_supercharged = true
			for p in vfx.projectiles:
				if p["owner"] == "player" and p["kind"] == "katon_big":
					p["radius"] = 1.25
					p["damage"] *= 1.65
					p["node"].scale = Vector3.ONE * 1.45
					_spawn_world_text(p["node"].position + Vector3(0, 1.3, 0), "ÜFLEME SÜPER ATEŞ x1.65!", Color(1.0, 0.88, 0.25), 28)
					audio.play_sfx("fire_whoosh", 0.0)

	# Aktif 3D Alan
	if active_domain != "":
		domain_timer -= sim_dt
		if active_domain == "shrine":
			shrine_tick -= sim_dt
			if shrine_tick <= 0.0:
				shrine_tick = 0.24
				audio.play_sfx("slash", -4.0)
				vfx.spawn_slash_arc(boss.position + Vector3(0, 1.35, 0), Color(1.0, 0.14, 0.28), 3.0)
				_damage_boss(18.0, 0.0, 0.0, "CLEAVE", Color(1.0, 0.26, 0.36), false)
		if domain_timer <= 0.0:
			active_domain = ""
			_set_arena(active_chapter["arena"])
			vfx.spawn_shockwave_dome(Vector3(0, 1.5, 0), Color(1, 1, 1), 16.0, 0.55)
			audio.play_sfx("domain_shatter", -3.0)

	hero.tick(sim_dt, false)
	boss.tick(sim_dt, active_domain == "void")

	# Hero Dash çarpışması (Chidori / Black Flash!)
	if hero.dash_timer > 0.0 and not hero.dash_hit_done and absf(hero.position.x - hero.dash_target.x) < 0.75:
		hero.dash_hit_done = true
		var dm := 1.50 if active_domain == "void" else 1.0
		if hero.dash_kind == "chidori":
			for _i in range(4):
				vfx.spawn_lightning_arc(hero.position + Vector3(0.6, 1.3, 0), boss.position + Vector3(0, 1.3, 0), Color(0.32, 0.88, 1.0))
			_damage_boss(80.0 * dm, 4.5, 1.15, "CHIDORI!", Color(0.35, 0.90, 1.0), true)
		elif hero.dash_kind == "black_flash":
			vfx.spawn_shockwave_dome(boss.position + Vector3(0, 1.35, 0), Color(1.0, 0.14, 0.32), 7.5, 0.45)
			for _i in range(6):
				vfx.spawn_lightning_arc(boss.position + Vector3(0, 1.3, 0), boss.position + Vector3(randf_range(-2.6, 2.6), randf_range(0.3, 3.2), randf_range(-2.0, 2.0)), Color(1.0, 0.12, 0.30), Color(0.05, 0.0, 0.08), 0.32, 0.45)
			hero.ultimate = minf(100.0, hero.ultimate + 28.0)
			_damage_boss(114.0 * dm, 5.8, 1.5, "黒閃 BLACK FLASH!!", Color(1.0, 0.20, 0.38), true)

	# 3D Gölge Klonları güncelle
	var alive_clones: Array[Dictionary] = []
	for cl in vfx.clones:
		cl["life"] -= sim_dt
		var cnode: Node3D = cl["node"]
		if cl["life"] <= 0.0 or cl["hp"] <= 0 or not is_instance_valid(cnode):
			if is_instance_valid(cnode):
				vfx.spawn_burst(cnode.position + Vector3(0, 1.0, 0), Color(0.85, 0.95, 1.0), 10, 3.5)
				cnode.queue_free()
			continue
		if cnode.position.x < boss.position.x - 1.4:
			cnode.position.x += float(cl["speed"]) * sim_dt
		else:
			cl["cd"] -= sim_dt
			if cl["cd"] <= 0.0:
				cl["cd"] = 0.75
				vfx.spawn_slash_arc(boss.position + Vector3(0, 1.3, 0), Color(0.45, 0.90, 1.0), 2.0)
				_damage_boss(16.0, 0.0, 0.0, "KLON", Color(0.48, 0.90, 1.0), false)
		alive_clones.append(cl)
	vfx.clones = alive_clones

	_tick_projectiles(sim_dt)
	_tick_boss_ai(sim_dt)

	# Dinamik Naruto Storm 3D Arena Kamerası
	var mid_x := (hero.position.x + boss.position.x) * 0.5
	var dist := absf(boss.position.x - hero.position.x)
	var cam_z := clampf(6.8 + dist * 0.38, 7.6, 10.6)
	cam_target_pos = Vector3(mid_x + sin(global_t * 0.5) * 0.35, 2.55, cam_z)
	cam_target_look = Vector3(mid_x, 1.35, 0.0)


func _tick_projectiles(dt: float) -> void:
	# Mermi-mermi etkileşimi
	var remove_set: Dictionary = {}
	for i in range(vfx.projectiles.size()):
		var p1 := vfx.projectiles[i]
		if remove_set.has(i) or p1["owner"] != "player":
			continue
		for j in range(vfx.projectiles.size()):
			var p2 := vfx.projectiles[j]
			if remove_set.has(j) or p2["owner"] != "boss":
				continue
			if p1["node"].position.distance_to(p2["node"].position) < (float(p1["radius"]) + float(p2["radius"]) + 0.35):
				if bool(p1["piercing"]):
					remove_set[j] = true
					vfx.spawn_burst(p2["node"].position, Color(0.80, 0.32, 1.0), 14, 5.0)
				elif bool(p1["extinguishes_fire"]) and (p2["kind"] == "katon_small" or p2["kind"] == "fuga_arrow"):
					remove_set[j] = true
					vfx.spawn_burst(p2["node"].position, Color(0.85, 0.96, 1.0), 18, 4.5)
					_spawn_world_text(p2["node"].position + Vector3(0, 0.9, 0), "ATEŞ SÖNDÜRÜLDÜ!", Color(0.45, 0.90, 1.0), 22)

	var alive: Array[Dictionary] = []
	for i in range(vfx.projectiles.size()):
		var p := vfx.projectiles[i]
		var node: Node3D = p["node"]
		if remove_set.has(i) or not is_instance_valid(node):
			if is_instance_valid(node):
				node.queue_free()
			continue
		p["age"] += dt
		if float(p["age"]) > float(p["max_age"]) or absf(node.position.x) > 14.0:
			node.queue_free()
			continue
		node.position += p["vel"] * dt
		if p["kind"] == "suiton":
			for c_idx in range(node.get_child_count()):
				var ch_n := node.get_child(c_idx)
				if ch_n is MeshInstance3D:
					ch_n.position.y = sin(float(p["age"]) * 13.0 - c_idx * 0.65) * 0.32
		elif p["kind"] != "kunai" and p["kind"] != "fuga_arrow" and p["kind"] != "dismantle":
			node.rotation.y += dt * 7.5
			node.rotation.x += dt * 4.2

		var hit := false
		if p["owner"] == "player":
			if not bool(p["hit_boss"]) and absf(node.position.x - boss.position.x) < (float(p["radius"]) + 0.95):
				p["hit_boss"] = true
				var lbl := "YANSITMA!" if bool(p["reflected"]) else ""
				_damage_boss(float(p["damage"]), float(p["knockback"]), float(p["stun"]), lbl, p["color"], false)
				if not bool(p["piercing"]):
					hit = true
		else:
			for cl in vfx.clones:
				if cl["hp"] > 0 and is_instance_valid(cl["node"]) and absf(node.position.x - cl["node"].position.x) < (float(p["radius"]) + 0.72):
					cl["hp"] = 0
					audio.play_sfx("poof", -2.0)
					_spawn_world_text(cl["node"].position + Vector3(0, 2.1, 0), "KLON KORUDU!", Color(0.45, 0.92, 1.0), 22)
					hit = true
					break
			if not hit and absf(node.position.x - hero.position.x) < (float(p["radius"]) + 0.85):
				_damage_hero(float(p["damage"]))
				hit = true

		if hit:
			node.queue_free()
		else:
			alive.append(p)
	vfx.projectiles = alive


func _tick_boss_ai(dt: float) -> void:
	if boss.stun_timer > 0.0 or boss.bind_timer > 0.0 or active_domain == "void":
		return
	var aggr: float = float(active_chapter["aggression"])

	if boss.charge_timer > 0.0:
		boss.charge_timer -= dt
		if boss.charge_timer <= 0.0:
			var atk := boss.charge_attack
			boss.charge_attack = ""
			_execute_boss_heavy(atk)
			boss.ai_timer = maxf(1.3, 2.5 / aggr)
		return

	boss.ai_timer -= dt
	if boss.ai_timer > 0.0:
		return

	var bpos := boss.position + Vector3(-1.0, 1.32, 0)
	var roll := randf()
	boss.play_anim("CastBeam", false, 0.48)

	match active_chapter["boss_key"]:
		"boss_rogue":
			if roll < 0.42:
				audio.play_sfx("slash", -2.0)
				for dy in [-0.35, 0.0, 0.35]:
					vfx.spawn_energy_projectile("boss", "kunai", bpos + Vector3(0, dy, 0), Vector3(-9.5, dy * 0.25, 0), 0.28, 11.0, Color.WHITE, Color(1.0, 0.28, 0.35), Color(0.8, 0.1, 0.15))
			elif roll < 0.72:
				audio.play_sfx("fire_whoosh", -2.0)
				vfx.spawn_energy_projectile("boss", "katon_small", bpos, Vector3(-7.8, 0, 0), 0.56, 17.0, Color(1, 0.95, 0.75), Color(1, 0.38, 0.10), Color(0.9, 0.08, 0.02))
			else:
				_start_boss_charge("rogue_slash", 1.8)
				return
		"boss_curse":
			if roll < 0.44:
				audio.play_sfx("hollow_purple", -4.0)
				for dy in [-0.45, 0.0, 0.45]:
					vfx.spawn_energy_projectile("boss", "curse_orb", bpos + Vector3(0, dy, 0), Vector3(-8.4, dy * 0.22, 0), 0.38, 14.0, Color(1, 0.85, 1), Color(0.76, 0.24, 1.0), Color(0.38, 0.05, 0.85))
			elif roll < 0.74:
				audio.play_sfx("rasengan_boom", -3.0)
				vfx.spawn_energy_projectile("boss", "curse_orb", bpos, Vector3(-7.2, 0, 0), 0.68, 22.0, Color(1, 0.85, 1), Color(0.65, 0.18, 1.0), Color(0.28, 0.04, 0.75))
			else:
				_start_boss_charge("curse_beam", 1.7)
				return
		_:  # Sukuna
			if roll < 0.42:
				audio.play_sfx("slash", -1.0)
				vfx.spawn_energy_projectile("boss", "dismantle", bpos + Vector3(0, 0.2, 0), Vector3(-10.5, 0, 0), 0.52, 16.0, Color.WHITE, Color(1.0, 0.16, 0.28), Color(0.7, 0.04, 0.10))
				vfx.spawn_energy_projectile("boss", "dismantle", bpos + Vector3(0.8, -0.2, 0), Vector3(-9.2, 0, 0), 0.52, 16.0, Color.WHITE, Color(1.0, 0.16, 0.28), Color(0.7, 0.04, 0.10))
			elif roll < 0.72:
				audio.play_sfx("fire_whoosh", 0.0)
				vfx.spawn_energy_projectile("boss", "fuga_arrow", bpos, Vector3(-9.8, 0, 0), 0.68, 24.0, Color(1, 0.96, 0.8), Color(1, 0.44, 0.10), Color(0.95, 0.12, 0.02))
			else:
				_start_boss_charge("sukuna_cleave", 1.6)
				return

	boss.ai_timer = maxf(1.2, (2.3 + randf_range(-0.3, 0.4)) / aggr)


func _start_boss_charge(atk: String, dur: float) -> void:
	boss.charge_attack = atk
	boss.charge_max = dur
	boss.charge_timer = dur
	boss.play_anim("ChargeAura", true)
	audio.play_sfx("boss_charge", -1.0)


func _execute_boss_heavy(atk: String) -> void:
	var bpos := boss.position + Vector3(-1.0, 1.32, 0)
	if atk == "rogue_slash":
		audio.play_sfx("slash", 0.0)
		vfx.spawn_slash_arc(hero.position + Vector3(0, 1.3, 0), Color(1.0, 0.18, 0.30), 3.0)
		_damage_hero(22.0, "GÖLGE KESİĞİ")
	elif atk == "curse_beam":
		audio.play_sfx("hollow_purple", 0.0)
		vfx.spawn_energy_projectile("boss", "curse_orb", bpos, Vector3(-11.2, 0, 0), 0.85, 26.0, Color(1, 0.9, 1), Color(0.84, 0.22, 1.0), Color(0.45, 0.05, 0.95))
	else:
		audio.play_sfx("slash", 0.0)
		for _i in range(4):
			vfx.spawn_slash_arc(hero.position + Vector3(0, 1.3, 0), Color(1.0, 0.14, 0.28), 3.2)
		_damage_hero(26.0, "CLEAVE!")


func _tick_domain_clash(dt: float) -> void:
	clash_timer += dt
	hero.tick(dt)
	boss.tick(dt)

	if cutin_timer <= 0.0:
		if clash_meter < 0.98:
			clash_meter -= (0.145 + 0.025 * sin(clash_timer * 4.0)) * dt
			if vision.breath_blowing:
				clash_meter += 0.34 * dt

		# 3D Enerji Çarpışma Işınlarını güncelle!
		var seam_x := lerpf(-3.2, 3.2, clampf(clash_meter, 0.0, 1.0))
		var left_len := maxf(0.3, seam_x - (hero.position.x + 0.8))
		var right_len := maxf(0.3, (boss.position.x - 0.8) - seam_x)
		clash_beam_l.position = Vector3(hero.position.x + 0.8 + left_len * 0.5, 1.35, 0)
		clash_beam_l.scale = Vector3(1.0, left_len, 1.0)
		clash_beam_r.position = Vector3(seam_x + right_len * 0.5, 1.35, 0)
		clash_beam_r.scale = Vector3(1.0, right_len, 1.0)
		clash_core.position = Vector3(seam_x, 1.35, 0)
		var sc := 0.9 + 0.2 * sin(global_t * 18.0)
		clash_core.scale = Vector3.ONE * sc
		clash_light.position = clash_core.position

		var bar_w := 860.0
		var lw := bar_w * clampf(clash_meter, 0.0, 1.0)
		clash_bar_l.size.x = lw
		clash_bar_r.position.x = lw
		clash_bar_r.size.x = bar_w - lw

		cam_target_pos = Vector3(seam_x * 0.45 + sin(global_t * 2.2) * 0.8, 2.2, 7.6)
		cam_target_look = Vector3(seam_x * 0.5, 1.35, 0)

		if clash_meter >= 0.98 or (clash_timer >= clash_max_time and clash_meter >= 0.50):
			clash_root.visible = false
			audio.play_sfx("domain_shatter", 0.0)
			vfx.spawn_shockwave_dome(clash_core.position, Color(0.55, 0.95, 1.0), 16.0, 0.70)
			cam_shake = 0.50
			state = "FIGHTING"
			active_domain = "void"
			domain_timer = 5.5
			_set_arena("void")
			_register_style("DOMAIN_CLASH_WIN", 45.0)
			_damage_boss(165.0, 6.0, 4.5, "ALAN KIRILDI!!", Color(0.50, 0.96, 1.0), false)
			_sync_ui_visibility()
		elif clash_meter <= 0.0 or clash_timer >= clash_max_time:
			clash_root.visible = false
			audio.play_sfx("domain_shatter", -1.0)
			cam_shake = 0.42
			state = "FIGHTING"
			for _i in range(6):
				vfx.spawn_slash_arc(hero.position + Vector3(0, 1.3, 0), Color(1.0, 0.14, 0.28), 3.4)
			var dmg := minf(38.0, maxf(0.0, hero.hp - 15.0))
			if dmg > 0.0:
				_damage_hero(dmg, "TAPINAK BASKINI")
			_sync_ui_visibility()


func _update_camera(dt: float) -> void:
	var dest_pos := cam_target_pos
	var dest_look := cam_target_look

	# Süper Cut-In sırasında dramatik yakın 3D kamera açısı!
	if cam_cutin_timer > 0.0 and cam_cutin_focus != null:
		cam_cutin_timer = maxf(0.0, cam_cutin_timer - dt)
		var fpos := cam_cutin_focus.position
		var side_sign := -1.0 if cam_cutin_focus == hero else 1.0
		dest_pos = Vector3(fpos.x + side_sign * 1.4, 1.65, 3.6)
		dest_look = Vector3(fpos.x, 1.45, 0.0)

	camera.position = camera.position.lerp(dest_pos, clampf(dt * 7.5, 0.0, 1.0))
	if cam_shake > 0.01:
		camera.position += Vector3(randf_range(-cam_shake, cam_shake), randf_range(-cam_shake, cam_shake), 0.0)
		cam_shake *= exp(-dt * 11.0)
	else:
		cam_shake = 0.0
	camera.look_at(dest_look, Vector3.UP)


# ------------------------------------------------------------------ GİRDİ (KLAVYE)
func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	var kc: Key = event.keycode

	if kc == KEY_M:
		var on := audio.toggle_bgm()
		_spawn_floating_2d(Vector2(1130, 120), "MÜZİK: AÇIK" if on else "MÜZİK: KAPALI", Color(0.85, 0.94, 1.0), 18, 0.9)
		return

	match state:
		"TITLE":
			if kc == KEY_UP or kc == KEY_W:
				title_menu_idx = (title_menu_idx + title_btns.size() - 1) % title_btns.size()
				audio.play_sfx("menu_move", -4.0)
				_refresh_title_focus()
			elif kc == KEY_DOWN or kc == KEY_S:
				title_menu_idx = (title_menu_idx + 1) % title_btns.size()
				audio.play_sfx("menu_move", -4.0)
				_refresh_title_focus()
			elif kc == KEY_ENTER or kc == KEY_SPACE:
				_activate_title_item(title_menu_idx)
			elif kc == KEY_ESCAPE:
				get_tree().quit()

		"GRIMOIRE":
			if kc in [KEY_ESCAPE, KEY_ENTER, KEY_SPACE, KEY_TAB, KEY_G]:
				audio.play_sfx("menu_move", -4.0)
				state = prev_state_grimoire
				_sync_ui_visibility()

		"CUTSCENE":
			if kc == KEY_ENTER or kc == KEY_SPACE:
				_advance_cutscene()
			elif kc == KEY_ESCAPE:
				_finish_cutscene()

		"FIGHTING":
			if kc == KEY_ESCAPE:
				audio.play_sfx("menu_move", -4.0)
				_enter_title()
			elif kc == KEY_TAB:
				ui_quick_drawer.visible = not ui_quick_drawer.visible
				audio.play_sfx("menu_move", -5.0)
			elif kc == KEY_T:
				touch_enabled = not touch_enabled
				if ui_touch_pad != null:
					ui_touch_pad.visible = touch_enabled
				audio.play_sfx("menu_move", -5.0)
			elif kc == KEY_G:
				prev_state_grimoire = "FIGHTING"
				state = "GRIMOIRE"
				_sync_ui_visibility()
			elif kc == KEY_B and is_training:
				training_boss_idx = (training_boss_idx + 1) % GameData.CHAPTERS.size()
				_begin_fight(GameData.CHAPTERS[training_boss_idx])
			else:
				for t in GameData.TECHNIQUES:
					if int(t["key"]) == kc:
						trigger_jutsu(t["name"], 2.4)
						return

		"DOMAIN_CLASH":
			if kc == KEY_SPACE:
				clash_meter = minf(1.0, clash_meter + 0.085)
				audio.play_sfx("seal_snap", -2.0)
				cam_shake = maxf(cam_shake, 0.14)
			else:
				for t in GameData.TECHNIQUES:
					if int(t["key"]) == kc:
						trigger_jutsu(t["name"], 2.6)
						return

		"STAGE_CLEAR":
			if kc == KEY_ENTER or kc == KEY_SPACE:
				audio.play_sfx("menu_select", -2.0)
				_start_cutscene(chapter_idx + 1, false)
			elif kc == KEY_ESCAPE:
				_enter_title()

		"VICTORY", "GAME_OVER":
			if kc == KEY_ENTER or kc == KEY_SPACE:
				audio.play_sfx("menu_select", -2.0)
				if state == "GAME_OVER":
					_begin_fight(active_chapter)
				else:
					_enter_title()
			elif kc == KEY_ESCAPE:
				_enter_title()


func _advance_cutscene() -> void:
	if cutscene_idx < cutscene_lines.size():
		var full_txt: String = cutscene_lines[cutscene_idx]["text"]
		if cutscene_chars < full_txt.length() - 1:
			cutscene_chars = float(full_txt.length())
			dlg_text.text = full_txt
			return
	audio.play_sfx("menu_move", -5.0)
	cutscene_idx += 1
	cutscene_chars = 0.0
	if cutscene_idx >= cutscene_lines.size():
		_finish_cutscene()
	else:
		_refresh_cutscene_line()


func _refresh_cutscene_line() -> void:
	if cutscene_idx >= cutscene_lines.size():
		return
	var line: Dictionary = cutscene_lines[cutscene_idx]
	dlg_portrait.texture = portraits.get(line["who"], null)
	dlg_name.text = line["name"]
	dlg_role.text = line["role"]
	dlg_text.text = ""
	dlg_hint.text = "(%d/%d)  [SPACE / ENTER] Devam ▶" % [cutscene_idx + 1, cutscene_lines.size()]


func _finish_cutscene() -> void:
	if cutscene_after == "FIGHTING":
		_begin_fight(active_chapter)
	elif cutscene_after == "STAGE_CLEAR":
		state = "STAGE_CLEAR"
		_show_result()
	else:
		state = "VICTORY"
		_show_result()


func _show_result() -> void:
	var ginfo := _get_rank_info(style_peak)
	res_grade.text = ginfo[1]
	res_grade.add_theme_color_override("font_color", ginfo[3])
	if state == "GAME_OVER":
		res_title.text = "YENİLGİ  •  敗北"
		res_title.add_theme_color_override("font_color", Color(1.0, 0.25, 0.34))
		res_sub.text = "Mühürlerini hızlandır, Shinra Tensei ve Kawarimi ile savun!"
		res_btn_hint.text = "[ENTER / SPACE] TEKRAR DENE    •    [ESC] ANA MENÜ"
	elif state == "STAGE_CLEAR":
		res_title.text = "BÖLÜM %d TAMAMLANDI!" % (chapter_idx + 1)
		res_title.add_theme_color_override("font_color", Color(0.38, 0.90, 1.0))
		res_sub.text = "Sıradaki Bölüm: %s" % GameData.CHAPTERS[chapter_idx + 1]["title"]
		res_btn_hint.text = "[ENTER / SPACE] SONRAKİ BÖLÜM ▶    •    [ESC] ANA MENÜ"
	else:
		res_title.text = "ZAFER!  •  完全勝利"
		res_title.add_theme_color_override("font_color", Color(1.0, 0.86, 0.34))
		res_sub.text = "Lanetlerin Kralı Sukuna yenildi! İki dünya kurtarıldı!"
		res_btn_hint.text = "[ENTER / SPACE] ANA MENÜYE DÖN"

	res_stats.text = "Kullanılan Teknik:   %d\nEn Yüksek Kombo:   %d HIT\nCounter Break:   %d\nShinra Yansıtma:   %d\nEn Hızlı Mühür:   %.1f / sn" % [stat_jutsus, stat_max_combo, stat_breaks, stat_reflects, stat_peak_sps]
	_sync_ui_visibility()


# ------------------------------------------------------------------ UI OLUŞTURMA (ANİME HUD)
func _lbl(txt: String, sz: int, col: Color, use_bold: bool = true) -> Label:
	var l := Label.new()
	l.text = txt
	l.add_theme_font_override("font", font_bold if use_bold else font_reg)
	l.add_theme_font_size_override("font_size", sz)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_shadow_color", Color(0.02, 0.02, 0.06, 0.92))
	l.add_theme_constant_override("shadow_offset_x", 2)
	l.add_theme_constant_override("shadow_offset_y", 2)
	return l


func _panel_style(bg: Color, border: Color, rad: int = 10, bw: int = 2) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(bw)
	s.set_corner_radius_all(rad)
	return s


func _bar_style(fill: Color, bg: Color, border: Color) -> Array:
	var sf := StyleBoxFlat.new()
	sf.bg_color = fill
	sf.set_corner_radius_all(4)
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(4)
	return [sf, sb]


func _build_ui() -> void:
	ui_layer = CanvasLayer.new()
	add_child(ui_layer)

	floating_layer = Control.new()
	floating_layer.set_anchors_preset(Control.PRESET_FULL_RECT)
	floating_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui_layer.add_child(floating_layer)

	_build_title_ui()
	_build_cutscene_ui()
	_build_hud_ui()
	_build_cutin_ui()
	_build_clash_ui()
	_build_grimoire_ui()
	_build_result_ui()


func _build_title_ui() -> void:
	ui_title = Control.new()
	ui_title.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_layer.add_child(ui_title)

	# Üst başlık logosu (Canlı 3D Shibuya + Hero vs Sukuna önünde!)
	var sub_top := _lbl("忍と呪術師  •  BLENDER + GODOT 4 VULKAN 3D", 20, Color(0.42, 0.88, 1.0))
	sub_top.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub_top.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	sub_top.position.y = 32
	ui_title.add_child(sub_top)

	var logo := _lbl("SHINOBI & SORCERER", 54, Color(1, 0.99, 0.96))
	logo.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	logo.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	logo.position.y = 62
	ui_title.add_child(logo)

	var ecl := _lbl("E C L I P S E   3 D", 28, Color(1.0, 0.24, 0.36))
	ecl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ecl.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	ecl.position.y = 132
	ui_title.add_child(ecl)

	var items := [
		["HİKAYE MODU", "3 Bölüm • Gölge Vadisi'nden Sukuna'ya"],
		["ANTRENMAN ARENASI", "Sınırsız Çakra • Tüm 14 Mührü 3D Dene"],
		["TEKNİK KİTABI", "14 Naruto & JJK Jutsu Rehberi"],
		["ÇIKIŞ", "Oyundan Ayrıl"],
	]
	title_btns.clear()
	for idx in range(items.size()):
		var btn := Button.new()
		btn.position = Vector2(435, 360 + idx * 74)
		btn.size = Vector2(410, 62)
		btn.text = "%s\n%s" % [items[idx][0], items[idx][1]]
		btn.add_theme_font_override("font", font_bold)
		btn.add_theme_font_size_override("font_size", 17)
		btn.pressed.connect(_activate_title_item.bind(idx))
		ui_title.add_child(btn)
		title_btns.append(btn)
	_refresh_title_focus()

	title_status_lbl = _lbl("● KLAVYE & UDP SENSÖR HAZIR", 15, Color(0.45, 0.96, 0.68))
	title_status_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title_status_lbl.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	title_status_lbl.position.y = 682
	ui_title.add_child(title_status_lbl)


func _refresh_title_focus() -> void:
	for i in range(title_btns.size()):
		var b := title_btns[i]
		var sel := (i == title_menu_idx)
		var st := _panel_style(Color(0.10, 0.14, 0.26, 0.88) if sel else Color(0.05, 0.07, 0.14, 0.78), Color(0.35, 0.88, 1.0) if sel else Color(0.32, 0.38, 0.52, 0.7), 10, 3 if sel else 2)
		b.add_theme_stylebox_override("normal", st)
		b.add_theme_stylebox_override("hover", st)
		b.add_theme_stylebox_override("focus", st)
		b.add_theme_color_override("font_color", Color.WHITE if sel else Color(0.76, 0.82, 0.90))


func _activate_title_item(idx: int) -> void:
	audio.play_sfx("menu_select", -2.0)
	match idx:
		0: start_story()
		1: start_training()
		2:
			prev_state_grimoire = "TITLE"
			state = "GRIMOIRE"
			_sync_ui_visibility()
		3: get_tree().quit()


func _build_cutscene_ui() -> void:
	ui_cutscene = Control.new()
	ui_cutscene.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_layer.add_child(ui_cutscene)

	var top := Panel.new()
	top.position = Vector2(0, 0)
	top.size = Vector2(1280, 74)
	top.add_theme_stylebox_override("panel", _panel_style(Color(0.03, 0.04, 0.08, 0.88), Color(1.0, 0.25, 0.36, 0.85), 0, 2))
	ui_cutscene.add_child(top)

	dlg_chap_title = _lbl("BÖLÜM I", 24, Color(1.0, 0.88, 0.42))
	dlg_chap_title.position = Vector2(30, 10)
	top.add_child(dlg_chap_title)

	dlg_chap_sub = _lbl("", 15, Color(0.78, 0.86, 0.95), false)
	dlg_chap_sub.position = Vector2(30, 42)
	top.add_child(dlg_chap_sub)

	var skip_btn := Button.new()
	skip_btn.text = "DİYALOĞU GEÇ ▶▶"
	skip_btn.position = Vector2(1075, 16)
	skip_btn.size = Vector2(180, 42)
	skip_btn.add_theme_font_override("font", font_bold)
	skip_btn.add_theme_font_size_override("font_size", 14)
	skip_btn.add_theme_stylebox_override("normal", _panel_style(Color(0.14, 0.12, 0.22, 0.90), Color(1.0, 0.35, 0.45), 8, 2))
	skip_btn.pressed.connect(_finish_cutscene)
	top.add_child(skip_btn)

	var box := Panel.new()
	box.position = Vector2(40, 504)
	box.size = Vector2(1200, 196)
	box.add_theme_stylebox_override("panel", _panel_style(Color(0.04, 0.05, 0.11, 0.90), Color(0.38, 0.86, 1.0, 0.92), 14, 3))
	box.gui_input.connect(func(ev: InputEvent):
		if (ev is InputEventMouseButton and ev.pressed) or (ev is InputEventScreenTouch and ev.pressed):
			_advance_cutscene()
	)
	ui_cutscene.add_child(box)

	dlg_portrait = TextureRect.new()
	dlg_portrait.position = Vector2(20, 20)
	dlg_portrait.size = Vector2(156, 156)
	dlg_portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	box.add_child(dlg_portrait)

	dlg_name = _lbl("RENJI", 24, Color(0.38, 0.88, 1.0))
	dlg_name.position = Vector2(198, 18)
	box.add_child(dlg_name)

	dlg_role = _lbl("Shinobi Büyücüsü", 15, Color(0.70, 0.78, 0.88), false)
	dlg_role.position = Vector2(450, 24)
	box.add_child(dlg_role)

	dlg_text = _lbl("", 22, Color(0.96, 0.97, 1.0), false)
	dlg_text.position = Vector2(198, 66)
	dlg_text.size = Vector2(970, 90)
	dlg_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(dlg_text)

	dlg_hint = _lbl("[SPACE / ENTER] Devam ▶", 15, Color(0.65, 0.90, 1.0))
	dlg_hint.position = Vector2(930, 162)
	box.add_child(dlg_hint)


func _build_hud_ui() -> void:
	ui_hud = Control.new()
	ui_hud.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui_layer.add_child(ui_hud)

	# SOL ÜST: HERO
	var hp_p := TextureRect.new()
	hp_p.position = Vector2(20, 16)
	hp_p.size = Vector2(78, 78)
	hp_p.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	hp_p.texture = portraits.get("hero", null)
	ui_hud.add_child(hp_p)

	var hname := _lbl("RENJI", 20, Color.WHITE)
	hname.position = Vector2(110, 14)
	ui_hud.add_child(hname)

	hero_hp_lbl = _lbl("HP 100/100", 14, Color(0.62, 1.0, 0.78))
	hero_hp_lbl.position = Vector2(360, 18)
	ui_hud.add_child(hero_hp_lbl)

	hero_hp_bar = ProgressBar.new()
	hero_hp_bar.position = Vector2(110, 42)
	hero_hp_bar.size = Vector2(340, 20)
	hero_hp_bar.show_percentage = false
	var st_hp := _bar_style(Color(0.20, 0.90, 0.56), Color(0.07, 0.08, 0.14), Color(0.55, 0.72, 0.88))
	hero_hp_bar.add_theme_stylebox_override("fill", st_hp[0])
	hero_hp_bar.add_theme_stylebox_override("background", st_hp[1])
	ui_hud.add_child(hero_hp_bar)

	hero_ck_bar = ProgressBar.new()
	hero_ck_bar.position = Vector2(110, 67)
	hero_ck_bar.size = Vector2(250, 12)
	hero_ck_bar.show_percentage = false
	var st_ck := _bar_style(Color(0.25, 0.78, 1.0), Color(0.06, 0.08, 0.14), Color(0.40, 0.76, 0.95))
	hero_ck_bar.add_theme_stylebox_override("fill", st_ck[0])
	hero_ck_bar.add_theme_stylebox_override("background", st_ck[1])
	ui_hud.add_child(hero_ck_bar)

	hero_ult_bar = ProgressBar.new()
	hero_ult_bar.position = Vector2(110, 84)
	hero_ult_bar.size = Vector2(250, 12)
	hero_ult_bar.show_percentage = false
	var st_u := _bar_style(Color(1.0, 0.84, 0.28), Color(0.08, 0.07, 0.12), Color(0.85, 0.72, 0.35))
	hero_ult_bar.add_theme_stylebox_override("fill", st_u[0])
	hero_ult_bar.add_theme_stylebox_override("background", st_u[1])
	ui_hud.add_child(hero_ult_bar)

	hero_ult_lbl = _lbl("ALAN %35", 13, Color(1.0, 0.90, 0.45))
	hero_ult_lbl.position = Vector2(368, 80)
	ui_hud.add_child(hero_ult_lbl)

	hero_buff_lbl = _lbl("", 13, Color(0.50, 0.94, 1.0))
	hero_buff_lbl.position = Vector2(110, 102)
	ui_hud.add_child(hero_buff_lbl)

	# SAĞ ÜST: BOSS
	boss_portrait_hud = TextureRect.new()
	boss_portrait_hud.position = Vector2(1182, 16)
	boss_portrait_hud.size = Vector2(78, 78)
	boss_portrait_hud.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ui_hud.add_child(boss_portrait_hud)

	boss_name_lbl = _lbl("BOSS", 20, Color(1.0, 0.94, 0.95))
	boss_name_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	boss_name_lbl.position = Vector2(830, 14)
	boss_name_lbl.size = Vector2(340, 26)
	ui_hud.add_child(boss_name_lbl)

	boss_hp_lbl = _lbl("HP 460/460", 14, Color(1.0, 0.65, 0.70))
	boss_hp_lbl.position = Vector2(830, 18)
	ui_hud.add_child(boss_hp_lbl)

	boss_hp_bar = ProgressBar.new()
	boss_hp_bar.position = Vector2(830, 42)
	boss_hp_bar.size = Vector2(340, 20)
	boss_hp_bar.fill_mode = ProgressBar.FILL_END_TO_BEGIN
	boss_hp_bar.show_percentage = false
	var st_bhp := _bar_style(Color(0.94, 0.20, 0.30), Color(0.08, 0.06, 0.12), Color(0.95, 0.45, 0.55))
	boss_hp_bar.add_theme_stylebox_override("fill", st_bhp[0])
	boss_hp_bar.add_theme_stylebox_override("background", st_bhp[1])
	ui_hud.add_child(boss_hp_bar)

	boss_sub_lbl = _lbl("", 14, Color(0.90, 0.76, 0.82))
	boss_sub_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	boss_sub_lbl.position = Vector2(780, 68)
	boss_sub_lbl.size = Vector2(390, 22)
	ui_hud.add_child(boss_sub_lbl)

	boss_status_lbl = _lbl("", 14, Color(0.50, 0.92, 1.0))
	boss_status_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	boss_status_lbl.position = Vector2(780, 90)
	boss_status_lbl.size = Vector2(390, 22)
	ui_hud.add_child(boss_status_lbl)

	# Boss Şarj Uyarı Barı
	boss_charge_box = Control.new()
	boss_charge_box.position = Vector2(815, 130)
	boss_charge_box.visible = false
	ui_hud.add_child(boss_charge_box)
	var ch_lbl := _lbl("⚠ BOSS ŞARJ! CHIDORI / BLACK FLASH AT!", 15, Color(1.0, 0.88, 0.35))
	boss_charge_box.add_child(ch_lbl)
	boss_charge_bar = ProgressBar.new()
	boss_charge_bar.position = Vector2(0, 24)
	boss_charge_bar.size = Vector2(320, 14)
	boss_charge_bar.show_percentage = false
	var st_ch := _bar_style(Color(1.0, 0.18, 0.30), Color(0.08, 0.04, 0.08), Color(1.0, 0.85, 0.35))
	boss_charge_bar.add_theme_stylebox_override("fill", st_ch[0])
	boss_charge_bar.add_theme_stylebox_override("background", st_ch[1])
	boss_charge_box.add_child(boss_charge_bar)

	# ÜST ORTA: CANLI PiP KAMERA
	var pip_panel := Panel.new()
	pip_panel.position = Vector2(544, 10)
	pip_panel.size = Vector2(192, 152)
	pip_panel.add_theme_stylebox_override("panel", _panel_style(Color(0.04, 0.06, 0.11, 0.86), Color(0.42, 0.65, 0.88, 0.90), 8, 2))
	ui_hud.add_child(pip_panel)

	pip_rect = TextureRect.new()
	pip_rect.position = Vector2(4, 4)
	pip_rect.size = Vector2(184, 120)
	pip_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	pip_panel.add_child(pip_rect)

	pip_placeholder = _lbl("3D EL MÜHRÜ SENSÖRÜ\nKlavye: 1-0 / Q-R", 12, Color(0.55, 0.86, 1.0))
	pip_placeholder.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	pip_placeholder.position = Vector2(6, 44)
	pip_placeholder.size = Vector2(180, 44)
	pip_panel.add_child(pip_placeholder)

	pip_seal_lbl = _lbl("BÖLÜM 1 / 3", 13, Color(0.75, 0.86, 0.96))
	pip_seal_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	pip_seal_lbl.position = Vector2(4, 127)
	pip_seal_lbl.size = Vector2(184, 20)
	pip_panel.add_child(pip_seal_lbl)

	# SOL ORTA: STİL DERECESİ
	style_rank_lbl = _lbl("", 48, Color(1.0, 0.82, 0.32))
	style_rank_lbl.position = Vector2(24, 130)
	ui_hud.add_child(style_rank_lbl)
	style_sub_lbl = _lbl("", 13, Color(1.0, 0.82, 0.32))
	style_sub_lbl.position = Vector2(26, 188)
	ui_hud.add_child(style_sub_lbl)
	style_combo_lbl = _lbl("", 20, Color(1.0, 0.94, 0.55))
	style_combo_lbl.position = Vector2(26, 210)
	ui_hud.add_child(style_combo_lbl)

	# [TAB] Hızlı Mühür Çekmecesi
	ui_quick_drawer = Panel.new()
	ui_quick_drawer.position = Vector2(18, 130)
	ui_quick_drawer.size = Vector2(420, 440)
	ui_quick_drawer.visible = false
	ui_quick_drawer.add_theme_stylebox_override("panel", _panel_style(Color(0.04, 0.06, 0.12, 0.90), Color(0.38, 0.86, 1.0, 0.85), 10, 2))
	ui_hud.add_child(ui_quick_drawer)
	var qt := _lbl("HIZLI MÜHÜR LİSTESİ ([TAB] Kapat)", 15, Color(1.0, 0.90, 0.45))
	qt.position = Vector2(14, 10)
	ui_quick_drawer.add_child(qt)
	for i in range(GameData.TECHNIQUES.size()):
		var t: Dictionary = GameData.TECHNIQUES[i]
		var ql := _lbl("[%s] %s  —  %s" % [t["hotkey"], t["display"], t["seals"]], 12, t["accent"])
		ql.position = Vector2(14, 38 + i * 28)
		ui_quick_drawer.add_child(ql)

	# ALT KONTROL ŞERİDİ + MOBİL DOKUNMATİK JUTSU PANELİ
	ui_touch_pad = Control.new()
	ui_touch_pad.position = Vector2(0, 558)
	ui_touch_pad.size = Vector2(1280, 128)
	ui_touch_pad.visible = touch_enabled
	ui_hud.add_child(ui_touch_pad)

	var pad_bg := ColorRect.new()
	pad_bg.color = Color(0.02, 0.03, 0.08, 0.72)
	pad_bg.size = Vector2(1280, 128)
	ui_touch_pad.add_child(pad_bg)

	for i in range(GameData.TECHNIQUES.size()):
		var sp: Dictionary = GameData.TECHNIQUES[i]
		var row := i / 7
		var col := i % 7
		var b := Button.new()
		b.position = Vector2(16 + col * 180, 8 + row * 58)
		b.size = Vector2(172, 50)
		var cost_tag := "ALAN!" if bool(sp["domain"]) else ("%dÇK" % int(sp["cost"]) if int(sp["cost"]) > 0 else "+ÇK")
		b.text = "%s\n%s" % [sp["display"], cost_tag]
		b.add_theme_font_override("font", font_bold)
		b.add_theme_font_size_override("font_size", 12)
		var ac: Color = sp["accent"]
		var st_n := _panel_style(Color(ac.r * 0.16, ac.g * 0.16, ac.b * 0.22, 0.88), ac, 8, 2)
		var st_p := _panel_style(Color(ac.r * 0.45, ac.g * 0.45, ac.b * 0.55, 0.95), Color.WHITE, 8, 2)
		b.add_theme_stylebox_override("normal", st_n)
		b.add_theme_stylebox_override("hover", st_p)
		b.add_theme_stylebox_override("pressed", st_p)
		b.pressed.connect(trigger_jutsu.bind(sp["name"], 2.5))
		ui_touch_pad.add_child(b)

	# Üst-orta hızlı dokunmatik araç butonları (Menü / Kitap / Müzik / Boss Değiştir)
	var util_specs := [
		["KİTAP", Vector2(462, 118), Callable(self, "_open_grimoire_from_fight")],
		["♪ SES", Vector2(746, 118), Callable(self, "_toggle_bgm_btn")],
		["MENÜ", Vector2(746, 16), Callable(self, "_enter_title")],
	]
	for us in util_specs:
		var ub := Button.new()
		ub.text = us[0]
		ub.position = us[1]
		ub.size = Vector2(72, 32)
		ub.add_theme_font_override("font", font_bold)
		ub.add_theme_font_size_override("font_size", 12)
		ub.add_theme_stylebox_override("normal", _panel_style(Color(0.06, 0.08, 0.16, 0.85), Color(0.45, 0.72, 0.95), 6, 1))
		ub.pressed.connect(us[2])
		ui_hud.add_child(ub)

	touch_boss_btn = Button.new()
	touch_boss_btn.text = "BOSS ▶"
	touch_boss_btn.position = Vector2(462, 16)
	touch_boss_btn.size = Vector2(74, 32)
	touch_boss_btn.add_theme_font_override("font", font_bold)
	touch_boss_btn.add_theme_font_size_override("font_size", 12)
	touch_boss_btn.add_theme_stylebox_override("normal", _panel_style(Color(0.18, 0.08, 0.14, 0.90), Color(1.0, 0.65, 0.30), 6, 1))
	touch_boss_btn.pressed.connect(_cycle_training_boss)
	ui_hud.add_child(touch_boss_btn)

	var bot := Panel.new()
	bot.position = Vector2(0, 686)
	bot.size = Vector2(1280, 34)
	bot.add_theme_stylebox_override("panel", _panel_style(Color(0.02, 0.03, 0.07, 0.78), Color(0, 0, 0, 0), 0, 0))
	ui_hud.add_child(bot)
	var bl := _lbl("[T] Dokunmatik Panel  •  [TAB] Hızlı Liste  •  [G] Kitap  •  [1-0 / Q-R] Klavye  •  [M] Müzik  •  [ESC] Menü", 13, Color(0.78, 0.84, 0.94), false)
	bl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	bl.position = Vector2(0, 6)
	bl.size = Vector2(1280, 24)
	bot.add_child(bl)


func _build_cutin_ui() -> void:
	ui_cutin = Control.new()
	ui_cutin.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_cutin.visible = false
	ui_cutin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ui_layer.add_child(ui_cutin)

	var bar_t := ColorRect.new()
	bar_t.color = Color(0, 0, 0, 0.94)
	bar_t.size = Vector2(1280, 66)
	ui_cutin.add_child(bar_t)

	var bar_b := ColorRect.new()
	bar_b.color = Color(0, 0, 0, 0.94)
	bar_b.position = Vector2(0, 654)
	bar_b.size = Vector2(1280, 66)
	ui_cutin.add_child(bar_b)

	cutin_ribbon = ColorRect.new()
	cutin_ribbon.position = Vector2(0, 266)
	cutin_ribbon.size = Vector2(1280, 184)
	ui_cutin.add_child(cutin_ribbon)

	cutin_tex = TextureRect.new()
	cutin_tex.position = Vector2(64, 272)
	cutin_tex.size = Vector2(580, 172)
	cutin_tex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ui_cutin.add_child(cutin_tex)

	cutin_kanji = _lbl("虚式・茈", 54, Color.WHITE)
	cutin_kanji.position = Vector2(690, 286)
	ui_cutin.add_child(cutin_kanji)

	cutin_title = _lbl("HOLLOW PURPLE!", 28, Color(0.80, 0.35, 1.0))
	cutin_title.position = Vector2(692, 368)
	ui_cutin.add_child(cutin_title)


func _build_clash_ui() -> void:
	ui_clash = Control.new()
	ui_clash.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_clash.visible = false
	ui_layer.add_child(ui_clash)

	var hdr := Panel.new()
	hdr.size = Vector2(1280, 134)
	hdr.add_theme_stylebox_override("panel", _panel_style(Color(0.03, 0.02, 0.06, 0.84), Color(0, 0, 0, 0), 0, 0))
	ui_clash.add_child(hdr)

	var ttl := _lbl("領域の押し合い  •  3D ALAN ÇARPIŞMASI!", 34, Color(1.0, 0.92, 0.45))
	ttl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ttl.position = Vector2(0, 14)
	ttl.size = Vector2(1280, 44)
	hdr.add_child(ttl)

	var bar_bg := Panel.new()
	bar_bg.position = Vector2(210, 68)
	bar_bg.size = Vector2(860, 30)
	bar_bg.add_theme_stylebox_override("panel", _panel_style(Color(0.08, 0.04, 0.10), Color.WHITE, 6, 3))
	hdr.add_child(bar_bg)

	clash_bar_l = ColorRect.new()
	clash_bar_l.color = Color(0.28, 0.82, 1.0)
	clash_bar_l.position = Vector2(2, 2)
	clash_bar_l.size = Vector2(420, 26)
	bar_bg.add_child(clash_bar_l)

	clash_bar_r = ColorRect.new()
	clash_bar_r.color = Color(0.96, 0.18, 0.30)
	clash_bar_r.position = Vector2(422, 2)
	clash_bar_r.size = Vector2(436, 26)
	bar_bg.add_child(clash_bar_r)

	var l1 := _lbl("RENJI (SONSUZ BOŞLUK)", 16, Color(0.45, 0.90, 1.0))
	l1.position = Vector2(210, 102)
	hdr.add_child(l1)
	var l2 := _lbl("SUKUNA (KÖTÜCÜL TAPINAK)", 16, Color(1.0, 0.30, 0.40))
	l2.position = Vector2(835, 102)
	hdr.add_child(l2)

	clash_prompt = _lbl("HIZLI MÜHÜR ÖR  •  ÜFLE  •  [SPACE] VEYA AŞAĞIYA HIZLI DOKUN!", 20, Color(1.0, 0.92, 0.42))
	clash_prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	clash_prompt.position = Vector2(0, 588)
	clash_prompt.size = Vector2(1280, 34)
	ui_clash.add_child(clash_prompt)

	var clash_tap := Button.new()
	clash_tap.text = "⚡ ALAN GÜCÜ — HIZLI DOKUN! ⚡"
	clash_tap.position = Vector2(400, 626)
	clash_tap.size = Vector2(480, 68)
	clash_tap.add_theme_font_override("font", font_bold)
	clash_tap.add_theme_font_size_override("font_size", 22)
	clash_tap.add_theme_stylebox_override("normal", _panel_style(Color(0.10, 0.24, 0.45, 0.92), Color(0.45, 0.94, 1.0), 14, 3))
	clash_tap.add_theme_stylebox_override("pressed", _panel_style(Color(0.25, 0.58, 0.85, 0.98), Color.WHITE, 14, 3))
	clash_tap.pressed.connect(func():
		clash_meter = minf(1.0, clash_meter + 0.09)
		audio.play_sfx("seal_snap", -2.0)
		cam_shake = maxf(cam_shake, 0.14)
	)
	ui_clash.add_child(clash_tap)


func _build_grimoire_ui() -> void:
	ui_grimoire = Control.new()
	ui_grimoire.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_grimoire.visible = false
	ui_layer.add_child(ui_grimoire)

	var shade := ColorRect.new()
	shade.color = Color(0.02, 0.03, 0.08, 0.90)
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_grimoire.add_child(shade)

	var t := _lbl("TEKNİK KİTABI  •  忍術・呪術図鑑 (14 TEKNİK)", 32, Color(1.0, 0.90, 0.48))
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	t.position = Vector2(0, 18)
	t.size = Vector2(1280, 42)
	ui_grimoire.add_child(t)

	var g_back := Button.new()
	g_back.text = "◀ GERİ DÖN"
	g_back.position = Vector2(1110, 18)
	g_back.size = Vector2(138, 40)
	g_back.add_theme_font_override("font", font_bold)
	g_back.add_theme_font_size_override("font_size", 15)
	g_back.add_theme_stylebox_override("normal", _panel_style(Color(0.12, 0.16, 0.28, 0.95), Color(0.45, 0.90, 1.0), 8, 2))
	g_back.pressed.connect(func():
		state = prev_state_grimoire
		_sync_ui_visibility()
	)
	ui_grimoire.add_child(g_back)

	var sub := _lbl("Kamera karşısında el mühürlerini yap veya test için klavye tuşlarını kullan  •  [ESC / ENTER] Geri Dön", 14, Color(0.76, 0.85, 0.95), false)
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.position = Vector2(0, 62)
	sub.size = Vector2(1280, 24)
	ui_grimoire.add_child(sub)

	for i in range(GameData.TECHNIQUES.size()):
		var sp: Dictionary = GameData.TECHNIQUES[i]
		var col := i / 7
		var row := i % 7
		var card := Panel.new()
		card.position = Vector2(36 + col * 616, 98 + row * 85)
		card.size = Vector2(592, 76)
		card.add_theme_stylebox_override("panel", _panel_style(Color(0.05, 0.07, 0.14, 0.92), sp["accent"], 9, 2))
		ui_grimoire.add_child(card)

		var cost_s := "ALAN %100" if bool(sp["domain"]) else ("%d ÇK" % int(sp["cost"]) if int(sp["cost"]) > 0 else "+ÇAKRA")
		var h1 := _lbl("[%s] %s  %s" % [sp["universe"], sp["display"], sp["kanji"]], 16, Color.WHITE)
		h1.position = Vector2(14, 6)
		card.add_child(h1)

		var h2 := _lbl("[%s] • %s" % [sp["hotkey"], cost_s], 13, sp["accent"])
		h2.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		h2.position = Vector2(410, 8)
		h2.size = Vector2(168, 22)
		card.add_child(h2)

		var s1 := _lbl("Mühür: %s" % sp["seals"], 13, Color(0.55, 0.90, 1.0))
		s1.position = Vector2(14, 31)
		card.add_child(s1)

		var s2 := _lbl(sp["tip"], 12, Color(0.80, 0.85, 0.92), false)
		s2.position = Vector2(14, 51)
		card.add_child(s2)


func _build_result_ui() -> void:
	ui_result = Control.new()
	ui_result.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_result.visible = false
	ui_layer.add_child(ui_result)

	var shade := ColorRect.new()
	shade.color = Color(0.02, 0.03, 0.08, 0.80)
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_result.add_child(shade)

	var card := Panel.new()
	card.position = Vector2(310, 145)
	card.size = Vector2(660, 430)
	card.add_theme_stylebox_override("panel", _panel_style(Color(0.05, 0.07, 0.14, 0.95), Color(1.0, 0.85, 0.34), 16, 3))
	ui_result.add_child(card)

	res_title = _lbl("ZAFER!", 38, Color(1.0, 0.85, 0.34))
	res_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	res_title.position = Vector2(0, 26)
	res_title.size = Vector2(660, 48)
	card.add_child(res_title)

	res_sub = _lbl("", 17, Color(0.84, 0.90, 0.96), false)
	res_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	res_sub.position = Vector2(0, 82)
	res_sub.size = Vector2(660, 28)
	card.add_child(res_sub)

	var gl := _lbl("STİL DERECESİ", 18, Color(0.74, 0.80, 0.90))
	gl.position = Vector2(78, 142)
	card.add_child(gl)

	res_grade = _lbl("S++", 84, Color(1.0, 0.20, 0.38))
	res_grade.position = Vector2(72, 180)
	card.add_child(res_grade)

	res_stats = _lbl("", 18, Color(0.95, 0.95, 0.82), false)
	res_stats.position = Vector2(305, 145)
	card.add_child(res_stats)

	res_btn_hint = _lbl("[ENTER] DEVAM", 15, Color(0.70, 0.80, 0.92))
	res_btn_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	res_btn_hint.position = Vector2(0, 326)
	res_btn_hint.size = Vector2(660, 24)
	card.add_child(res_btn_hint)

	res_primary_btn = Button.new()
	res_primary_btn.text = "DEVAM ▶"
	res_primary_btn.position = Vector2(70, 358)
	res_primary_btn.size = Vector2(250, 52)
	res_primary_btn.add_theme_font_override("font", font_bold)
	res_primary_btn.add_theme_font_size_override("font_size", 18)
	res_primary_btn.add_theme_stylebox_override("normal", _panel_style(Color(0.10, 0.22, 0.36, 0.95), Color(0.42, 0.92, 1.0), 10, 2))
	res_primary_btn.pressed.connect(func():
		audio.play_sfx("menu_select", -2.0)
		if state == "STAGE_CLEAR":
			_start_cutscene(chapter_idx + 1, false)
		elif state == "GAME_OVER":
			_begin_fight(active_chapter)
		else:
			_enter_title()
	)
	card.add_child(res_primary_btn)

	res_menu_btn = Button.new()
	res_menu_btn.text = "ANA MENÜ"
	res_menu_btn.position = Vector2(340, 358)
	res_menu_btn.size = Vector2(250, 52)
	res_menu_btn.add_theme_font_override("font", font_bold)
	res_menu_btn.add_theme_font_size_override("font_size", 18)
	res_menu_btn.add_theme_stylebox_override("normal", _panel_style(Color(0.14, 0.12, 0.22, 0.95), Color(0.70, 0.76, 0.88), 10, 2))
	res_menu_btn.pressed.connect(_enter_title)
	card.add_child(res_menu_btn)


func _sync_ui_visibility() -> void:
	ui_title.visible = (state == "TITLE")
	ui_cutscene.visible = (state == "CUTSCENE")
	ui_hud.visible = (state == "FIGHTING")
	if ui_touch_pad != null:
		ui_touch_pad.visible = touch_enabled and (state == "FIGHTING")
	if touch_boss_btn != null:
		touch_boss_btn.visible = is_training and (state == "FIGHTING")
	ui_clash.visible = (state == "DOMAIN_CLASH")
	ui_grimoire.visible = (state == "GRIMOIRE")
	ui_result.visible = (state in ["STAGE_CLEAR", "VICTORY", "GAME_OVER"])


func _update_hud() -> void:
	hero_hp_bar.value = 100.0 * hero.hp / hero.max_hp
	hero_hp_lbl.text = "HP %d/%d" % [int(ceil(hero.hp)), int(hero.max_hp)]
	hero_ck_bar.value = hero.chakra
	hero_ult_bar.value = hero.ultimate
	hero_ult_lbl.text = "ALAN HAZIR! (6/7)" if hero.ultimate >= 99.5 else "ALAN %%%d" % int(hero.ultimate)

	var buffs := ""
	if hero.invuln_timer > 0.0:
		buffs += "★ DOKUNULMAZ %.1fs   " % hero.invuln_timer
	if vfx.clones.size() > 0:
		buffs += "★ %dx 3D KLON" % vfx.clones.size()
	hero_buff_lbl.text = buffs

	boss_hp_bar.value = 100.0 * boss.hp / boss.max_hp
	boss_hp_lbl.text = "HP %d/%d" % [int(ceil(boss.hp)), int(boss.max_hp)]
	if active_domain != "":
		boss_status_lbl.text = "◆ ALAN AKTİF: %s (%.1fs)" % ["SONSUZ BOŞLUK" if active_domain == "void" else "KÖTÜCÜL TAPINAK", domain_timer]
	elif boss.bind_timer > 0.0:
		boss_status_lbl.text = "◆ GÖLGE BAĞI (%.1fs)" % boss.bind_timer
	elif boss.stun_timer > 0.0:
		boss_status_lbl.text = "◆ SERSEMLEDİ (%.1fs)" % boss.stun_timer
	else:
		boss_status_lbl.text = ""

	boss_charge_box.visible = (boss.charge_timer > 0.0)
	if boss_charge_box.visible:
		boss_charge_bar.value = 100.0 * (1.0 - boss.charge_timer / maxf(0.01, boss.charge_max))

	# PiP kamera güncelle
	if vision.pip_texture != null:
		pip_rect.texture = vision.pip_texture
		pip_placeholder.visible = false
	else:
		pip_placeholder.visible = true

	if vision.combo.size() > 0:
		var parts: Array[String] = []
		for s in vision.combo:
			parts.append(str(GameData.SEAL_TR.get(s, s)))
		pip_seal_lbl.text = "→".join(parts)
	elif vision.current_seal != "":
		pip_seal_lbl.text = "%s (%d%%)" % [str(GameData.SEAL_TR.get(vision.current_seal, vision.current_seal)), int(vision.confidence * 100)]
	else:
		pip_seal_lbl.text = "ANTRENMAN [B: Boss]" if is_training else "BÖLÜM %d / 3" % int(active_chapter["num"])

	if style_score > 2.0 or combo_hits > 0:
		var r := _get_rank_info(style_score)
		style_rank_lbl.text = r[1]
		style_rank_lbl.add_theme_color_override("font_color", r[3])
		style_sub_lbl.text = r[2]
		style_sub_lbl.add_theme_color_override("font_color", r[3])
		style_combo_lbl.text = "%d HIT!" % combo_hits if combo_hits > 1 else ""
	else:
		style_rank_lbl.text = ""
		style_sub_lbl.text = ""
		style_combo_lbl.text = ""


func _spawn_world_text(wpos: Vector3, txt: String, col: Color, sz: int = 26) -> void:
	var sp := camera.unproject_position(wpos)
	_spawn_floating_2d(sp, txt, col, sz, 0.95)


func _spawn_floating_2d(pos: Vector2, txt: String, col: Color, sz: int = 26, dur: float = 0.95) -> void:
	var l := _lbl(txt, sz, col)
	floating_layer.add_child(l)
	var x := clampf(pos.x - txt.length() * sz * 0.28, 24.0, 1256.0 - txt.length() * sz * 0.56)
	l.position = Vector2(x, clampf(pos.y, 40.0, 620.0))
	floating_texts.append({"node": l, "t": 0.0, "dur": dur})


func _update_floating_texts(dt: float) -> void:
	var alive: Array[Dictionary] = []
	for item in floating_texts:
		item["t"] += dt
		var l: Label = item["node"]
		var p: float = float(item["t"]) / maxf(0.01, float(item["dur"]))
		if p >= 1.0 or not is_instance_valid(l):
			if is_instance_valid(l):
				l.queue_free()
			continue
		l.position.y -= dt * 52.0
		l.modulate.a = clampf((1.0 - p) * 2.0, 0.0, 1.0)
		l.visible = (cutin_timer <= 0.0)
		alive.append(item)
	floating_texts = alive


# ------------------------------------------------------------------ VULKAN 3D GÖRSEL DOĞRULAMA
func _step_screenshot_audit() -> void:
	if audit_wait > 0:
		audit_wait -= 1
		return
	match audit_step:
		0:
			audit_wait = 12
		1:
			_save_shot("3d_01_title.png")
			start_story()
			cutscene_chars = 999.0
			dlg_text.text = cutscene_lines[0]["text"]
			audit_wait = 14
		2:
			_save_shot("3d_02_cutscene.png")
			_begin_fight(GameData.CHAPTERS[0])
			hero.ultimate = 100.0
			trigger_jutsu("Kage Bunshin no Jutsu", 2.8)
			trigger_jutsu("Rasengan", 3.1)
			cutin_timer = 0.0
			cam_cutin_timer = 0.0
			ui_cutin.visible = false
			_start_boss_charge("rogue_slash", 1.8)
			audit_wait = 14
		3:
			_save_shot("3d_03_combat_valley.png")
			_begin_fight(GameData.CHAPTERS[1])
			hero.ultimate = 100.0
			trigger_jutsu("Hollow Purple", 3.4)
			audit_wait = 12
		4:
			_save_shot("3d_04_cutin_shibuya.png")
			cutin_timer = 0.0
			cam_cutin_timer = 0.0
			ui_cutin.visible = false
			_clear_floating_texts()
			hero.chakra = 100.0
			hero.ultimate = 100.0
			trigger_jutsu("Infinite Void", 3.2)
			cutin_timer = 0.0
			cam_cutin_timer = 0.0
			ui_cutin.visible = false
			_sync_ui_visibility()
			trigger_jutsu("Kage Mane no Jutsu", 2.8)
			audit_wait = 16
		5:
			_save_shot("3d_05_domain_void.png")
			_begin_fight(GameData.CHAPTERS[2])
			start_domain_clash()
			cutin_timer = 0.0
			cam_cutin_timer = 0.0
			ui_cutin.visible = false
			clash_meter = 0.56
			audit_wait = 16
		6:
			_save_shot("3d_06_domain_clash.png")
			state = "GRIMOIRE"
			_sync_ui_visibility()
			audit_wait = 8
		7:
			_save_shot("3d_07_grimoire.png")
			print("[AUDIT] ALL 7 REAL 3D VULKAN SCREENSHOTS CAPTURED! FPS=", Engine.get_frames_per_second())
			get_tree().quit()
	audit_step += 1


func _open_grimoire_from_fight() -> void:
	prev_state_grimoire = "FIGHTING"
	state = "GRIMOIRE"
	_sync_ui_visibility()


func _toggle_bgm_btn() -> void:
	audio.toggle_bgm()


func _cycle_training_boss() -> void:
	training_boss_idx = (training_boss_idx + 1) % GameData.CHAPTERS.size()
	_begin_fight(GameData.CHAPTERS[training_boss_idx])


func _save_shot(fname: String) -> void:
	var img := get_viewport().get_texture().get_image()
	var full := audit_dir + "/" + fname
	img.save_png(full)
	print("[AUDIT] Saved ", full)

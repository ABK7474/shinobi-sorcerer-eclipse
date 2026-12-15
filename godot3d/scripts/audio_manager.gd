class_name AudioManager
extends Node

var _bgm_player := AudioStreamPlayer.new()
var _sfx_players: Array[AudioStreamPlayer] = []
var _sfx_idx: int = 0
var _streams: Dictionary = {}
var current_bgm: String = ""
var bgm_muted: bool = false


func _ready() -> void:
	_bgm_player.volume_db = -8.0
	add_child(_bgm_player)
	for i in range(12):
		var p := AudioStreamPlayer.new()
		add_child(p)
		_sfx_players.append(p)
	_load_all_wavs()


const KNOWN_WAVS := [
	"bgm_menu", "bgm_battle", "bgm_final",
	"sfx_menu_move", "sfx_menu_select", "sfx_dialogue_blip",
	"sfx_seal_snap", "sfx_cutin_boom", "sfx_poof", "sfx_fire_whoosh",
	"sfx_chidori", "sfx_rasengan_boom", "sfx_hollow_purple", "sfx_black_flash",
	"sfx_shinra", "sfx_suiton", "sfx_gamabunta", "sfx_kage_mane", "sfx_kawarimi",
	"sfx_void_open", "sfx_shrine_open", "sfx_domain_shatter", "sfx_slash",
	"sfx_hit_heavy", "sfx_hit_light", "sfx_counter_break", "sfx_block",
	"sfx_boss_charge", "sfx_victory", "sfx_defeat",
]


func _load_all_wavs() -> void:
	for stem in KNOWN_WAVS:
		var stream := _load_wav("res://assets/audio/" + stem + ".wav", stem.begins_with("bgm_"))
		if stream != null:
			_streams[stem] = stream


func _load_wav(path: String, loop: bool) -> AudioStreamWAV:
	# Hem Godot resource hem ham WAV yükleme desteği
	var res := load(path)
	if res is AudioStreamWAV:
		if loop:
			res.loop_mode = AudioStreamWAV.LOOP_FORWARD
			res.loop_begin = 0
			res.loop_end = int(res.data.size() / 4)
		return res
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return null
	var bytes := f.get_buffer(f.get_length())
	if bytes.size() < 44:
		return null
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_16_BITS
	wav.mix_rate = 22050
	wav.stereo = true
	wav.data = bytes.slice(44)
	if loop:
		wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		wav.loop_begin = 0
		wav.loop_end = int(wav.data.size() / 4)
	return wav


func play_bgm(track: String) -> void:
	var key := "bgm_" + track
	if current_bgm == key and _bgm_player.playing:
		return
	current_bgm = key
	if bgm_muted or not _streams.has(key):
		return
	_bgm_player.stream = _streams[key]
	_bgm_player.play()


func toggle_bgm() -> bool:
	bgm_muted = not bgm_muted
	if bgm_muted:
		_bgm_player.stop()
	elif current_bgm != "" and _streams.has(current_bgm):
		_bgm_player.stream = _streams[current_bgm]
		_bgm_player.play()
	return not bgm_muted


func play_sfx(name: String, volume_db: float = -2.0) -> void:
	var key := "sfx_" + name
	if not _streams.has(key):
		return
	var p := _sfx_players[_sfx_idx]
	_sfx_idx = (_sfx_idx + 1) % _sfx_players.size()
	p.stream = _streams[key]
	p.volume_db = volume_db
	p.play()

class_name VisionClient
extends Node

signal jutsu_triggered(jutsu_name: String, sps: float)

var _event_udp := PacketPeerUDP.new()
var _pip_udp := PacketPeerUDP.new()

var current_seal: String = ""
var confidence: float = 0.0
var combo: Array = []
var cam_fps: float = 0.0
var camera_ok: bool = false
var breath_blowing: bool = false
var breath_power: float = 0.0
var connected: bool = false
var _last_packet_t: float = -10.0

var pip_texture: ImageTexture = null
var _pip_image := Image.new()


func _ready() -> void:
	_event_udp.bind(17777, "127.0.0.1")
	_pip_udp.bind(17778, "127.0.0.1")


func _process(_delta: float) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	while _event_udp.get_available_packet_count() > 0:
		var raw := _event_udp.get_packet().get_string_from_utf8()
		var parsed: Variant = JSON.parse_string(raw)
		if typeof(parsed) == TYPE_DICTIONARY:
			_last_packet_t = now
			connected = true
			current_seal = str(parsed.get("seal", "")) if parsed.get("seal", null) != null else ""
			confidence = float(parsed.get("conf", 0.0))
			combo = parsed.get("combo", [])
			cam_fps = float(parsed.get("fps", 0.0))
			camera_ok = bool(parsed.get("camera_ok", false))
			breath_blowing = bool(parsed.get("breath", false))
			breath_power = float(parsed.get("breath_power", 0.0))
			for ev in parsed.get("events", []):
				if typeof(ev) == TYPE_DICTIONARY and ev.has("name"):
					jutsu_triggered.emit(str(ev["name"]), float(ev.get("sps", 1.8)))

	if now - _last_packet_t > 2.5:
		connected = false
		camera_ok = false

	# En son PiP JPEG karesini çöz (eskileri atla ki gecikme birikmesin!)
	var latest_jpg: PackedByteArray = PackedByteArray()
	while _pip_udp.get_available_packet_count() > 0:
		latest_jpg = _pip_udp.get_packet()
	if latest_jpg.size() > 64:
		var err := _pip_image.load_jpg_from_buffer(latest_jpg)
		if err == OK:
			if pip_texture == null:
				pip_texture = ImageTexture.create_from_image(_pip_image)
			else:
				pip_texture.update(_pip_image)


func _exit_tree() -> void:
	_event_udp.close()
	_pip_udp.close()

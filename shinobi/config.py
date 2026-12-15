"""Proje sabitleri, mühür tanımları ve varsayılan ayarlar."""

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SAMPLES_DIR = DATA_DIR / "samples"
MODELS_DIR = PROJECT_ROOT / "models"
MODEL_PATH = MODELS_DIR / "seal_model.joblib"
HAND_LANDMARKER_MODEL_PATH = MODELS_DIR / "hand_landmarker.task"
SELFIE_SEGMENTER_MODEL_PATH = MODELS_DIR / "selfie_segmenter.tflite"
FACE_DETECTOR_MODEL_PATH = MODELS_DIR / "blaze_face_short_range.tflite"
FACE_LANDMARKER_MODEL_PATH = MODELS_DIR / "face_landmarker.task"

HAND_LANDMARKER_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
SELFIE_SEGMENTER_URL = (
    "https://storage.googleapis.com/mediapipe-models/image_segmenter/"
    "selfie_segmenter/float16/latest/selfie_segmenter.tflite"
)
FACE_DETECTOR_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_detector/"
    "blaze_face_short_range/float16/1/blaze_face_short_range.tflite"
)
FACE_LANDMARKER_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/1/face_landmarker.task"
)


@dataclass(frozen=True)
class SealSpec:
    id: str
    display_tr: str
    japanese: str
    hint: str


# Tüm klasik 12 Naruto zodyak mührü + kage_bunshin + idle.
# Not: collect.py ile istediğin sırayla çekebilirsin; train.py kayıtlı olanlarla eğitir.
SEALS: list[SealSpec] = [
    SealSpec("idle", "Serbest (Idle)", "Mu", "Muhur yok: eller acik/rahat, farkli pozisyonlar"),
    SealSpec("kage_bunshin", "Kage Bunshin", "Kage Bunshin", "Isaret+orta parmaklar arti (+) seklinde kesisir"),
    SealSpec("ox", "Okuz", "Ushi", "Sag el yatay, sol el dik; parmaklar uc uca (Chidori)"),
    SealSpec("hare", "Tavsan", "U", "Sag serce dik, sol el sag eli kavrar (Chidori)"),
    SealSpec("monkey", "Maymun", "Saru", "Avuclar yatay ters yonlu, basparmaklar kilitli (Chidori)"),
    SealSpec("tiger", "Kaplan", "Tora", "Iki el birlesik, isaret+orta parmaklar yukari"),
    SealSpec("snake", "Yilan", "Mi", "Parmaklar birbirine gecmis, eller kenetli"),
    SealSpec("ram", "Koc", "Hitsuji", "Sol el sag elin ustunde, iki parmak dik"),
    SealSpec("boar", "Domuz", "I", "Eller yumruk birlesik, bilekler asagi egik"),
    SealSpec("horse", "At", "Uma", "Isaret parmaklari uc uca ucgen, digerleri ic ice"),
    SealSpec("dragon", "Ejderha", "Tatsu", "Parmaklar kenetli, sol basparmak ustte"),
    SealSpec("rat", "Fare", "Ne", "Sol el sag isaret+orta parmaklari sarar"),
    SealSpec("bird", "Kus", "Tori", "Yuzuk+serce ic ice, isaret parmak uclari birlesik"),
    SealSpec("dog", "Kopek", "Inu", "Sol yumruk uzerinde sag el acik duz"),
    # Jujutsu Kaisen — Domain Expansion & Lanetli Teknik mühürleri
    SealSpec("infinite_void", "Infinite Void", "Muryoukuusho", "Tek el: orta parmak isaret parmaginin arkasina capraz (Gojo)"),
    SealSpec("malevolent_shrine", "Malevolent Shrine", "Fukuma Mizushi", "Iki el: orta+yuzuk dik birlesik, isaret+serce yanlardan kavisli (Sukuna)"),
    SealSpec("hollow_purple", "Hollow Purple", "Kyoshiki Murasaki", "Tek el: parmak siklatma / isaret parmagi hedef + basparmak dik (Gojo)"),
    SealSpec("black_flash", "Black Flash", "Kokusen", "Tek el: siki yumruk tam kameraya / ileri dogru"),
    SealSpec("shadow_garden", "Shadow Garden", "Kango Aneitei", "Iki el: golge kurt/kopek basi isareti (Megumi)"),
    # Naruto — Özel Hareketler
    SealSpec("rasengan", "Rasengan", "Rasengan", "Sag avuc yukari canak acik, sol el ustunde cakra dondurur gibi"),
    SealSpec("shinra_tensei", "Shinra Tensei", "Shinra Tensei", "Iki el acik avuc tam kameraya / ileri itme (Pain)"),
]

SEAL_MAP: dict[str, SealSpec] = {s.id: s for s in SEALS}

# Canlı algılama varsayılanları
DEFAULT_CAMERA_INDEX = 0
DEFAULT_CONFIDENCE_THRESHOLD = 0.70
DEFAULT_STABLE_FRAMES = 5          # Bir mührün "kilitlenmesi" için gereken kararlı kare sayısı
DEFAULT_SMOOTHING_WINDOW = 5       # Olasılık yumuşatma penceresi
DEFAULT_COMBO_TIMEOUT_SEC = 4.0    # Yeni mühür gelmezse kombo zincirinin sıfırlanma süresi
DEFAULT_MAX_COMBO_LEN = 6

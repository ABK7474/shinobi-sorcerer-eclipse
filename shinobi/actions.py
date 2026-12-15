"""Aşama 2 için modüler jutsu/aksiyon kancası.

Şimdilik yalnızca algılanan mühür ve komboları loglar.
İleride Shinobi OS, Git Jutsu, JutsuLang veya Raspberry Pi komutlarını
doğrudan buraya bağlayacağız.
"""

from __future__ import annotations

from dataclasses import dataclass

from shinobi.anime_vfx import play_seal_snap


@dataclass(frozen=True)
class JutsuDefinition:
    name: str
    sequence: tuple[str, ...]
    description: str


# Örnek kombo tanımları (modeli bu mühürlerle eğittiğinde otomatik tetiklenir)
DEFAULT_JUTSUS: list[JutsuDefinition] = [
    JutsuDefinition(
        name="Chidori",
        sequence=("ox", "hare", "monkey"),
        description="Bin Kus - Sag elini kapatinca baslar, acinca biter",
    ),
    JutsuDefinition(
        name="Kage Bunshin no Jutsu",
        sequence=("kage_bunshin",),
        description="Golge Klonu (tek muhur)",
    ),
    JutsuDefinition(
        name="Katon: Goukakyuu no Jutsu",
        sequence=("snake", "ram", "monkey", "boar", "horse", "tiger"),
        description="Ates Topu - 6'li muhurden sonra agzindan ufleyince cikar!",
    ),
    JutsuDefinition(
        name="Rasengan",
        sequence=("rasengan",),
        description="Donen Cakra Kuresi - Avucunda doner, yumruk yapinca patlar!",
    ),
    JutsuDefinition(
        name="Infinite Void",
        sequence=("infinite_void",),
        description="Domain Expansion: Unlimited Void (Gojo Satoru)",
    ),
    JutsuDefinition(
        name="Malevolent Shrine",
        sequence=("malevolent_shrine",),
        description="Domain Expansion: Malevolent Shrine (Ryomen Sukuna)",
    ),
    JutsuDefinition(
        name="Suiton: Suiryuudan no Jutsu",
        sequence=("ox", "dragon", "bird", "tiger"),
        description="Su Ejderhasi - Atesi sondurur ve geriye iter",
    ),
    JutsuDefinition(
        name="Kuchiyose no Jutsu",
        sequence=("boar", "dog", "bird", "monkey", "ram"),
        description="Cagirma Jutsusu - Gamabunta muttefik cagirir",
    ),
    JutsuDefinition(
        name="Kage Mane no Jutsu",
        sequence=("rat",),
        description="Golge Sabitleme - Dusmani 3 sn yere mihlar",
    ),
    JutsuDefinition(
        name="Shinra Tensei",
        sequence=("shinra_tensei",),
        description="Yuce Itme - Tum gelen saldirilari geri yansitir!",
    ),
    JutsuDefinition(
        name="Hollow Purple",
        sequence=("hollow_purple",),
        description="Kyoshiki Murasaki - Ekrani delen dev mor enerji isini!",
    ),
    JutsuDefinition(
        name="Black Flash",
        sequence=("black_flash",),
        description="Kokusen - Siyah-kizil uzay kirilmasi (2.5x kritik!)",
    ),
    JutsuDefinition(
        name="Chimera Shadow Garden",
        sequence=("shadow_garden",),
        description="Megumi - Golgelerden firlayan 2 Lanet Kurdu!",
    ),
    JutsuDefinition(
        name="Kawarimi no Jutsu",
        sequence=("ram", "boar", "tiger"),
        description="Yer Degistirme Jutsusu",
    ),
]


class ActionDispatcher:
    """Algılanan mühürleri ve eşleşen jutsu kombolarını işler."""

    def __init__(self, jutsus: list[JutsuDefinition] | None = None) -> None:
        self.jutsus = jutsus if jutsus is not None else list(DEFAULT_JUTSUS)
        self.last_triggered: str = ""

    def on_seal(self, seal_id: str, confidence: float) -> None:
        """Yeni bir mühür kilitlendiğinde çağrılır."""
        play_seal_snap()
        print(f"[MUHUR] {seal_id} (guven: {confidence:.0%})")

    def check_combo(self, sequence: list[str]) -> JutsuDefinition | None:
        """Mevcut kombo zincirinin sonu tanımlı bir jutsuyla eşleşiyor mu bakar."""
        if not sequence:
            return None
        # Uzun kombolara öncelik ver
        for jutsu in sorted(self.jutsus, key=lambda j: len(j.sequence), reverse=True):
            n = len(jutsu.sequence)
            if len(sequence) >= n and tuple(sequence[-n:]) == jutsu.sequence:
                self.last_triggered = jutsu.name
                print(f"🔥 [JUTSU TETIKLENDI] {jutsu.name} -> {jutsu.description}")
                return jutsu
        return None

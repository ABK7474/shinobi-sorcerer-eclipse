"""Hikaye bölümü tanımları, Türkçe karakter diyalogları ve 14 Naruto + JJK teknik kataloğu."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class TechniqueSpec:
    name: str                  # GAME_JUTSUS ile birebir aynı anahtar
    display_name: str          # Ekranda gösterilen ad
    kanji: str                 # Otantik Japonca Kanji
    universe: str              # "NARUTO" | "JJK"
    seals_text: str            # Okunaklı mühür dizilimi
    hotkey_label: str          # Klavye kısayol etiketi
    chakra_cost: int           # 0..100 (Alanlar Ultimate barı da harcar)
    is_domain: bool
    role: str                  # "SALDIRI" | "KARŞI" | "SAVUNMA" | "KONTROL" | "ALAN"
    accent: Tuple[int, int, int]
    tip: str


TECHNIQUE_CATALOG: list[TechniqueSpec] = [
    TechniqueSpec(
        name="Kage Bunshin no Jutsu",
        display_name="Kage Bunshin",
        kanji="影分身の術",
        universe="NARUTO",
        seals_text="Kage Bunshin (Tek Mühür)",
        hotkey_label="1",
        chakra_cost=0,
        is_domain=False,
        role="SAVUNMA",
        accent=(115, 225, 255),
        tip="2 Gölge Klonu çağırır, hasarı karşılar ve +16 Çakra yeniler.",
    ),
    TechniqueSpec(
        name="Katon: Housenka",
        display_name="Housenka Ateşi",
        kanji="火遁・鳳仙火の術",
        universe="NARUTO",
        seals_text="Yılan → Kaplan",
        hotkey_label="2",
        chakra_cost=14,
        is_domain=False,
        role="SALDIRI",
        accent=(255, 130, 45),
        tip="Hızlı 3'lü anka ateş topu yağmuru; kombo başlatmak için ideal.",
    ),
    TechniqueSpec(
        name="Chidori",
        display_name="Chidori",
        kanji="千鳥",
        universe="NARUTO",
        seals_text="Öküz → Tavşan → Maymun",
        hotkey_label="3",
        chakra_cost=26,
        is_domain=False,
        role="KARŞI",
        accent=(85, 220, 255),
        tip="Yüksek hızlı şimşek atılımı! Boss şarj yaparken COUNTER BREAK yapar.",
    ),
    TechniqueSpec(
        name="Rasengan",
        display_name="Rasengan",
        kanji="螺旋丸",
        universe="NARUTO",
        seals_text="Rasengan (Tek Mühür)",
        hotkey_label="4",
        chakra_cost=24,
        is_domain=False,
        role="SALDIRI",
        accent=(65, 195, 255),
        tip="Dönen çakra küresi fırlatır; sert geri itme ve 1.2 sn sersemletme.",
    ),
    TechniqueSpec(
        name="Katon: Goukakyuu no Jutsu",
        display_name="Dev Katon",
        kanji="火遁・豪火球の術",
        universe="NARUTO",
        seals_text="Yılan→Koç→Maymun→Domuz→At→Kaplan (+Üfle!)",
        hotkey_label="5",
        chakra_cost=36,
        is_domain=False,
        role="SALDIRI",
        accent=(255, 95, 30),
        tip="Devasa ateş küresi! Mikrofona üflersen %65 SÜPER ATEŞ bonusu alır.",
    ),
    TechniqueSpec(
        name="Infinite Void",
        display_name="Infinite Void",
        kanji="領域展開・無量空処",
        universe="JJK",
        seals_text="Infinite Void (Tek Mühür)",
        hotkey_label="6",
        chakra_cost=45,
        is_domain=True,
        role="ALAN",
        accent=(115, 220, 255),
        tip="Alan Açılımı! Boss 6 sn tamamen donar, tüm saldırılar %50 kritik vurur.",
    ),
    TechniqueSpec(
        name="Malevolent Shrine",
        display_name="Malevolent Shrine",
        kanji="領域展開・伏魔御廚子",
        universe="JJK",
        seals_text="Malevolent Shrine (Tek Mühür)",
        hotkey_label="7",
        chakra_cost=45,
        is_domain=True,
        role="ALAN",
        accent=(255, 45, 70),
        tip="Alan Açılımı! 6 sn boyunca aralıksız Cleave & Dismantle kesik fırtınası.",
    ),
    TechniqueSpec(
        name="Hollow Purple",
        display_name="Hollow Purple",
        kanji="虚式・茈",
        universe="JJK",
        seals_text="Hollow Purple (Tek Mühür)",
        hotkey_label="8",
        chakra_cost=40,
        is_domain=False,
        role="SALDIRI",
        accent=(205, 85, 255),
        tip="Önüne çıkan mermileri yok edip ekranı delen devasa mor boşluk küresi!",
    ),
    TechniqueSpec(
        name="Black Flash",
        display_name="Black Flash",
        kanji="黒閃",
        universe="JJK",
        seals_text="Black Flash (Tek Mühür)",
        hotkey_label="9",
        chakra_cost=28,
        is_domain=False,
        role="KARŞI",
        accent=(255, 40, 85),
        tip="Uzayı kıran siyah-kızıl kritik darbe! Boss şarjını kırar + Ultimate doldurur.",
    ),
    TechniqueSpec(
        name="Shinra Tensei",
        display_name="Shinra Tensei",
        kanji="神羅天征",
        universe="NARUTO",
        seals_text="Shinra Tensei (Tek Mühür)",
        hotkey_label="0",
        chakra_cost=22,
        is_domain=False,
        role="KARŞI",
        accent=(185, 235, 255),
        tip="Yüce itme! Gelen TÜM düşman mermilerini 2.5× hasarla geri yansıtır!",
    ),
    TechniqueSpec(
        name="Kage Mane no Jutsu",
        display_name="Kage Mane",
        kanji="影真似の術",
        universe="NARUTO",
        seals_text="Fare (Tek Mühür)",
        hotkey_label="Q",
        chakra_cost=18,
        is_domain=False,
        role="KONTROL",
        accent=(155, 130, 235),
        tip="Gölge bağı ile Boss'u 3.5 sn yere mıhlar; büyük kombolar için fırsat açar.",
    ),
    TechniqueSpec(
        name="Kawarimi no Jutsu",
        display_name="Kawarimi",
        kanji="替身の術",
        universe="NARUTO",
        seals_text="Koç → Domuz → Kaplan",
        hotkey_label="W",
        chakra_cost=0,
        is_domain=False,
        role="SAVUNMA",
        accent=(225, 185, 115),
        tip="Kütük bırakıp saldırıdan sıyrıl! 2.6 sn dokunulmazlık + +22 Çakra.",
    ),
    TechniqueSpec(
        name="Suiton: Suiryuudan no Jutsu",
        display_name="Su Ejderhası",
        kanji="水遁・水龍弾の術",
        universe="NARUTO",
        seals_text="Öküz → Ejder → Kuş → Kaplan",
        hotkey_label="E",
        chakra_cost=28,
        is_domain=False,
        role="KARŞI",
        accent=(55, 175, 255),
        tip="Ateş saldırılarını söndüren dev Su Ejderhası dalgası + güçlü geri itme!",
    ),
    TechniqueSpec(
        name="Kuchiyose no Jutsu",
        display_name="Gamabunta Çağrısı",
        kanji="口寄せの術",
        universe="NARUTO",
        seals_text="Domuz→Köpek→Kuş→Maymun→Koç",
        hotkey_label="R",
        chakra_cost=34,
        is_domain=False,
        role="SAVUNMA",
        accent=(255, 195, 75),
        tip="Dev şok dalgasıyla boss'u sarsar ve +26 Can + +30 Çakra yeniler!",
    ),
]

TECHNIQUE_BY_NAME: dict[str, TechniqueSpec] = {t.name: t for t in TECHNIQUE_CATALOG}


@dataclass(frozen=True)
class DialogueLine:
    speaker_key: str     # "hero" | "boss_rogue" | "boss_curse" | "boss_sukuna"
    speaker_name: str
    speaker_title: str
    side: str            # "left" | "right"
    text: str


@dataclass(frozen=True)
class ChapterSpec:
    chapter_num: int
    chapter_title: str
    chapter_subtitle: str
    stage_key: str
    bgm_key: str
    boss_key: str
    boss_name: str
    boss_title: str
    boss_kanji: str
    boss_hp: int
    boss_speed: float
    boss_aggression: float
    has_domain_clash: bool
    intro_dialogue: tuple[DialogueLine, ...]
    outro_dialogue: tuple[DialogueLine, ...]


CHAPTERS: list[ChapterSpec] = [
    ChapterSpec(
        chapter_num=1,
        chapter_title="BÖLÜM I — GÖLGE VADİSİ",
        chapter_subtitle="Mühürlerin Uyanışı",
        stage_key="valley",
        bgm_key="battle",
        boss_key="boss_rogue",
        boss_name="KAGE NO SHISUI",
        boss_title="Kızıl Bulut Suikastçısı",
        boss_kanji="暁の影・シスイ",
        boss_hp=460,
        boss_speed=1.0,
        boss_aggression=1.0,
        has_domain_clash=False,
        intro_dialogue=(
            DialogueLine(
                "boss_rogue", "KAGE NO SHISUI", "Kızıl Bulut Suikastçısı", "right",
                "İki dünyanın sınırı çatladı... Mühürlerin efendisi olacak çocuk sen misin?",
            ),
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Shibuya'daki lanet fırtınası bu vadiden besleniyor. Yolumdan çekil!",
            ),
            DialogueLine(
                "boss_rogue", "KAGE NO SHISUI", "Kızıl Bulut Suikastçısı", "right",
                "Güzel sözler. Bakalım ellerin gözlerimden daha hızlı mühür örebilecek mi!",
            ),
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Çakra ve Lanetli Enerji tek bedende... Başlıyoruz! (İpucu: Shinra Tensei mermileri yansıtır!)",
            ),
        ),
        outro_dialogue=(
            DialogueLine(
                "boss_rogue", "KAGE NO SHISUI", "Kızıl Bulut Suikastçısı", "right",
                "Hıh... Ellerindeki hız gerçekmiş. Ama Shibuya'da seni bekleyen şey bir insan değil.",
            ),
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Karanlığın kaynağı ne olursa olsun durduracağım. Shibuya'ya ilerliyorum!",
            ),
        ),
    ),
    ChapterSpec(
        chapter_num=2,
        chapter_title="BÖLÜM II — LANETLİ SHIBUYA",
        chapter_subtitle="Karanlığın Sesi",
        stage_key="shibuya",
        bgm_key="battle",
        boss_key="boss_curse",
        boss_name="KUROGANE",
        boss_title="Özel Derece Lanetli Ruh",
        boss_kanji="特級呪霊・黒鉄",
        boss_hp=680,
        boss_speed=1.18,
        boss_aggression=1.22,
        has_domain_clash=False,
        intro_dialogue=(
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Tüm cadde paramparça... Bu kadar yoğun bir lanet basıncı daha önce hissetmemiştim.",
            ),
            DialogueLine(
                "boss_curse", "KUROGANE", "Özel Derece Lanetli Ruh", "right",
                "KRRAAAH! Taze bir büyücü... Çakranın kokusu kemiklerimi titretiyor!",
            ),
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Lanetlerin Kralı'na giden kapıyı sen tutuyorsun demek. Hollow Purple ile seni silip atacağım!",
            ),
            DialogueLine(
                "boss_curse", "KUROGANE", "Özel Derece Lanetli Ruh", "right",
                "Gel bakalım! Kemik zırhım senin tüm ateşini ve şimşeğini yutacak!",
            ),
        ),
        outro_dialogue=(
            DialogueLine(
                "boss_curse", "KUROGANE", "Özel Derece Lanetli Ruh", "right",
                "İmkânsız... Bir ölümlünün mühürleri nasıl bu kadar saf enerji taşır...",
            ),
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Gökyüzü tamamen kızıla döndü... Lanetlerin Kralı uyanmış. Son savaş başlıyor!",
            ),
        ),
    ),
    ChapterSpec(
        chapter_num=3,
        chapter_title="BÖLÜM III — LANETLERİN TAHTI",
        chapter_subtitle="Alan Çarpışması",
        stage_key="shibuya",
        bgm_key="final",
        boss_key="boss_sukuna",
        boss_name="RYOMEN SUKUNA",
        boss_title="Lanetlerin Kralı",
        boss_kanji="呪いの王・両面宿儺",
        boss_hp=940,
        boss_speed=1.32,
        boss_aggression=1.38,
        has_domain_clash=True,
        intro_dialogue=(
            DialogueLine(
                "boss_sukuna", "RYOMEN SUKUNA", "Lanetlerin Kralı", "right",
                "Demek köpeklerimi aşıp karşıma kadar gelebildin, küçük shinobi.",
            ),
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Ryomen Sukuna! Bu şehri ve iki dünyayı da senin tapınağına kurban etmeyeceğim!",
            ),
            DialogueLine(
                "boss_sukuna", "RYOMEN SUKUNA", "Lanetlerin Kralı", "right",
                "Küstahlığın hoşuma gitti. Bana tüm tekniklerini, tüm mühürlerini göster!",
            ),
            DialogueLine(
                "boss_sukuna", "RYOMEN SUKUNA", "Lanetlerin Kralı", "right",
                "Alanımı açtığımda diz çökmezsen seni ciddiye alacağım. Haydi eğlendir beni!",
            ),
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Alanını açtığında kendi Alanımla karşılık vereceğim! Hazır ol, Lanetlerin Kralı!",
            ),
        ),
        outro_dialogue=(
            DialogueLine(
                "boss_sukuna", "RYOMEN SUKUNA", "Lanetlerin Kralı", "right",
                "Hahahah... Güzeldi! Mühürlerinin hızı ve iraden gerçekten takdire şayan, shinobi.",
            ),
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Karanlık dağılıyor... Shibuya ve Gölge Vadisi arasındaki yarık nihayet kapandı.",
            ),
            DialogueLine(
                "hero", "RENJI", "Shinobi Büyücüsü", "left",
                "Bu güç sadece ellerimde değil, her mühürde yaşamaya devam edecek. Görev tamamlandı!",
            ),
        ),
    ),
]

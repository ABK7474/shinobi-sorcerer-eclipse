// SHINOBI & SORCERER: ECLIPSE 3D — Three.js WebGL2 + Blender GLB + On-Device 20-Class Hand-Seal AI

import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { WebGameAudio } from './audio.js';
import { MobileVisionEngine } from './vision.js';

const TECHNIQUES = [
  { name: 'Kage Bunshin no Jutsu', display: 'Kage Bunshin', kanji: '影分身の術', universe: 'NARUTO', seals: 'Kage Bunshin', key: '1', cost: 0, domain: false, accent: '#6be3ff', tip: '2 adet 3D Gölge Klonu çağırır + +16 Çakra yeniler.' },
  { name: 'Katon: Housenka', display: 'Housenka', kanji: '火遁・鳳仙火', universe: 'NARUTO', seals: 'Yılan → Kaplan', key: '2', cost: 14, domain: false, accent: '#ff8430', tip: "Hızlı 3'lü anka ateş topu yağmuru." },
  { name: 'Chidori', display: 'Chidori', kanji: '千鳥', universe: 'NARUTO', seals: 'Öküz → Tavşan → Maymun', key: '3', cost: 26, domain: false, accent: '#48dcff', tip: '3D şimşek atılımı! Boss şarjında COUNTER BREAK!' },
  { name: 'Rasengan', display: 'Rasengan', kanji: '螺旋丸', universe: 'NARUTO', seals: 'Rasengan', key: '4', cost: 24, domain: false, accent: '#3ac2ff', tip: 'Dönen 3D çakra küresi + 1.3 sn sersemletme.' },
  { name: 'Katon: Goukakyuu no Jutsu', display: 'Dev Katon', kanji: '火遁・豪火球', universe: 'NARUTO', seals: 'Yılan→Koç→Maymun→Domuz→At→Kaplan (+Üfle!)', key: '5', cost: 36, domain: false, accent: '#ff5222', tip: 'Dev ateş topu! Mikrofona üflersen x1.65 SÜPER ATEŞ!' },
  { name: 'Infinite Void', display: 'Infinite Void', kanji: '領域展開・無量空処', universe: 'JJK', seals: 'Infinite Void', key: '6', cost: 45, domain: true, accent: '#6ee6ff', tip: '3D Kara Delik Alanı! Boss 6 sn donar (+%50 kritik).' },
  { name: 'Malevolent Shrine', display: 'Shrine', kanji: '領域展開・伏魔御廚子', universe: 'JJK', seals: 'Malevolent Shrine', key: '7', cost: 45, domain: true, accent: '#ff2b4a', tip: '3D Kötücül Tapınak! 6 sn Cleave kesik fırtınası.' },
  { name: 'Hollow Purple', display: 'Hollow Purple', kanji: '虚式・茈', universe: 'JJK', seals: 'Hollow Purple', key: '8', cost: 40, domain: false, accent: '#c952ff', tip: 'Tüm mermileri silen dev mor 3D boşluk küresi!' },
  { name: 'Black Flash', display: 'Black Flash', kanji: '黒閃', universe: 'JJK', seals: 'Black Flash', key: '9', cost: 28, domain: false, accent: '#ff2454', tip: 'Siyah-kızıl kritik darbe! COUNTER BREAK + Ultimate.' },
  { name: 'Shinra Tensei', display: 'Shinra Tensei', kanji: '神羅天征', universe: 'NARUTO', seals: 'Shinra Tensei', key: '0', cost: 22, domain: false, accent: '#b2eeff', tip: 'Gelen TÜM mermileri 2.5× hasarla geri yansıtır!' },
  { name: 'Kage Mane no Jutsu', display: 'Kage Mane', kanji: '影真似の術', universe: 'NARUTO', seals: 'Fare', key: 'q', cost: 18, domain: false, accent: '#997aff', tip: 'Boss 3.5 sn yere gölge bağıyla mıhlanır.' },
  { name: 'Kawarimi no Jutsu', display: 'Kawarimi', kanji: '替身の術', universe: 'NARUTO', seals: 'Koç → Domuz → Kaplan', key: 'w', cost: 0, domain: false, accent: '#e8bc72', tip: 'Kütük bırakıp sıyrıl! 2.6 sn dokunulmaz + +22 ÇK.' },
  { name: 'Suiton: Suiryuudan no Jutsu', display: 'Su Ejderhası', kanji: '水遁・水龍弾', universe: 'NARUTO', seals: 'Öküz → Ejder → Kuş → Kaplan', key: 'e', cost: 28, domain: false, accent: '#36b2ff', tip: 'Ateşi söndüren 3D Su Ejderhası dalgası!' },
  { name: 'Kuchiyose no Jutsu', display: 'Gamabunta', kanji: '口寄せの術', universe: 'NARUTO', seals: 'Domuz→Köpek→Kuş→Maymun→Koç', key: 'r', cost: 34, domain: false, accent: '#ffc748', tip: 'Altın şok sütunu + +26 Can & +30 Çakra!' },
];

const CHAPTERS = [
  {
    num: 1, title: 'BÖLÜM I — GÖLGE VADİSİ', subtitle: 'Mühürlerin Uyanışı', arena: 'valley', bgm: 'battle',
    bossKey: 'boss_rogue', bossName: 'KAGE NO SHISUI', bossTitle: 'Kızıl Bulut Suikastçısı', bossKanji: '暁の影・シスイ',
    bossHp: 460, aggr: 1.0, domainClash: false,
    intro: [
      { who: 'boss_rogue', name: 'KAGE NO SHISUI', role: 'Kızıl Bulut Suikastçısı', text: 'İki dünyanın sınırı çatladı... Mühürlerin efendisi olacak genç shinobi sen misin?' },
      { who: 'hero', name: 'RENJI', role: 'Shinobi Büyücüsü', text: "Shibuya'daki lanet fırtınası bu vadiden besleniyor. Yolumdan çekil!" },
      { who: 'boss_rogue', name: 'KAGE NO SHISUI', role: 'Kızıl Bulut Suikastçısı', text: 'Bakalım ellerin Sharingan gözlerimden daha hızlı mühür örebilecek mi!' },
    ],
    outro: [
      { who: 'boss_rogue', name: 'KAGE NO SHISUI', role: 'Kızıl Bulut Suikastçısı', text: "Ellerindeki hız gerçekmiş... Ama Shibuya'da seni bekleyen şey bir insan değil." },
      { who: 'hero', name: 'RENJI', role: 'Shinobi Büyücüsü', text: "Shibuya'ya ilerliyorum!" },
    ],
  },
  {
    num: 2, title: 'BÖLÜM II — LANETLİ SHIBUYA', subtitle: 'Karanlığın Sesi', arena: 'shibuya', bgm: 'battle',
    bossKey: 'boss_curse', bossName: 'KUROGANE', bossTitle: 'Özel Derece Lanet', bossKanji: '特級呪霊・黒鉄',
    bossHp: 680, aggr: 1.22, domainClash: false,
    intro: [
      { who: 'hero', name: 'RENJI', role: 'Shinobi Büyücüsü', text: 'Tüm Shibuya paramparça... Bu kadar yoğun lanet basıncı daha önce hissetmemiştim.' },
      { who: 'boss_curse', name: 'KUROGANE', role: 'Özel Derece Lanet', text: 'KRRAAAH! Çakranın kokusu kemik zırhımı titretiyor! Seni burada yutacağım!' },
      { who: 'hero', name: 'RENJI', role: 'Shinobi Büyücüsü', text: 'Hollow Purple ile seni silip atacağım!' },
    ],
    outro: [
      { who: 'boss_curse', name: 'KUROGANE', role: 'Özel Derece Lanet', text: 'İmkânsız... Bir ölümlünün el mühürleri nasıl bu kadar saf enerji taşır...' },
      { who: 'hero', name: 'RENJI', role: 'Shinobi Büyücüsü', text: 'Gökyüzü kızıla döndü... Lanetlerin Kralı uyanmış!' },
    ],
  },
  {
    num: 3, title: 'BÖLÜM III — LANETLERİN TAHTI', subtitle: '3D Alan Çarpışması', arena: 'shibuya', bgm: 'final',
    bossKey: 'boss_sukuna', bossName: 'RYOMEN SUKUNA', bossTitle: 'Lanetlerin Kralı', bossKanji: '呪いの王・両面宿儺',
    bossHp: 940, aggr: 1.38, domainClash: true,
    intro: [
      { who: 'boss_sukuna', name: 'RYOMEN SUKUNA', role: 'Lanetlerin Kralı', text: 'Demek köpeklerimi aşıp karşıma kadar gelebildin, küçük shinobi.' },
      { who: 'hero', name: 'RENJI', role: 'Shinobi Büyücüsü', text: 'Ryomen Sukuna! Bu şehri senin tapınağına kurban etmeyeceğim!' },
      { who: 'boss_sukuna', name: 'RYOMEN SUKUNA', role: 'Lanetlerin Kralı', text: 'Alanımı açtığımda diz çökmezsen seni ciddiye alacağım. Haydi eğlendir beni!' },
    ],
    outro: [
      { who: 'boss_sukuna', name: 'RYOMEN SUKUNA', role: 'Lanetlerin Kralı', text: 'Hahahah... Güzeldi! Mühürlerinin hızı ve iraden gerçekten takdire şayan, shinobi.' },
      { who: 'hero', name: 'RENJI', role: 'Shinobi Büyücüsü', text: 'Yarık kapandı, iki dünya kurtarıldı! Görev tamamlandı!' },
    ],
  },
];

const SEAL_TR = {
  kage_bunshin: 'Kage Bunshin', ox: 'Öküz', hare: 'Tavşan', monkey: 'Maymun', tiger: 'Kaplan',
  snake: 'Yılan', ram: 'Koç', boar: 'Domuz', horse: 'At', dragon: 'Ejder', rat: 'Fare',
  bird: 'Kuş', dog: 'Köpek', rasengan: 'Rasengan', shinra_tensei: 'Shinra Tensei',
  infinite_void: 'Infinite Void', malevolent_shrine: 'Shrine', hollow_purple: 'Hollow Purple', black_flash: 'Black Flash',
};

const $ = (id) => document.getElementById(id);

class Shinobi3DWebGame {
  constructor() {
    this.audio = new WebGameAudio();
    this.state = 'LOADING';
    this.prevGrimoire = 'TITLE';
    this.isTraining = false;
    this.chapterIdx = 0;
    this.trainBossIdx = 0;
    this.activeChapter = CHAPTERS[0];

    this.scene = new THREE.Scene();
    this.scene.fog = new THREE.FogExp2(0x0c1428, 0.014);
    this.camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.1, 140);
    this.camera.position.set(0, 2.5, 9.2);

    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setSize(window.innerWidth, window.innerHeight);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    $('canvas-wrap').appendChild(this.renderer.domElement);

    // Işıklar
    this.ambient = new THREE.AmbientLight(0x4c5d88, 1.05);
    this.scene.add(this.ambient);
    this.keyLight = new THREE.DirectionalLight(0xdce8ff, 1.55);
    this.keyLight.position.set(6, 12, 8);
    this.scene.add(this.keyLight);
    this.rimLight = new THREE.DirectionalLight(0x55d4ff, 1.1);
    this.rimLight.position.set(-7, 6, -8);
    this.scene.add(this.rimLight);

    this.loader = new GLTFLoader();
    this.assets = { arenas: {}, chars: {} };
    this.arenasGroup = new THREE.Group();
    this.scene.add(this.arenasGroup);
    this.vfxGroup = new THREE.Group();
    this.scene.add(this.vfxGroup);

    this.hero = null;
    this.boss = null;
    this.projectiles = [];
    this.clones = [];
    this.temps = [];

    this.clashGroup = new THREE.Group();
    this.clashGroup.visible = false;
    this.scene.add(this.clashGroup);
    this._buildClashMeshes();

    // Oyun değişkenleri
    this.globalT = 0;
    this.camShake = 0;
    this.camTargetPos = new THREE.Vector3(0, 2.5, 9.0);
    this.camTargetLook = new THREE.Vector3(0, 1.35, 0);
    this.cutinTimer = 0;
    this.activeDomain = '';
    this.domainTimer = 0;
    this.shrineTick = 0;
    this.katonWindow = 0;
    this.katonSuper = false;
    this.clashMeter = 0.48;
    this.clashTimer = 0;

    this.styleScore = 0;
    this.stylePeak = 0;
    this.comboHits = 0;
    this.comboTimer = 0;
    this.stats = { jutsus: 0, maxCombo: 0, breaks: 0, reflects: 0, peakSps: 0 };

    this.cutLines = [];
    this.cutIdx = 0;
    this.cutAfter = 'FIGHTING';

    this.vision = new MobileVisionEngine({
      videoEl: $('cam-video'),
      canvasEl: $('pip-canvas'),
      onJutsu: (name, sps) => this.triggerJutsu(name, sps),
      onStatus: (msg) => {
        $('pip-badge').textContent = msg;
        $('title-status').textContent = `● ${msg} • [Ana Ekrana Ekle = Tam Ekran Mobil Uygulama]`;
      },
    });

    this._buildUI();
    this._bindEvents();
    this._initLoad();
  }

  _buildClashMeshes() {
    const geom = new THREE.CylinderGeometry(0.32, 0.32, 1, 16);
    geom.rotateZ(Math.PI / 2);
    this.clashL = new THREE.Mesh(geom, new THREE.MeshBasicMaterial({ color: 0x3edcff }));
    this.clashR = new THREE.Mesh(geom, new THREE.MeshBasicMaterial({ color: 0xff2848 }));
    this.clashCore = new THREE.Mesh(new THREE.SphereGeometry(0.68, 16, 12), new THREE.MeshBasicMaterial({ color: 0xfff0aa }));
    this.clashGroup.add(this.clashL, this.clashR, this.clashCore);
  }

  async _initLoad() {
    try {
      const arenaKeys = ['valley', 'shibuya', 'void', 'shrine'];
      const charKeys = ['hero_renji', 'boss_rogue', 'boss_curse', 'boss_sukuna'];
      for (const k of arenaKeys) {
        $('loading-text').textContent = `3D Arena yükleniyor (${k})...`;
        const gltf = await this.loader.loadAsync(`./assets/models/arena_${k}.glb`);
        gltf.scene.visible = false;
        this.arenasGroup.add(gltf.scene);
        this.assets.arenas[k] = gltf.scene;
      }
      for (const k of charKeys) {
        $('loading-text').textContent = `3D Karakter yükleniyor (${k})...`;
        this.assets.chars[k] = await this.loader.loadAsync(`./assets/models/${k}.glb`);
      }
      $('loading-screen').classList.add('hidden');
      this.enterTitle();
      this._lastT = performance.now();
      requestAnimationFrame((t) => this._loop(t));
    } catch (e) {
      $('loading-text').textContent = '3D model yükleme hatası: ' + e.message;
      console.error(e);
    }
  }

  _spawnFighter(charKey, xPos, faceRight, hpVal) {
    const gltf = this.assets.chars[charKey];
    const root = gltf.scene;
    root.position.set(xPos, 0, 0);
    root.rotation.set(0, faceRight ? Math.PI * 0.5 : -Math.PI * 0.5, 0);
    root.visible = true;
    if (!root.parent) this.scene.add(root);

    const mixer = new THREE.AnimationMixer(root);
    const actions = {};
    for (const clip of gltf.animations) {
      actions[clip.name] = mixer.clipAction(clip);
    }
    const f = {
      key: charKey, root, mixer, actions, curAnim: '',
      homeX: xPos, hp: hpVal, maxHp: hpVal, chakra: 100, ult: 35,
      vx: 0, vy: 0, invuln: 0, stun: 0, bind: 0,
      dashT: 0, dashTargetX: xPos, dashKind: '', dashHit: false,
      aiT: 1.8, chargeT: 0, chargeMax: 1.7, chargeAtk: '', clashUsed: false,
    };
    this._playAnim(f, 'Idle', true);
    return f;
  }

  _playAnim(f, name, loop = false) {
    if (!f || !f.actions[name] || f.curAnim === name) return;
    if (f.curAnim && f.actions[f.curAnim]) f.actions[f.curAnim].fadeOut(0.12);
    const act = f.actions[name];
    act.reset();
    act.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, loop ? Infinity : 1);
    act.clampWhenFinished = !loop;
    act.fadeIn(0.12).play();
    f.curAnim = name;
  }

  _hideOtherChars(keepA, keepB) {
    for (const [k, gltf] of Object.entries(this.assets.chars)) {
      gltf.scene.visible = (k === keepA || k === keepB);
    }
  }

  _setArena(key) {
    for (const [k, grp] of Object.entries(this.assets.arenas)) grp.visible = (k === key);
    if (key === 'valley') {
      this.scene.background = new THREE.Color(0x0b152a);
      this.scene.fog.color.setHex(0x101e3a);
      this.keyLight.color.setHex(0xd6e6ff);
      this.rimLight.color.setHex(0x55ccff);
    } else if (key === 'shibuya') {
      this.scene.background = new THREE.Color(0x180912);
      this.scene.fog.color.setHex(0x280c16);
      this.keyLight.color.setHex(0xffc9bf);
      this.rimLight.color.setHex(0xff3858);
    } else if (key === 'void') {
      this.scene.background = new THREE.Color(0x030612);
      this.scene.fog.color.setHex(0x071330);
      this.keyLight.color.setHex(0xbdeeff);
      this.rimLight.color.setHex(0x70e5ff);
    } else {
      this.scene.background = new THREE.Color(0x1b0408);
      this.scene.fog.color.setHex(0x30060c);
      this.keyLight.color.setHex(0xff9a9e);
      this.rimLight.color.setHex(0xff2038);
    }
  }

  _clearVfx() {
    while (this.vfxGroup.children.length > 0) this.vfxGroup.remove(this.vfxGroup.children[0]);
    this.projectiles = [];
    this.clones = [];
    this.temps = [];
    $('float-layer').innerHTML = '';
  }

  _syncScreens() {
    $('ui-title').classList.toggle('hidden', this.state !== 'TITLE');
    $('ui-cutscene').classList.toggle('hidden', this.state !== 'CUTSCENE');
    $('ui-hud').classList.toggle('hidden', this.state !== 'FIGHTING');
    $('ui-clash').classList.toggle('hidden', this.state !== 'DOMAIN_CLASH');
    $('ui-grimoire').classList.toggle('hidden', this.state !== 'GRIMOIRE');
    $('ui-result').classList.toggle('hidden', !['STAGE_CLEAR', 'VICTORY', 'GAME_OVER'].includes(this.state));
    $('btn-boss-swap').classList.toggle('hidden', !this.isTraining);
    // Bağımsız PiP kamera: Savaşta üst-ortada, Menü/Alan Çarpışmasında sağ-üst köşede (asla display:none olmaz!)
    const pip = $('pip-floating');
    if (pip) {
      pip.classList.toggle('corner', this.state !== 'FIGHTING');
      pip.style.opacity = (this.state === 'GRIMOIRE' || this.state === 'CUTSCENE') ? '0.01' : '1';
      pip.style.pointerEvents = (this.state === 'GRIMOIRE' || this.state === 'CUTSCENE') ? 'none' : 'auto';
    }
  }

  enterTitle() {
    this.state = 'TITLE';
    this._clearVfx();
    this.clashGroup.visible = false;
    this._setArena('shibuya');
    this._hideOtherChars('hero_renji', 'boss_sukuna');
    this.hero = this._spawnFighter('hero_renji', -3.0, true, 100);
    this.boss = this._spawnFighter('boss_sukuna', 3.0, false, 940);
    this.audio.setBgm('menu');
    this._syncScreens();
  }

  startStory() {
    this.audio.unlock();
    this.isTraining = false;
    this.chapterIdx = 0;
    this.stats = { jutsus: 0, maxCombo: 0, breaks: 0, reflects: 0, peakSps: 0 };
    this._startCutscene(0, false);
  }

  startTraining() {
    this.audio.unlock();
    this.isTraining = true;
    this.trainBossIdx = 0;
    this._beginFight(CHAPTERS[0]);
  }

  _startCutscene(idx, isOutro) {
    this.chapterIdx = idx;
    this.activeChapter = CHAPTERS[idx];
    this.state = 'CUTSCENE';
    this._clearVfx();
    this.clashGroup.visible = false;
    this._setArena(this.activeChapter.arena);
    this._hideOtherChars('hero_renji', this.activeChapter.bossKey);
    this.hero = this._spawnFighter('hero_renji', -3.2, true, 100);
    this.boss = this._spawnFighter(this.activeChapter.bossKey, 3.2, false, this.activeChapter.bossHp);

    this.cutLines = isOutro ? this.activeChapter.outro : this.activeChapter.intro;
    this.cutIdx = 0;
    this.cutAfter = isOutro ? (idx >= CHAPTERS.length - 1 ? 'VICTORY' : 'STAGE_CLEAR') : 'FIGHTING';
    $('dlg-chap-title').textContent = this.activeChapter.title;
    $('dlg-chap-sub').textContent = `${this.activeChapter.subtitle} • ${this.activeChapter.bossKanji}`;
    this._showCutLine();
    this.audio.setBgm('menu');
    this._syncScreens();
  }

  _showCutLine() {
    const ln = this.cutLines[this.cutIdx];
    if (!ln) return this._finishCutscene();
    $('dlg-portrait').src = `./assets/ui/${ln.who}_portrait.png`;
    $('dlg-name').textContent = ln.name;
    $('dlg-role').textContent = ln.role;
    $('dlg-text').textContent = ln.text;
    $('dlg-hint').textContent = `(${this.cutIdx + 1}/${this.cutLines.length}) Devam için dokun ▶`;
  }

  _finishCutscene() {
    if (this.cutAfter === 'FIGHTING') this._beginFight(this.activeChapter);
    else { this.state = this.cutAfter; this._showResult(); }
  }

  _beginFight(ch) {
    this.activeChapter = ch;
    this.state = 'FIGHTING';
    this._clearVfx();
    this.clashGroup.visible = false;
    this.activeDomain = '';
    this.domainTimer = 0;
    this.styleScore = 0; this.stylePeak = 0; this.comboHits = 0;
    this._setArena(ch.arena);
    this._hideOtherChars('hero_renji', ch.bossKey);
    this.hero = this._spawnFighter('hero_renji', -4.0, true, 100);
    if (this.isTraining) this.hero.ult = 100;
    this.boss = this._spawnFighter(ch.bossKey, 4.0, false, ch.bossHp);

    $('boss-portrait-hud').src = `./assets/ui/${ch.bossKey}_portrait.png`;
    $('boss-name-txt').textContent = ch.bossName;
    $('boss-sub-txt').textContent = `${ch.bossKanji} • ${ch.bossTitle}`;
    this.audio.setBgm(ch.bgm);
    this.audio.play('seal');
    this._floatText(window.innerWidth / 2, window.innerHeight * 0.34, 'BAŞLA! 戦闘開始', '#ffe26a', 34);
    this._syncScreens();
  }

  startDomainClash() {
    this.boss.clashUsed = true;
    this.boss.chargeT = 0;
    this._clearVfx();
    this.state = 'DOMAIN_CLASH';
    this.clashMeter = 0.48;
    this.clashTimer = 0;
    this._setArena('shrine');
    this.hero.root.position.set(-4.3, 0, 0);
    this.boss.root.position.set(4.3, 0, 0);
    this._playAnim(this.hero, 'CastBeam', true);
    this._playAnim(this.boss, 'DomainPose', true);
    this.clashGroup.visible = true;
    this._triggerCutin('boss_sukuna', 'MALEVOLENT SHRINE!', '領域展開・伏魔御廚子', '#ff2848');
    this.audio.play('shrine');
    this.camShake = 0.4;
    this._syncScreens();
  }

  _triggerCutin(key, title, kanji, color) {
    this.cutinTimer = 0.56;
    $('cutin-img').src = `./assets/ui/${key}_cutin.png`;
    $('cutin-kanji').textContent = kanji;
    $('cutin-title').textContent = title;
    $('cutin-title').style.color = color;
    $('cutin-band').style.background = `${color}44`;
    $('ui-cutin').classList.remove('hidden');
  }

  _floatText(x, y, text, color = '#ffe26a', size = 22) {
    const el = document.createElement('div');
    el.className = 'float-txt';
    el.textContent = text;
    el.style.left = `${Math.max(70, Math.min(window.innerWidth - 70, x))}px`;
    el.style.top = `${Math.max(70, Math.min(window.innerHeight - 120, y))}px`;
    el.style.color = color;
    el.style.fontSize = `${size}px`;
    $('float-layer').appendChild(el);
    setTimeout(() => el.remove(), 960);
  }

  _worldToScreen(v3) {
    const p = v3.clone().project(this.camera);
    return [(p.x * 0.5 + 0.5) * window.innerWidth, (-p.y * 0.5 + 0.5) * window.innerHeight];
  }

  _spawnOrb(owner, kind, pos, vx, vy, radius, dmg, colorHex, opts = {}) {
    const mesh = new THREE.Mesh(
      new THREE.SphereGeometry(radius, 18, 12),
      new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.90 })
    );
    mesh.position.copy(pos);
    const light = new THREE.PointLight(colorHex, Math.min(5, radius * 4), radius * 9);
    mesh.add(light);
    this.vfxGroup.add(mesh);
    this.projectiles.push({ owner, kind, mesh, vx, vy, radius, dmg, colorHex, age: 0, hitBoss: false, ...opts });
  }

  _spawnShockwave(pos, colorHex, maxR = 7.5, dur = 0.5) {
    const mesh = new THREE.Mesh(
      new THREE.SphereGeometry(1, 20, 14),
      new THREE.MeshBasicMaterial({ color: colorHex, wireframe: true, transparent: true, opacity: 0.75 })
    );
    mesh.position.copy(pos);
    mesh.scale.setScalar(0.3);
    this.vfxGroup.add(mesh);
    this.temps.push({ mesh, kind: 'shock', t: 0, dur, maxR });
  }

  triggerJutsu(name, sps = 2.0) {
    this.audio.unlock();
    const spec = TECHNIQUES.find((t) => t.name === name);
    if (!spec) return;

    if (this.state === 'DOMAIN_CLASH') {
      const boost = spec.domain ? 0.24 : 0.14;
      this.clashMeter = Math.min(1, this.clashMeter + boost);
      this.audio.play('seal');
      this.camShake = Math.max(this.camShake, 0.2);
      this._floatText(window.innerWidth * 0.45, window.innerHeight * 0.42, `+${Math.round(boost * 100)}% ALAN GÜCÜ!`, spec.accent, 24);
      return;
    }
    if (this.state !== 'FIGHTING') return;

    if (!this.isTraining) {
      if (spec.domain && this.hero.ult < 99.5) {
        this._floatText(window.innerWidth * 0.3, window.innerHeight * 0.4, 'ALAN BARI %100 OLMALI!', '#ff6878', 20);
        return;
      }
      if (this.hero.chakra < spec.cost) {
        this._floatText(window.innerWidth * 0.3, window.innerHeight * 0.4, 'YETERSİZ ÇAKRA! (Kage Bunshin / Kawarimi)', '#ffa84c', 18);
        return;
      }
      this.hero.chakra = Math.max(0, this.hero.chakra - spec.cost);
      if (spec.domain) this.hero.ult = 0;
    }

    this.stats.jutsus++;
    this.stats.peakSps = Math.max(this.stats.peakSps, sps);
    const mult = (1 + Math.min(0.45, Math.max(0, (sps - 1.4) * 0.16))) * (this.activeDomain === 'void' ? 1.5 : 1.0);
    const castPos = this.hero.root.position.clone().add(new THREE.Vector3(1.0, 1.3, 0));
    const [hx, hy] = this._worldToScreen(this.hero.root.position.clone().add(new THREE.Vector3(0, 2.2, 0)));

    this.audio.play('seal');
    this._addStyle(18);

    switch (name) {
      case 'Kage Bunshin no Jutsu':
        this._playAnim(this.hero, 'SealWeave');
        this.audio.play('poof');
        this.hero.chakra = Math.min(100, this.hero.chakra + 16);
        this.hero.ult = Math.min(100, this.hero.ult + 8);
        for (let i = 0; i < 2; i++) {
          const cm = new THREE.Mesh(new THREE.CapsuleGeometry(0.32, 1.15, 6, 10), new THREE.MeshBasicMaterial({ color: 0x55e6ff, transparent: true, opacity: 0.6 }));
          cm.position.set(this.hero.root.position.x + 1.1 + i * 0.85, 0.95, i === 0 ? -0.5 : 0.5);
          this.vfxGroup.add(cm);
          this.clones.push({ mesh: cm, hp: 1, life: 5.5, cd: 0.4 + i * 0.25 });
        }
        this._floatText(hx, hy, 'KAGE BUNSHIN! +16 ÇK', spec.accent, 21);
        break;
      case 'Katon: Housenka':
        this._playAnim(this.hero, 'CastBeam');
        this.audio.play('fire');
        for (const dy of [-0.35, 0, 0.35]) this._spawnOrb('player', 'katon_small', castPos.clone(), 11.0, dy * 0.4, 0.32, 22 * mult, 0xff6a1a);
        break;
      case 'Chidori':
        this._playAnim(this.hero, 'DashAttack');
        this.audio.play('chidori');
        this._triggerCutin('hero', 'CHIDORI!', spec.kanji, spec.accent);
        this.hero.dashT = 0.42; this.hero.dashTargetX = this.boss.root.position.x - 1.5; this.hero.dashKind = 'chidori'; this.hero.dashHit = false; this.hero.invuln = Math.max(this.hero.invuln, 0.6);
        break;
      case 'Rasengan':
        this._playAnim(this.hero, 'CastBeam');
        this.audio.play('rasengan');
        this._triggerCutin('hero', 'RASENGAN!', spec.kanji, spec.accent);
        this._spawnOrb('player', 'rasengan', castPos, 10.5, 0, 0.62, 70 * mult, 0x3ac6ff, { stun: 1.3, kb: 4.0 });
        break;
      case 'Katon: Goukakyuu no Jutsu': {
        this._playAnim(this.hero, 'CastBeam');
        this.audio.play('fire');
        this._triggerCutin('hero', 'KATON: GOUKAKYUU!', spec.kanji, spec.accent);
        this.katonWindow = 1.6;
        this.katonSuper = this.vision.breathBlowing;
        const b = this.katonSuper ? 1.65 : 1.0;
        this._spawnOrb('player', 'katon_big', castPos, 8.6, 0, this.katonSuper ? 1.15 : 0.85, 98 * mult * b, 0xff4814, { kb: 4.0 });
        if (this.katonSuper) this._floatText(hx, hy, 'ÜFLEME SÜPER ATEŞ x1.65!', '#ffe255', 24);
        break;
      }
      case 'Infinite Void':
        this._playAnim(this.hero, 'DomainPose');
        this.audio.play('void');
        this._triggerCutin('hero', 'INFINITE VOID', spec.kanji, spec.accent);
        this.activeDomain = 'void'; this.domainTimer = 6.2; this._setArena('void');
        this.boss.stun = Math.max(this.boss.stun, 6.2); this.boss.chargeT = 0;
        this._spawnShockwave(this.hero.root.position.clone().add(new THREE.Vector3(0, 1.2, 0)), 0x67e8ff, 15, 0.7);
        this._floatText(window.innerWidth / 2, window.innerHeight * 0.34, 'ALAN AÇILIMI: SONSUZ BOŞLUK!', '#74ecff', 28);
        break;
      case 'Malevolent Shrine':
        this._playAnim(this.hero, 'DomainPose');
        this.audio.play('shrine');
        this._triggerCutin('hero', 'MALEVOLENT SHRINE', spec.kanji, spec.accent);
        this.activeDomain = 'shrine'; this.domainTimer = 6.2; this.shrineTick = 0.15; this._setArena('shrine');
        this._spawnShockwave(this.hero.root.position.clone().add(new THREE.Vector3(0, 1.2, 0)), 0xff2244, 15, 0.7);
        this._floatText(window.innerWidth / 2, window.innerHeight * 0.34, 'ALAN AÇILIMI: KÖTÜCÜL TAPINAK!', '#ff4864', 28);
        break;
      case 'Hollow Purple':
        this._playAnim(this.hero, 'CastBeam');
        this.audio.play('purple');
        this._triggerCutin('hero', 'HOLLOW PURPLE!', spec.kanji, spec.accent);
        this._spawnOrb('player', 'hollow_purple', castPos, 9.4, 0, 1.0, 128 * mult, 0xb838ff, { piercing: true, stun: 1.0, kb: 5.0 });
        this.camShake = 0.3;
        break;
      case 'Black Flash':
        this._playAnim(this.hero, 'DashAttack');
        this.audio.play('blackflash');
        this._triggerCutin('hero', 'BLACK FLASH!', spec.kanji, spec.accent);
        this.hero.dashT = 0.36; this.hero.dashTargetX = this.boss.root.position.x - 1.45; this.hero.dashKind = 'black_flash'; this.hero.dashHit = false; this.hero.invuln = Math.max(this.hero.invuln, 0.6);
        break;
      case 'Shinra Tensei': {
        this._playAnim(this.hero, 'CastBeam');
        this.audio.play('shinra');
        this._spawnShockwave(this.hero.root.position.clone().add(new THREE.Vector3(0, 1.2, 0)), 0x99eeff, 8.5, 0.5);
        let ref = 0;
        for (const p of this.projectiles) {
          if (p.owner === 'boss') {
            p.owner = 'player'; p.vx = Math.abs(p.vx) * 1.65 + 4; p.dmg = Math.max(46, p.dmg * 2.5);
            p.mesh.material.color.setHex(0x66f0ff); p.reflected = true; p.hitBoss = false; ref++;
          }
        }
        if (ref > 0) {
          this.stats.reflects += ref; this.hero.ult = Math.min(100, this.hero.ult + 18 * ref);
          this._floatText(hx + 40, hy, `YANSITMA x${ref}! (2.5x)`, '#70f5ff', 25);
        } else {
          this._damageBoss(36 * mult, 5.2, 0.7, 'SHINRA TENSEI!', spec.accent, false);
        }
        break;
      }
      case 'Kage Mane no Jutsu':
        this._playAnim(this.hero, 'SealWeave');
        this.boss.bind = 3.6; this.boss.chargeT = 0; this.hero.ult = Math.min(100, this.hero.ult + 12);
        const bar = new THREE.Mesh(new THREE.BoxGeometry(Math.abs(this.boss.root.position.x - this.hero.root.position.x), 0.05, 0.42), new THREE.MeshBasicMaterial({ color: 0x1a0c36 }));
        bar.position.set((this.hero.root.position.x + this.boss.root.position.x) * 0.5, 0.06, 0);
        this.vfxGroup.add(bar);
        this.temps.push({ mesh: bar, kind: 'fade', t: 0, dur: 3.6 });
        this._floatText(window.innerWidth * 0.72, window.innerHeight * 0.36, 'GÖLGE BAĞI! (3.6 sn)', '#b88aff', 24);
        break;
      case 'Kawarimi no Jutsu':
        this._playAnim(this.hero, 'SealWeave');
        this.audio.play('poof');
        const log = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.9, 10), new THREE.MeshLambertMaterial({ color: 0x7a4b25 }));
        log.position.set(this.hero.root.position.x, 0.75, 0); log.rotation.z = 0.45;
        this.vfxGroup.add(log);
        this.temps.push({ mesh: log, kind: 'log', t: 0, dur: 1.2 });
        this.hero.invuln = 2.6; this.hero.vy = 7.0; this.hero.chakra = Math.min(100, this.hero.chakra + 22); this.hero.ult = Math.min(100, this.hero.ult + 10);
        this._floatText(hx, hy, 'KAWARIMI! DOKUNULMAZ +22 ÇK', '#f5d278', 21);
        break;
      case 'Suiton: Suiryuudan no Jutsu':
        this._playAnim(this.hero, 'CastBeam');
        this.audio.play('rasengan');
        this._spawnOrb('player', 'suiton', castPos, 10.0, 0, 0.62, 80 * mult, 0x26b4ff, { extFire: true, stun: 0.85, kb: 4.5 });
        break;
      case 'Kuchiyose no Jutsu':
        this._playAnim(this.hero, 'CastBeam');
        this.audio.play('break');
        this._triggerCutin('hero', 'GAMABUNTA ÇAĞRISI!', spec.kanji, spec.accent);
        this._spawnShockwave(this.boss.root.position.clone().add(new THREE.Vector3(0, 1.0, 0)), 0xffc842, 9.0, 0.7);
        this.hero.hp = Math.min(100, this.hero.hp + 26); this.hero.chakra = Math.min(100, this.hero.chakra + 30);
        this._damageBoss(84 * mult, 4.5, 1.4, 'GAMABUNTA ŞOKU!', '#ffd052', false);
        break;
    }
  }

  _damageBoss(amt, kb, stun, label, col, canCounter) {
    if (canCounter && this.boss.chargeT > 0) {
      amt += 65; stun = Math.max(stun, 2.3); kb = Math.max(kb, 5.2);
      this.boss.chargeT = 0; this.stats.breaks++; this.hero.ult = Math.min(100, this.hero.ult + 34);
      this.audio.play('break'); this.camShake = 0.42; this._addStyle(32);
      const [bx, by] = this._worldToScreen(this.boss.root.position.clone().add(new THREE.Vector3(0, 2.8, 0)));
      this._floatText(bx, by, 'COUNTER BREAK!!', '#ffe84a', 30);
    } else {
      this.audio.play('hit'); this.camShake = Math.max(this.camShake, 0.16);
    }
    const dmg = Math.max(1, Math.round(amt));
    this.boss.hp = Math.max(0, this.boss.hp - dmg);
    this._playAnim(this.boss, 'HitReact');
    if (stun > 0) this.boss.stun = Math.max(this.boss.stun, stun);
    if (kb > 0 && this.boss.bind <= 0) this.boss.vx = Math.max(this.boss.vx, kb);
    this.hero.ult = Math.min(100, this.hero.ult + Math.min(18, dmg * 0.16));

    const [bx, by] = this._worldToScreen(this.boss.root.position.clone().add(new THREE.Vector3(0, 2.2, 0)));
    this._floatText(bx, by, label ? `${label} -${dmg}` : `-${dmg}`, col, dmg >= 70 ? 28 : 22);

    if (this.isTraining && this.boss.hp <= 1) {
      this.boss.hp = this.boss.maxHp;
      this._floatText(bx, by - 36, 'ANTRENMAN CANI YENİLENDİ!', '#76ffae', 20);
      return;
    }
    if (!this.isTraining && this.activeChapter.domainClash && !this.boss.clashUsed && this.boss.hp > 0 && this.boss.hp <= this.boss.maxHp * 0.56) {
      this.startDomainClash(); return;
    }
    if (this.boss.hp <= 0 && !this.isTraining) {
      this.audio.play('victory');
      this._startCutscene(this.chapterIdx, true);
    }
  }

  _damageHero(amt, label = 'HASAR') {
    const [hx, hy] = this._worldToScreen(this.hero.root.position.clone().add(new THREE.Vector3(0, 2.2, 0)));
    if (this.hero.invuln > 0) {
      this._floatText(hx, hy, 'SIYRILDI!', '#75f5ff', 22); return;
    }
    if (this.isTraining) amt *= 0.25;
    const d = Math.round(amt);
    this.hero.hp = Math.max(this.isTraining ? 1 : 0, this.hero.hp - d);
    this.hero.vx = -3.6; this._playAnim(this.hero, 'HitReact');
    this.styleScore = Math.max(0, this.styleScore - 24); this.comboHits = 0;
    this.audio.play('hit'); this.camShake = 0.25;
    this._floatText(hx, hy, `${label} -${d}`, '#ff4d63', 24);
    if (this.hero.hp <= 0 && !this.isTraining) {
      this.state = 'GAME_OVER'; this._showResult();
    }
  }

  _addStyle(pts) {
    this.styleScore = Math.min(150, this.styleScore + pts);
    this.stylePeak = Math.max(this.stylePeak, this.styleScore);
    this.comboHits++; this.comboTimer = 4.2;
    this.stats.maxCombo = Math.max(this.stats.maxCombo, this.comboHits);
  }

  _rankInfo(sc) {
    const list = [
      [0, 'D', 'DULL', '#a6b0c4'], [16, 'C', 'CHAKRA', '#5ec8ff'], [34, 'B', 'BLAZING', '#52f09a'],
      [54, 'A', 'AWAKENED', '#ffd046'], [76, 'S', 'SHINOBI', '#ff7337'], [100, 'SS', 'SORCERER', '#d755ff'], [128, 'S++', 'SPECIAL GRADE', '#ff2d5f'],
    ];
    let cur = list[0];
    for (const r of list) if (sc >= r[0]) cur = r;
    return cur;
  }

  _showResult() {
    const [, grade, , gcol] = this._rankInfo(this.stylePeak);
    $('res-grade').textContent = grade; $('res-grade').style.color = gcol;
    if (this.state === 'GAME_OVER') {
      $('res-title').textContent = 'YENİLGİ • 敗北';
      $('res-sub').textContent = 'Mühürlerini hızlandır, Shinra Tensei ve Kawarimi ile savun!';
      $('btn-res-next').textContent = 'TEKRAR DENE';
    } else if (this.state === 'STAGE_CLEAR') {
      $('res-title').textContent = `BÖLÜM ${this.chapterIdx + 1} TAMAMLANDI!`;
      $('res-sub').textContent = `Sıradaki: ${CHAPTERS[this.chapterIdx + 1].title}`;
      $('btn-res-next').textContent = 'SONRAKİ BÖLÜM ▶';
    } else {
      $('res-title').textContent = 'ZAFER! • 完全勝利';
      $('res-sub').textContent = 'Lanetlerin Kralı Sukuna yenildi! İki dünya kurtarıldı!';
      $('btn-res-next').textContent = 'TEKRAR OYNA';
    }
    $('res-stats').innerHTML = `Kullanılan Teknik: <b>${this.stats.jutsus}</b><br>En Yüksek Kombo: <b>${this.stats.maxCombo} HIT</b><br>Counter Break: <b>${this.stats.breaks}</b><br>Shinra Yansıtma: <b>${this.stats.reflects}</b><br>En Hızlı Mühür: <b>${this.stats.peakSps.toFixed(1)} / sn</b>`;
    this._syncScreens();
  }

  _loop(now) {
    requestAnimationFrame((t) => this._loop(t));
    const dt = Math.min((now - this._lastT) / 1000, 0.05);
    this._lastT = now;
    this.globalT += dt;

    if (this.cutinTimer > 0) {
      this.cutinTimer = Math.max(0, this.cutinTimer - dt);
      if (this.cutinTimer === 0) $('ui-cutin').classList.add('hidden');
    }

    if (this.hero) this.hero.mixer.update(dt);
    if (this.boss) this.boss.mixer.update(dt);

    if (this.state === 'TITLE') {
      const a = Math.sin(this.globalT * 0.3) * 0.28;
      this.camTargetPos.set(Math.sin(a) * 9.4, 2.35, Math.cos(a) * 9.4);
      this.camTargetLook.set(0, 1.5, -1.5);
    } else if (this.state === 'CUTSCENE') {
      const ln = this.cutLines[this.cutIdx];
      const left = ln && ln.who === 'hero';
      this.camTargetPos.set(left ? -1.4 : 1.4, 2.0, 5.2);
      this.camTargetLook.set(left ? -3.0 : 3.0, 1.45, 0);
    } else if (this.state === 'FIGHTING') {
      this._tickFight(dt);
    } else if (this.state === 'DOMAIN_CLASH') {
      this._tickClash(dt);
    }

    // Menü ve Alan Çarpışmasında da canlı el mührü etiketini PiP altında göster!
    if (this.vision.active && this.state !== 'FIGHTING') {
      if (this.vision.combo.length > 0) {
        $('pip-badge').textContent = this.vision.combo.map((s) => SEAL_TR[s] || s).join('→');
      } else if (this.vision.currentSeal) {
        $('pip-badge').textContent = `${SEAL_TR[this.vision.currentSeal] || this.vision.currentSeal} (${Math.round(this.vision.confidence * 100)}%)`;
      } else {
        $('pip-badge').textContent = this.vision.breathBlowing ? '🔥 ÜFLEME!' : 'KAMERA AKTİF (EL GÖSTER)';
      }
    }

    // Kamera yumuşatma & sarsıntı
    this.camera.position.lerp(this.camTargetPos, Math.min(1, dt * 7.5));
    if (this.camShake > 0.01) {
      this.camera.position.x += (Math.random() - 0.5) * this.camShake * 2;
      this.camera.position.y += (Math.random() - 0.5) * this.camShake * 2;
      this.camShake *= Math.exp(-dt * 11);
    }
    this.camera.lookAt(this.camTargetLook);
    this.renderer.render(this.scene, this.camera);
  }

  _tickFight(rawDt) {
    const dt = this.cutinTimer > 0 ? rawDt * 0.14 : rawDt;
    if (this.comboTimer > 0) { this.comboTimer = Math.max(0, this.comboTimer - dt); if (this.comboTimer === 0) this.comboHits = 0; }
    this.styleScore = Math.max(0, this.styleScore - (this.comboTimer <= 0 ? 3.0 : 0.85) * dt);

    if (this.isTraining) { this.hero.chakra = 100; this.hero.ult = 100; }
    else this.hero.chakra = Math.min(100, this.hero.chakra + 7.5 * dt);

    if (this.katonWindow > 0) {
      this.katonWindow = Math.max(0, this.katonWindow - dt);
      if (this.vision.breathBlowing && !this.katonSuper) {
        this.katonSuper = true;
        for (const p of this.projectiles) if (p.owner === 'player' && p.kind === 'katon_big') {
          p.dmg *= 1.65; p.mesh.scale.setScalar(1.4);
          this._floatText(window.innerWidth * 0.48, window.innerHeight * 0.35, 'ÜFLEME SÜPER ATEŞ x1.65!', '#ffe255', 25);
        }
      }
    }

    if (this.activeDomain) {
      this.domainTimer -= dt;
      if (this.activeDomain === 'shrine') {
        this.shrineTick -= dt;
        if (this.shrineTick <= 0) { this.shrineTick = 0.28; this.audio.play('slash'); this._damageBoss(18, 0, 0, 'CLEAVE', '#ff425e', false); }
      }
      if (this.domainTimer <= 0) { this.activeDomain = ''; this._setArena(this.activeChapter.arena); }
    }

    // Savaşçı fiziği
    for (const f of [this.hero, this.boss]) {
      f.invuln = Math.max(0, f.invuln - dt); f.stun = Math.max(0, f.stun - dt); f.bind = Math.max(0, f.bind - dt);
      f.root.position.y += f.vy * dt;
      if (f.root.position.y > 0) f.vy -= 18 * dt; else { f.root.position.y = 0; f.vy = 0; }
      if (f.dashT > 0) {
        f.dashT = Math.max(0, f.dashT - dt);
        f.root.position.x += (f.dashTargetX - f.root.position.x) * Math.min(1, dt * 16);
        if (!f.dashHit && Math.abs(f.root.position.x - f.dashTargetX) < 0.75) {
          f.dashHit = true;
          const dm = this.activeDomain === 'void' ? 1.5 : 1.0;
          if (f.dashKind === 'chidori') this._damageBoss(80 * dm, 4.5, 1.15, 'CHIDORI!', '#55e8ff', true);
          else { this._spawnShockwave(this.boss.root.position.clone().add(new THREE.Vector3(0, 1.3, 0)), 0xff224c, 7.5, 0.45); this.hero.ult = Math.min(100, this.hero.ult + 28); this._damageBoss(114 * dm, 5.5, 1.5, '黒閃 BLACK FLASH!!', '#ff2855', true); }
        }
      } else {
        f.root.position.x += f.vx * dt; f.vx *= Math.exp(-dt * 7.5);
        if (f.bind <= 0) f.root.position.x += (f.homeX - f.root.position.x) * Math.min(1, dt * 3.2);
        f.root.position.x = Math.max(-7.5, Math.min(7.5, f.root.position.x));
      }
      if (f.curAnim !== 'Idle' && f.actions[f.curAnim] && !f.actions[f.curAnim].isRunning() && f.chargeT <= 0) this._playAnim(f, 'Idle', true);
    }

    // Klonlar
    this.clones = this.clones.filter((c) => {
      c.life -= dt;
      if (c.life <= 0 || c.hp <= 0) { this.vfxGroup.remove(c.mesh); return false; }
      if (c.mesh.position.x < this.boss.root.position.x - 1.4) c.mesh.position.x += 4.5 * dt;
      else { c.cd -= dt; if (c.cd <= 0) { c.cd = 0.75; this._damageBoss(16, 0, 0, 'KLON', '#6ce8ff', false); } }
      return true;
    });

    // Mermiler
    this.projectiles = this.projectiles.filter((p) => {
      p.age += dt;
      p.mesh.position.x += p.vx * dt; p.mesh.position.y += p.vy * dt;
      if (p.age > 3.8 || Math.abs(p.mesh.position.x) > 13.5) { this.vfxGroup.remove(p.mesh); return false; }
      if (p.owner === 'player') {
        for (const o of this.projectiles) {
          if (o.owner === 'boss' && o.mesh.position.distanceTo(p.mesh.position) < p.radius + o.radius + 0.35) {
            if (p.piercing || (p.extFire && (o.kind === 'katon_small' || o.kind === 'fuga'))) o.age = 99;
          }
        }
        if (!p.hitBoss && Math.abs(p.mesh.position.x - this.boss.root.position.x) < p.radius + 0.9) {
          p.hitBoss = true;
          this._damageBoss(p.dmg, p.kb || 0, p.stun || 0, p.reflected ? 'YANSITMA!' : '', '#ffe270', false);
          if (!p.piercing) { this.vfxGroup.remove(p.mesh); return false; }
        }
      } else {
        for (const c of this.clones) {
          if (c.hp > 0 && Math.abs(p.mesh.position.x - c.mesh.position.x) < p.radius + 0.7) { c.hp = 0; this.vfxGroup.remove(p.mesh); return false; }
        }
        if (Math.abs(p.mesh.position.x - this.hero.root.position.x) < p.radius + 0.85) {
          this._damageHero(p.dmg); this.vfxGroup.remove(p.mesh); return false;
        }
      }
      return true;
    });

    // Geçici efektler
    this.temps = this.temps.filter((t) => {
      t.t += dt; const pr = t.t / t.dur;
      if (pr >= 1) { this.vfxGroup.remove(t.mesh); return false; }
      if (t.kind === 'shock') { t.mesh.scale.setScalar(0.3 + pr * t.maxR); t.mesh.material.opacity = (1 - pr) * 0.75; }
      if (t.kind === 'log') { t.mesh.position.y = Math.max(0.24, t.mesh.position.y - dt * 2.2); t.mesh.rotation.x += dt * 7; }
      return true;
    });

    // Boss AI
    if (this.boss.stun <= 0 && this.boss.bind <= 0 && this.activeDomain !== 'void') {
      if (this.boss.chargeT > 0) {
        this.boss.chargeT -= dt;
        if (this.boss.chargeT <= 0) {
          this._damageHero(24, 'AĞIR DARBE');
          this.boss.aiT = 2.2 / this.activeChapter.aggr;
        }
      } else {
        this.boss.aiT -= dt;
        if (this.boss.aiT <= 0) {
          const bp = this.boss.root.position.clone().add(new THREE.Vector3(-1, 1.3, 0));
          const r = Math.random();
          if (r < 0.42) {
            this._playAnim(this.boss, 'CastBeam'); this.audio.play('slash');
            for (const dy of [-0.35, 0, 0.35]) this._spawnOrb('boss', 'kunai', bp.clone(), -9.2, dy * 0.25, 0.28, 12, 0xff3b58);
            this.boss.aiT = 2.3 / this.activeChapter.aggr;
          } else if (r < 0.72) {
            this._playAnim(this.boss, 'CastBeam'); this.audio.play('fire');
            this._spawnOrb('boss', 'fuga', bp, -8.2, 0, 0.58, 20, this.activeChapter.bossKey === 'boss_curse' ? 0xb438ff : 0xff5a20);
            this.boss.aiT = 2.4 / this.activeChapter.aggr;
          } else {
            this.boss.chargeT = 1.75; this.boss.chargeMax = 1.75; this._playAnim(this.boss, 'ChargeAura', true);
          }
        }
      }
    }

    const midX = (this.hero.root.position.x + this.boss.root.position.x) * 0.5;
    this.camTargetPos.set(midX + Math.sin(this.globalT * 0.5) * 0.3, 2.5, 9.2);
    this.camTargetLook.set(midX, 1.35, 0);
    this._updateHudDom();
  }

  _tickClash(dt) {
    this.clashTimer += dt;
    if (this.cutinTimer > 0) return;
    if (this.clashMeter < 0.98) {
      this.clashMeter -= 0.145 * dt;
      if (this.vision.breathBlowing) this.clashMeter += 0.36 * dt;
    }
    const m = Math.max(0, Math.min(1, this.clashMeter));
    $('clash-left').style.width = `${m * 100}%`;
    $('clash-right').style.width = `${(1 - m) * 100}%`;

    const seamX = -3.2 + m * 6.4;
    const lenL = Math.max(0.3, seamX - (this.hero.root.position.x + 0.8));
    const lenR = Math.max(0.3, (this.boss.root.position.x - 0.8) - seamX);
    this.clashL.position.set(this.hero.root.position.x + 0.8 + lenL * 0.5, 1.35, 0); this.clashL.scale.set(lenL, 1, 1);
    this.clashR.position.set(seamX + lenR * 0.5, 1.35, 0); this.clashR.scale.set(lenR, 1, 1);
    this.clashCore.position.set(seamX, 1.35, 0);
    this.camTargetPos.set(seamX * 0.4, 2.2, 7.6); this.camTargetLook.set(seamX * 0.5, 1.35, 0);

    if (this.clashMeter >= 0.98 || (this.clashTimer >= 7.0 && this.clashMeter >= 0.5)) {
      this.clashGroup.visible = false; this.state = 'FIGHTING';
      this.activeDomain = 'void'; this.domainTimer = 5.5; this._setArena('void');
      this.audio.play('break'); this._addStyle(45);
      this._damageBoss(165, 6.0, 4.5, 'ALAN KIRILDI!!', '#6bf0ff', false);
      this._syncScreens();
    } else if (this.clashMeter <= 0 || this.clashTimer >= 7.0) {
      this.clashGroup.visible = false; this.state = 'FIGHTING';
      this._damageHero(Math.min(36, Math.max(0, this.hero.hp - 15)), 'TAPINAK BASKINI');
      this._syncScreens();
    }
  }

  _updateHudDom() {
    $('hero-hp-fill').style.width = `${(this.hero.hp / this.hero.maxHp) * 100}%`;
    $('hero-hp-txt').textContent = `${Math.ceil(this.hero.hp)}/${this.hero.maxHp}`;
    $('hero-ck-fill').style.width = `${this.hero.chakra}%`;
    $('hero-ult-fill').style.width = `${this.hero.ult}%`;
    $('hero-ult-txt').textContent = this.hero.ult >= 99.5 ? '★ ALAN HAZIR!' : `ALAN %${Math.floor(this.hero.ult)}`;

    $('boss-hp-fill').style.width = `${(this.boss.hp / this.boss.maxHp) * 100}%`;
    $('boss-hp-txt').textContent = `${Math.ceil(this.boss.hp)}/${this.boss.maxHp}`;
    $('boss-status-txt').textContent = this.activeDomain ? `◆ ALAN: ${this.activeDomain === 'void' ? 'SONSUZ BOŞLUK' : 'TAPINAK'} (${this.domainTimer.toFixed(1)}s)` : this.boss.bind > 0 ? `◆ GÖLGE BAĞI (${this.boss.bind.toFixed(1)}s)` : this.boss.stun > 0 ? `◆ SERSEMLEDİ (${this.boss.stun.toFixed(1)}s)` : '';

    $('boss-charge-wrap').classList.toggle('hidden', this.boss.chargeT <= 0);
    if (this.boss.chargeT > 0) $('boss-charge-fill').style.width = `${(1 - this.boss.chargeT / this.boss.chargeMax) * 100}%`;

    const showStyle = this.styleScore > 2 || this.comboHits > 0;
    $('style-box').classList.toggle('hidden', !showStyle);
    if (showStyle) {
      const [, rk, sub, col] = this._rankInfo(this.styleScore);
      $('style-rank').textContent = rk; $('style-rank').style.color = col;
      $('style-sub').textContent = sub; $('style-sub').style.color = col;
      $('style-combo').textContent = this.comboHits > 1 ? `${this.comboHits} HIT!` : '';
    }

    if (this.vision.active) {
      if (this.vision.combo.length > 0) {
        $('pip-badge').textContent = this.vision.combo.map((s) => SEAL_TR[s] || s).join('→');
      } else if (this.vision.currentSeal) {
        $('pip-badge').textContent = `${SEAL_TR[this.vision.currentSeal] || this.vision.currentSeal} (${Math.round(this.vision.confidence * 100)}%)`;
      } else {
        $('pip-badge').textContent = this.vision.breathBlowing ? '🔥 ÜFLEME ALGILANDI!' : 'KAMERA AKTİF';
      }
    }
  }

  _buildUI() {
    // 14 Dokunmatik Jutsu Butonu + Teknik Kitabı Kartları
    const deck = $('touch-deck');
    const grid = $('grim-grid');
    for (const sp of TECHNIQUES) {
      const btn = document.createElement('button');
      btn.className = 'jutsu-btn';
      btn.style.setProperty('--acc', sp.accent);
      const costStr = sp.domain ? 'ALAN!' : sp.cost > 0 ? `${sp.cost} ÇK` : '+ÇK';
      btn.innerHTML = `<span class="j-name">${sp.display}</span><span class="j-cost">${costStr}</span>`;
      btn.addEventListener('click', () => this.triggerJutsu(sp.name, 2.5));
      deck.appendChild(btn);

      const card = document.createElement('div');
      card.className = 'grim-card';
      card.style.setProperty('--acc', sp.accent);
      card.innerHTML = `<div class="grim-card-top"><span>[${sp.universe}] ${sp.display} ${sp.kanji}</span><span style="color:${sp.accent}">[${sp.key.toUpperCase()}] • ${costStr}</span></div><div class="grim-seals">Mühür: ${sp.seals}</div><div class="grim-tip">${sp.tip}</div>`;
      grid.appendChild(card);
    }
  }

  async _toggleCamera() {
    this.audio.unlock();
    if (this.vision.active) {
      this.vision.stop();
      $('btn-cam-hud').classList.remove('active');
      $('btn-cam-title').textContent = '📷 KAMERA EL MÜHRÜ AÇ';
    } else {
      const ok = await this.vision.start();
      if (ok) {
        $('btn-cam-hud').classList.add('active');
        $('btn-cam-title').textContent = '📷 KAMERA AKTİF (KAPAT)';
      }
    }
  }

  _bindEvents() {
    window.addEventListener('resize', () => {
      this.camera.aspect = window.innerWidth / window.innerHeight;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(window.innerWidth, window.innerHeight);
    });
    $('btn-story').onclick = () => this.startStory();
    $('btn-training').onclick = () => this.startTraining();
    $('btn-grimoire').onclick = () => { this.prevGrimoire = 'TITLE'; this.state = 'GRIMOIRE'; this._syncScreens(); };
    $('btn-grim-back').onclick = () => { this.state = this.prevGrimoire; this._syncScreens(); };
    $('btn-cam-title').onclick = () => this._toggleCamera();
    $('btn-cam-hud').onclick = () => this._toggleCamera();
    $('pip-frame').onclick = () => this._toggleCamera();
    $('btn-sound').onclick = () => { this.audio.unlock(); this.audio.toggleMute(); };
    $('btn-book-hud').onclick = () => { this.prevGrimoire = 'FIGHTING'; this.state = 'GRIMOIRE'; this._syncScreens(); };
    $('btn-menu-hud').onclick = () => this.enterTitle();
    $('btn-boss-swap').onclick = () => { this.trainBossIdx = (this.trainBossIdx + 1) % CHAPTERS.length; this._beginFight(CHAPTERS[this.trainBossIdx]); };
    $('btn-skip-cut').onclick = () => this._finishCutscene();
    $('dlg-box').onclick = () => { this.cutIdx++; this._showCutLine(); };
    $('btn-clash-tap').onclick = () => { this.clashMeter = Math.min(1, this.clashMeter + 0.09); this.audio.play('seal'); this.camShake = 0.14; };
    $('btn-res-next').onclick = () => {
      if (this.state === 'STAGE_CLEAR') this._startCutscene(this.chapterIdx + 1, false);
      else if (this.state === 'GAME_OVER') this._beginFight(this.activeChapter);
      else this.startStory();
    };
    $('btn-res-menu').onclick = () => this.enterTitle();

    window.addEventListener('keydown', (e) => {
      const k = e.key.toLowerCase();
      if (this.state === 'CUTSCENE' && (k === 'enter' || k === ' ')) { this.cutIdx++; this._showCutLine(); return; }
      if (this.state === 'DOMAIN_CLASH' && k === ' ') { this.clashMeter = Math.min(1, this.clashMeter + 0.09); this.audio.play('seal'); return; }
      if (this.state === 'FIGHTING') {
        const found = TECHNIQUES.find((t) => t.key === k);
        if (found) this.triggerJutsu(found.name, 2.5);
      }
    });

    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('./sw.js').catch(() => {});
    }
  }
}

new Shinobi3DWebGame();

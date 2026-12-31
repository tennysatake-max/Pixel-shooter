import json, math, os, random, sys
from contextlib import contextmanager
import pygame

W, H, GROUND = 480, 270, 236
W0 = 480  # عرض پایه؛ W در صحنه‌ی بازی با عرض گوشی بزرگ می‌شود
SS = 2  # رزولوشن داخلی دو برابر است تا جزئیات دیده شوند (مختصات بازی همان 480x270 است)
# سیو در حافظه‌ی خود اپ
_SAVE_DIR = os.environ.get("ANDROID_PRIVATE") or os.path.dirname(os.path.abspath(__file__))
SAVE_FILE = os.path.join(_SAVE_DIR, "save.json")


def _p(pt):
    return (pt[0] * SS, pt[1] * SS)


def _r(r):
    x, y, w, h = r
    return pygame.Rect(int(x * SS), int(y * SS), max(0, int(w * SS)), max(0, int(h * SS)))


class D:
    """رسم با مختصات منطقی روی صفحه‌ی با رزولوشن بالا."""
    @staticmethod
    def rect(s, c, r, w=0, radius=0):
        pygame.draw.rect(s, c, _r(r), int(w * SS), border_radius=int(radius * SS))

    @staticmethod
    def circle(s, c, pos, r, w=0):
        pygame.draw.circle(s, c, _p(pos), max(0, r * SS), int(w * SS))

    @staticmethod
    def line(s, c, a, b, w=1):
        pygame.draw.line(s, c, _p(a), _p(b), max(1, int(w * SS)))

    @staticmethod
    def lines(s, c, closed, pts, w=1):
        pygame.draw.lines(s, c, closed, [_p(p) for p in pts], max(1, int(w * SS)))

    @staticmethod
    def polygon(s, c, pts, w=0):
        pygame.draw.polygon(s, c, [_p(p) for p in pts], int(w * SS))

    @staticmethod
    def ellipse(s, c, r, w=0):
        pygame.draw.ellipse(s, c, _r(r), int(w * SS))

    @staticmethod
    def arc(s, c, r, a, b, w=1):
        pygame.draw.arc(s, c, _r(r), a, b, max(1, int(w * SS)))


def mouse_pos():
    x, y = pygame.mouse.get_pos()
    return (x / SS, y / SS)


def shade(c, k):
    """k>1 روشن‌تر، k<1 تیره‌تر"""
    if k >= 1:
        return tuple(int(v + (255 - v) * min(1, k - 1)) for v in c[:3])
    return tuple(int(v * max(0, k)) for v in c[:3])


def mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def outline(art, color=(16, 10, 26)):
    edge = pygame.mask.from_surface(art).to_surface(setcolor=color + (255,), unsetcolor=(0, 0, 0, 0))
    out = pygame.Surface((art.get_width() + 2, art.get_height() + 2), pygame.SRCALPHA)
    for d in ((0, 1), (2, 1), (1, 0), (1, 2)):
        out.blit(edge, d)
    out.blit(art, (1, 1))
    return out


# name: stars, damage, cooldown, bullets, spread, speed, color, special
GUNS = {
    "Pistol": (1, 12, 18, 1, .02, 8, (255, 230, 120), ""),
    "SMG": (1, 6, 7, 1, .12, 8, (255, 190, 90), ""),
    "Shotgun": (2, 8, 36, 5, .22, 7, (255, 140, 80), ""),
    "Rifle": (2, 13, 12, 1, .03, 10, (200, 255, 140), ""),
    "Sniper": (3, 55, 45, 1, 0, 15, (120, 255, 255), "pierce"),
    "Triple": (3, 12, 15, 3, .12, 9, (120, 255, 160), ""),
    "Rocket": (4, 45, 40, 1, 0, 6, (255, 90, 60), "boom"),
    "Plasma": (4, 19, 10, 1, .02, 9, (190, 120, 255), "pierce"),
    "Dragon": (5, 30, 16, 3, .15, 8, (255, 80, 20), "boom"),
    "Starfall": (5, 24, 6, 1, .2, 8, (255, 120, 230), "homing"),
}
for i, n in enumerate("Revolver Uzi Crossbow DoubleBarrel Burst Flamer Laser Minigun Frost Grenade Tesla Railgun Vortex Inferno Galaxy".split()):
    st = 1 + i // 3
    GUNS[n] = (st, [16,7,22, 9,11,5, 30,9,14, 55,24,90, 40,48,32][i], [20,6,28, 30,9,3, 22,5,11, 38,12,35, 18,18,8][i],
               [1,1,1, 6,3,2, 1,1,3, 1,3,1, 3,3,3][i], [0,.14,0, .25,.04,.2, 0,.16,.1, .02,.2,0, .2,.25,.3][i],
               [9,8,11, 7,10,6, 14,10,9, 6,9,18, 7,8,9][i], [(255,200,100),(255,255,150),(180,140,90),(255,120,60),(150,255,200),(255,100,20),(255,40,80),(255,220,80),(140,220,255),(120,200,60),(100,180,255),(255,255,255),(170,80,255),(255,130,30),(130,160,255)][i],
               ["","","pierce", "","","pierce", "pierce","","pierce", "boom","homing","pierce", "homing","boom","homing"][i])
for i, n in enumerate(("Dagger,Hatchet,Shortsword,Machete,Cleaver,Katana,BattleAxe,Kunai,Rapier,Sabre,"
                       "Claymore,TwinFang,WarAxe,Scimitar,MoonKnife,FrostBlade,FlameAxe,ThunderSword,VenomDagger,CrystalSaber,"
                       "DragonSlayer,Excalibur,VoidScythe,SunBreaker,GodCleaver").split(",")):
    st = 1 + i // 5
    GUNS[n] = (st, 14 + st * 12 + i % 5 * 3, 14 + i % 5 * 3, 0, 0, 28 + st * 6,
               [(210,210,220),(160,220,160),(120,190,255),(200,110,255),(255,200,40)][(i + i // 5) % 5], "melee")
for n, g in list(GUNS.items()):
    if g[7] == "homing":
        GUNS[n] = g[:7] + ("",)

TIERS = "Cloth Leather Bone Iron Steel Frost Flame Shadow Crystal Dragon".split()
SLOTS = [("Helm", "armor", 3, 2), ("Gloves", "dmg", 3, 3), ("Boots", "spd", 2, 2)]
RATES = {5: 2, 4: 10, 3: 23, 2: 30, 1: 35}  # percent
SCOL = {1: (190, 190, 190), 2: (110, 220, 110), 3: (90, 160, 255), 4: (190, 110, 255), 5: (255, 200, 40)}
PRICE = {1: 200, 2: 500, 3: 1200}
# hp, speed, damage, color, abilities
ENEMIES = {"knife": (30, 1.3, 8, (200, 80, 80), ""), "sword": (70, .7, 16, (150, 90, 160), ""),
           "archer": (35, .6, 10, (80, 140, 70), "shoot arc"), "gunner": (45, .6, 9, (170, 130, 60), "shoot"),
           "bat": (22, 1.1, 8, (120, 60, 170), "fly"), "slime": (40, .8, 9, (80, 210, 110), "jump blob"),
           "ninja": (35, 1.6, 11, (35, 35, 50), "jump"), "shield": (90, .6, 12, (110, 120, 140), "shield"),
           "bomber": (30, 1.4, 22, (220, 110, 40), "boom"), "mage": (45, .5, 12, (70, 70, 190), "shoot"),
           "lancer": (60, .9, 14, (190, 170, 90), "dash"), "wasp": (20, 1.7, 7, (240, 200, 30), "fly"),
           "ghost": (40, .7, 11, (200, 220, 240), "fly"), "drone": (35, .8, 8, (130, 140, 150), "fly shoot"),
           "imp": (45, .9, 10, (220, 60, 40), "fly shoot arc"), "boss": (420, .8, 16, (120, 30, 40), "shoot")}
BODIES = {"Beast": (45, 1.3, (170, 100, 60), "jump"), "Spider": (32, 1.4, (80, 50, 100), ""),
          "Mech": (70, .6, (120, 150, 170), "shield"), "Orc": (80, .7, (90, 140, 60), ""),
          "Skeleton": (35, .9, (225, 220, 200), ""), "Plant": (55, .35, (50, 160, 70), ""),
          "Jelly": (30, .8, (230, 110, 200), "fly"), "Raven": (26, 1.5, (60, 60, 90), "fly")}
ARMS = {"Claw": (10, ""), "Spear": (13, "dash"), "Bow": (9, "shoot arc"), "Staff": (11, "shoot"), "Bomb": (18, "boom")}
EXTRA = []
for body, (hp, spd, col, flag) in BODIES.items():
    for j, (arm, (dmg, how)) in enumerate(ARMS.items()):
        name = f"{arm} {body}"
        ENEMIES[name] = (hp, spd, dmg, tuple(max(0, min(255, c + j * 18 - 36)) for c in col), f"{flag} {how}")
        EXTRA.append(name)
ENEMIES["boss"] = ENEMIES.pop("boss")  # boss stays last
NEW = {"unlocked": 1, "coins": 300, "xp": 0, "level": 1, "points": 0, "hp": 0, "dmg": 0,
       "spd": 0, "slots": ["Pistol", ""], "armor": [], "worn": [-1, -1, -1], "guns": {"Pistol": 1}, "gun": "Pistol", "skins": ["Hero"], "skin": "Hero", "pity": 0, "pities": {}, "theme": 0}

def load():
    data = json.loads(json.dumps(NEW))
    try:
        with open(SAVE_FILE) as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass
    return data

def save():
    with open(SAVE_FILE, "w") as f:
        json.dump(S, f)

LEVELS = 210

def mag_size(gun):
    return max(4, min(40, 240 // GUNS[gun][2]))

def gear(i):
    name, kind, base, step = SLOTS[i % 3]
    return f"{TIERS[i // 3]} {name}", kind, base + step * (i // 3)

def bonus(kind):
    total = sum(gear(i)[2] for i in S["worn"] if i >= 0 and gear(i)[1] == kind)
    if kind != "armor":
        total += BONUS[S["skin"]][kind == "spd"]
    return total / 100

def xp_need():
    return 80 + S["level"] * 60

def add_xp(n):
    S["xp"] += n
    while S["xp"] >= xp_need():
        S["xp"] -= xp_need()
        S["level"] += 1
        S["points"] += 1

BANNERS = ("gun", "melee", "skin")

def spin(banner):
    pity = S["pities"]
    pity[banner] = pity.get(banner, 0) + 1
    stars = 5 if pity[banner] >= 90 else random.choices(list(RATES), RATES.values())[0]
    if stars == 5:
        pity[banner] = 0
    if banner == "skin":
        pool = [n for n in SKINS if SKINS[n][0] == stars and n != "Hero"]
    else:
        pool = [n for n in GUNS if GUNS[n][0] == stars and (GUNS[n][7] == "melee") == (banner == "melee")]
    if not pool:
        S["coins"] += 40
        return "40 coins", stars
    name = random.choice(pool)
    if banner != "skin" and S["guns"].get(name, 0) < 5:
        S["guns"][name] = S["guns"].get(name, 0) + 1
    elif banner == "skin" and name not in S["skins"]:
        S["skins"].append(name)
    else:
        S["coins"] += stars * 30
    return name, stars



def enemy_hp_scale(level):
    """جان دشمن‌ها با جلو رفتن مرحله‌ها سریع‌تر زیاد می‌شود"""
    k = level - 1
    return 1.2 + .065 * k + .00018 * k * k

# ───────────────────────── ظاهر سلاح‌ها ─────────────────────────
# هر سلاح روی بوم 128x64 کشیده می‌شود؛ نقطه‌ی (0,0) محل دستِ بازیکن است و لوله/تیغه به سمت راست.
GRIP = (26, 32)
STEEL, DARK, IRON, WHITE = (176, 184, 200), (52, 54, 68), (104, 110, 126), (245, 248, 255)
WOOD, LEATHER, GOLD, BRASS = (138, 88, 48), (96, 58, 40), (255, 204, 64), (198, 152, 70)


class Art:
    def __init__(self):
        self.s = pygame.Surface((128, 64), pygame.SRCALPHA)

    def P(self, c, *pts):
        pygame.draw.polygon(self.s, c, [(x + GRIP[0], y + GRIP[1]) for x, y in pts])

    def R(self, c, x, y, w, h, rad=0):
        pygame.draw.rect(self.s, c, (x + GRIP[0], y + GRIP[1], w, h), border_radius=rad)

    def C(self, c, x, y, r, w=0):
        pygame.draw.circle(self.s, c, (x + GRIP[0], y + GRIP[1]), r, w)

    def L(self, c, a, b, w=1):
        pygame.draw.line(self.s, c, (a[0] + GRIP[0], a[1] + GRIP[1]), (b[0] + GRIP[0], b[1] + GRIP[1]), w)

    def E(self, c, x, y, w, h):
        pygame.draw.ellipse(self.s, c, (x + GRIP[0], y + GRIP[1], w, h))

    def tube(self, c, x, y, w, h):
        """استوانه‌ی فلزی با نور و سایه"""
        self.R(c, x, y, w, h)
        self.R(shade(c, 1.4), x, y, w, max(1, h // 4))
        self.R(shade(c, .65), x, y + h - max(1, h // 4), w, max(1, h // 4))

    def pgrip(self, c=WOOD, x=-4, y=2, ln=13):
        """دسته‌ی تپانچه‌ای"""
        self.P(c, (x, y), (x + 8, y), (x + 4, y + ln), (x - 5, y + ln))
        self.L(shade(c, 1.35), (x + 1, y + 2), (x - 3, y + ln - 2), 1)
        for i in range(3):
            self.L(shade(c, .6), (x - 1 - i, y + 4 + i * 3), (x + 4 - i, y + 4 + i * 3))
        self.L(DARK, (x + 8, y + 2), (x + 11, y + 7), 2)
        self.L(DARK, (x + 11, y + 7), (x + 4, y + 8), 2)

    def stock(self, c=WOOD, x=-4):
        self.P(c, (x, -4), (x, 4), (x - 10, 8), (x - 21, 12), (x - 21, -1), (x - 10, -3))
        self.L(shade(c, 1.35), (x - 19, 1), (x - 3, -2), 2)
        self.R(DARK, x - 22, -1, 3, 13)

    def scope(self, x, y, w, lens=(90, 220, 255)):
        self.tube(DARK, x, y, w, 7)
        self.tube(DARK, x - 4, y - 1, 6, 9)
        self.tube(DARK, x + w - 2, y - 1, 7, 9)
        self.R(lens, x + w + 4, y + 1, 2, 5)
        self.R(IRON, x + 4, y + 7, 3, 4)
        self.R(IRON, x + w - 8, y + 7, 3, 4)

    def gem(self, x, y, c, r=4):
        self.P(c, (x, y - r), (x + r, y), (x, y + r), (x - r, y))
        self.P(shade(c, 1.6), (x, y - r + 1), (x - r + 1, y), (x, y))
        self.C(WHITE, x - 1, y - 1, 1)

    def blade(self, c, *pts, ridge=None):
        self.P(c, *pts)
        if ridge:
            self.L(shade(c, 1.55), ridge[0], ridge[1], 2)
            self.L(shade(c, .68), (ridge[0][0], ridge[0][1] + 2), (ridge[1][0], ridge[1][1] + 2), 1)

    def handle(self, c=LEATHER, x=-12, ln=18, th=6, wrap=None, pommel=GOLD):
        self.R(c, x, -th // 2, ln, th)
        for i in range(x + 1, x + ln - 2, 4):
            self.L(wrap or shade(c, 1.5), (i, -th // 2), (i + 3, th // 2 - 1))
        self.C(pommel, x - 1, 0, th // 2 + 1)
        self.C(shade(pommel, 1.5), x - 2, -1, 1)


GUN_ART = {}


def art(fn):
    GUN_ART[fn.__name__] = fn
    return fn


# ── اسلحه‌های گرم ──
@art
def Pistol(a):
    a.pgrip()
    a.tube(IRON, -6, -6, 30, 9)
    a.R(DARK, -6, 3, 22, 3)
    a.R(DARK, 24, -4, 3, 5)
    for i in range(4):
        a.L(DARK, (-3 + i * 3, -5), (-3 + i * 3, 0))
    a.R(DARK, 19, -9, 3, 3)


@art
def Revolver(a):
    a.pgrip((160, 84, 40), -6, 2, 14)
    a.tube(STEEL, 10, -7, 30, 5)
    a.R(STEEL, 10, -2, 26, 2)
    a.R(IRON, -8, -7, 20, 11, 3)
    a.E(STEEL, -1, -8, 14, 13)
    for i in range(3):
        a.L(DARK, (2 + i * 4, -6), (2 + i * 4, 2), 2)
    a.P(DARK, (-8, -7), (-12, -13), (-7, -11), (-4, -7))
    a.R(GOLD, 36, -10, 3, 3)
    a.C(GOLD, -2, 5, 2)


@art
def SMG(a):
    a.pgrip(DARK)
    a.tube((70, 76, 90), -12, -8, 34, 12)
    a.tube(IRON, 22, -5, 10, 6)
    a.R(DARK, 32, -4, 5, 4)
    a.P(IRON, (8, 4), (15, 4), (20, 22), (13, 23))
    for i in range(4):
        a.L(DARK, (10 + i, 8 + i * 4), (16 + i, 8 + i * 4))
    a.L(IRON, (-12, -5), (-24, -5), 3)
    a.L(IRON, (-24, -5), (-24, 7), 3)
    for i in range(5):
        a.C(DARK, -4 + i * 5, -4, 1)
    a.R((255, 150, 60), -10, 0, 12, 2)


@art
def Uzi(a):
    a.P(DARK, (-5, 2), (5, 2), (3, 18), (-7, 18))
    a.P(IRON, (-4, 18), (2, 18), (1, 28), (-5, 28))
    a.R((90, 96, 112), -14, -9, 34, 12, 2)
    a.R(STEEL, -14, -9, 34, 3)
    a.R(DARK, -2, -13, 8, 4)
    a.tube(DARK, 20, -5, 7, 5)
    a.tube((60, 60, 70), 27, -6, 12, 7)
    for i in range(3):
        a.L(DARK, (30 + i * 3, -6), (30 + i * 3, 0))
    a.R((255, 230, 90), 8, -4, 8, 3)


@art
def Shotgun(a):
    a.stock((150, 80, 40))
    a.pgrip((150, 80, 40), -4, 2, 9)
    a.R(IRON, -6, -7, 20, 12, 2)
    a.tube(STEEL, 14, -7, 48, 5)
    a.tube(IRON, 14, -1, 42, 4)
    a.tube((170, 100, 50), 22, -2, 20, 8)
    for i in range(5):
        a.L(shade(WOOD, .55), (25 + i * 3, -1), (25 + i * 3, 5))
    for i in range(4):
        a.R((220, 50, 40), -3 + i * 4, -5, 3, 7)
        a.R(GOLD, -3 + i * 4, 0, 3, 2)


@art
def DoubleBarrel(a):
    a.stock((110, 62, 34))
    a.pgrip((110, 62, 34), -4, 2, 9)
    a.P(BRASS, (-6, -8), (10, -8), (14, 4), (-6, 5))
    a.L(shade(BRASS, .6), (-3, -4), (8, -1))
    a.C(shade(BRASS, 1.4), 2, -2, 3, 1)
    a.tube(STEEL, 10, -9, 46, 6)
    a.tube(STEEL, 10, -2, 46, 6)
    for y in (-6, 1):
        a.C(DARK, 56, y, 3)
    a.tube((110, 62, 34), 14, 4, 18, 5)
    a.R(BRASS, 34, -9, 3, 13)
    a.P(DARK, (-4, -8), (-8, -14), (-2, -11))


@art
def Rifle(a):
    a.stock((92, 104, 70))
    a.pgrip(DARK)
    a.tube((96, 110, 74), -8, -7, 30, 11)
    a.tube((76, 88, 60), 22, -6, 20, 9)
    for i in range(4):
        a.R(DARK, 25 + i * 4, -4, 2, 4)
    a.tube(IRON, 42, -4, 20, 4)
    a.R(DARK, 60, -5, 7, 6)
    a.P(DARK, (6, 4), (14, 4), (20, 18), (12, 21))
    a.R(DARK, -2, -12, 18, 3)
    a.R(DARK, 0, -10, 3, 3)
    a.R(DARK, 48, -11, 3, 7)


@art
def Burst(a):
    a.pgrip((40, 60, 70))
    a.P((50, 130, 130), (-20, -7), (24, -8), (40, -4), (40, 3), (6, 4), (-6, 8), (-22, 10))
    a.L(shade((50, 130, 130), 1.5), (-18, -6), (24, -7), 2)
    for y in (-6, -2, 2):
        a.tube(STEEL, 40, y, 16, 3)
    a.P(DARK, (12, 4), (21, 4), (21, 18), (13, 18))
    a.scope(-4, -18, 18, (150, 255, 200))
    for i in range(3):
        a.R((150, 255, 200), 14 + i * 7, -3, 4, 3)


@art
def Sniper(a):
    a.stock((60, 72, 84), -6)
    a.pgrip(DARK)
    a.tube((70, 84, 100), -10, -6, 32, 10)
    a.tube(IRON, 22, -4, 66, 5)
    a.R(DARK, 86, -6, 10, 9, 2)
    for i in range(3):
        a.L(STEEL, (88 + i * 3, -5), (88 + i * 3, 1))
    a.scope(-6, -18, 28, (120, 255, 255))
    a.P(DARK, (2, 4), (10, 4), (10, 15), (3, 15))
    a.L(IRON, (46, 0), (38, 18), 2)
    a.L(IRON, (46, 0), (56, 18), 2)
    a.R((120, 255, 255), -6, -2, 16, 2)


@art
def Triple(a):
    a.pgrip((40, 90, 60))
    a.P((60, 150, 100), (-12, -9), (16, -11), (24, -7), (24, 6), (-10, 6))
    for y, ln in ((-13, 26), (-3, 34), (7, 26)):
        a.tube(STEEL, 18, y, ln, 6)
        a.R((140, 255, 180), 18 + ln, y + 1, 4, 4)
    a.P((40, 100, 70), (20, -14), (28, -14), (28, 14), (20, 14))
    a.C((160, 255, 190), 2, -2, 5)
    a.C(WHITE, 1, -3, 2)


@art
def Rocket(a):
    a.pgrip(DARK, -4, 6, 14)
    a.pgrip(DARK, 22, 6, 10)
    a.tube((92, 112, 64), -24, -10, 66, 17)
    a.P((70, 86, 48), (-24, -10), (-30, -14), (-30, 11), (-24, 7))
    a.tube((70, 86, 48), 38, -12, 8, 21)
    a.P((220, 60, 40), (46, -9), (58, -5), (62, -2), (58, 2), (46, 6))
    a.R((240, 230, 210), 46, -9, 3, 16)
    for i in range(3):
        a.P(GOLD, (-12 + i * 9, -9), (-8 + i * 9, -9), (-16 + i * 9, 6), (-20 + i * 9, 6))
    a.scope(4, -21, 12, (255, 90, 60))


@art
def Plasma(a):
    a.pgrip((60, 40, 90))
    a.P((110, 80, 170), (-14, -8), (10, -12), (26, -8), (26, 4), (-10, 6))
    for i in range(4):
        a.E((60, 40, 100), 24 + i * 9, -11 + i, 7, 18 - i * 2)
        a.E((200, 140, 255), 26 + i * 9, -9 + i, 3, 14 - i * 2)
    a.R((200, 140, 255), 24, -3, 36, 3)
    a.C((200, 140, 255), 62, -2, 6)
    a.C(WHITE, 61, -3, 3)
    a.C((240, 210, 255), 2, -4, 6)
    a.C((170, 100, 255), 2, -4, 4)
    a.P((140, 110, 210), (-8, -10), (4, -19), (14, -11))


@art
def Dragon(a):
    red, gold = (188, 36, 30), (255, 196, 60)
    a.pgrip((90, 20, 20))
    a.P(red, (-18, -6), (0, -11), (30, -9), (44, -13), (60, -10), (66, -5), (52, -4), (52, 0), (64, 4), (48, 8), (30, 5), (-10, 6))
    for i in range(6):
        a.P(gold, (-12 + i * 8, -8), (-7 + i * 8, -18 + i % 2 * 3), (-4 + i * 8, -9))
        a.C(shade(red, .65), -6 + i * 8, -2, 3)
    a.P(gold, (44, -13), (36, -24), (50, -13))
    a.C((255, 255, 120), 49, -7, 3)
    a.R(DARK, 49, -9, 1, 4)
    for x in (54, 58, 62):
        a.P(WHITE, (x, -4), (x + 2, 0), (x + 3, -4))
    a.C((255, 130, 20), 60, -1, 3)
    a.P(gold, (-18, -6), (-26, -14), (-22, 0), (-26, 8), (-14, 5))


@art
def Starfall(a):
    pink = (230, 90, 200)
    a.pgrip((90, 40, 110))
    a.P((120, 60, 160), (-14, -6), (20, -8), (40, -4), (40, 2), (-8, 6))
    a.L((255, 190, 250), (-12, -5), (38, -3), 2)
    pts = []
    for i in range(10):
        r = 15 if i % 2 == 0 else 6
        q = i * math.pi / 5 - math.pi / 2
        pts.append((50 + math.cos(q) * r, -2 + math.sin(q) * r))
    a.P(pink, *pts)
    a.C(GOLD, 50, -2, 5)
    a.C(WHITE, 48, -4, 2)
    for x, y in ((-6, -12), (8, -15), (22, -13), (68, -10), (66, 8)):
        a.L(WHITE, (x - 3, y), (x + 3, y))
        a.L(WHITE, (x, y - 3), (x, y + 3))


@art
def Crossbow(a):
    a.stock(WOOD, -8)
    a.pgrip(WOOD)
    a.tube(WOOD, -10, -3, 52, 7)
    a.P(IRON, (32, -2), (36, -2), (30, -24), (24, -28), (30, -16))
    a.P(IRON, (32, 2), (36, 2), (30, 24), (24, 28), (30, 16))
    a.L((230, 230, 215), (25, -27), (0, -2))
    a.L((230, 230, 215), (25, 27), (0, 2))
    a.L((180, 140, 90), (-2, -5), (48, -5), 2)
    a.P(STEEL, (48, -9), (58, -5), (48, -1))
    a.P((210, 60, 60), (-2, -5), (-8, -10), (4, -5))


@art
def Flamer(a):
    a.pgrip(DARK)
    a.pgrip(DARK, 24, 4, 10)
    a.E((200, 50, 40), -24, 2, 36, 18)
    a.E((250, 110, 80), -20, 4, 24, 5)
    a.R(GOLD, -8, 2, 4, 18)
    a.tube(IRON, -10, -8, 34, 10)
    a.tube(BRASS, 24, -6, 30, 6)
    for i in range(4):
        a.R(DARK, 30 + i * 6, -8, 3, 10)
    a.P(DARK, (54, -8), (64, -11), (64, 5), (54, 2))
    a.L(DARK, (4, 4), (20, 2), 3)
    a.P((255, 120, 20), (66, -3), (78, -12), (74, -4), (86, -2), (74, 1), (78, 8))
    a.P((255, 230, 90), (66, -3), (74, -7), (78, -2), (74, 3))


@art
def Laser(a):
    a.pgrip((180, 186, 200))
    a.P((228, 232, 244), (-16, -6), (-4, -12), (30, -9), (44, -5), (44, 1), (20, 6), (-12, 6))
    a.P((180, 186, 204), (-12, 1), (38, 0), (20, 6), (-12, 6))
    a.R((255, 30, 80), -8, -3, 36, 3)
    a.R(WHITE, -8, -2, 36, 1)
    a.tube(DARK, 44, -4, 8, 5)
    for i in range(3):
        a.C((255, 30, 80), 56 + i * 6, -2, 4 - i, 1)
    a.P((255, 30, 80), (-2, -12), (8, -18), (16, -11))


@art
def Minigun(a):
    a.pgrip(DARK, -8, 8, 13)
    a.R((80, 86, 100), -18, -12, 30, 22, 5)
    a.R(shade(IRON, 1.3), -15, -11, 24, 3)
    a.L(DARK, (-12, -12), (-8, -20), 3)
    a.L(DARK, (-8, -20), (6, -20), 3)
    a.L(DARK, (6, -20), (10, -12), 3)
    for y in (-10, -5, 0, 5):
        a.tube(STEEL, 12, y, 52, 4)
    for x in (16, 40, 60):
        a.tube(IRON, x, -12, 5, 23)
    for i in range(7):
        a.R(GOLD, -20 + i * 4, 10 + abs(3 - i), 3, 9)


@art
def Frost(a):
    ice = (150, 220, 255)
    a.pgrip((50, 90, 140))
    a.P((70, 130, 190), (-14, -7), (16, -9), (30, -6), (30, 4), (-10, 6))
    a.E((210, 245, 255), -6, -9, 18, 13)
    a.P(ice, (26, -8), (58, -3), (26, 4))
    a.P(WHITE, (26, -6), (54, -3), (26, -3))
    for x, y, h in ((6, -8, -14), (18, -9, -10), (30, -6, -13), (8, 6, 10), (24, 4, 12)):
        a.P(ice, (x - 4, y), (x + 2, y + h), (x + 5, y))
        a.L(WHITE, (x - 2, y), (x + 2, y + h))


@art
def Grenade(a):
    a.stock((80, 70, 50))
    a.pgrip(DARK)
    a.tube((100, 110, 70), -8, -7, 22, 12)
    a.C(DARK, 16, 2, 13)
    a.C(IRON, 16, 2, 11)
    for i in range(6):
        q = i * 1.047
        a.C((120, 200, 60), 16 + math.cos(q) * 7, 2 + math.sin(q) * 7, 3)
    a.C(DARK, 16, 2, 2)
    a.tube((84, 94, 58), 26, -9, 30, 13)
    a.tube(DARK, 52, -10, 6, 15)
    a.R(DARK, 28, -15, 3, 6)


@art
def Tesla(a):
    blue = (100, 190, 255)
    a.pgrip((50, 50, 80))
    a.tube((76, 84, 120), -14, -7, 30, 12)
    for i in range(5):
        a.E((200, 110, 50), 14 + i * 7, -10, 5, 18)
        a.L((255, 180, 110), (16 + i * 7, -9), (16 + i * 7, 6))
    a.R(IRON, 14, -2, 38, 3)
    a.C(STEEL, 58, -1, 8)
    a.C(WHITE, 55, -4, 2)
    for pts in (((58, -9), (64, -18), (60, -18), (70, -27)), ((66, -1), (73, 4), (70, 6), (80, 10)), ((58, 7), (62, 15), (57, 16), (66, 24))):
        for i in range(3):
            a.L(blue, pts[i], pts[i + 1], 2)
    a.E(blue, -8, -17, 12, 11)
    a.E(WHITE, -5, -15, 4, 4)


@art
def Railgun(a):
    a.stock((40, 44, 58), -10)
    a.pgrip(DARK)
    a.R((62, 70, 92), -16, -10, 34, 18, 3)
    a.P((200, 208, 228), (16, -10), (82, -8), (86, -5), (16, -4))
    a.P((160, 168, 190), (16, 2), (86, 3), (82, 6), (16, 8))
    for i in range(8):
        a.R((90, 240, 255), 20 + i * 8, -3, 4, 4)
    a.R(WHITE, 18, -2, 66, 1)
    for i in range(3):
        a.tube((90, 240, 255), -12 + i * 8, -14, 5, 5)
    a.R((90, 240, 255), -12, 1, 24, 2)


@art
def Vortex(a):
    pur = (170, 80, 255)
    a.pgrip((50, 20, 80))
    a.P((80, 40, 130), (-16, -6), (4, -10), (26, -8), (22, 6), (-10, 6))
    a.P((110, 60, 180), (22, -8), (44, -18), (60, -14), (46, -12), (36, -4))
    a.P((110, 60, 180), (20, 5), (42, 16), (60, 12), (46, 10), (36, 2))
    for r, c in ((12, (90, 30, 150)), (9, pur), (6, (220, 160, 255)), (3, (20, 0, 40))):
        a.C(c, 46, -1, r)
    for i in range(3):
        q = i * 2.1
        a.L((230, 190, 255), (46 + math.cos(q) * 4, -1 + math.sin(q) * 4), (46 + math.cos(q + 1) * 13, -1 + math.sin(q + 1) * 13), 2)
    a.gem(-2, -2, (255, 90, 220), 5)


@art
def Inferno(a):
    a.pgrip((60, 24, 20))
    a.stock((60, 24, 20), -10)
    a.P((70, 34, 30), (-14, -8), (30, -10), (40, -6), (40, 5), (-10, 6))
    a.tube((110, 60, 40), 38, -10, 22, 7)
    a.tube((110, 60, 40), 38, -1, 22, 7)
    a.P((255, 120, 20), (60, -12), (72, -4), (64, -3), (78, 0), (64, 3), (72, 8), (60, 7))
    for i in range(5):
        a.P((255, 110 + i * 25, 20), (-10 + i * 9, -8), (-6 + i * 9, -20 - i % 2 * 4), (-1 + i * 9, -9))
    a.L((255, 160, 40), (-10, 0), (8, -4), 2)
    a.L((255, 160, 40), (8, -4), (20, 2), 2)
    a.L((255, 160, 40), (20, 2), (36, -3), 2)


@art
def Galaxy(a):
    base, star = (36, 30, 86), (130, 170, 255)
    a.pgrip((24, 20, 60))
    a.P(base, (-22, -4), (-10, -12), (30, -12), (56, -7), (70, -4), (56, 0), (30, 5), (-8, 6), (-18, 10))
    a.L((190, 210, 255), (-20, -4), (-10, -11), 2)
    a.L((190, 210, 255), (-10, -11), (56, -7), 2)
    for x, y in ((-10, -6), (-2, -2), (6, -9), (14, -3), (22, -7), (32, -1), (40, -6), (48, -4), (-14, 2)):
        a.R(WHITE, x, y, 2, 2)
    a.C(star, 8, -4, 8, 1)
    a.E((255, 140, 230), -6, -7, 30, 6)
    a.C(WHITE, 9, -4, 3)
    a.P(star, (20, -12), (34, -24), (40, -11))
    a.P(star, (24, 5), (36, 16), (42, 3))
    a.C(star, 74, -4, 4)
    a.C(WHITE, 74, -4, 2)


# ── سلاح‌های سرد ──
@art
def Dagger(a):
    a.handle(LEATHER, -10, 15, 5, pommel=IRON)
    a.R(BRASS, 5, -8, 4, 16, 2)
    a.blade(STEEL, (9, -5), (28, -4), (38, 0), (28, 4), (9, 5), ridge=((10, 0), (32, 0)))


@art
def Hatchet(a):
    a.tube((160, 104, 56), -14, -3, 50, 6)
    a.R(LEATHER, -14, -4, 14, 8)
    a.P(IRON, (26, -5), (38, -5), (44, -19), (30, -22), (20, -17))
    a.L(WHITE, (21, -17), (31, -21), 2)
    a.L(WHITE, (31, -21), (43, -19), 2)
    a.R(DARK, 27, -5, 11, 10)


@art
def Shortsword(a):
    a.handle((70, 44, 30), -12, 17, 6, pommel=BRASS)
    a.P(BRASS, (5, -11), (10, -9), (10, 9), (5, 11))
    a.blade(STEEL, (10, -6), (44, -5), (56, 0), (44, 5), (10, 6), ridge=((11, 0), (48, 0)))


@art
def Machete(a):
    a.handle(DARK, -13, 19, 7, wrap=IRON, pommel=DARK)
    a.blade((150, 158, 170), (6, -4), (34, -7), (56, -11), (68, -5), (62, 4), (34, 4), (6, 3))
    a.L(WHITE, (34, 3), (62, 3), 2)
    a.L(DARK, (8, -3), (54, -8), 2)
    for x in (10, 18):
        a.C(DARK, x, 0, 1)


@art
def Cleaver(a):
    a.handle(WOOD, -13, 21, 7, pommel=IRON)
    a.R(IRON, 6, -4, 6, 8)
    a.P((168, 176, 190), (12, -16), (46, -18), (50, -12), (48, 10), (12, 8))
    a.R(WHITE, 13, 6, 35, 3)
    a.C(DARK, 42, -11, 4)
    a.L(shade(STEEL, .6), (14, -12), (34, -13))
    a.C((160, 40, 40), 30, 4, 2)
    a.C((160, 40, 40), 38, 2, 1)


@art
def Katana(a):
    a.handle((24, 24, 34), -18, 24, 6, wrap=(220, 220, 230), pommel=GOLD)
    a.E(GOLD, 5, -8, 6, 16)
    a.E((60, 50, 40), 7, -5, 2, 10)
    a.R(GOLD, 11, -3, 4, 6)
    a.P((206, 214, 228), (15, -3), (44, -5), (70, -10), (90, -19), (84, -9), (64, -2), (42, 2), (15, 3))
    a.L(WHITE, (16, 2), (42, 1), 2)
    a.L(WHITE, (42, 1), (66, -4), 2)
    a.L(WHITE, (66, -4), (86, -13), 2)


@art
def BattleAxe(a):
    a.tube((110, 70, 40), -20, -3, 78, 6)
    a.R(LEATHER, -12, -4, 16, 8)
    for s in (-1, 1):
        a.P(IRON, (40, 3 * s), (52, 3 * s), (62, 22 * s), (48, 27 * s), (32, 21 * s), (38, 12 * s))
        a.L(WHITE, (33, 21 * s), (48, 26 * s), 2)
        a.L(WHITE, (48, 26 * s), (61, 22 * s), 2)
        a.C(BRASS, 46, 13 * s, 3)
    a.R(BRASS, 40, -6, 12, 12)
    a.P(STEEL, (58, -4), (72, 0), (58, 4))


@art
def Kunai(a):
    a.handle((30, 30, 40), -8, 18, 4, wrap=(200, 40, 50), pommel=DARK)
    a.C(IRON, -13, 0, 6, 2)
    a.blade((90, 96, 112), (10, -3), (20, -9), (42, 0), (20, 9), (10, 3), ridge=((11, 0), (36, 0)))
    a.L((200, 40, 50), (-18, 2), (-22, 12), 2)
    a.L((200, 40, 50), (-17, 4), (-14, 15), 2)


@art
def Rapier(a):
    a.handle((100, 30, 40), -12, 16, 4, wrap=GOLD)
    a.C(GOLD, 6, 0, 10, 2)
    a.E(GOLD, 2, -11, 9, 22)
    a.E(shade(GOLD, .65), 4, -7, 5, 14)
    a.L(GOLD, (-10, 8), (6, 10), 2)
    a.L(GOLD, (-10, 8), (-12, 2), 2)
    a.P((220, 226, 240), (10, -2), (84, -1), (92, 0), (84, 1), (10, 2))
    a.L(WHITE, (12, 0), (86, 0))


@art
def Sabre(a):
    a.handle((30, 30, 70), -12, 17, 6, wrap=GOLD)
    a.P(GOLD, (5, -9), (10, -7), (10, 6), (0, 13), (-12, 9), (-12, 5), (0, 8), (5, 4))
    a.P((196, 204, 222), (10, -4), (40, -5), (62, -10), (78, -20), (74, -8), (58, 0), (38, 3), (10, 3))
    a.L(WHITE, (12, 2), (40, 1), 2)
    a.L(WHITE, (40, 1), (70, -9), 2)
    a.L((200, 50, 60), (-13, 2), (-20, 12), 2)


@art
def Claymore(a):
    a.handle(LEATHER, -22, 30, 7, pommel=IRON)
    a.P(IRON, (8, -4), (2, -17), (8, -19), (16, -4), (16, 4), (8, 19), (2, 17), (8, 4))
    for y in (-18, 18):
        a.C(IRON, 4, y, 3)
    a.blade((182, 190, 206), (16, -7), (78, -6), (94, 0), (78, 6), (16, 7), ridge=((17, -1), (82, -1)))


@art
def TwinFang(a):
    a.handle((40, 70, 40), -12, 18, 7, wrap=(150, 220, 120), pommel=BRASS)
    for s in (-1, 1):
        a.P((236, 228, 200), (6, 2 * s), (16, 12 * s), (36, 16 * s), (58, 6 * s), (38, 9 * s), (20, 5 * s))
        a.L(WHITE, (20, 9 * s), (40, 13 * s), 2)
        a.C((150, 255, 90), 58, 6 * s, 2)
    a.E((60, 110, 60), 4, -7, 12, 14)
    a.C((255, 210, 40), 11, 0, 3)
    a.R(DARK, 11, -3, 1, 6)


@art
def WarAxe(a):
    a.tube((80, 50, 34), -22, -3, 82, 6)
    for x in (-16, -8, 0):
        a.R(BRASS, x, -4, 3, 8)
    a.P((90, 94, 108), (38, -4), (56, -4), (70, -24), (58, -20), (52, -28), (34, -18), (42, -12))
    a.L(WHITE, (34, -18), (52, -27), 2)
    a.L(WHITE, (58, -20), (69, -24), 2)
    a.P(IRON, (42, 4), (52, 4), (48, 20))
    a.C((190, 30, 30), 47, -10, 4)
    a.P(STEEL, (60, -3), (74, 0), (60, 3))


@art
def Scimitar(a):
    a.handle((40, 90, 100), -12, 17, 6, wrap=GOLD)
    a.P(GOLD, (5, -12), (10, -8), (10, 8), (5, 12), (7, 0))
    a.blade((214, 196, 140), (10, -3), (34, -6), (52, -12), (66, -22), (80, -20), (72, -15), (74, -6), (60, 4), (34, 6), (10, 3))
    a.L(WHITE, (12, 2), (36, 4), 2)
    a.L(WHITE, (36, 4), (60, 2), 2)
    a.L(WHITE, (60, 2), (73, -7), 2)
    a.gem(8, 0, (40, 200, 190), 3)


@art
def MoonKnife(a):
    a.handle((30, 30, 80), -12, 17, 5, wrap=(190, 200, 255), pommel=(200, 210, 240))
    moon = (222, 230, 255)
    a.P(moon, (6, -3), (16, -20), (34, -27), (52, -20), (62, -6), (48, -14), (34, -17), (22, -12), (16, 0), (22, 12), (34, 16), (48, 12), (62, 4), (52, 19), (34, 26), (16, 19), (6, 3))
    a.L(WHITE, (16, -20), (34, -26), 2)
    a.L(WHITE, (34, -26), (52, -20), 2)
    a.gem(11, 0, (120, 140, 255), 5)


@art
def FrostBlade(a):
    ice = (140, 215, 255)
    a.handle((40, 70, 120), -14, 20, 6, wrap=WHITE, pommel=ice)
    a.P((90, 150, 220), (6, -5), (2, -18), (12, -9), (20, -13), (14, -3), (14, 3), (20, 13), (12, 9), (2, 18), (6, 5))
    a.P(ice, (14, -5), (30, -10), (34, -5), (48, -12), (52, -5), (68, -8), (86, 0), (68, 8), (52, 5), (48, 12), (34, 5), (30, 10), (14, 5))
    a.L(WHITE, (15, 0), (80, 0), 3)
    for x, y in ((30, -15), (62, 14), (76, -13), (44, 17)):
        a.L(WHITE, (x - 2, y), (x + 2, y))
        a.L(WHITE, (x, y - 2), (x, y + 2))


@art
def FlameAxe(a):
    a.tube((70, 30, 24), -20, -3, 74, 6)
    a.R((150, 40, 30), -12, -4, 14, 8)
    a.P((255, 90, 20), (36, -5), (40, -18), (34, -28), (48, -22), (50, -30), (56, -21), (68, -27), (64, -15), (72, -10), (58, -4))
    a.P((255, 220, 70), (42, -7), (46, -18), (54, -14), (62, -20), (60, -9), (54, -5))
    a.P((110, 40, 36), (36, -4), (58, -4), (64, 16), (48, 25), (30, 18), (40, 8))
    a.L((255, 180, 60), (31, 18), (48, 24), 3)
    a.L((255, 180, 60), (48, 24), (63, 16), 3)
    a.gem(47, 2, (255, 200, 40), 5)


@art
def ThunderSword(a):
    bolt = (255, 232, 80)
    a.handle((50, 40, 100), -14, 20, 6, wrap=bolt, pommel=bolt)
    a.P((70, 80, 170), (6, -5), (0, -16), (10, -12), (16, -4), (16, 4), (10, 12), (0, 16), (6, 5))
    a.P(bolt, (14, -6), (44, -9), (38, -2), (66, -8), (60, -2), (90, -1), (54, 7), (58, 2), (32, 9), (36, 3), (14, 6))
    a.L(WHITE, (16, 0), (40, -4), 2)
    a.L(WHITE, (40, -4), (38, 1), 2)
    a.L(WHITE, (38, 1), (62, -3), 2)
    a.L(WHITE, (62, -3), (82, -1), 2)
    a.C((120, 200, 255), 10, 0, 4)
    for x, y in ((28, -16), (56, 14), (76, -12)):
        a.L((150, 210, 255), (x, y), (x + 4, y + 4), 2)
        a.L((150, 210, 255), (x + 4, y + 4), (x + 1, y + 6), 2)


@art
def VenomDagger(a):
    g = (110, 220, 60)
    a.handle((34, 50, 30), -12, 17, 5, wrap=g, pommel=(90, 160, 50))
    a.P((60, 110, 50), (4, -5), (8, -15), (13, -6), (13, 6), (8, 15), (4, 5))
    a.P((74, 90, 74), (12, -5), (22, -9), (30, -3), (40, -8), (50, -1), (56, 8), (42, 3), (32, 7), (22, 2), (12, 5))
    a.L(g, (14, 0), (24, -4), 2)
    a.L(g, (24, -4), (32, 2), 2)
    a.L(g, (32, 2), (42, -3), 2)
    a.L(g, (42, -3), (52, 5), 2)
    a.E((200, 255, 90), 46, 9, 5, 8)
    a.E((200, 255, 90), 26, 8, 4, 6)
    a.C((255, 60, 60), 9, 0, 2)


@art
def CrystalSaber(a):
    a.handle((190, 196, 214), -16, 22, 7, wrap=DARK, pommel=STEEL)
    a.R(DARK, 6, -6, 5, 12)
    a.P((120, 80, 220), (11, -7), (22, -11), (40, -6), (54, -10), (74, -5), (92, 0), (72, 6), (54, 9), (38, 5), (24, 10), (11, 6))
    a.P((170, 240, 255), (11, -4), (38, -5), (54, -6), (86, 0), (54, 4), (24, 5), (11, 3))
    a.L(WHITE, (12, -1), (82, 0), 2)
    for x1, x2 in ((22, 38), (40, 54), (56, 74)):
        a.L((230, 200, 255), (x1, -9), (x2, -1))


@art
def DragonSlayer(a):
    a.handle((50, 24, 20), -24, 32, 8, wrap=(190, 40, 30), pommel=(190, 40, 30))
    a.P((150, 30, 26), (8, -6), (2, -22), (14, -16), (18, -24), (20, -8), (20, 8), (18, 24), (14, 16), (2, 22), (8, 6))
    a.P((86, 92, 108), (20, -13), (74, -14), (80, -8), (84, -14), (100, 0), (84, 12), (20, 13))
    a.L(STEEL, (22, 11), (82, 10), 3)
    a.L(WHITE, (22, -12), (73, -13), 2)
    for i in range(5):
        a.P((200, 50, 30), (28 + i * 10, -4), (33 + i * 10, -8), (36 + i * 10, 0), (33 + i * 10, 6))
    a.C((255, 200, 40), 13, 0, 5)
    a.R(DARK, 12, -4, 2, 8)


@art
def Excalibur(a):
    gold, blue = (255, 210, 70), (40, 80, 200)
    a.handle(blue, -18, 25, 6, wrap=gold, pommel=gold)
    a.gem(-20, 0, (80, 170, 255), 5)
    # بال‌های طلایی محافظ
    for s in (-1, 1):
        a.P(gold, (6, 3 * s), (4, 14 * s), (-4, 24 * s), (8, 20 * s), (6, 26 * s), (16, 16 * s), (20, 18 * s), (18, 6 * s))
        a.L(shade(gold, 1.6), (6, 12 * s), (-2, 22 * s), 2)
        a.L(shade(gold, .65), (10, 8 * s), (15, 15 * s), 2)
    a.blade((226, 236, 255), (16, -8), (30, -6), (82, -5), (100, 0), (82, 5), (30, 6), (16, 8))
    a.R(gold, 18, -2, 58, 4)
    a.L(WHITE, (18, -1), (74, -1))
    for x in range(30, 72, 10):
        a.P(blue, (x, -2), (x + 3, 0), (x, 2), (x - 3, 0))
    a.L(WHITE, (30, -5), (86, -4), 2)
    a.gem(11, 0, (60, 200, 255), 7)
    for x, y in ((48, -15), (74, 13), (92, -12)):
        a.L((255, 245, 180), (x - 4, y), (x + 4, y))
        a.L((255, 245, 180), (x, y - 4), (x, y + 4))


@art
def VoidScythe(a):
    pur = (175, 80, 255)
    a.tube((40, 26, 60), -24, -3, 86, 6)
    for x in (-16, -4, 30):
        a.R(pur, x, -4, 4, 8)
    a.P((46, 14, 78), (50, -6), (66, -4), (78, 4), (80, 22), (68, 30), (44, 28), (62, 22), (68, 14), (62, 6), (50, 4))
    a.L(pur, (65, -4), (78, 4), 3)
    a.L(pur, (78, 4), (80, 22), 3)
    a.L(pur, (80, 22), (68, 29), 3)
    a.L((230, 190, 255), (68, 30), (46, 28), 2)
    a.P((46, 14, 78), (52, -5), (48, -20), (62, -10), (62, -4))
    a.C((20, 0, 36), 57, -1, 7)
    a.C(pur, 57, -1, 7, 2)
    a.C((255, 120, 255), 57, -1, 2)


@art
def SunBreaker(a):
    gold = (255, 190, 30)
    a.tube((130, 60, 30), -22, -4, 70, 8)
    a.R(gold, -14, -5, 4, 10)
    a.R(gold, 0, -5, 4, 10)
    for i in range(12):
        q = i * math.pi / 6
        a.P((255, 140, 20), (62 + math.cos(q - .2) * 16, math.sin(q - .2) * 16),
            (62 + math.cos(q) * 30, math.sin(q) * 29), (62 + math.cos(q + .2) * 16, math.sin(q + .2) * 16))
    a.R(shade(gold, .75), 46, -17, 32, 34, 6)
    a.R(gold, 49, -14, 26, 28, 4)
    a.C((255, 245, 170), 62, 0, 9)
    a.C((255, 150, 20), 62, 0, 5)
    a.C(WHITE, 60, -2, 2)
    a.P(gold, (76, -6), (90, 0), (76, 6))


@art
def GodCleaver(a):
    a.handle((240, 240, 250), -24, 32, 8, wrap=GOLD, pommel=GOLD)
    a.C((90, 230, 255), -25, 0, 3)
    for s in (-1, 1):
        a.P(WHITE, (8, 4 * s), (0, 16 * s), (-10, 22 * s), (2, 23 * s), (-4, 29 * s), (14, 22 * s), (18, 8 * s))
    a.P(GOLD, (16, -12), (70, -22), (96, -16), (100, 0), (92, 18), (60, 14), (16, 10))
    a.P((235, 242, 255), (20, -8), (70, -17), (93, -13), (96, 0), (89, 14), (60, 10), (20, 7))
    a.L(WHITE, (22, -7), (92, -12), 2)
    for x in (32, 48, 64):
        a.L((60, 190, 255), (x, -6), (x + 8, 4), 2)
        a.L((60, 190, 255), (x + 8, -6), (x, 4), 2)
    a.gem(12, 0, (90, 230, 255), 7)
    a.C(GOLD, 82, 0, 8, 2)
    a.C((90, 230, 255), 82, 0, 4)


_gun_cache = {}


def gun_image(name, scale=1.0):
    """تصویر سلاح با خط دور؛ نقطه‌ی دست در (GRIP+1) قرار دارد."""
    key = (name, scale)
    if key not in _gun_cache:
        a = Art()
        GUN_ART[name](a)
        img = outline(a.s)
        if scale != 1:
            img = pygame.transform.scale(img, (int(img.get_width() * scale), int(img.get_height() * scale)))
        _gun_cache[key] = img
    return _gun_cache[key]


_icon_cache = {}


def gun_icon(name, maxw, maxh):
    """نسخه‌ی بریده‌شده برای منوها (اندازه بر حسب پیکسل واقعی)"""
    key = (name, maxw, maxh)
    if key not in _icon_cache:
        img = gun_image(name)
        img = img.subsurface(img.get_bounding_rect()).copy()
        k = min(maxw / img.get_width(), maxh / img.get_height())
        _icon_cache[key] = pygame.transform.scale(img, (max(1, int(img.get_width() * k)), max(1, int(img.get_height() * k))))
    return _icon_cache[key]


# ───────────────────────── اسکین‌ها (۴۰ تا) ─────────────────────────
# name: stars, رنگ لباس, رنگ کلاه/مو, damage%, speed%, ویژگی‌ها
def _s(stars, shirt, accent, dmg, spd, **kw):
    return dict(stars=stars, shirt=shirt, accent=accent, bonus=(dmg, spd), **kw)


TAN, FAIR, BROWN, PALE = (222, 164, 120), (252, 212, 180), (146, 96, 68), (226, 222, 232)
SKIN_DATA = {
    "Hero": _s(1, (52, 112, 222), (210, 56, 56), 0, 0, top="jacket", hair="spiky", hairc=(112, 66, 36), head="headband", back="scarf"),
    "Forest": _s(2, (56, 142, 76), (126, 86, 46), 0, 8, top="tunic", hair="long", hairc=(150, 92, 40), head="leaf", back="quiver"),
    "Ninja": _s(3, (36, 36, 52), (214, 36, 56), 0, 15, top="gi", head="ninja", back="katana", pants=(30, 30, 44), gloves=(52, 52, 70)),
    "Robot": _s(4, (150, 162, 186), (0, 228, 255), 18, 8, top="mech", head="robot", skin=(170, 182, 204), pants=(98, 108, 132), back="jetpack"),
    "King": _s(5, (176, 30, 50), (255, 206, 60), 30, 15, top="royal", head="crown", beard=(196, 186, 176), hair="short", hairc=(196, 186, 176), back="cape", capec=(150, 16, 40)),
    "Miner": _s(2, (158, 112, 64), (255, 214, 0), 8, 0, top="overall", head="miner", beard=(96, 60, 34), back="backpack"),
    "Pirate": _s(3, (132, 34, 36), (26, 24, 28), 15, 0, top="coat", head="tricorn", beard=(40, 26, 20), face="patch", skin=TAN),
    "Samurai": _s(4, (170, 30, 48), (62, 58, 72), 25, 5, top="samurai", head="kabuto", face="menpo", back="banner", pants=(52, 42, 60), legs="hakama"),
    "Phoenix": _s(5, (232, 82, 20), (255, 214, 60), 40, 10, top="armor", head="phoenix", hair="long", hairc=(255, 124, 20), back="wings", capec=(255, 112, 20), aura=(255, 140, 30)),
    "Void": _s(5, (52, 18, 92), (190, 92, 255), 25, 25, top="robe", head="hood", face="void", back="tentacles", aura=(180, 90, 255)),
    "Knight": _s(3, (158, 168, 190), (200, 36, 46), 14, 2, top="armor", head="knight", back="cape", capec=(180, 34, 44), pants=(118, 128, 150)),
    "Viking": _s(3, (116, 84, 60), (176, 182, 196), 18, 0, top="fur", head="viking", beard=(226, 132, 40), hair="braids", hairc=(226, 132, 40)),
    "Wizard": _s(4, (52, 66, 166), (255, 220, 90), 28, 0, top="robe", head="wizard", beard=(236, 236, 242), hair="long", hairc=(236, 236, 242)),
    "Cowboy": _s(2, (190, 140, 90), (112, 70, 40), 7, 4, top="vest", head="cowboy", face="bandana", pants=(72, 94, 140), skin=TAN),
    "Astronaut": _s(4, (232, 236, 244), (255, 140, 30), 14, 14, top="suit", head="astro", back="oxygen", pants=(220, 224, 236), gloves=(255, 140, 30)),
    "Pharaoh": _s(4, (240, 234, 214), (255, 196, 40), 26, 6, top="pharaoh", head="nemes", skin=TAN, pants=(240, 234, 214), legs="skirt", face="kohl"),
    "Archer": _s(1, (112, 124, 60), (90, 58, 34), 3, 3, top="tunic", head="hood", back="quiver"),
    "Spartan": _s(4, (196, 140, 62), (206, 28, 40), 28, 4, top="bronze", head="spartan", back="cape", capec=(190, 24, 36), skin=TAN, legs="skirt"),
    "Ronin": _s(3, (92, 96, 120), (186, 156, 100), 12, 10, top="gi", head="kasa", beard=(40, 34, 38), back="katana", legs="hakama", pants=(58, 56, 72)),
    "Kunoichi": _s(3, (112, 40, 122), (255, 112, 170), 6, 18, top="gi", head="kunoichi", face="veil", hair="ponytail", hairc=(34, 24, 46), back="scarf", female=True),
    "Geisha": _s(3, (214, 52, 90), (255, 200, 90), 4, 16, top="kimono", head="geisha", hair="bun", hairc=(26, 20, 30), skin=(255, 236, 228), female=True, legs="robe"),
    "Vampire": _s(4, (40, 24, 36), (196, 20, 44), 30, 10, top="suit_tie", hair="slick", hairc=(22, 16, 26), skin=PALE, back="highcape", capec=(130, 8, 30), face="fangs"),
    "Necromancer": _s(5, (40, 46, 50), (120, 255, 140), 38, 6, top="robe", head="hood", face="skull", back="skulls", aura=(110, 255, 140)),
    "Paladin": _s(5, (236, 232, 220), (255, 206, 70), 34, 12, top="armor", head="halohelm", hair="long", hairc=(250, 214, 110), back="cape", capec=(40, 90, 200), aura=(255, 224, 120)),
    "Gladiator": _s(2, (150, 100, 60), (170, 178, 190), 10, 2, top="gladiator", head="glad", skin=BROWN, legs="skirt"),
    "Cyberpunk": _s(4, (34, 36, 54), (0, 255, 220), 20, 18, top="jacket", head="visor", hair="mohawk", hairc=(255, 40, 170), pants=(48, 40, 74)),
    "Hacker": _s(2, (30, 40, 34), (70, 255, 110), 6, 7, top="hoodie", head="hood", face="glow"),
    "Diver": _s(2, (38, 108, 130), (222, 172, 70), 5, 8, top="suit", head="diver", back="oxygen"),
    "Firefighter": _s(2, (188, 130, 42), (220, 40, 30), 9, 3, top="firecoat", head="firehat", pants=(150, 104, 36), back="oxygen"),
    "Soldier": _s(1, (96, 112, 66), (72, 84, 50), 5, 0, top="vest_army", head="army", pants=(90, 100, 62), back="backpack"),
    "Pahlevan": _s(5, (30, 122, 140), (255, 196, 60), 36, 14, top="pahlevan", head="pahlevan", beard=(40, 24, 20), hair="long", hairc=(40, 24, 20), skin=TAN, back="cape", capec=(150, 28, 40), pants=(120, 34, 44)),
    "Detective": _s(1, (150, 116, 80), (74, 52, 40), 2, 2, top="coat", head="fedora", face="mustache", hairc=(70, 44, 30)),
    "Santa": _s(2, (206, 30, 40), (248, 248, 252), 8, 5, top="santa", head="santa", beard=(250, 250, 255), back="sack"),
    "Frost Queen": _s(5, (130, 200, 244), (232, 250, 255), 30, 20, top="dress", head="tiara", hair="long", hairc=(224, 242, 255), skin=PALE, female=True, back="cape", capec=(80, 140, 220), aura=(170, 230, 255), legs="robe"),
    "Druid": _s(3, (92, 112, 56), (170, 130, 80), 10, 10, top="fur", head="antlers", beard=(130, 150, 90), back="leaves"),
    "Monk": _s(1, (226, 126, 36), (128, 36, 28), 0, 6, top="monk", head="bald", face="beads", skin=TAN, legs="hakama", pants=(206, 108, 30)),
    "Assassin": _s(4, (232, 232, 236), (176, 24, 36), 26, 16, top="coat", head="hood", face="shadow", pants=(56, 52, 62)),
    "Steampunk": _s(3, (116, 76, 56), (206, 160, 76), 12, 6, top="vest", head="tophat", face="goggles", back="gears", hair="short", hairc=(150, 76, 40)),
    "Demon": _s(5, (86, 14, 20), (255, 70, 30), 45, 8, top="demon", head="horns", skin=(198, 62, 56), back="batwings", capec=(110, 16, 26), aura=(255, 60, 30), face="fangs"),
    "Angel": _s(5, (248, 248, 255), (255, 214, 90), 26, 28, top="dress", head="halo", hair="long", hairc=(255, 222, 130), back="angelwings", aura=(255, 240, 170), legs="robe"),
}
SKINS = {n: (d["stars"], d["shirt"], d["accent"]) for n, d in SKIN_DATA.items()}
BONUS = {n: d["bonus"] for n, d in SKIN_DATA.items()}


def draw_character(name, frame):
    """frame: 0..5 راه رفتن، 6 و 7 ایستاده (نفس کشیدن)، 8 پرش. بوم 80x80، پاها روی y=74، مرکز x=40، رو به راست."""
    d = SKIN_DATA[name]
    s = pygame.Surface((80, 80), pygame.SRCALPHA)

    def R(c, x, y, w, h, rad=0):
        pygame.draw.rect(s, c, (x, y, w, h), border_radius=rad)

    def P(c, *pts):
        pygame.draw.polygon(s, c, pts)

    def C(c, x, y, r, w=0):
        pygame.draw.circle(s, c, (x, y), r, w)

    def L(c, a, b, w=1):
        pygame.draw.line(s, c, a, b, w)

    def E(c, x, y, w, h):
        pygame.draw.ellipse(s, c, (x, y, w, h))

    main, acc = d["shirt"], d["accent"]
    skin = d.get("skin", FAIR)
    pants = d.get("pants", shade(main, .55))
    boots = shade(pants, .55)
    gloves = d.get("gloves", shade(acc, .7))
    hairc = d.get("hairc", (70, 44, 30))
    capec = d.get("capec", acc)
    top, head, face, back = d.get("top"), d.get("head"), d.get("face"), d.get("back")
    hair, legs, female = d.get("hair"), d.get("legs"), d.get("female")
    walking = frame < 12
    ph = frame * math.pi / 6 if walking else 0
    stride = math.sin(ph) * 9 if walking else 0
    bob = round(-abs(math.cos(ph)) * 2) + 1 if walking else 1 if frame == 13 else 0
    wave = math.sin((ph if walking else frame) + WIND * 1.57) * 2.6
    y = bob  # جابه‌جایی بالاتنه

    # ── پشت کاراکتر ──
    if back in ("cape", "highcape"):
        P(shade(capec, .75), (34, 34 + y), (46, 34 + y), (46, 66), (36, 69 + wave), (30, 65), (23 - abs(stride) / 2, 68 - wave), (20 - abs(stride), 62))
        P(capec, (34, 34 + y), (42, 34 + y), (34, 66), (24 - abs(stride) / 2, 65 - wave))
        L(shade(capec, 1.35), (34, 38 + y), (26, 62), 2)
        if back == "highcape":
            P(capec, (31, 36 + y), (24, 16 + y), (38, 32 + y))
            P(capec, (49, 36 + y), (56, 16 + y), (42, 32 + y))
    elif back == "wings":
        for i in range(6):
            P((255, 70 + i * 32, 20), (36, 36 + y + i * 2), (6 + i * 3, 10 + i * 10 + wave * 2), (20 + i * 2, 30 + i * 7))
    elif back == "angelwings":
        for side in (-1, 1):
            for i in range(6):
                c = shade((226, 232, 252), 1 + i * .15)
                P(c, (40, 36 + y + i * 2), (40 + side * (36 - i * 3), 10 + i * 9 + wave * 2), (40 + side * (22 - i), 34 + y + i * 6))
    elif back == "batwings":
        for side in (-1, 1):
            tip = (40 + side * 36, 14 + wave * 3)
            P(capec, (40, 36 + y), (40 + side * 16, 16 + wave), tip, (40 + side * 31, 36), (40 + side * 26, 33), (40 + side * 20, 46), (40 + side * 15, 40))
            L((40, 6, 10), (40, 36 + y), (40 + side * 16, 16 + wave), 2)
            L((40, 6, 10), (40 + side * 16, 16 + wave), tip, 2)
        L(skin, (36, 56), (22, 66 + wave), 3)
        P(acc, (22, 63 + wave), (16, 66 + wave), (22, 70 + wave))
    elif back == "tentacles":
        for i in range(4):
            px, py = 34, 40 + i * 5 + y
            for j in range(5):
                nx, ny = px - 5, py + math.sin(ph + i + j + frame) * 4 + (i - 2)
                L(mix(main, acc, j / 5), (px, py), (nx, ny), 6 - j)
                px, py = nx, ny
    elif back == "katana":
        L((30, 26, 34), (26, 60), (52, 20 + y), 5)
        L(acc, (30, 54), (34, 48), 5)
        L((230, 230, 240), (50, 23 + y), (58, 10 + y), 3)
        L(GOLD, (47, 22 + y), (54, 26 + y), 3)
    elif back == "quiver":
        P((110, 70, 40), (24, 34 + y), (33, 31 + y), (39, 55 + y), (30, 58 + y))
        for i in range(3):
            L((200, 170, 120), (26 + i * 3, 33 + y), (20 + i * 4, 20 + y), 2)
            P(acc if i % 2 else (235, 235, 240), (20 + i * 4, 18 + y), (17 + i * 4, 24 + y), (23 + i * 4, 24 + y))
    elif back == "backpack":
        R((110, 80, 50), 22, 36 + y, 13, 20, 4)
        R((140, 104, 66), 23, 45 + y, 10, 8, 2)
        R((196, 160, 90), 23, 32 + y, 13, 6, 3)
    elif back == "oxygen":
        R((150, 160, 180), 23, 34 + y, 9, 22, 4)
        R((210, 220, 236), 25, 36 + y, 3, 18)
        L((60, 60, 74), (27, 35 + y), (38, 26 + y), 2)
    elif back == "jetpack":
        R((90, 100, 124), 22, 35 + y, 12, 20, 3)
        for bx in (23, 29):
            P((255, 150, 30), (bx, 55 + y), (bx + 4, 55 + y), (bx + 2, 63 + y + abs(wave) * 3))
            P((255, 240, 150), (bx + 1, 55 + y), (bx + 3, 55 + y), (bx + 2, 59 + y))
    elif back == "banner":
        L((90, 60, 40), (30, 52), (28, 4), 2)
        R(main, 12, 5, 16, 24)
        C((245, 240, 230), 20, 15, 5)
        R(GOLD, 12, 5, 16, 3)
    elif back == "sack":
        E((150, 104, 56), 14, 34 + y, 24, 26)
        R(GOLD, 25, 33 + y, 8, 4)
    elif back == "gears":
        for gx, gy, r in ((26, 40, 8), (24, 54, 6)):
            for i in range(8):
                a = i * .785 + ph / 2
                L(BRASS, (gx, gy + y), (gx + math.cos(a) * (r + 3), gy + y + math.sin(a) * (r + 3)), 3)
            C(BRASS, gx, gy + y, r)
            C((90, 60, 30), gx, gy + y, r // 2)
    elif back == "leaves":
        for i in range(9):
            E(shade((80, 150, 60), .8 + i % 3 * .2), 24 + i % 3 * 3, 32 + i * 3 + y, 11, 6)
    elif back == "skulls":
        for i, (sx, sy) in enumerate(((18, 26), (16, 48), (62, 20))):
            oy = math.sin(ph + i * 2 + frame) * 3
            C(acc, sx, sy + oy, 6)
            C((10, 40, 20), sx - 2, sy - 1 + oy, 1)
            C((10, 40, 20), sx + 3, sy - 1 + oy, 1)
            P(shade(acc, .7), (sx - 3, sy + 4 + oy), (sx - 8, sy + 12 + oy), (sx + 1, sy + 7 + oy))
    elif back == "scarf":
        P(acc, (36, 31 + y), (18 - abs(stride), 34 + wave * 2), (14 - abs(stride), 42 + wave * 3), (24, 39 + wave), (36, 37 + y))
        L(shade(acc, 1.4), (34, 33 + y), (20 - abs(stride), 37 + wave * 2), 1)

    # موی بلند پشت سر
    if hair == "long":
        P(shade(hairc, .8), (30, 16 + y), (50, 16 + y), (49, 38 + y), (44, 34 + y), (38, 44 + y), (30, 41 + y + wave), (26, 36 + y))
        L(shade(hairc, 1.2), (31, 22 + y), (30, 38 + y), 2)
    elif hair == "ponytail":
        P(hairc, (32, 13 + y), (20, 16 + y), (12 - wave, 30 + wave), (16, 44 + wave), (20, 30 + y), (32, 21 + y))
        R(acc, 29, 13 + y, 4, 7)
    elif hair == "braids":
        for i in range(5):
            E(shade(hairc, 1 - i % 2 * .2), 26 - i, 22 + i * 5 + y, 8, 7)

    # ── دست عقب ──
    armsw = -stride * .7 if walking else 0
    sleeve = skin if top in ("gladiator", "pahlevan", "bronze") else main
    L(shade(sleeve, .7), (34, 37 + y), (31 + armsw, 46 + y), 6)
    L(shade(sleeve, .7), (31 + armsw, 46 + y), (32 + armsw * 1.6, 53 + y), 5)
    C(shade(gloves, .7), 32 + armsw * 1.6, 54 + y, 3)

    # ── پاها ──
    def leg(hx, sw, dark):
        k = .72 if dark else 1
        lift = max(0, math.cos(ph) * (7 if sw == stride else -7)) if walking else 0
        foot, fy = hx + sw, 71 - lift
        knee = (hx + sw * .5 + (1 if lift else 0), 62 - lift / 2)
        if frame == 14:
            foot, fy, knee = hx + (5 if not dark else -4), 66 if not dark else 70, (hx + (6 if not dark else 0), 60)
        pc = shade(pants if legs != "skirt" else skin, k)
        L(pc, (hx, 53 + y), knee, 7)
        L(pc, knee, (foot, fy - 2), 6)
        C(pc, knee[0], knee[1], 3)
        bc = shade(boots if top != "monk" else skin, k)
        P(bc, (foot - 4, fy - 6), (foot + 2, fy - 6), (foot + 3, fy - 2), (foot + 8, fy), (foot + 8, fy + 3), (foot - 4, fy + 3))
        L(shade(bc, 1.4), (foot - 3, fy - 5), (foot + 1, fy - 5), 2)
        if top in ("armor", "samurai", "mech", "bronze"):
            C(shade(acc, k), knee[0] + 1, knee[1], 3)

    leg(37, -stride, True)
    leg(43, stride, False)
    if legs == "hakama":
        P(pants, (33, 52 + y), (47, 52 + y), (50 + stride / 2, 66), (41, 66), (40, 58), (38, 66), (30 - stride / 2, 66))
        L(shade(pants, 1.3), (36, 54 + y), (33 - stride / 3, 64))
        L(shade(pants, 1.3), (44, 54 + y), (47 + stride / 3, 64))
    elif legs == "robe":
        P(main, (33, 50 + y), (47, 50 + y), (54 + abs(stride) / 3, 73), (26 - abs(stride) / 3, 73))
        L(shade(main, .75), (38, 54 + y), (34, 72), 2)
        L(shade(main, .75), (44, 54 + y), (48, 72), 2)
        R(acc, 26 - abs(stride) // 3, 70, 28 + abs(stride) * 2 // 3, 3)
    elif legs == "skirt":
        for i in range(5):
            R(acc if top == "pharaoh" and i % 2 else shade(main, .85 if i % 2 else 1.1), 32 + i * 3, 52 + y, 3, 11)

    # ── تنه ──
    if female:
        P(main, (33, 34 + y), (47, 34 + y), (44, 46 + y), (47, 54 + y), (33, 54 + y), (36, 46 + y))
    else:
        P(main, (31, 34 + y), (49, 34 + y), (46, 54 + y), (34, 54 + y))
    L(shade(main, .7), (34, 37 + y), (36, 52 + y), 3)
    L(shade(main, 1.3), (47, 36 + y), (45, 50 + y), 2)
    R(shade(acc, .8), 34, 50 + y, 13, 4)
    R(GOLD, 41, 50 + y, 4, 4)

    if top == "jacket":
        R((240, 240, 244), 40, 35 + y, 6, 15)
        P(shade(main, 1.25), (39, 34 + y), (43, 34 + y), (40, 43 + y))
        L(shade(main, .5), (43, 40 + y), (43, 50 + y))
        R(acc, 34, 40 + y, 4, 3)
    elif top == "tunic":
        P(shade(main, .7), (38, 34 + y), (47, 34 + y), (43, 41 + y))
        P(main, (34, 54 + y), (46, 54 + y), (48, 59 + y), (32, 59 + y))
        L((100, 66, 40), (33, 35 + y), (46, 50 + y), 3)
    elif top == "gi":
        P(skin, (40, 34 + y), (46, 34 + y), (43, 40 + y))
        L(shade(main, 1.5), (47, 34 + y), (38, 50 + y), 2)
        L(shade(main, 1.5), (36, 34 + y), (43, 43 + y), 2)
        R(acc, 34, 49 + y, 13, 4)
        P(acc, (35, 52 + y), (31, 62 + y + wave), (35, 62 + y + wave), (38, 52 + y))
    elif top == "kimono":
        L((250, 240, 230), (37, 34 + y), (43, 44 + y), 3)
        L((250, 240, 230), (46, 34 + y), (40, 47 + y), 3)
        R(acc, 34, 45 + y, 13, 8)
        R(shade(acc, .7), 34, 48 + y, 13, 2)
        for fx, fy in ((36, 38), (45, 56), (33, 64), (46, 68)):
            for i in range(5):
                C((255, 214, 226), fx + math.cos(i * 1.256) * 2.5, fy + y + math.sin(i * 1.256) * 2.5, 2)
            C(GOLD, fx, fy + y, 1)
    elif top == "armor":
        P(shade(main, 1.15), (34, 36 + y), (47, 36 + y), (45, 47 + y), (40, 50 + y), (36, 47 + y))
        L(shade(main, 1.6), (37, 38 + y), (37, 45 + y), 2)
        P(acc, (41, 39 + y), (44, 43 + y), (41, 47 + y), (38, 43 + y))
        L(shade(main, .6), (34, 47 + y), (47, 47 + y))
    elif top == "bronze":
        for i in range(2):
            E(shade(main, 1.15), 34 + i * 7, 37 + y, 7, 7)
        for i in range(3):
            L(shade(main, .7), (37, 45 + y + i * 3), (45, 45 + y + i * 3))
        L(shade(main, .6), (41, 38 + y), (41, 53 + y))
    elif top == "samurai":
        for i in range(5):
            R(main if i % 2 else shade(main, .7), 33, 37 + y + i * 3, 15, 3)
        for i in range(4):
            R(GOLD, 36 + i * 3, 37 + y, 1, 15)
        P(acc, (32, 53 + y), (48, 53 + y), (50, 60 + y), (30, 60 + y))
        for x in (35, 40, 45):
            L(main, (x, 54 + y), (x, 59 + y), 2)
    elif top == "mech":
        R(shade(main, 1.2), 34, 36 + y, 13, 11, 3)
        C(acc, 41, 42 + y, 4)
        C(WHITE, 40, 41 + y, 1)
        for i in range(3):
            R(shade(main, .5), 36, 48 + y + i * 2, 9, 1)
    elif top in ("royal", "santa"):
        R((246, 244, 238), 38, 34 + y, 5, 20)
        P((246, 244, 238), (30, 33 + y), (50, 33 + y), (46, 40 + y), (40, 37 + y), (34, 40 + y))
        if top == "royal":
            for x in (33, 37, 44, 47):
                R(DARK, x, 36 + y, 1, 2)
            C(GOLD, 40, 43 + y, 3)
            C((60, 120, 255), 40, 43 + y, 1)
        else:
            for by in (42, 47):
                C(DARK, 40, by + y, 1)
            R((246, 244, 238), 33, 53 + y, 15, 4)
            R((40, 30, 30), 33, 49 + y, 14, 4)
            R(GOLD, 39, 48 + y, 6, 6)
    elif top == "overall":
        R((70, 96, 140), 35, 43 + y, 12, 11)
        L((70, 96, 140), (35, 43 + y), (34, 35 + y), 3)
        L((70, 96, 140), (46, 43 + y), (47, 35 + y), 3)
        R((50, 70, 110), 38, 46 + y, 6, 5)
        C(GOLD, 36, 44 + y, 1)
        C(GOLD, 45, 44 + y, 1)
    elif top in ("coat", "firecoat"):
        P(shade(main, .8), (34, 50 + y), (39, 50 + y), (36 - abs(stride) / 2, 67), (29 - abs(stride) / 2, 65))
        P(main, (42, 50 + y), (47, 50 + y), (51 + abs(stride) / 3, 64), (45, 65))
        P(shade(main, 1.25), (37, 34 + y), (42, 34 + y), (40, 45 + y))
        P(shade(main, 1.25), (43, 34 + y), (48, 34 + y), (43, 45 + y))
        for by in (43, 47):
            C(GOLD, 44, by + y, 1)
        if top == "firecoat":
            R((255, 236, 90), 33, 44 + y, 15, 3)
            R((220, 228, 236), 33, 45 + y, 15, 1)
        elif name == "Assassin":
            R(acc, 34, 48 + y, 13, 5)
            P(acc, (38, 52 + y), (44, 52 + y), (42, 64 + wave))
    elif top == "vest":
        R(shade(main, 1.5), 39, 35 + y, 7, 15)
        L(shade(main, .55), (38, 34 + y), (39, 50 + y), 3)
        L(shade(main, .55), (47, 34 + y), (45, 50 + y), 3)
        P(acc, (38, 33 + y), (46, 33 + y), (42, 39 + y))
        C(GOLD, 36, 41 + y, 2)
    elif top == "vest_army":
        R((66, 76, 46), 34, 38 + y, 13, 13, 2)
        for x in (35, 41):
            R((88, 100, 62), x, 43 + y, 5, 6)
            L((50, 58, 36), (x, 45 + y), (x + 4, 45 + y))
        for x, yy, c in ((36, 36, (50, 60, 36)), (44, 40, (130, 140, 90)), (33, 48, (50, 60, 36))):
            C(c, x, yy + y, 2)
    elif top == "suit":
        R(shade(main, .85), 35, 40 + y, 11, 8, 2)
        C((230, 60, 50), 38, 43 + y, 1)
        C((60, 200, 90), 42, 43 + y, 1)
        R(acc, 33, 35 + y, 4, 5)
        R(shade(acc, .8), 33, 49 + y, 15, 3)
    elif top == "suit_tie":
        P((240, 236, 240), (38, 34 + y), (46, 34 + y), (42, 46 + y))
        P(acc, (41, 36 + y), (43, 36 + y), (44, 46 + y), (42, 49 + y), (40, 46 + y))
        C(GOLD, 42, 38 + y, 2)
    elif top == "robe":
        P(main, (34, 50 + y), (47, 50 + y), (52 + abs(stride) / 3, 68), (28 - abs(stride) / 3, 68))
        L(acc, (41, 34 + y), (40, 68), 2)
        L(acc, (29 - abs(stride) // 3, 67), (51 + abs(stride) // 3, 67), 2)
        R(shade(acc, .75), 33, 49 + y, 15, 4)
        for x, yy in ((35, 40), (46, 57), (34, 60)):
            L(acc, (x - 2, yy), (x + 2, yy))
            L(acc, (x, yy - 2), (x, yy + 2))
    elif top == "dress":
        C(acc, 41, 39 + y, 3)
        L(acc, (34, 35 + y), (41, 39 + y), 2)
        L(acc, (47, 35 + y), (41, 39 + y), 2)
        R(acc, 35, 48 + y, 11, 3)
    elif top == "fur":
        for i in range(7):
            C(shade((190, 160, 120), 1 - i % 2 * .15), 31 + i * 3, 35 + y + i % 2 * 2, 4)
        L((70, 46, 30), (34, 38 + y), (46, 52 + y), 3)
        C(BRASS, 40, 45 + y, 3)
    elif top == "pharaoh":
        for i, c in enumerate((GOLD, (40, 110, 200), GOLD, (190, 50, 40))):
            pygame.draw.arc(s, c, (32 - i, 25 + y - i, 18 + i * 2, 16 + i * 3), 3.4, 6.0, 2)
        P(GOLD, (38, 52 + y), (44, 52 + y), (45, 64), (37, 64))
        L((40, 110, 200), (41, 54 + y), (41, 62), 2)
    elif top == "gladiator":
        P(skin, (33, 35 + y), (47, 35 + y), (45, 50 + y), (35, 50 + y))
        L(shade(skin, .75), (41, 37 + y), (41, 49 + y))
        L(main, (33, 36 + y), (46, 50 + y), 4)
        E(acc, 29, 31 + y, 12, 11)
        C(shade(acc, 1.4), 34, 35 + y, 2)
    elif top == "monk":
        P(skin, (39, 34 + y), (48, 34 + y), (46, 47 + y))
        P(acc, (31, 34 + y), (37, 34 + y), (47, 52 + y), (42, 54 + y))
    elif top == "demon":
        P(skin, (37, 34 + y), (46, 34 + y), (42, 50 + y))
        L(acc, (39, 40 + y), (44, 44 + y), 2)
        L(acc, (44, 40 + y), (39, 46 + y), 2)
        for x in (31, 49):
            P((30, 20, 24), (x - 4, 37 + y), (x + (-7 if x < 40 else 7), 28 + y), (x + 2, 34 + y))
    elif top == "pahlevan":
        P(main, (33, 35 + y), (47, 35 + y), (46, 54 + y), (34, 54 + y))
        P(skin, (39, 34 + y), (44, 34 + y), (41.5, 39 + y))
        for yy in (41, 46):
            for x in (37, 41, 45):
                P(acc, (x, yy - 2 + y), (x + 2, yy + y), (x, yy + 2 + y), (x - 2, yy + y))
        R((150, 28, 40), 33, 49 + y, 15, 5)
        E(acc, 27, 32 + y, 11, 9)
        E(acc, 43, 32 + y, 11, 9)
        C((40, 200, 200), 49, 36 + y, 2)
    elif top == "hoodie":
        R(shade(main, 1.3), 36, 45 + y, 11, 6, 2)
        L(acc, (40, 35 + y), (39, 42 + y))
        L(acc, (44, 35 + y), (45, 42 + y))
    if name == "Hacker":
        for i in range(4):
            R(acc, 35 + i * 3, 38 + y + i % 2 * 2, 2, 2)
    if name == "Cyberpunk":
        L(acc, (33, 36 + y), (36, 52 + y), 2)
        L((255, 40, 170), (47, 36 + y), (45, 52 + y), 2)

    # ── سر ──
    new_head(s, name, 5 + y, round(wave))

    # ── دست جلو (اسلحه در این دست است) ──
    front = sleeve
    L(front, (44, 37 + y), (47, 45 + y), 7)
    L(front, (47, 45 + y), (52, 47 + y), 6)
    C(front, 44, 37 + y, 4)
    R(shade(acc, .85), 48, 44 + y, 3, 6)
    C(gloves if name not in ("Monk", "Gladiator") else skin, 53, 47 + y, 4)
    if top in ("armor", "samurai", "mech", "bronze", "royal"):
        E(shade(acc if top != "armor" else main, 1.1), 38, 32 + y, 13, 9)
        L(shade(acc, 1.5), (41, 34 + y), (47, 34 + y), 2)
    return s


_skin_cache = {}


def skin_image(name, frame, face=1, scale=1.0):
    global BLINK
    blink = (pygame.time.get_ticks() + len(name) * 370) % 2800 < 140
    key = (name, frame, face, scale, blink)
    if key not in _skin_cache:
        BLINK = blink
        img = outline(draw_character(name, frame))
        if face < 0:
            img = pygame.transform.flip(img, True, False)
        if scale != 1:
            img = pygame.transform.scale(img, (int(img.get_width() * scale), int(img.get_height() * scale)))
        _skin_cache[key] = img
    return _skin_cache[key]


# ───────────────────────── تم مرحله‌ها (۴۲ تم × ۵ مرحله = ۲۱۰) ─────────────────────────
# name, آسمان بالا, آسمان پایین, خاک, چمن, افکت, منظره
LEVEL_THEMES = [
    ("Meadow", (90, 160, 232), (196, 232, 255), (115, 78, 50), (70, 185, 80), "", "meadow"),
    ("Ice", (120, 180, 235), (225, 245, 255), (110, 150, 190), (230, 250, 255), "ice", "iceland"),
    ("Desert", (245, 160, 96), (255, 222, 150), (190, 140, 80), (240, 210, 130), "wind", "desert"),
    ("Volcano", (46, 14, 24), (150, 52, 30), (60, 40, 40), (255, 110, 30), "meteor", "volcano"),
    ("Space", (6, 5, 24), (36, 24, 74), (70, 70, 90), (170, 170, 200), "low", "space"),
    ("Jungle", (34, 96, 84), (130, 190, 120), (80, 55, 35), (40, 150, 50), "bounce", "jungle"),
    ("Swamp", (54, 72, 60), (130, 146, 96), (60, 60, 40), (130, 150, 50), "slow", "swamp"),
    ("Night City", (14, 14, 46), (72, 46, 110), (60, 60, 70), (0, 230, 220), "dark", "city"),
    ("Candy", (255, 170, 214), (255, 228, 240), (160, 90, 120), (255, 120, 180), "bounce", "candy"),
    ("Cave", (22, 16, 30), (62, 46, 60), (85, 70, 75), (140, 120, 130), "meteor", "cave"),
    ("Autumn", (210, 120, 90), (250, 206, 130), (100, 65, 40), (210, 90, 30), "wind", "autumn"),
    ("Snow Peak", (80, 116, 176), (190, 214, 240), (90, 100, 120), (255, 255, 255), "ice", "snowpeak"),
    ("Graveyard", (24, 22, 42), (80, 68, 96), (55, 50, 50), (100, 110, 90), "dark", "graveyard"),
    ("Ocean", (40, 130, 200), (160, 222, 240), (170, 150, 100), (70, 220, 200), "low", "ocean"),
    ("Factory", (84, 72, 70), (196, 140, 92), (80, 80, 85), (230, 180, 40), "belt", "factory"),
    ("Sakura", (168, 204, 240), (255, 222, 230), (120, 80, 70), (250, 140, 170), "wind", "sakura"),
    ("Toxic", (30, 48, 24), (120, 160, 40), (50, 55, 45), (170, 255, 40), "slow", "toxic"),
    ("Crystal", (28, 14, 64), (100, 60, 150), (80, 60, 130), (150, 240, 255), "ice", "crystal"),
    ("Sky Temple", (110, 170, 250), (255, 238, 204), (200, 190, 170), (255, 215, 80), "low", "temple"),
    ("Hell", (28, 0, 0), (130, 24, 10), (50, 20, 20), (230, 20, 20), "meteor", "hell"),
    ("Zero-G Station", (3, 3, 14), (12, 22, 44), (90, 100, 120), (0, 255, 200), "zero", "station"),
    ("Moon", (6, 6, 14), (34, 34, 52), (130, 130, 140), (220, 220, 230), "low", "moon"),
    ("Warp Zone", (20, 0, 36), (80, 10, 100), (70, 30, 100), (255, 0, 200), "pulse", "warp"),
    ("Storm", (34, 42, 60), (112, 122, 140), (60, 60, 60), (180, 220, 255), "wind", "storm"),
    ("Abyss", (4, 4, 10), (20, 14, 44), (30, 30, 45), (90, 60, 200), "dark", "abyss"),
    ("Bamboo Forest", (150, 200, 170), (236, 244, 208), (92, 74, 48), (110, 190, 80), "", "bamboo"),
    ("Persepolis", (86, 120, 190), (250, 196, 128), (150, 116, 78), (232, 192, 120), "wind", "persepolis"),
    ("Mushroom Grove", (38, 22, 70), (126, 80, 150), (72, 50, 70), (110, 230, 180), "bounce", "mushroom"),
    ("Aurora", (4, 10, 30), (20, 52, 76), (80, 100, 130), (170, 255, 220), "ice", "aurora"),
    ("Pirate Bay", (232, 110, 90), (255, 206, 130), (110, 76, 50), (70, 170, 140), "", "pirate"),
    ("Clockwork", (58, 36, 22), (150, 106, 54), (90, 62, 36), (230, 180, 80), "belt", "clockwork"),
    ("Coral Reef", (10, 70, 130), (40, 170, 180), (190, 160, 110), (255, 120, 130), "low", "reef"),
    ("Neon Arcade", (10, 4, 30), (60, 10, 80), (30, 20, 56), (0, 255, 160), "", "arcade"),
    ("Savanna", (240, 120, 60), (255, 214, 110), (140, 90, 46), (200, 160, 50), "", "savanna"),
    ("Lantern Night", (20, 18, 56), (96, 44, 82), (70, 42, 44), (255, 160, 60), "", "lantern"),
    ("Old Castle", (80, 90, 130), (180, 170, 180), (84, 80, 86), (110, 140, 90), "", "castle"),
    ("Rainbow Valley", (130, 196, 255), (255, 244, 250), (150, 110, 90), (120, 220, 130), "bounce", "rainbow"),
    ("Dragon Lair", (30, 8, 14), (96, 36, 26), (66, 40, 36), (255, 190, 50), "meteor", "dragonlair"),
    ("Windmill Farm", (130, 190, 240), (255, 236, 190), (130, 88, 48), (226, 190, 60), "wind", "farm"),
    ("Isfahan Night", (10, 26, 70), (48, 88, 140), (130, 100, 76), (50, 200, 200), "", "isfahan"),
    ("Heaven", (190, 214, 255), (255, 250, 222), (226, 220, 210), (255, 214, 100), "low", "heaven"),
    ("Final Throne", (12, 0, 20), (90, 16, 44), (40, 24, 40), (255, 200, 70), "dark", "throne"),
]
THEMES = [(n, a, soil, grass, fx) for n, a, _, soil, grass, fx, _ in LEVEL_THEMES]
THEME_BG = {t[0]: (t[2], t[6]) for t in LEVEL_THEMES}
_sky_cache = {}


def sky(top, bottom):
    key = (top, bottom, W, H)
    if key not in _sky_cache:
        s = pygame.Surface((W * SS, H * SS))
        for y in range(0, H * SS, 4):
            pygame.draw.rect(s, mix(top, bottom, min(1, y / (GROUND * SS))), (0, y, W * SS, 4))
        _sky_cache[key] = s
    return _sky_cache[key]


def _rep(off, spacing, count, margin=80):
    """موقعیت‌های تکرارشونده برای لایه‌های پارالاکس"""
    period = spacing * count
    for i in range(count):
        yield i, (i * spacing - off) % period - margin


def _stars(s, t, n=60, h=170, c=(255, 255, 255)):
    rng = random.Random(n * 1000 + h)  # جای ثابت ولی پراکنده
    for i in range(n):
        x, y = rng.random() * W, rng.random() * h
        D.circle(s, c, (x, y), 1.4 if (t // 18 + i) % 11 == 0 else .6)


def _ridge(s, off, base, amp, color, step=70, cap=None):
    pts = [(-90, H)]
    for i, x in _rep(off, step, W // step + 4, step + 20):
        pts.append((x, base - amp * (.45 + ((int((i * step - off) // (step * (W // step + 4))) * 7 + i * 37) % 11) / 20)))
    pts.sort()
    full = [(-90, H)] + [p for p in pts if p[1] < H] + [(W + 90, H)]
    D.polygon(s, color, full)
    if cap:
        for x, y in full[1:-1]:
            D.polygon(s, cap, [(x, y), (x - 13, y + 14), (x - 5, y + 11), (x + 2, y + 17), (x + 8, y + 10), (x + 14, y + 15)])


def _hills(s, off, base, r, color, spacing=150):
    for i, x in _rep(off, spacing, W // spacing + 3, spacing):
        D.ellipse(s, color, (x - r, base - r * .45 - i % 3 * 8, r * 2, r * 1.6))


def _pine(s, x, y, h, c, snow=None):
    for i in range(3):
        w, top = h * (.42 - i * .08), y - h * (.45 + i * .27)
        D.polygon(s, c, [(x - w, top + h * .34), (x, top - h * .05), (x + w, top + h * .34)])
        if snow:
            D.polygon(s, snow, [(x - w * .45, top + h * .12), (x, top - h * .05), (x + w * .45, top + h * .12)])
    D.rect(s, shade(c, .6), (x - 2, y - h * .14, 4, h * .14))


def _tree(s, x, y, h, trunk, leaf, t):
    D.rect(s, trunk, (x - 3, y - h * .6, 6, h * .6))
    D.line(s, trunk, (x, y - h * .4), (x - h * .18, y - h * .65), 2)
    D.line(s, trunk, (x, y - h * .48), (x + h * .2, y - h * .72), 2)
    sway = math.sin(t / 30 + x) * 1.5
    for dx, dy, r, k in ((-.22, -.68, .2, .85), (.22, -.72, .2, .9), (0, -.86, .25, 1), (-.08, -.9, .14, 1.2)):
        D.circle(s, shade(leaf, k), (x + h * dx + sway, y + h * dy), h * r)


def _cloud(s, x, y, c, k=1):
    for dx, dy, r in ((0, 0, 11), (13, -5, 14), (28, 0, 10), (13, 3, 13)):
        D.circle(s, c, (x + dx * k, y + dy * k), r * k)


def draw_scene(s, th, t, cam):
    """پس‌زمینه‌ی کامل یک تم روی سطح s"""
    name, top, soil, grass, effect = th
    bottom, kind = THEME_BG[name]
    s.blit(sky(top, bottom), (0, 0))
    far, mid, near = cam * .12, cam * .3, cam * .55
    c1, c2 = mix(bottom, soil, .4), mix(bottom, soil, .75)
    G = GROUND

    if kind in ("meadow", "rainbow", "farm"):
        D.circle(s, (255, 244, 190), (400, 52), 24)
        if kind == "rainbow":
            for i, c in enumerate(((240, 90, 90), (250, 170, 70), (250, 230, 90), (110, 210, 120), (90, 160, 250), (160, 110, 230))):
                D.arc(s, c, (60 + i * 6, 40 + i * 6, 360 - i * 12, 320 - i * 12), 0, math.pi, 6)
        for i, x in _rep(far + t * .15, 190, 4, 90):
            _cloud(s, x, 40 + i % 3 * 22, (250, 252, 255))
        _hills(s, far, G - 20, 100, mix(grass, bottom, .55))
        _hills(s, mid, G + 6, 90, mix(grass, bottom, .25), 130)
        if kind == "farm":
            for i, x in _rep(mid, 260, 3, 40):
                D.polygon(s, (232, 220, 196), [(x - 14, G), (x - 8, G - 74), (x + 8, G - 74), (x + 14, G)])
                D.polygon(s, (170, 60, 50), [(x - 11, G - 74), (x, G - 90), (x + 11, G - 74)])
                D.rect(s, (90, 60, 40), (x - 4, G - 18, 8, 18))
                for b in range(4):
                    a = t / 40 + b * math.pi / 2 + i
                    ex, ey = x + math.cos(a) * 34, G - 72 + math.sin(a) * 34
                    D.line(s, (110, 80, 50), (x, G - 72), (ex, ey), 2)
                    D.line(s, (250, 244, 226), (x + math.cos(a) * 12, G - 72 + math.sin(a) * 12), (ex, ey), 6)
            for i, x in _rep(near, 12, 44, 20):
                D.line(s, (226, 184, 60), (x, G), (x + math.sin(t / 20 + i) * 3, G - 14 - i % 3 * 3), 1.5)
        else:
            for i, x in _rep(near, 110, 6, 40):
                _tree(s, x, G, 46 + i % 3 * 14, (110, 74, 44), (64, 156, 72), t)

    elif kind in ("iceland", "snowpeak"):
        _ridge(s, far, G - 20, 150, mix(bottom, (90, 120, 170), .5), 110, (250, 252, 255))
        _ridge(s, mid, G + 10, 100, mix(bottom, (70, 100, 150), .7), 90, (235, 245, 255))
        if kind == "iceland":
            for i, x in _rep(near, 90, 7, 40):
                h = 30 + i * 13 % 34
                D.polygon(s, (180, 228, 250), [(x - 14, G), (x - 4, G - h), (x + 3, G - h * .6), (x + 9, G - h * .8), (x + 16, G)])
                D.line(s, (255, 255, 255), (x - 4, G - h), (x + 1, G), 1)
        else:
            for i, x in _rep(near, 62, 10, 30):
                _pine(s, x, G, 44 + i * 17 % 36, (40, 82, 90), (245, 250, 255))
        for i in range(60):
            D.circle(s, (255, 255, 255), ((i * 71 + math.sin(t / 30 + i) * 12 - cam * .4) % W, (i * 43 + t * (.5 + i % 3 * .25)) % G), 1 + (i % 5 == 0) * .6)

    elif kind in ("desert", "persepolis"):
        D.circle(s, (255, 236, 170), (360, 70), 34)
        if kind == "desert":
            for i, x in _rep(far, 240, 3, 120):
                h = 72 + i % 2 * 30
                D.polygon(s, (196, 140, 90), [(x - h, G - 14), (x, G - 14 - h), (x + h * .2, G - 14)])
                D.polygon(s, (232, 180, 112), [(x + h * .2, G - 14), (x, G - 14 - h), (x + h, G - 14)])
            _hills(s, mid, G + 14, 110, (226, 176, 100), 170)
            for i, x in _rep(near, 170, 4, 40):
                c = (60, 134, 84)
                D.rect(s, c, (x - 4, G - 48, 9, 48), radius=4)
                D.line(s, c, (x, G - 26), (x - 13, G - 30), 5)
                D.line(s, c, (x - 13, G - 30), (x - 13, G - 42), 5)
                D.line(s, c, (x, G - 20), (x + 14, G - 22), 5)
                D.line(s, c, (x + 14, G - 22), (x + 14, G - 36), 5)
        else:
            _ridge(s, far, G - 30, 70, (166, 120, 116), 120)
            stone, dk = (214, 180, 132), (160, 126, 90)
            for i, x in _rep(mid, 64, 10, 30):
                h = 96 if i % 4 != 2 else 56
                D.rect(s, dk, (x - 10, G - 16, 20, 16))
                D.rect(s, stone, (x - 6, G - 16 - h, 12, h))
                for k in (-3, 0, 3):
                    D.line(s, dk, (x + k, G - 16 - h), (x + k, G - 17), .5)
                if i % 4 != 2:
                    D.rect(s, stone, (x - 15, G - 24 - h, 30, 8))
                    D.circle(s, stone, (x - 15, G - 26 - h), 5)
                    D.circle(s, stone, (x + 15, G - 26 - h), 5)
            for i, x in _rep(near, 210, 3, 60):
                D.rect(s, dk, (x, G - 30, 60, 30))
                for k in range(6):
                    D.rect(s, stone, (x + 4 + k * 10, G - 24, 5, 18), radius=2)
                    D.circle(s, stone, (x + 6.5 + k * 10, G - 26), 3)

    elif kind in ("volcano", "hell", "dragonlair"):
        if kind == "volcano":
            for i, x in _rep(far, 300, 3, 130):
                D.polygon(s, (60, 28, 34), [(x - 130, G), (x - 24, G - 140), (x + 24, G - 140), (x + 130, G)])
                D.polygon(s, (255, 120, 30), [(x - 24, G - 140), (x + 24, G - 140), (x + 12, G - 122), (x + 4, G - 80), (x - 4, G - 118), (x - 14, G - 124)])
                for k in range(8):
                    u = (t * .7 + k * 23) % 90
                    D.circle(s, mix((255, 150, 40), (80, 50, 56), u / 90), (x + math.sin(k + u / 15) * u / 3, G - 144 - u), 4 + u / 9)
        else:
            _ridge(s, far, G - 20, 120, mix(top, soil, .7), 60)
            for i, x in _rep(mid, 80, 8, 40):
                D.polygon(s, shade(soil, .8), [(x - 22, 0), (x + 22, 0), (x + 3, 36 + i * 29 % 40)])
                D.polygon(s, shade(soil, .7), [(x - 16, G), (x + (i % 2) * 8, G - 50 - i * 31 % 46), (x + 18, G)])
        if kind == "dragonlair":
            for i, x in _rep(near, 150, 5, 70):
                D.ellipse(s, (196, 140, 30), (x - 44, G - 20, 88, 40))
                for k in range(22):
                    D.circle(s, (255, 214, 80) if (t // 10 + k + i) % 9 else (255, 255, 220), (x - 36 + k * 37 % 72, G - 3 - k * 13 % 15), 2.4)
            for i, x in _rep(mid, 340, 2, 100):
                for sd in (-1, 1):
                    D.polygon(s, (50, 14, 20), [(x, G - 96), (x + sd * 70, G - 150 + math.sin(t / 18) * 8), (x + sd * 52, G - 90), (x + sd * 30, G - 104), (x + sd * 16, G - 72)])
                D.ellipse(s, (50, 14, 20), (x - 18, G - 108, 36, 60))
                D.circle(s, (255, 210, 40), (x - 6, G - 94), 2.4)
                D.circle(s, (255, 210, 40), (x + 6, G - 94), 2.4)
        for i in range(34):
            D.circle(s, (255, 130 + i % 3 * 40, 30), ((i * 61 - cam * .5 + math.sin(t / 20 + i) * 8) % W, G - (t * (.4 + i % 4 * .2) + i * 41) % G), 1)
        for i, x in _rep(near, 34, 17, 34):
            D.circle(s, (255, 90, 20), (x, G + 4), 9 + math.sin(t / 12 + i) * 3)

    elif kind in ("space", "moon", "station"):
        _stars(s, t, 110, 225)
        if kind == "space":
            D.circle(s, (230, 120, 90), (370 - far % 40, 66), 34)
            D.circle(s, (250, 160, 110), (360 - far % 40, 56), 17)
            D.ellipse(s, (240, 220, 170), (316 - far % 40, 55, 108, 24), 2)
            D.circle(s, (110, 180, 240), (90, 120), 13)
            _ridge(s, mid, G + 20, 70, (52, 46, 86), 80)
        elif kind == "moon":
            D.circle(s, (60, 130, 220), (110 - far % 30, 60), 30)
            for dx, dy, r in ((-10, -6, 11), (9, 4, 9), (-4, 14, 6)):
                D.circle(s, (80, 180, 100), (110 - far % 30 + dx, 60 + dy), r)
            _hills(s, mid, G + 8, 80, (92, 92, 106), 120)
            for i, x in _rep(near, 90, 7, 40):
                D.ellipse(s, (130, 130, 146), (x, G - 14 + i % 2 * 5, 34, 9))
                D.ellipse(s, (70, 70, 84), (x + 4, G - 12 + i % 2 * 5, 26, 6))
        else:
            D.circle(s, (70, 110, 200), (240, 380), 215)
            D.circle(s, (130, 190, 250), (240, 380), 215, 2)
            for i, x in _rep(mid, 160, 4, 60):
                D.rect(s, (64, 72, 94), (x, 0, 18, G))
                D.rect(s, (110, 120, 146), (x + 3, 0, 4, G))
                for y in range(18, G, 40):
                    D.circle(s, (0, 255, 200) if (t // 25 + i + y) % 3 else (255, 90, 90), (x + 13, y), 2)
                D.line(s, (90, 100, 124), (x + 18, 30), (x + 160, 30), 5)
                D.line(s, (90, 100, 124), (x + 18, 30), (x + 90, 70), 2)

    elif kind in ("jungle", "bamboo", "swamp", "toxic"):
        _hills(s, far, G - 14, 90, mix(bottom, (20, 80, 60), .4), 120)
        if kind == "jungle":
            for i, x in _rep(mid, 84, 8, 40):
                D.rect(s, (60, 50, 34), (x - 5, 0, 10, G))
                for k in range(4):
                    D.circle(s, shade((30, 120, 60), .8 + k % 2 * .3), (x - 24 + k * 16, 8 + (i + k) % 3 * 8), 22)
            for i, x in _rep(near, 58, 11, 30):
                ln = 46 + i * 23 % 70
                D.lines(s, (48, 140, 56), False, [(x + math.sin(t / 26 + i + k) * k, k * ln / 6) for k in range(7)], 2)
                for k in range(1, 7, 2):
                    D.ellipse(s, (70, 170, 66), (x + math.sin(t / 26 + i + k) * k, k * ln / 6, 7, 4))
                for d in (-1, 1):
                    D.ellipse(s, (36, 130, 54), (x + d * 12 - 14, G - 14, 30, 16))
        elif kind == "bamboo":
            for layer, off, c, sp in ((0, mid, (150, 196, 130), 27), (1, near, (80, 150, 70), 58)):
                for i, x in _rep(off + layer * 11, sp, W // sp + 4, 40):
                    x += i * 13 % 17
                    sw = math.sin(t / 40 + i) * (3 + layer * 3)
                    D.line(s, c, (x, G), (x + sw, -6), 4 + layer * 3)
                    for k in range(6):
                        y = 14 + k * 40 + i * 9 % 30
                        xx = x + sw * (G - y) / G
                        D.line(s, shade(c, .6), (xx - 3 - layer * 2, y), (xx + 3 + layer * 2, y), 1.5)
                        if (k + i) % 3 == 0:
                            for d in (6, 12):
                                D.polygon(s, c, [(xx, y), (xx + 20, y - 12 + d), (xx + 9, y - 1 + d * .5)])
        else:
            leaf = (90, 120, 66) if kind == "swamp" else (130, 200, 30)
            for i, x in _rep(mid, 100, 7, 50):
                trunk = (46, 44, 34)
                D.polygon(s, trunk, [(x - 11, G), (x - 3, G - 90), (x + 3, G - 90), (x + 11, G)])
                for k, (dx, dy) in enumerate(((-30, -112), (26, -124), (-18, -138), (34, -96))):
                    D.line(s, trunk, (x, G - 70 - k * 6), (x + dx, G + dy), 2.5)
                    if kind == "swamp":
                        D.line(s, leaf, (x + dx, G + dy), (x + dx + math.sin(t / 30 + k) * 3, G + dy + 26), 1.5)
            if kind == "toxic":
                for i, x in _rep(near, 120, 6, 40):
                    D.rect(s, (80, 90, 80), (x, G - 34, 26, 34), radius=4)
                    D.rect(s, (220, 220, 40), (x, G - 24, 26, 9))
                    D.circle(s, (40, 40, 30), (x + 13, G - 19.5), 3)
                    for k in range(5):
                        u = (t * .5 + k * 21 + i * 9) % 80
                        D.circle(s, (170, 255, 60), (x + 13 + math.sin(u / 9 + k) * 9, G - 36 - u), 3.5 - u / 30, 1)
            for i in range(9):
                D.ellipse(s, mix(bottom, (200, 220, 160), .4), ((i * 73 + t * .2 - near) % (W + 140) - 100, G - 18 + i % 3 * 4, 110, 12), 1)
            for i in range(14):
                D.circle(s, (220, 255, 120), ((i * 89 - cam * .5 + math.sin(t / 24 + i) * 18) % W, 90 + i * 29 % 120 + math.cos(t / 30 + i) * 12), 1.3)

    elif kind in ("city", "arcade"):
        _stars(s, t, 40, 90)
        if kind == "city":
            D.circle(s, (240, 240, 220), (400, 48), 20)
            D.circle(s, top, (391, 42), 18)
            for layer, off, c, sp in ((0, far, (40, 34, 82), 46), (1, mid, (22, 20, 52), 64)):
                for i, x in _rep(off, sp, W // sp + 3, sp):
                    h = 60 + (i * 47 + layer * 29) % 90 - layer * 20
                    D.rect(s, c, (x, G - h, sp - 8, h))
                    D.line(s, c, (x + 10, G - h), (x + 10, G - h - 12), 1.5)
                    if (t // 30 + i) % 2:
                        D.circle(s, (255, 60, 60), (x + 10, G - h - 12), 1.5)
                    for wy in range(int(G - h) + 6, G - 6, 11):
                        for k in range(3 + layer):
                            if (k * 7 + wy + i * 3) % 5 < 2:
                                D.rect(s, ((255, 220, 110), (90, 240, 255))[(i + wy) % 2], (x + 5 + k * 11, wy, 4, 5))
        else:
            for i in range(1, 8):
                D.line(s, (110, 30, 140), (0, 120 + i * i * 2.4), (W, 120 + i * i * 2.4), 1)
            for i, x in _rep(mid, 40, 15, 40):
                D.line(s, (110, 30, 140), (x, 122), (240 + (x - 240) * 2.6, G), 1)
            for i, x in _rep(mid, 130, 5, 50):
                c = ((255, 40, 170), (0, 230, 255), (255, 220, 40))[i % 3]
                D.rect(s, (24, 14, 50), (x, G - 66, 34, 66), radius=4)
                D.rect(s, c, (x, G - 66, 34, 66), 1.5, radius=4)
                D.rect(s, shade(c, .5), (x + 6, G - 56, 22, 18))
                D.rect(s, c, (x + 8 + (t // 4 + i * 7) % 15, G - 49, 4, 4))
                D.circle(s, c, (x + 12, G - 28), 3)
                D.circle(s, (255, 255, 255), (x + 23, G - 28), 2.5)
            for i, x in _rep(far + t * .4, 90, 7, 40):
                y = 30 + i * 37 % 70
                c = ((255, 40, 170), (0, 230, 255), (255, 220, 40))[i % 3]
                if i % 2:
                    D.rect(s, c, (x, y, 16, 16), 2)
                else:
                    D.circle(s, c, (x, y), 9, 2)

    elif kind == "candy":
        _hills(s, far, G - 10, 100, (255, 190, 220), 140)
        _hills(s, mid, G + 14, 90, (250, 160, 200), 120)
        for i, x in _rep(near, 100, 6, 40):
            h, r = 50 + i * 19 % 40, 17
            D.rect(s, (255, 250, 250), (x - 2, G - h, 5, h))
            for k in range(4):
                D.circle(s, ((255, 80, 140), (255, 255, 255), (120, 220, 255), (255, 255, 255))[k] if i % 2 else ((190, 110, 255), (255, 240, 130))[k % 2], (x, G - h), r - k * 4)
        for i, x in _rep(far + t * .2, 130, 5, 60):
            _cloud(s, x, 34 + i % 3 * 24, (255, 244, 250))

    elif kind in ("cave", "crystal", "mushroom", "abyss"):
        _ridge(s, far, G - 30, 70, mix(top, soil, .45), 70)
        for i, x in _rep(mid, 46, 13, 30):
            D.polygon(s, mix(top, soil, .7), [(x - 15, 0), (x + 15, 0), (x + i % 3 * 3 - 3, 30 + i * 37 % 60)])
        if kind == "cave":
            for i, x in _rep(near, 76, 8, 30):
                D.polygon(s, shade(soil, .8), [(x - 14, G), (x, G - 24 - i * 23 % 40), (x + 14, G)])
            for i, x in _rep(mid, 170, 4, 50):
                D.circle(s, (255, 150, 50), (x, G - 62), 5 + math.sin(t / 5 + i) * 1.5)
                D.circle(s, (255, 220, 120), (x, G - 62), 2.5)
                D.rect(s, (90, 60, 40), (x - 1.5, G - 58, 3, 14))
        elif kind == "crystal":
            for i, x in _rep(near, 84, 7, 40):
                c = ((150, 240, 255), (220, 130, 255), (130, 150, 255))[i % 3]
                for dx, h, w in ((0, 58, 9), (-13, 34, 7), (13, 40, 7)):
                    D.polygon(s, shade(c, .75), [(x + dx - w, G), (x + dx * 1.4 - w * .6, G - h * .8), (x + dx * 1.6, G - h), (x + dx + w, G)])
                    D.line(s, c, (x + dx * 1.6, G - h), (x + dx, G), 1.5)
                if (t // 14 + i) % 5 == 0:
                    D.line(s, (255, 255, 255), (x - 6, G - 58), (x + 6, G - 58))
                    D.line(s, (255, 255, 255), (x, G - 64), (x, G - 52))
        elif kind == "mushroom":
            for i, x in _rep(mid, 120, 6, 60):
                h, c = 70 + i * 31 % 60, ((236, 70, 110), (170, 90, 240), (60, 190, 220))[i % 3]
                D.polygon(s, (224, 208, 214), [(x - 9, G), (x - 5, G - h), (x + 5, G - h), (x + 9, G)])
                D.ellipse(s, c, (x - 36, G - h - 24, 72, 36))
                D.ellipse(s, shade(c, .6), (x - 30, G - h, 60, 10))
                for dx, dy, r in ((-18, -14, 5), (4, -19, 4), (20, -10, 3)):
                    D.circle(s, (255, 244, 230), (x + dx, G - h + dy), r)
            for i in range(26):
                D.circle(s, (130, 255, 200), ((i * 79 - cam * .4 + math.sin(t / 30 + i) * 12) % W, G - (t * .25 + i * 37) % G), 1.2)
        else:
            for i, x in _rep(mid, 110, 6, 50):
                y = 60 + i * 41 % 130
                if (t + i * 47) % 200 > 14:
                    for d in (-9, 9):
                        D.ellipse(s, (150, 90, 255), (x + d - 5, y - 2.5, 10, 5))
                        D.rect(s, (255, 255, 255), (x + d - .5, y - 2.5, 1, 5))
            for k in range(3):
                pts = [(x, 170 + k * 22 + math.sin(x / 40 + t / 30 + k) * 16) for x in range(-10, W + 20, 24)]
                D.lines(s, (70 + k * 20, 40, 150 + k * 40), False, pts, 2)

    elif kind in ("autumn", "savanna", "sakura"):
        D.circle(s, (255, 226, 160) if kind != "sakura" else (255, 140, 140), (390, 66), 30)
        if kind == "sakura":
            D.polygon(s, (150, 160, 200), [(60 - far % 40, G - 20), (170 - far % 40, G - 140), (200 - far % 40, G - 140), (320 - far % 40, G - 20)])
            D.polygon(s, (250, 250, 255), [(142 - far % 40, G - 110), (170 - far % 40, G - 140), (200 - far % 40, G - 140), (232 - far % 40, G - 108),
                                           (210 - far % 40, G - 116), (192 - far % 40, G - 104), (172 - far % 40, G - 118), (158 - far % 40, G - 106)])
            _hills(s, mid, G + 16, 90, (186, 170, 200), 130)
            for i, x in _rep(mid, 290, 3, 60):
                for k in range(3):
                    y, w = G - 30 - k * 30, 34 - k * 7
                    D.rect(s, (236, 224, 214), (x - w * .55, y - 14, w * 1.1, 24))
                    D.rect(s, (150, 50, 50), (x - 4, y - 10, 8, 16))
                    D.polygon(s, (70, 56, 80), [(x - w - 8, y - 12), (x - w * .5, y - 21), (x + w * .5, y - 21), (x + w + 8, y - 12), (x + w - 2, y - 14), (x - w + 2, y - 14)])
                D.line(s, (232, 180, 60), (x, G - 111), (x, G - 128), 2)
            for i, x in _rep(near, 124, 5, 50):
                _tree(s, x, G, 62 + i % 2 * 16, (90, 56, 52), (255, 166, 196), t)
            for i in range(46):
                x = (i * 67 + t * (.8 + i % 3 * .3) - cam * .5) % W
                y = (i * 41 + t * (.45 + i % 4 * .12) + math.sin(t / 18 + i) * 7) % G
                D.ellipse(s, (255, 182, 208) if i % 3 else (255, 224, 236), (x, y, 4 + math.sin(t / 7 + i) * 1.5, 2.6))
        elif kind == "autumn":
            _ridge(s, far, G - 20, 100, (190, 112, 92), 110)
            _hills(s, mid, G + 10, 90, (170, 90, 56), 130)
            for i, x in _rep(near, 96, 7, 40):
                _tree(s, x, G, 52 + i % 3 * 16, (96, 60, 38), ((214, 90, 36), (232, 160, 40), (176, 50, 36))[i % 3], t)
            for i in range(36):
                D.polygon(s, ((230, 110, 30), (250, 180, 40))[i % 2], [(x := (i * 67 + t * 1.2 - cam * .5) % W, y := (i * 41 + t * .6 + math.sin(t / 14 + i) * 9) % G), (x + 4, y - 2), (x + 5, y + 2)])
        else:
            _hills(s, far, G - 6, 130, (206, 130, 62), 200)
            for i, x in _rep(mid, 150, 5, 50):
                D.line(s, (80, 46, 30), (x, G), (x + 3, G - 52), 5)
                D.line(s, (80, 46, 30), (x + 2, G - 34), (x - 22, G - 58), 2.5)
                D.ellipse(s, (96, 116, 40), (x - 42, G - 76, 84, 22))
                D.ellipse(s, (120, 140, 50), (x - 26, G - 84, 54, 16))
            for i, x in _rep(near, 270, 2, 60):
                c = (74, 40, 34)
                D.rect(s, c, (x, G - 46, 30, 17), radius=5)
                D.line(s, c, (x + 27, G - 44), (x + 36, G - 76), 6)
                D.ellipse(s, c, (x + 31, G - 82, 15, 9))
                for lx in (3, 9, 21, 27):
                    D.line(s, c, (x + lx, G - 32), (x + lx, G), 2.5)
            for i, x in _rep(near, 16, 32, 20):
                D.line(s, (220, 170, 50), (x, G), (x + math.sin(t / 25 + i) * 3, G - 10 - i % 4 * 2), 1.2)

    elif kind in ("graveyard", "castle", "throne"):
        _stars(s, t, 30, 100)
        D.circle(s, (240, 236, 210) if kind != "throne" else (230, 40, 50), (90, 62), 27)
        _ridge(s, far, G - 10, 80, mix(bottom, (20, 14, 30), .55), 100)
        if kind == "graveyard":
            for i, x in _rep(mid, 74, 8, 40):
                c = (86, 84, 100)
                if i % 3:
                    D.rect(s, c, (x - 9, G - 30, 18, 30), radius=8)
                    D.line(s, shade(c, .6), (x, G - 24), (x, G - 14), 2)
                    D.line(s, shade(c, .6), (x - 4, G - 20), (x + 4, G - 20), 2)
                else:
                    D.rect(s, c, (x - 3, G - 42, 6, 42))
                    D.rect(s, c, (x - 11, G - 33, 22, 6))
            for i, x in _rep(near, 190, 3, 50):
                D.line(s, (24, 20, 30), (x, G), (x, G - 82), 6)
                for dx, dy in ((-30, -104), (24, -112), (-14, -124), (32, -76)):
                    D.line(s, (24, 20, 30), (x, G - 66), (x + dx, G + dy), 2)
            for i in range(8):
                x, y = (i * 131 + t * 1.4) % (W + 60) - 30, 40 + i * 23 % 80 + math.sin(t / 10 + i) * 8
                f = math.sin(t / 4 + i) * 4
                D.polygon(s, (20, 14, 28), [(x, y), (x - 9, y - f), (x - 4, y + 2), (x, y + 3), (x + 4, y + 2), (x + 9, y - f)])
        else:
            c = (90, 88, 108) if kind == "castle" else (48, 20, 46)
            for i, x in _rep(mid, 220, 4, 90):
                D.rect(s, c, (x, G - 80, 110, 80))
                for k in range(7):
                    D.rect(s, c, (x + k * 16, G - 90, 10, 12))
                for tx in (x - 14, x + 104):
                    D.rect(s, shade(c, .85), (tx, G - 124, 24, 124))
                    D.polygon(s, (130, 56, 66) if kind == "castle" else (220, 170, 50), [(tx - 5, G - 124), (tx + 12, G - 158), (tx + 29, G - 124)])
                    D.rect(s, (255, 206, 90), (tx + 9, G - 104, 6, 11), radius=3)
                D.rect(s, (30, 20, 26), (x + 40, G - 42, 30, 42), radius=14)
                D.polygon(s, (190, 36, 44), [(x + 22, G - 70), (x + 36, G - 70), (x + 36, G - 38), (x + 29, G - 46), (x + 22, G - 38)])
            if kind == "throne":
                for i, x in _rep(near, 96, 7, 40):
                    D.rect(s, (30, 14, 34), (x - 7, 0, 14, G))
                    D.line(s, (255, 200, 70), (x - 7, 0), (x - 7, G), 1)
                    D.circle(s, (255, 90, 40), (x, G - 90), 6 + math.sin(t / 5 + i) * 2)
                    D.circle(s, (255, 220, 100), (x, G - 90), 3)

    elif kind in ("ocean", "reef", "pirate"):
        if kind != "reef":
            D.circle(s, (255, 238, 170), (390, 76 if kind == "ocean" else 150), 28)
            for i, x in _rep(far + t * .12, 200, 4, 90):
                _cloud(s, x, 36 + i % 2 * 26, mix(bottom, (255, 255, 255), .6))
            sea = (38, 120, 180) if kind == "ocean" else (130, 80, 110)
            D.rect(s, sea, (0, 168, W, G - 168))
            for k in range(5):
                pts = [(x, 174 + k * 13 + math.sin((x + cam * .2) / 22 + t / 20 + k) * 2.5) for x in range(-10, W + 20, 14)]
                D.lines(s, mix(sea, (255, 255, 255), .25 + k * .08), False, pts, 1.2)
            for i, x in _rep(mid, 250 if kind == "pirate" else 330, 3, 70):
                y = 180 + math.sin(t / 26 + i) * 3
                D.polygon(s, (90, 56, 36), [(x - 36, y - 10), (x + 40, y - 10), (x + 26, y + 8), (x - 26, y + 8)])
                D.line(s, (60, 40, 28), (x, y - 10), (x, y - 74), 3)
                sail = (30, 26, 34) if kind == "pirate" else (248, 244, 232)
                D.polygon(s, sail, [(x + 3, y - 70), (x + 34, y - 50), (x + 30, y - 22), (x + 3, y - 18)])
                D.polygon(s, sail, [(x - 3, y - 62), (x - 30, y - 24), (x - 3, y - 22)])
                if kind == "pirate":
                    D.circle(s, (240, 240, 240), (x + 17, y - 46), 5)
                    D.line(s, (240, 240, 240), (x + 10, y - 36), (x + 24, y - 30), 2)
                    D.line(s, (240, 240, 240), (x + 24, y - 36), (x + 10, y - 30), 2)
            if kind == "pirate":
                for i, x in _rep(near, 230, 3, 60):
                    D.lines(s, (110, 76, 46), False, [(x, G), (x + 6, G - 30), (x + 15, G - 58)], 5)
                    for dx, dy in ((-34, 6), (-22, -16), (6, -22), (30, -8), (28, 14)):
                        D.polygon(s, (50, 140, 80), [(x + 15, G - 58), (x + 15 + dx * .6, G - 66 + dy * .4), (x + 15 + dx, G - 58 + dy + math.sin(t / 24 + i) * 2)])
        else:
            for i in range(6):
                x = i * 100 + math.sin(t / 50 + i) * 18 - far % 100
                D.polygon(s, mix(top, (130, 230, 230), .16), [(x, 0), (x + 24, 0), (x + 80, G), (x + 34, G)])
            _hills(s, mid, G + 12, 70, (30, 80, 110), 100)
            for i, x in _rep(near, 66, 9, 30):
                c = ((255, 100, 130), (255, 160, 60), (170, 90, 220), (60, 200, 150))[i % 4]
                if i % 2:
                    for k in (-1, 0, 1):
                        D.lines(s, c, False, [(x + k * 5 + math.sin(t / 18 + i + j) * j * 1.2, G - j * 9) for j in range(5 + (i + k) % 3)], 3)
                else:
                    D.line(s, c, (x, G), (x, G - 30), 5)
                    for dx, dy in ((-13, -40), (12, -44), (-6, -52)):
                        D.line(s, c, (x, G - 22), (x + dx, G + dy), 3.5)
                        D.circle(s, shade(c, 1.4), (x + dx, G + dy), 3)
            for i in range(9):
                x, y = (i * 101 + t * (.5 + i % 3 * .25) - cam * .4) % (W + 40) - 20, 40 + i * 37 % 150 + math.sin(t / 20 + i) * 5
                c = ((255, 200, 50), (255, 120, 90), (120, 220, 255))[i % 3]
                D.ellipse(s, c, (x, y, 16, 9))
                D.polygon(s, c, [(x + 2, y + 4.5), (x - 6, y - 1), (x - 6, y + 10)])
                D.circle(s, (20, 20, 30), (x + 12, y + 3.5), 1.2)
            for i in range(20):
                D.circle(s, (200, 244, 255), ((i * 59 - cam * .3) % W, G - (t * .6 + i * 47) % G), 1 + i % 3, .8)

    elif kind in ("factory", "clockwork"):
        def gear_wheel(x, y, r, c, a):
            for k in range(10):
                q = a + k * .628
                D.line(s, c, (x, y), (x + math.cos(q) * (r + 6), y + math.sin(q) * (r + 6)), 6)
            D.circle(s, c, (x, y), r)
            D.circle(s, shade(c, .55), (x, y), r * .6)
            D.circle(s, c, (x, y), r * .22)
        if kind == "factory":
            for i, x in _rep(far, 150, 5, 70):
                D.rect(s, (90, 70, 72), (x, G - 96, 70, 96))
                for k in range(3):
                    D.polygon(s, (90, 70, 72), [(x + k * 23, G - 96), (x + k * 23, G - 114), (x + k * 23 + 23, G - 96)])
                D.rect(s, (70, 54, 58), (x + 76, G - 150, 16, 150))
                D.rect(s, (220, 80, 60), (x + 76, G - 144, 16, 8))
                for k in range(6):
                    u = (t * .4 + k * 17 + i * 11) % 90
                    D.circle(s, mix((196, 180, 176), top, u / 90), (x + 84 + u * .5, G - 154 - u * .6), 5 + u / 10)
                for wy in (G - 80, G - 52):
                    for k in range(4):
                        D.rect(s, (255, 206, 100), (x + 8 + k * 15, wy, 8, 12))
            for i, x in _rep(mid, 210, 3, 60):
                D.rect(s, (56, 56, 66), (x, G - 30, 120, 7))
                for k in range(5):
                    D.rect(s, (200, 150, 50), (x + (t * .7 + k * 26) % 112, G - 44, 13, 13))
                for k in range(7):
                    D.circle(s, (130, 130, 144), (x + 8 + k * 17, G - 20), 5)
                D.line(s, (56, 56, 66), (x + 8, G - 18), (x + 8, G), 4)
                D.line(s, (56, 56, 66), (x + 110, G - 18), (x + 110, G), 4)
        else:
            for i, x in _rep(far, 130, 5, 60):
                gear_wheel(x, 50 + i * 53 % 130, 32 + i % 3 * 10, (112, 78, 42), t / 90 * (1 if i % 2 else -1))
            for i, x in _rep(mid, 100, 6, 40):
                gear_wheel(x, G - 14 - i % 2 * 30, 20, (168, 120, 60), -t / 50 * (1 if i % 2 else -1))
            cx = 240 - far % 60
            D.circle(s, (230, 204, 150), (cx, 80), 46)
            D.circle(s, (120, 80, 40), (cx, 80), 46, 4)
            for k in range(12):
                q = k * .524
                D.line(s, (70, 44, 24), (cx + math.cos(q) * 34, 80 + math.sin(q) * 34), (cx + math.cos(q) * 40, 80 + math.sin(q) * 40), 2)
            D.line(s, (40, 24, 14), (cx, 80), (cx + math.cos(t / 40) * 32, 80 + math.sin(t / 40) * 32), 2)
            D.line(s, (40, 24, 14), (cx, 80), (cx + math.cos(t / 480) * 20, 80 + math.sin(t / 480) * 20), 3.5)

    elif kind in ("temple", "heaven"):
        D.circle(s, (255, 250, 214), (240, 70), 36)
        for k in range(14):
            q = k * .449 + t / 300
            D.line(s, (255, 244, 196), (240 + math.cos(q) * 44, 70 + math.sin(q) * 44), (240 + math.cos(q) * 76, 70 + math.sin(q) * 76), 2)
        for i, x in _rep(far + t * .1, 120, 6, 60):
            _cloud(s, x, 120 + i % 3 * 26, (255, 255, 255), 1.2)
        for i, x in _rep(mid, 170, 4, 70):
            y = 150 + i % 2 * 34 + math.sin(t / 40 + i) * 4
            D.polygon(s, (160, 134, 120), [(x - 40, y), (x + 40, y), (x + 14, y + 30), (x - 6, y + 40), (x - 22, y + 22)])
            D.rect(s, (130, 200, 110) if kind == "temple" else (255, 222, 130), (x - 40, y - 4, 80, 6))
            for k in range(4):
                D.rect(s, (246, 238, 220), (x - 27 + k * 16, y - 36, 6, 32))
            D.polygon(s, (236, 222, 190), [(x - 34, y - 36), (x, y - 58), (x + 34, y - 36)])
            D.line(s, (232, 184, 60), (x - 34, y - 36), (x + 34, y - 36), 3)
        for i, x in _rep(near, 80, 8, 40):
            _cloud(s, x, G - 2, (250, 250, 255), 1.3)

    elif kind == "warp":
        for k in range(14):
            r = (k * 26 + t) % 360
            D.circle(s, mix((255, 0, 200), (0, 220, 255), (k % 7) / 7), (240 - far % 30, 110), r, 1.5)
        for i in range(70):
            q, r = i * 2.4, (i * 17 + t * (2 + i % 3)) % 320
            D.line(s, (255, 190, 255), (240 + math.cos(q) * r, 110 + math.sin(q) * r), (240 + math.cos(q) * (r + 4 + r / 16), 110 + math.sin(q) * (r + 4 + r / 16)), 1)
        for i, x in _rep(mid, 120, 6, 50):
            y = 120 + math.sin(t / 30 + i * 2) * 50
            D.polygon(s, (90, 30, 140), [(x, y - 20), (x + 14, y), (x, y + 20), (x - 14, y)])
            D.polygon(s, (255, 60, 220), [(x, y - 20), (x + 14, y), (x, y + 20), (x - 14, y)], 1.5)

    elif kind == "storm":
        _ridge(s, far, G, 90, (60, 68, 88), 90)
        for i, x in _rep(far + t * .5, 90, 8, 60):
            _cloud(s, x, 22 + i % 3 * 16, (70, 78, 100), 1.7)
        if t % 140 < 9:
            x = 80 + (t // 140 * 137) % 320
            pts = [(x, 30)] + [(x + ((k * 31 + t // 140) % 29) - 14, 30 + k * 28) for k in range(1, 7)]
            D.lines(s, (150, 200, 255), False, pts, 4)
            D.lines(s, (255, 255, 255), False, pts, 1.5)
        for i, x in _rep(near, 90, 7, 40):
            _pine(s, x, G, 50 + i * 13 % 30, (36, 50, 54))
        for i in range(90):
            x, y = (i * 47 - t * 3 - cam * .5) % W, (i * 29 + t * 8) % G
            D.line(s, (170, 200, 240), (x, y), (x - 3, y + 8), .7)

    elif kind == "aurora":
        _stars(s, t, 80, 150)
        for k, c in enumerate(((60, 255, 160), (90, 200, 255), (190, 110, 255))):
            for x in range(-4, W + 8, 7):
                y = 40 + k * 22 + math.sin((x + cam * .1) / 48 + t / 50 + k * 2) * 20
                h = 24 + math.sin(x / 19 + t / 24 + k) * 12
                D.line(s, mix(mix(top, bottom, y / G), c, .55), (x, y), (x + 3, y + h), 3.5)
        _ridge(s, far, G, 110, (30, 52, 84), 100, (180, 220, 240))
        for i, x in _rep(near, 70, 9, 30):
            _pine(s, x, G, 42 + i * 19 % 34, (14, 40, 52), (150, 200, 220))
        for i, x in _rep(mid, 320, 2, 40):
            D.ellipse(s, (220, 236, 250), (x, G - 30, 54, 44))
            D.rect(s, (60, 90, 130), (x + 20, G - 12, 14, 14), radius=6)

    elif kind == "lantern":
        _stars(s, t, 36, 100)
        _ridge(s, far, G - 10, 80, (58, 30, 70), 110)
        for i, x in _rep(mid, 130, 5, 60):
            D.rect(s, (60, 30, 46), (x - 34, G - 44, 68, 44))
            D.polygon(s, (30, 18, 34), [(x - 48, G - 44), (x - 30, G - 62), (x + 30, G - 62), (x + 48, G - 44)])
            for k in (-18, 6):
                D.rect(s, (255, 190, 90), (x + k, G - 30, 13, 18))
        for i in range(22):
            y = G - (t * (.2 + i % 4 * .08) + i * 53) % (G + 20)
            x = (i * 83 - cam * .3 + math.sin(t / 40 + i) * 10) % W
            k = .6 + i % 3 * .25
            D.ellipse(s, (255, 130, 50), (x - 7 * k, y - 9 * k, 14 * k, 18 * k))
            D.ellipse(s, (255, 220, 120), (x - 4 * k, y - 4 * k, 8 * k, 11 * k))
            D.rect(s, (120, 40, 30), (x - 4 * k, y - 10 * k, 8 * k, 2 * k))
        for i, x in _rep(near, 120, 5, 50):
            D.line(s, (40, 20, 30), (x, G), (x, G - 74), 3)
            D.line(s, (40, 20, 30), (x, G - 72), (x + 120, G - 72), 1)
            for k in range(1, 4):
                yy = G - 66 + math.sin(t / 20 + i + k) * 2
                D.ellipse(s, (232, 50, 50), (x + k * 30 - 7, yy, 14, 17))
                D.rect(s, (255, 200, 60), (x + k * 30 - 4, yy - 2, 8, 3))
                D.line(s, (255, 200, 60), (x + k * 30, yy + 17), (x + k * 30, yy + 23), 1)

    elif kind == "isfahan":
        _stars(s, t, 70, 130)
        D.circle(s, (246, 240, 210), (70, 46), 18)
        D.circle(s, top, (79, 41), 16)
        tile, gold = (40, 160, 180), (240, 200, 90)
        for i, x in _rep(mid, 250, 3, 100):
            D.rect(s, (188, 150, 110), (x - 56, G - 70, 112, 70))
            D.rect(s, tile, (x - 58, G - 76, 116, 8))
            D.ellipse(s, tile, (x - 34, G - 134, 68, 66))
            D.polygon(s, tile, [(x - 24, G - 124), (x, G - 152), (x + 24, G - 124)])
            D.rect(s, (188, 150, 110), (x - 34, G - 101, 68, 26))
            D.rect(s, tile, (x - 34, G - 104, 68, 7))
            for k in range(-2, 3):
                D.circle(s, gold, (x + k * 12, G - 118), 2.5, 1)
            D.line(s, gold, (x, G - 152), (x, G - 164), 1.5)
            D.circle(s, gold, (x, G - 165), 2.5)
            for dx in (-78, 78):
                D.rect(s, (188, 150, 110), (x + dx - 6, G - 130, 12, 130))
                D.rect(s, tile, (x + dx - 9, G - 132, 18, 7))
                D.ellipse(s, tile, (x + dx - 6, G - 146, 12, 16))
                for y in range(G - 116, G - 20, 22):
                    D.rect(s, tile, (x + dx - 6, y, 12, 4))
            for k in (-36, 0, 36):
                w = 24 if k == 0 else 18
                D.rect(s, (30, 60, 100), (x + k - w / 2, G - 52, w, 52))
                D.polygon(s, (30, 60, 100), [(x + k - w / 2, G - 52), (x + k, G - 66), (x + k + w / 2, G - 52)])
                D.lines(s, gold, False, [(x + k - w / 2, G), (x + k - w / 2, G - 52), (x + k, G - 66), (x + k + w / 2, G - 52), (x + k + w / 2, G)], 1.2)
        for i, x in _rep(near, 125, 5, 40):
            D.ellipse(s, (20, 70, 66), (x - 8, G - 58, 16, 54))
            D.rect(s, (60, 40, 30), (x - 1.5, G - 8, 3, 8))

    # مه ملایم نزدیک زمین تا سکوها خوانا بمانند
    D.line(s, mix(bottom, soil, .5), (0, GROUND - 1), (W, GROUND - 1), 1)


# ───────────────────────── تم‌های منو ─────────────────────────
# name, ink, accent, button fill, hover fill, panel
THEME_UI = [
    ("Galaxy", (236, 232, 255), (160, 130, 255), (28, 22, 58), (74, 52, 146), (18, 14, 42)),
    ("Japan", (48, 34, 34), (190, 44, 44), (250, 243, 228), (255, 220, 214), (246, 237, 218)),
    ("Neon", (255, 250, 255), (0, 245, 255), (36, 8, 52), (150, 20, 120), (26, 6, 40)),
]


def ui_backdrop(s, th, t):
    if th == 0:  # کهکشان
        s.blit(sky((6, 4, 22), (26, 12, 52)), (0, 0))
        for x, y, r, c in ((90, 200, 90, (48, 20, 84)), (130, 180, 55, (66, 28, 104)), (420, 60, 70, (18, 40, 90)), (395, 80, 40, (28, 60, 120))):
            for k in range(5):
                D.circle(s, mix((14, 8, 36), c, (k + 1) / 5), (x + math.sin(t / 90 + k) * 4, y), r * (1 - k * .17))
        _stars(s, t, 130, H)
        for arm in range(3):  # کهکشان مارپیچی
            for i in range(46):
                q = arm * 2.094 + i * .17 + t / 260
                r = 3 + i * 1.9
                c = mix((255, 230, 255), (90, 80, 220), i / 46)
                D.circle(s, c, (318 + math.cos(q) * r, 138 + math.sin(q) * r * .46), 2.2 - i / 30)
        D.circle(s, (255, 244, 220), (318, 138), 7)
        D.circle(s, (210, 110, 90), (58, 62), 22)
        D.circle(s, (240, 150, 110), (52, 55), 10)
        D.ellipse(s, (240, 214, 170), (24, 52, 68, 19), 1.5)
        u = t % 190
        if u < 40:
            x, y = 480 - u * 9, 20 + u * 3.6
            D.line(s, (150, 180, 255), (x, y), (x + 45, y - 18), 1.5)
            D.circle(s, (255, 255, 255), (x, y), 2)
    elif th == 1:  # ژاپنی ساده
        s.blit(sky((244, 236, 218), (252, 240, 226)), (0, 0))
        for i in range(70):  # بافت کاغذ
            x, y = (i * 131) % W, (i * 71) % H
            D.line(s, (232, 221, 200), (x, y), (x + 7, y + (i % 3 - 1) * 2), .7)
        D.circle(s, (206, 58, 50), (362, 106), 62)
        D.polygon(s, (112, 124, 150), [(180, 232), (306, 126), (336, 126), (480, 232)])
        D.polygon(s, (250, 248, 244), [(276, 151), (306, 126), (336, 126), (372, 154), (352, 148), (336, 160), (318, 146), (300, 158)])
        for k, (c, y) in enumerate((((188, 190, 196), 226), ((150, 156, 162), 240), ((96, 104, 104), 256))):
            pts = [(-10, H)] + [(x, y + math.sin(x / 55 + k * 2) * 9) for x in range(-10, W + 40, 30)] + [(W + 10, H)]
            D.polygon(s, c, pts)
        red = (170, 40, 36)  # دروازه توری
        for x in (404, 448):
            D.rect(s, red, (x, 190, 6, 62))
        D.polygon(s, red, [(388, 184), (470, 184), (466, 193), (392, 193)])
        D.line(s, (44, 30, 30), (386, 182), (472, 182), 4)
        D.rect(s, red, (398, 202, 62, 5))
        for i, x in enumerate((10, 28, 45)):  # بامبو
            sw = math.sin(t / 60 + i) * 3
            D.line(s, (98, 134, 84), (x, H), (x + sw, 96 + i * 30), 5 - i)
            for y in range(120 + i * 30, H, 34):
                D.line(s, (62, 90, 54), (x - 3 + i, y), (x + 3 - i, y), 1.5)
            D.polygon(s, (98, 134, 84), [(x + sw, 100 + i * 30), (x + sw + 24, 90 + i * 30), (x + sw + 8, 104 + i * 30)])
        D.lines(s, (70, 46, 40), False, [(W, 10), (430, 26), (392, 22), (366, 34)], 4)  # شاخه‌ی ساکورا
        D.lines(s, (70, 46, 40), False, [(430, 26), (416, 52), (398, 60)], 2)
        for fx, fy in ((366, 34), (392, 22), (430, 26), (416, 52), (398, 60), (452, 20), (412, 30), (380, 30)):
            for i in range(5):
                D.circle(s, (248, 168, 190), (fx + math.cos(i * 1.256) * 5, fy + math.sin(i * 1.256) * 5), 4)
            D.circle(s, (250, 210, 90), (fx, fy), 2)
        for i in range(28):
            x = (i * 97 - t * (.35 + i % 3 * .15) + math.sin(t / 30 + i) * 14) % W
            y = (i * 59 + t * (.4 + i % 4 * .1)) % H
            D.ellipse(s, (240, 150, 176), (x, y, 5 + math.sin(t / 8 + i) * 2, 3))
    else:  # نئون
        s.blit(sky((16, 2, 40), (150, 24, 110)), (0, 0))
        _stars(s, t, 45, 110, (190, 230, 255))
        for k in range(46):  # خورشید راه‌راه
            y = 88 + k * 2
            half = math.sqrt(max(0, 52 * 52 - (y - 134) ** 2)) if y < 134 + 52 else 0
            if not (y > 130 and (y - t // 6) % 9 < 3):
                D.rect(s, mix((255, 230, 80), (255, 40, 150), k / 46), (240 - half, y, half * 2, 2))
        for i in range(17):
            h = 24 + i * 37 % 44
            x = i * 30 - 8
            if abs(x - 226) > 62:
                D.rect(s, (22, 4, 44), (x, 180 - h, 24, h))
                D.line(s, (255, 40, 180), (x, 180 - h), (x + 24, 180 - h), 1)
                for y in range(184 - h, 176, 9):
                    D.rect(s, (0, 230, 255) if (i + y + t // 40) % 4 == 0 else (90, 40, 120), (x + 5, y, 3, 4))
        D.rect(s, (14, 0, 30), (0, 180, W, 90))
        for x in range(-12, 13):
            D.line(s, (210, 30, 200), (240 + x * 18, 180), (240 + x * 96, H), 1)
        for k in range(7):
            u = ((k * 20 + t * .7) % 140) / 140
            D.line(s, (0, 220, 255), (0, 180 + u * u * 90), (W, 180 + u * u * 90), 1)
        for x, d in ((34, 1), (446, -1)):  # نخل
            D.lines(s, (10, 0, 22), False, [(x, H), (x + d * 5, 190), (x + d * 13, 126)], 6)
            for dx, dy in ((-36, 14), (-26, -12), (2, -22), (30, -10), (36, 18)):
                D.polygon(s, (10, 0, 22), [(x + d * 13, 126), (x + d * 13 + dx * .6, 118 + dy * .4), (x + d * 13 + dx, 126 + dy)])


# ───────────────────────── اسکیل‌ها ─────────────────────────
ELEMENTS = {
    "fire": (255, 110, 40), "ice": (130, 220, 255), "volt": (255, 232, 70), "poison": (130, 230, 60),
    "void": (180, 90, 255), "holy": (255, 236, 160), "blood": (235, 40, 70), "wind": (150, 255, 210), "steel": (210, 222, 240),
}
ELEMENT_INFO = {
    "fire": "Burn", "ice": "Slow", "volt": "Stun", "poison": "Poison", "void": "Pull",
    "holy": "Heal on hit", "blood": "Lifesteal", "wind": "Knockback", "steel": "+25% damage",
}
# برای هر سلاح: (اسکیل ۱، اسکیل ۲، اولتیمیت) به صورت (اسم، نوع، عنصر) - هیچ ترکیب «نوع+عنصر» تکراری نیست
_SKILL_TEXT = """
Pistol|Quick Fan,fan,steel|Field Medic,heal,holy|Bullet Judgment,judgment,steel
SMG|Spray Ring,nova,fire|Adrenaline,rage,blood|Lead Storm,meteor,steel
Shotgun|Buckshot Wall,wall,fire|Recoil Leap,blink,wind|Hellfire Barrage,meteor,fire
Rifle|Piercing Line,beam,steel|Proximity Mines,mines,fire|Air Strike,army,steel
Sniper|Frozen Moment,freeze,ice|Spotter Drone,drone,steel|Deadeye Cannon,megabeam,steel
Triple|Trident Fan,fan,poison|Triad Orbit,orbit,wind|Triple Nova,supernova,poison
Rocket|Carpet Bombs,rain,fire|Blast Shield,shield,fire|Doomsday Comet,bigsword,fire
Plasma|Plasma Ring,nova,void|Arc Field,field,volt|Fusion Beam,megabeam,void
Dragon|Dragon Breath,trail,fire|Scale Armor,shield,blood|Wyrm Ascension,dragon,fire
Starfall|Stardust,rain,holy|Comet Swarm,swarm,holy|Cosmic Rain,meteor,holy
Revolver|Six Shooter,swarm,steel|Outlaw Roll,blink,steel|High Noon,timeslash,fire
Uzi|Twin Spray,fan,volt|Sugar Rush,rage,volt|Bullet Hurricane,army,volt
Crossbow|Arrow Rain,rain,steel|Toxic Bolts,cloud,poison|Hunter's Moon,meteor,wind
DoubleBarrel|Thunder Clap,wave,volt|Iron Hide,shield,steel|Twin Cataclysm,supernova,fire
Burst|Burst Turret,turret,steel|Tri Volley,swarm,wind|Pulse Judgment,judgment,volt
Flamer|Wall of Flame,trail,blood|Fire Tornado,tornado,fire|Inferno Tide,tsunami,fire
Laser|Laser Sweep,beam,blood|Mirror Drone,drone,holy|Orbital Ray,megabeam,blood
Minigun|Sentry Gun,turret,fire|Overheat,rage,fire|Iron Legion,army,fire
Frost|Ice Spikes,pillar,ice|Frost Armor,shield,ice|Absolute Zero,blizzard,ice
Grenade|Cluster Mines,mines,poison|Gas Cloud,cloud,fire|Bio Hazard,tsunami,poison
Tesla|Chain Lightning,chain,volt|Static Field,field,steel|Thunder Throne,judgment,holy
Railgun|Rail Lance,beam,ice|Magnet Pulse,wave,steel|Planet Piercer,megabeam,ice
Vortex|Mini Singularity,field,void|Warp Step,blink,void|Event Horizon,blackhole,void
Inferno|Eruption,pillar,fire|Phoenix Heart,heal,fire|Armageddon,dragon,blood
Galaxy|Star Orbit,orbit,holy|Nebula Cloud,cloud,void|Big Bang,supernova,void
Dagger|Shadow Step,dash,void|Knife Ring,nova,steel|Thousand Cuts,timeslash,steel
Hatchet|Throwing Axe,boomerang,steel|War Cry,rage,wind|Woodsman's Fury,blades,wind
Shortsword|Lunge,dash,steel|Guardian Stance,shield,holy|Sword Rain,blades,steel
Machete|Jungle Cleave,wave,poison|Vine Trap,field,poison|Green Tempest,tsunami,wind
Cleaver|Butcher Slam,pillar,blood|Gory Feast,heal,blood|Slaughterhouse,blades,blood
Katana|Iaido Slash,dash,wind|Petal Blades,orbit,blood|Final Cherry,timeslash,blood
BattleAxe|Ground Splitter,pillar,steel|Rolling Axe,saw,steel|Ragnarok,bigsword,steel
Kunai|Kunai Fan,fan,void|Smoke Bomb,cloud,steel|Shadow Legion,army,void
Rapier|Flurry Thrust,dash,holy|Riposte Orbit,orbit,steel|Royal Execution,judgment,blood
Sabre|Crescent Wave,wave,wind|Cavalry Charge,dash,fire|Gale Regiment,blades,holy
Claymore|Highland Sweep,wave,holy|Stone Wall,wall,steel|Titan's Verdict,bigsword,wind
TwinFang|Fang Boomerang,boomerang,poison|Serpent Swarm,swarm,poison|Hydra Rising,dragon,poison
WarAxe|Blood Saw,saw,blood|Berserk,rage,steel|Crimson Moon,supernova,blood
Scimitar|Sand Tornado,tornado,wind|Mirage,blink,holy|Desert Sandstorm,blizzard,wind
MoonKnife|Moon Boomerang,boomerang,void|Lunar Blessing,heal,void|Eclipse,blackhole,blood
FrostBlade|Ice Wall,wall,ice|Winter Ring,nova,ice|Glacier Fall,bigsword,ice
FlameAxe|Flame Saw,saw,fire|Ember Orbit,orbit,fire|Volcano Heart,tsunami,blood
ThunderSword|Storm Dash,dash,volt|Lightning Chain,chain,holy|Mjolnir Call,judgment,ice
VenomDagger|Poison Trail,trail,poison|Viper Chain,chain,poison|Plague Night,blizzard,poison
CrystalSaber|Crystal Shards,swarm,ice|Prism Beam,beam,holy|Diamond Storm,blades,ice
DragonSlayer|Slayer Wave,wave,fire|Dragon Blood,heal,wind|Dragonfall,dragon,steel
Excalibur|Holy Lance,beam,fire|Sacred Ground,field,holy|Sword of Kings,bigsword,holy
VoidScythe|Soul Reap,boomerang,blood|Dark Tornado,tornado,void|Abyss Gate,blackhole,poison
SunBreaker|Solar Flare,nova,holy|Sun Pillars,pillar,holy|Supernova Hammer,supernova,holy
GodCleaver|Heaven Rift,wave,void|Divine Aegis,shield,volt|Judgment Day,timeslash,holy
"""
WEAPON_SKILLS = {}
for _line in _SKILL_TEXT.strip().splitlines():
    _parts = _line.split("|")
    WEAPON_SKILLS[_parts[0]] = tuple(tuple(p.split(",")) for p in _parts[1:])

SKILL_CD = {"heal": 900, "shield": 900, "rage": 900, "freeze": 960, "turret": 840, "drone": 840, "blink": 360, "dash": 360}
SKILL_COST = (25, 35, 60)


def skills(name):
    return tuple(s[0] for s in WEAPON_SKILLS[name])


def skill_cooldown(gun, k):
    return 1200 if k == 2 else SKILL_CD.get(WEAPON_SKILLS[gun][k][1], (540, 660)[k])


class SkillSystem:
    """منطق و رسم اسکیل‌ها؛ بخشی از Game"""

    def init_skills(self):
        self.effects, self.shield, self.rage, self.shake_fx = [], 0, 0, 0

    def on_screen(self, reach=270):
        return [e for e in self.enemies if abs(e.x + e.w / 2 - self.p.x) < reach]

    def nearest(self, x, y, reach=260):
        near = [e for e in self.enemies if math.hypot(e.x - x, e.y - y) < reach]
        return min(near, key=lambda e: math.hypot(e.x - x, e.y - y)) if near else None

    def hit(self, e, dmg, elem, pct=0):
        """ضربه‌ی عنصری؛ pct درصدی از حداکثر جان دشمن است تا اسکیل‌ها در مرحله‌های بالا ضعیف نشوند"""
        if e not in self.enemies:
            return
        dmg += e.maxhp * pct * (.35 if e.kind == "boss" else 1)
        if elem == "steel":
            dmg *= 1.25
        elif elem == "fire":
            e.burn, e.burn_dmg = 180, max(e.burn_dmg if e.burn > 0 else 0, dmg * .12)
        elif elem == "poison":
            e.burn, e.burn_dmg = 300, max(e.burn_dmg if e.burn > 0 else 0, dmg * .1)
        elif elem == "ice":
            e.slow = 180
        elif elem == "volt" and e.kind != "boss":
            e.stun = max(e.stun, 45)
        elif elem == "blood":
            self.hp = min(self.maxhp, self.hp + 1.5)
        elif elem == "holy":
            self.hp = min(self.maxhp, self.hp + 1)
        elif elem == "wind" and e.kind != "boss":
            e.x = max(0, min(self.width - e.w, e.x + (26 if e.x > self.p.x else -26)))
        elif elem == "void" and e.kind != "boss":
            e.x += max(-22, min(22, self.p.x + self.face * 80 - e.x))
        self.damage(e, dmg)

    def area(self, x, y, r, dmg, elem, pct=0):
        for e in self.enemies[:]:
            if math.hypot(e.x + e.w / 2 - x, e.y + e.h / 2 - y) < r + e.w / 2:
                self.hit(e, dmg, elem, pct)

    def clear_bullets(self, x, y, r):
        self.shots = [b for b in self.shots if not (b["foe"] and math.hypot(b["x"] - x, b["y"] - y) < r)]

    def bolt(self, x, y, a, v, dmg, elem, pct=.03, homing=False, life=75):
        self.shots.append(dict(x=x, y=y, vx=math.cos(a) * v, vy=math.sin(a) * v, dmg=dmg, color=ELEMENTS[elem],
                               special="homing" if homing else "pierce", foe=False, life=life, g=0, hit=[], elem=elem, pct=pct))

    def add_effect(self, kind, elem, life, **kw):
        self.effects.append(dict(kind=kind, elem=elem, t=0, life=life, **kw))

    def skill(self, k, target):
        gun = S["gun"]
        cost = SKILL_COST[k]
        if self.cool[k] > 0 or self.stam < cost or self.state != "play" or self.cut > 0:
            return
        self.stam -= cost
        self.cool[k] = skill_cooldown(gun, k)
        name, kind, elem = WEAPON_SKILLS[gun][k]
        power = (30 + GUNS[gun][0] * 12) * (1 + .05 * S["dmg"] + bonus("dmg")) * wmult(gun) * (1 + .06 * (refine_of(gun) - 1))
        if k == 2:
            self.cut, self.pending = 75, (name, kind, elem, power)
            self.inv = 110
        else:
            self.cast(kind, elem, power, target)
            self.note = f"{name}  ({ELEMENT_INFO[elem]})"
            self.note_time = 100

    def cast(self, kind, elem, power, target):
        p = self.p
        x, y = p.x + 5, p.y + 9
        aim = math.atan2(target[1] - y, target[0] - x)
        d = 1 if target[0] >= x else -1
        self.face = d
        color = ELEMENTS[elem]
        self.burst(x, y, color, 24)
        if kind == "nova":
            for i in range(18):
                self.bolt(x, y, i * math.tau / 18, 6, power * .6, elem)
        elif kind == "fan":
            for i in range(-4, 5):
                self.bolt(x, y, aim + i * .09, 9, power * .55, elem)
        elif kind == "swarm":
            for i in range(10):
                self.bolt(x, y - 6, aim + (i - 4.5) * .5, 4.5, power * .55, elem, .035, True, 120)
        elif kind == "rain":
            self.add_effect("rain", elem, 90, x=target[0], power=power)
        elif kind == "wall":
            self.add_effect("wall", elem, 260, x=x + d * 46, power=power)
        elif kind == "orbit":
            self.add_effect("orbit", elem, 420, power=power)
        elif kind == "chain":
            done, px, py = [], x, y
            for _ in range(7):
                left = [e for e in self.enemies if e not in done and math.hypot(e.x - px, e.y - py) < (250 if not done else 130)]
                if not left:
                    break
                e = min(left, key=lambda e: math.hypot(e.x - px, e.y - py))
                nx, ny = e.x + e.w / 2, e.y + e.h / 2
                self.add_effect("zap", elem, 18, a=(px, py), b=(nx, ny))
                done.append(e)
                px, py = nx, ny
                self.hit(e, power * 1.1, elem, .08)
            if not done:
                self.add_effect("zap", elem, 18, a=(x, y), b=(x + math.cos(aim) * 160, y + math.sin(aim) * 160))
        elif kind == "field":
            self.add_effect("field", elem, 300, x=target[0], y=min(target[1], GROUND - 12), power=power)
        elif kind == "freeze":
            self.freeze = 180
            for e in self.on_screen():
                self.hit(e, power * .8, elem, .05)
            self.add_effect("flash", elem, 25)
        elif kind == "heal":
            self.hp = min(self.maxhp, self.hp + self.maxhp * .3)
            self.area(x, y, 75, power * .8, elem, .05)
            self.add_effect("ring", elem, 40, x=x, y=y, r=75)
        elif kind == "shield":
            self.shield = 300
        elif kind == "rage":
            self.rage = 360
        elif kind == "dash":
            x0 = p.x
            for _ in range(7):
                p.x = max(0, min(self.width - p.w, p.x + d * 17))
                self.area(p.x + 5, y, 28, power * .5, elem, .025)
                self.clear_bullets(p.x + 5, y, 30)
            self.inv = 45
            self.add_effect("slash", elem, 22, a=(x0 + 5, y), b=(p.x + 5, y))
        elif kind == "blink":
            old = (x, y)
            p.x = max(0, min(self.width - p.w, target[0] - 5))
            p.y = max(0, min(GROUND - p.h, target[1] - 9))
            p.vy = 0
            self.inv = 60
            for pos in (old, (p.x + 5, p.y + 9)):
                self.area(pos[0], pos[1], 55, power * .9, elem, .06)
                self.add_effect("ring", elem, 30, x=pos[0], y=pos[1], r=55)
        elif kind == "wave":
            for dd in (-1, 1):
                self.add_effect("wave", elem, 55, x=x, d=dd, power=power, seen=[])
        elif kind == "boomerang":
            self.add_effect("boomerang", elem, 100, x=x, y=y, vx=math.cos(aim) * 7.5, vy=math.sin(aim) * 7.5, power=power)
        elif kind == "turret":
            self.add_effect("turret", elem, 480, x=x + d * 24, y=p.y + p.h, power=power)
        elif kind == "drone":
            self.add_effect("drone", elem, 540, x=x, y=y - 34, power=power)
        elif kind == "cloud":
            self.add_effect("cloud", elem, 240, x=x + d * 40, y=GROUND - 30, d=d, power=power)
        elif kind == "trail":
            self.add_effect("trail", elem, 240, spots=[], power=power)
        elif kind == "beam":
            self.add_effect("beam", elem, 32, a=aim, power=power, seen=[])
        elif kind == "mines":
            for i in range(5):
                self.add_effect("mine", elem, 600, x=max(8, min(self.width - 8, x + d * (30 + i * 34))), power=power)
        elif kind == "tornado":
            self.add_effect("tornado", elem, 170, x=x + d * 20, d=d, power=power)
        elif kind == "saw":
            self.add_effect("saw", elem, 140, x=x, d=d, power=power)
        elif kind == "pillar":
            for i in range(6):
                self.add_effect("pillar", elem, 36 + i * 8, x=x + d * (34 + i * 34), delay=i * 8, power=power)

    def cast_ultimate(self):
        name, kind, elem, power = self.pending
        self.shake = 30
        self.inv = 180
        self.shots = [b for b in self.shots if not b["foe"]]
        self.add_effect("ult", elem, 140, style=kind, power=power, x=self.p.x + 5, d=self.face)
        self.add_effect("flash", elem, 30)

    def update_effects(self):
        p = self.p
        self.shield -= 1
        self.rage -= 1
        if self.rage > 0 and self.tick % 3 == 0:
            self.burst(p.x + 5, p.y + 12, (255, 80, 40), 1)
        if self.shield > 0:
            self.clear_bullets(p.x + 5, p.y + 9, 26)
            if self.tick % 20 == 0:
                gun = S["gun"]
                elem = next((s[2] for s in WEAPON_SKILLS[gun] if s[1] == "shield"), "steel")
                self.area(p.x + 5, p.y + 9, 24, 20 + GUNS[gun][0] * 8, elem, .03)
        for e in self.enemies[:]:
            e.stun -= 1
            e.slow -= 1
            e.burn -= 1
            if e.burn > 0 and e.burn % 30 == 0:
                self.damage(e, e.burn_dmg, False)
        for f in self.effects[:]:
            f["t"] += 1
            t, kind, el = f["t"], f["kind"], f["elem"]
            pw = f.get("power", 0)
            if kind == "rain" and t % 5 == 0 and t < 75:
                self.shots.append(dict(x=f["x"] + random.randint(-75, 75), y=0, vx=random.uniform(-.5, .5), vy=7, dmg=pw * .7,
                                       color=ELEMENTS[el], special="boom", foe=False, life=80, g=0, hit=[], elem=el, pct=.04))
            elif kind == "wall":
                self.clear_bullets(f["x"], GROUND - 30, 30)
                for e in self.enemies[:]:
                    if abs(e.x + e.w / 2 - f["x"]) < e.w / 2 + 9 and e.y + e.h > GROUND - 75:
                        if e.kind != "boss":
                            e.x = f["x"] + (10 if e.x + e.w / 2 > f["x"] else -10 - e.w)
                        if t % 20 == 0:
                            self.hit(e, pw * .4, el, .025)
            elif kind == "orbit":
                for i in range(3):
                    a = t / 11 + i * math.tau / 3
                    ox, oy = p.x + 5 + math.cos(a) * 36, p.y + 9 + math.sin(a) * 26
                    self.clear_bullets(ox, oy, 11)
                    if t % 12 == 0:
                        self.area(ox, oy, 14, pw * .45, el, .025)
            elif kind == "field" and t % 25 == 1:
                self.area(f["x"], f["y"], 56, pw * .35, el, .025)
            elif kind == "cloud":
                f["x"] += f["d"] * .6
                if t % 25 == 1:
                    self.area(f["x"], f["y"], 44, pw * .35, el, .025)
            elif kind == "trail":
                if t % 7 == 0 and t < 180:
                    f["spots"].append(p.x + 5)
                if t % 24 == 0:
                    for sx in f["spots"]:
                        self.area(sx, GROUND - 10, 14, pw * .25, el, .012)
            elif kind == "boomerang":
                if t > 30:
                    a = math.atan2(p.y + 9 - f["y"], p.x + 5 - f["x"])
                    f["vx"] = f["vx"] * .88 + math.cos(a) * 1.1
                    f["vy"] = f["vy"] * .88 + math.sin(a) * 1.1
                    if math.hypot(p.x + 5 - f["x"], p.y + 9 - f["y"]) < 12:
                        f["life"] = t
                f["x"] += f["vx"]
                f["y"] += f["vy"]
                self.clear_bullets(f["x"], f["y"], 16)
                if t % 8 == 0:
                    self.area(f["x"], f["y"], 17, pw * .7, el, .035)
            elif kind == "turret" and t % 24 == 0:
                e = self.nearest(f["x"], f["y"] - 12)
                if e:
                    self.bolt(f["x"], f["y"] - 13, math.atan2(e.y + e.h / 2 - f["y"] + 13, e.x + e.w / 2 - f["x"]), 9, pw * .45, el, .02)
            elif kind == "drone":
                f["x"] += (p.x + 5 - p.w * self.face - f["x"]) * .08
                f["y"] += (p.y - 26 + math.sin(t / 14) * 5 - f["y"]) * .12
                if t % 30 == 0:
                    e = self.nearest(f["x"], f["y"])
                    if e:
                        self.add_effect("zap", el, 8, a=(f["x"], f["y"]), b=(e.x + e.w / 2, e.y + e.h / 2))
                        self.hit(e, pw * .45, el, .02)
            elif kind == "mine":
                if t > 30 and any(abs(e.x + e.w / 2 - f["x"]) < e.w / 2 + 10 and e.y + e.h > GROUND - 40 for e in self.enemies):
                    self.area(f["x"], GROUND - 12, 46, pw * 1.3, el, .09)
                    self.add_effect("ring", el, 24, x=f["x"], y=GROUND - 10, r=46)
                    f["life"] = t
            elif kind == "tornado":
                f["x"] += f["d"] * 1.7
                self.clear_bullets(f["x"], GROUND - 40, 34)
                for e in self.enemies[:]:
                    if abs(e.x - f["x"]) < 34:
                        if e.kind != "boss":
                            e.x += (f["x"] - e.x) * .3
                            e.vy = -1.5
                        if t % 14 == 0:
                            self.hit(e, pw * .4, el, .025)
            elif kind == "saw":
                f["x"] += f["d"] * 3.4
                if t % 6 == 0:
                    self.area(f["x"], GROUND - 14, 18, pw * .7, el, .035)
            elif kind == "pillar" and t == f["delay"] + 8:
                for e in self.enemies[:]:
                    if abs(e.x + e.w / 2 - f["x"]) < e.w / 2 + 14 and e.y > GROUND - 130:
                        self.hit(e, pw * 1.2, el, .09)
            elif kind == "wave":
                f["x"] += f["d"] * 6
                for e in self.enemies[:]:
                    if e not in f["seen"] and abs(e.x + e.w / 2 - f["x"]) < 12 + e.w / 2 and e.y + e.h > GROUND - 70:
                        f["seen"].append(e)
                        self.hit(e, pw * 1.3, el, .09)
                self.clear_bullets(f["x"], GROUND - 30, 30)
            elif kind == "beam":
                x, y = p.x + 5, p.y + 9
                dx, dy = math.cos(f["a"]), math.sin(f["a"])
                for e in self.enemies[:]:
                    ex, ey = e.x + e.w / 2 - x, e.y + e.h / 2 - y
                    if e not in f["seen"] and ex * dx + ey * dy > 0 and abs(ex * dy - ey * dx) < 9 + e.w / 2:
                        f["seen"].append(e)
                        self.hit(e, pw * 1.5, el, .11)
            elif kind == "ult":
                # اولتیمیت: ۸ موج پیاپی و یک ضربه‌ی پایانی روی همه‌ی دشمن‌های نزدیک
                if f["style"] == "blackhole":
                    for e in self.on_screen(330):
                        if e.kind != "boss":
                            e.x += (f["x"] + f["d"] * 80 - e.x) * .07
                            e.y += (110 - e.y) * .07
                            e.vy = 0
                if t % 12 == 0 and t <= 96:
                    self.shake = 7
                    for e in self.on_screen(330):
                        self.hit(e, pw * .45, el, .04)
                if t == 112:
                    self.shake = 24
                    for e in self.on_screen(330):
                        self.hit(e, pw * 3, el, .2)
                    self.shots = [b for b in self.shots if not b["foe"]]
                    self.add_effect("flash", el, 20)
                self.inv = max(self.inv, 30)
            if f["t"] >= f["life"] and f in self.effects:
                self.effects.remove(f)

    def draw_effects(self, s, cam):
        p, T = self.p, self.tick
        px, py = p.x + 5 - cam, p.y + 9
        W_ = (255, 255, 255)
        if self.shield > 0 and (self.shield > 60 or self.shield % 8 < 4):
            c = (150, 210, 255)
            D.circle(s, c, (px, py - 3), 23 + math.sin(T / 6), 1.5)
            for i in range(6):
                a = T / 20 + i * math.tau / 6
                D.circle(s, W_, (px + math.cos(a) * 23, py - 3 + math.sin(a) * 23), 2)
        for f in self.effects:
            kind, t, el = f["kind"], f["t"], f["elem"]
            c, light = ELEMENTS[el], shade(ELEMENTS[el], 1.55)
            x = f.get("x", 0) - cam
            if kind == "wall":
                grow = min(1, t / 12, (f["life"] - t) / 20)
                for i in range(5):
                    h = (50 + math.sin(t / 5 + i * 1.7) * 9) * grow
                    D.polygon(s, c if i % 2 else light, [(x - 12 + i * 5, GROUND), (x - 9 + i * 5, GROUND - h), (x - 5 + i * 5, GROUND)])
            elif kind == "orbit":
                for i in range(3):
                    a = t / 11 + i * math.tau / 3
                    ox, oy = px + math.cos(a) * 36, py + math.sin(a) * 26
                    q = a * 3
                    D.polygon(s, c, [(ox + math.cos(q + k * math.pi / 2) * (10 if k % 2 == 0 else 3), oy + math.sin(q + k * math.pi / 2) * (10 if k % 2 == 0 else 3)) for k in range(4)])
                    D.circle(s, W_, (ox, oy), 2.5)
            elif kind == "field":
                y = f["y"]
                D.circle(s, c, (x, y), 56 * min(1, t / 14), 2)
                D.circle(s, light, (x, y), 38 + math.sin(t / 5) * 6, 1)
                for i in range(12):
                    a, r = i * .524 - t / 24, 18 + (i * 13 + t) % 38
                    D.circle(s, light, (x + math.cos(a) * r, y + math.sin(a) * r), 2)
            elif kind == "cloud":
                for i in range(9):
                    a = i * .7 + t / 30
                    D.circle(s, c if i % 2 else shade(c, .65), (x + math.cos(a) * 26, f["y"] + math.sin(a * 1.7) * 13), 11 + math.sin(t / 8 + i) * 3, 2.5)
            elif kind == "trail":
                for i, sx in enumerate(f["spots"]):
                    h = 10 + math.sin(t / 4 + i) * 4
                    D.polygon(s, c, [(sx - cam - 5, GROUND), (sx - cam, GROUND - h), (sx - cam + 5, GROUND)])
                    D.polygon(s, light, [(sx - cam - 2, GROUND), (sx - cam, GROUND - h * .55), (sx - cam + 2, GROUND)])
            elif kind == "boomerang":
                a = t * .5
                for k in (0, math.pi):
                    D.polygon(s, c, [(x, f["y"]), (x + math.cos(a + k) * 15, f["y"] + math.sin(a + k) * 15), (x + math.cos(a + k + .8) * 8, f["y"] + math.sin(a + k + .8) * 8)])
                D.circle(s, light, (x, f["y"]), 16, 1)
            elif kind == "turret":
                y = f["y"]
                D.line(s, (90, 90, 105), (x - 7, y), (x, y - 9), 2)
                D.line(s, (90, 90, 105), (x + 7, y), (x, y - 9), 2)
                D.rect(s, (110, 116, 134), (x - 7, y - 18, 14, 10), radius=3)
                D.rect(s, (50, 52, 66), (x + 4, y - 15, 10, 4))
                D.circle(s, c, (x - 2, y - 13), 3)
            elif kind == "drone":
                y = f["y"]
                D.ellipse(s, (130, 140, 160), (x - 8, y - 4, 16, 9))
                D.circle(s, c, (x, y + 1), 3)
                for dd in (-1, 1):
                    D.line(s, W_, (x + dd * 9 - 5 * math.cos(t), y - 6), (x + dd * 9 + 5 * math.cos(t), y - 6), 1)
            elif kind == "mine":
                D.ellipse(s, (60, 60, 74), (x - 7, GROUND - 6, 14, 6))
                D.circle(s, c if t // 10 % 2 else W_, (x, GROUND - 6), 2.5)
            elif kind == "tornado":
                for i in range(10):
                    w = 9 + i * 5.5
                    D.ellipse(s, c if i % 2 else light, (x - w / 2 + math.sin(t / 3 + i) * 5, GROUND - 8 - i * 8, w, 7), 1.5)
            elif kind == "saw":
                for i in range(10):
                    a = t / 2 * f["d"] + i * .628
                    D.polygon(s, c, [(x + math.cos(a) * 10, GROUND - 14 + math.sin(a) * 10), (x + math.cos(a + .25) * 18, GROUND - 14 + math.sin(a + .25) * 18), (x + math.cos(a + .6) * 10, GROUND - 14 + math.sin(a + .6) * 10)])
                D.circle(s, light, (x, GROUND - 14), 11)
                D.circle(s, c, (x, GROUND - 14), 4)
            elif kind == "pillar" and t > f["delay"]:
                u = t - f["delay"]
                h = min(1, u / 8) * 96
                w = max(2, 18 - u / 2)
                D.polygon(s, c, [(x - w, GROUND), (x - w * .5, GROUND - h * .8), (x, GROUND - h), (x + w * .5, GROUND - h * .7), (x + w, GROUND)])
                D.polygon(s, light, [(x - w * .4, GROUND), (x, GROUND - h * .75), (x + w * .4, GROUND)])
            elif kind == "wave":
                d = f["d"]
                for i in range(3):
                    xx = x - d * i * 9
                    D.polygon(s, c if i else light, [(xx - d * 14, GROUND), (xx, GROUND - 52 + i * 12), (xx + d * 12, GROUND - 20), (xx + d * 7, GROUND)])
            elif kind == "beam":
                w = max(1, 13 * math.sin(math.pi * t / f["life"]))
                end = (px + math.cos(f["a"]) * 520, py + math.sin(f["a"]) * 520)
                D.line(s, c, (px, py), end, w)
                D.line(s, W_, (px, py), end, w * .4)
                D.circle(s, light, (px, py), w)
            elif kind == "zap":
                (ax, ay), (bx, by) = f["a"], f["b"]
                pts = [(ax - cam, ay)] + [(ax - cam + (bx - ax) * i / 6 + random.uniform(-6, 6), ay + (by - ay) * i / 6 + random.uniform(-6, 6)) for i in range(1, 6)] + [(bx - cam, by)]
                D.lines(s, c, False, pts, 3)
                D.lines(s, W_, False, pts, 1)
            elif kind == "slash":
                (ax, ay), (bx, by) = f["a"], f["b"]
                w = max(0, 12 - t / 2)
                D.polygon(s, c, [(ax - cam, ay), ((ax + bx) / 2 - cam, ay - w), (bx - cam, by), ((ax + bx) / 2 - cam, ay + w)])
                D.line(s, W_, (ax - cam, ay), (bx - cam, by), 1.5)
            elif kind == "ring":
                u = t / f["life"]
                D.circle(s, c, (x, f["y"]), f["r"] * u, max(1, 6 * (1 - u)))
                D.circle(s, light, (x, f["y"]), f["r"] * u * .65, 1)
            elif kind == "flash":
                veil = pygame.Surface((W * SS, H * SS))
                veil.fill(light)
                veil.set_alpha(int(150 * (1 - t / f["life"])))
                s.blit(veil, (0, 0))
            elif kind == "ult":
                self.draw_ultimate(s, cam, f, c, light)

    def draw_ultimate(self, s, cam, f, c, light):
        t, style = f["t"], f["style"]
        x = f["x"] - cam
        WH = (255, 255, 255)
        dark = shade(c, .4)
        final = t >= 112
        u = t - 112
        for i in range(26):  # ذرات انرژی
            D.circle(s, light, ((i * 97 + t * 3) % W, H - (i * 53 + t * (3 + i % 4)) % H), 1.5)

        def star(cx, cy, r1, r2, n, rot, col, width=0):
            D.polygon(s, col, [(cx + math.cos(rot + i * math.pi / n) * (r1 if i % 2 == 0 else r2),
                                cy + math.sin(rot + i * math.pi / n) * (r1 if i % 2 == 0 else r2)) for i in range(n * 2)], width)

        def sword(cx, tip, ln, w):
            D.polygon(s, c, [(cx - w, tip - ln), (cx - w, tip - w * 2), (cx, tip), (cx + w, tip - w * 2), (cx + w, tip - ln)])
            D.polygon(s, WH, [(cx - w * .25, tip - ln), (cx, tip - w), (cx + w * .25, tip - ln)])
            D.rect(s, GOLD, (cx - w * 2.6, tip - ln - w * .7, w * 5.2, w * .7))
            D.rect(s, dark, (cx - w * .35, tip - ln - w * 3, w * .7, w * 2.4))
            D.circle(s, GOLD, (cx, tip - ln - w * 3), w * .6)

        if style == "meteor":
            for i in range(14):
                p = ((t * 1.6 + i * 37) % 80) / 80
                mx, my = (i * 83) % W + 110 * (1 - p), -20 + p * (GROUND + 20)
                for k in range(6):
                    D.circle(s, mix(c, dark, k / 6), (mx + k * 7, my - k * 11), 11 - k * 1.5)
                D.circle(s, light, (mx, my), 6)
                if p > .9:
                    D.circle(s, light, (mx, GROUND), (p - .9) * 500, 3)
        elif style == "blackhole":
            hx, hy = x + f["d"] * 80, 110
            r = min(46, t) if t < 112 else max(0, 46 - u * 3)
            for i in range(70):
                q = i * 1.7 - t / 7
                rr = (i * 23 - t * 3) % 200 + r
                D.line(s, c if i % 2 else light, (hx + math.cos(q) * rr, hy + math.sin(q) * rr * .6), (hx + math.cos(q + .2) * (rr - 9), hy + math.sin(q + .2) * (rr - 9) * .6), 2)
            for k in range(4):
                D.ellipse(s, mix(c, WH, k / 5), (hx - r * (2 - k * .2), hy - r * (.55 - k * .08), r * (4 - k * .4), r * (1.1 - k * .16)), 2)
            D.circle(s, c, (hx, hy), r + 3)
            D.circle(s, (6, 0, 14), (hx, hy), r)
        elif style == "blades":
            for i in range(18):
                p = ((t * 2.2 + i * 29) % 60) / 60
                sword((i * 71 + 20) % W, p * (GROUND + 12), 36, 4)
            if t > 80:
                sword(x + f["d"] * 70, min(GROUND, (t - 80) * 9), 140, 13)
        elif style == "megabeam":
            w = min(52, t * 1.2) if t < 112 else max(0, 70 - u * 2.5)
            y = 172
            ox = x + f["d"] * 14
            end = ox + f["d"] * 620
            for k, col in ((1.0, dark), (.72, c), (.45, light), (.2, WH)):
                D.line(s, col, (ox, y), (end, y), w * k + math.sin(t / 2) * 3)
                D.circle(s, col, (ox, y), (w * k) * .7)
            for i in range(10):
                xx = ox + f["d"] * ((t * 14 + i * 57) % 560)
                D.ellipse(s, light, (xx - 4, y - w * .75, 8, w * 1.5), 1.5)
        elif style == "judgment":
            D.ellipse(s, dark, (-40, -26, W + 80, 66))
            for i in range(9):
                D.circle(s, shade(c, .55), (i * 62 + math.sin(t / 8 + i) * 8, 18), 25)
            for i in range(5):
                if (t + i * 7) % 22 < 9 or final:
                    bx = (i * 103 + (t // 22) * 67) % W
                    pts = [(bx + random.uniform(-12, 12), 30 + k * (GROUND - 30) / 6) for k in range(7)]
                    D.lines(s, c, False, pts, 8)
                    D.lines(s, WH, False, pts, 2.5)
                    D.circle(s, light, pts[-1], 14, 3)
        elif style == "blizzard":
            for i in range(110):
                q = (i * 37 + t * 9) % (W + 80) - 40
                y = (i * 29 + math.sin(t / 7 + i) * 14 + t) % H
                D.line(s, c if i % 2 else light, (q, y), (q - 14 - i % 4 * 4, y - 3), 1.5)
            for i in range(9):
                p = min(1, max(0, (t - i * 9) / 16))
                bx, h = i * 58 + 14, p * (50 + i * 23 % 60)
                D.polygon(s, c, [(bx - 17, GROUND), (bx, GROUND - h), (bx + 17, GROUND)])
                D.polygon(s, light, [(bx - 6, GROUND), (bx, GROUND - h), (bx + 3, GROUND)])
            star(W / 2, 80, min(56, t), min(20, t / 3), 6, t / 30, light, 2)
        elif style == "dragon":
            d = f["d"]
            head = -90 + t * 5.2
            for i in range(26, -1, -1):
                q = head - i * 11
                sx = q if d > 0 else W - q
                sy = 108 + math.sin(q / 42) * 46
                r = max(3, 19 - i * .55)
                if i % 4 == 2:
                    for wd in (-1, 1):
                        if i < 12:
                            D.polygon(s, dark, [(sx, sy), (sx - d * 34, sy + wd * (48 + math.sin(t / 5) * 12)), (sx - d * 30, sy + wd * 14)])
                D.circle(s, c, (sx, sy), r)
                D.circle(s, light, (sx, sy + r * .35), r * .5)
                D.polygon(s, dark, [(sx - 6, sy - r * .7), (sx - d * 4, sy - r - 9), (sx + 6, sy - r * .7)])
                if i == 0:
                    D.polygon(s, c, [(sx, sy - 17), (sx + d * 38, sy - 8), (sx + d * 36, sy), (sx, sy + 3)])
                    D.polygon(s, c, [(sx, sy + 7), (sx + d * 32, sy + 16), (sx - d * 4, sy + 17)])
                    D.polygon(s, GOLD, [(sx - d * 4, sy - 16), (sx - d * 34, sy - 36), (sx - d * 8, sy - 6)])
                    D.circle(s, (255, 255, 90), (sx + d * 10, sy - 8), 4)
                    D.circle(s, (20, 0, 0), (sx + d * 11, sy - 8), 1.8)
                    for k in range(14):
                        D.circle(s, mix(light, c, k / 14), (sx + d * (42 + k * 9), sy + 7 + math.sin(k + t) * k * 1.4 + k * 3), 4 + k)
        elif style == "bigsword":
            tip = min(GROUND, -40 + max(0, t - 20) ** 2 / 16)
            sword(x + f["d"] * 100, tip, 170, 22)
            if t < 70:
                D.ellipse(s, light, (x + f["d"] * 100 - t, GROUND - t / 6, t * 2, t / 3), 2)
            elif tip >= GROUND:
                for k in range(3):
                    rr = (t * 7 + k * 80) % 340
                    D.ellipse(s, light if k % 2 else c, (x + f["d"] * 100 - rr, GROUND - rr / 7, rr * 2, rr / 3.5), 3)
                for i in range(12):
                    bx = x + f["d"] * 100 + (i - 5.5) * 24
                    D.line(s, light, (bx, GROUND), (bx + (i - 5.5) * 3, GROUND - 18 - math.sin(t / 3 + i) * 12), 3)
        elif style == "tsunami":
            front = -120 + t * 6
            for k, col in ((0, dark), (1, c), (2, light)):
                pts = [(-10, GROUND)]
                for q in range(-10, int(min(W + 10, front - k * 34)), 12):
                    crest = max(0, 1 - abs(front - k * 34 - q) / 130)
                    pts.append((q, GROUND - 24 + k * 8 - crest * (110 - k * 22) - math.sin(q / 19 - t / 4) * 7))
                pts.append((min(W + 10, front - k * 34), GROUND))
                if len(pts) > 2:
                    D.polygon(s, col, pts)
            for i in range(30):
                D.circle(s, WH, (front - i * 9 % 90, GROUND - 120 + i * 17 % 90 + math.sin(t / 3 + i) * 8), 2)
        elif style == "timeslash":
            veil = pygame.Surface((W * SS, H * SS))
            veil.fill((8, 4, 20))
            veil.set_alpha(130 if t < 112 else max(0, 130 - u * 6))
            s.blit(veil, (0, 0))
            D.circle(s, c, (240, 120), 70, 2)
            for i in range(12):
                q = i * .524
                D.line(s, c, (240 + math.cos(q) * 60, 120 + math.sin(q) * 60), (240 + math.cos(q) * 68, 120 + math.sin(q) * 68), 2)
            D.line(s, light, (240, 120), (240 + math.cos(-t / 20) * 50, 120 + math.sin(-t / 20) * 50), 2)
            for i in range(min(16, t // 6)):
                q = i * 2.39
                mx, my = 40 + i * 113 % 400, 50 + i * 67 % 170
                ln = 150 if final else 70
                a, b = (mx - math.cos(q) * ln, my - math.sin(q) * ln), (mx + math.cos(q) * ln, my + math.sin(q) * ln)
                D.line(s, c, a, b, 5 if final else 2.5)
                D.line(s, WH, a, b, 1)
        elif style == "army":
            for i in range(9):
                gx, gy = 34 + i * 52, 46 + (i % 3) * 22 + math.sin(t / 9 + i) * 5
                a = min(1, t / (10 + i * 3))
                D.circle(s, c, (gx, gy), 14 * a, 1.5)
                star(gx, gy, 12 * a, 5 * a, 4, t / 9, light)
                if t > 20 and (t + i * 5) % 9 < 5:
                    tx = gx + math.sin(i * 3 + t / 11) * 90
                    D.line(s, c, (gx, gy), (tx, GROUND), 3)
                    D.line(s, WH, (gx, gy), (tx, GROUND), 1)
                    D.circle(s, light, (tx, GROUND), 8, 2)
        elif style == "supernova":
            if not final:
                r = 8 + t * .34
                for i in range(30):
                    q, rr = i * 2.4 + t / 12, r + (1 - ((t * .03 + i * .13) % 1)) * 190
                    D.line(s, c, (240 + math.cos(q) * rr, 90 + math.sin(q) * rr), (240 + math.cos(q) * (rr - 14), 90 + math.sin(q) * (rr - 14)), 2)
                star(240, 90, r * 1.7, r * .7, 10, t / 18, c)
                D.circle(s, light, (240, 90), r)
                D.circle(s, WH, (240, 90), r * .55)
            else:
                for k in range(5):
                    D.circle(s, (WH, light, c, light, c)[k], (240, 90), u * 17 - k * 34 if u * 17 > k * 34 else 0, 9 - k)
        if final and u < 26:
            for k in range(3):
                D.circle(s, light if k % 2 else WH, (W / 2, H / 2), u * (16 - k * 3), max(1, 8 - u / 4))



# ───────────────────────── منطق بازی ─────────────────────────

class Body:
    def __init__(self, x, y, w=10, h=18):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.vy, self.ground = 0, False

    def rect(self):
        return pygame.Rect(int(self.x), int(self.y), self.w, self.h)

    def physics(self, plats):
        old = self.y + self.h
        self.vy = min(self.vy + .3, 7)
        self.y += self.vy
        self.ground = False
        for p in plats:  # one-way platforms
            if self.vy >= 0 and old <= p.y + 1 and self.y + self.h >= p.y and self.x + self.w > p.x and self.x < p.right:
                self.y, self.vy, self.ground = p.y - self.h, 0, True

# name, width, height, flies
BOSSES = [("Abyss Eye", 60, 60, True), ("Slime King", 64, 50, False), ("Four-Arm Golem", 48, 70, False),
          ("Bone Wyrm", 60, 40, True), ("Skull Lord", 56, 60, True), ("Elder Dragon", 56, 56, True)]

class Game(SkillSystem):
    def __init__(self, n):
        rng = random.Random(n)
        self.n, self.width = n, 1100 + min(n, 20) * 110
        self.plats = [pygame.Rect(0, GROUND, self.width, 40)]
        for x in range(200, self.width - 150, 170):
            y = GROUND - rng.randint(40, 55)
            self.plats.append(pygame.Rect(x, y, rng.randint(60, 100), 8))
            if rng.random() < .4:
                self.plats.append(pygame.Rect(x + 70, y - 48, 60, 8))
        self.spikes = [pygame.Rect(x, GROUND - 6, 24, 6) for x in range(420, self.width - 200, max(230, 390 - n * 2))]
        self.p = Body(30, GROUND - 18)
        self.maxhp = self.hp = 100 + S["hp"] * 20
        self.enemies = []
        self.theme = THEMES[(n - 1) // 5]
        pool = [k for k in list(ENEMIES)[:-1] if k not in EXTRA]
        kinds = pool[:min(5, n + 1)] if n <= 5 else [pool[(n - 1) // 5 % 15], pool[((n - 1) // 5 + 6) % 15], "knife", "gunner"]
        kinds += [EXTRA[(n * 2 * 7) % 40], EXTRA[((n * 2 + 1) * 7) % 40]]
        count = min(6 + n // 4, 16)
        for i in range(count):
            self.add(kinds[-1 - i] if i < 2 else rng.choice(kinds), 300 + i * (self.width - 350) / count)
        if n % 5 == 0:
            self.add("boss", self.width - 80)
        self.shots, self.drops, self.booms, self.fx = [], [], [], []
        self.cd = self.inv = self.earned = self.cam = self.tick = self.shake = self.reloading = self.flash = 0
        self.vx, self.face, self.mag, self.res, self.note = 0, 1, {}, {}, ""
        self.lights, self.cool, self.cut, self.freeze = [], [0, 0, 0], 0, 0
        self.init_skills()
        self.note_time = 0
        self.stam, self.tired, self.nums = 100, False, []
        self.dying = self.swing = 0
        self.talked = set()
        self.saws = [[x, x] for x in range(650, self.width - 200, 520)] if n > 3 else []
        self.state = "play"
        self.movers = [(pygame.Rect(x, GROUND - 100, 46, 8), x, rng.random() * 6) for x in range(380, self.width - 150, 430)]
        self.plats += [m[0] for m in self.movers]
        self.pads = [x for x in range(540, self.width - 150, 610)]
        self.axes = [x for x in range(760, self.width - 150, 570)] if n > 5 else []
        self.jets = [x for x in range(960, self.width - 150, 640)] if n > 10 else []

    def traps(self):
        p = self.p
        for r, base, phase in self.movers:
            old = r.x
            r.x = int(base + math.sin(self.tick / 60 + phase) * 60)
            if abs(p.y + p.h - r.y) < 2 and p.x + p.w > old and p.x < old + r.w:
                p.x += r.x - old
        for x in self.pads:
            if p.ground and p.y + p.h >= GROUND - 1 and abs(p.x + 5 - x) < 12:
                p.vy = -8.5
                self.burst(x, GROUND - 4, (90, 255, 220), 14)
        for x in self.axes:
            a = math.sin(self.tick / 40 + x) * 1.1
            if p.rect().colliderect(pygame.Rect(int(x + math.sin(a) * 90) - 9, int(120 + math.cos(a) * 90) - 9, 18, 18)):
                self.hurt(12)
        for x in self.jets:
            if (self.tick + x) % 180 > 120 and p.rect().colliderect(pygame.Rect(x - 6, GROUND - 46, 12, 46)):
                self.hurt(9)

    def add(self, kind, x):
        fly = "fly" in ENEMIES[kind][4]
        e = Body(x, 100, *BOSSES[(self.n // 5 - 1) % 6][1:3]) if kind == "boss" else Body(x, 70, 14, 12) if fly else Body(x, 100)
        e.kind, e.cd, e.flash = kind, 60, 0
        e.burn, e.burn_dmg, e.slow, e.stun = 0, 0, 0, 0
        e.hp = e.maxhp = ENEMIES[kind][0] * enemy_hp_scale(self.n) * (1.3 + min(self.n, 50) * .012 if kind == "boss" else 1)
        self.enemies.append(e)

    def ammo(self):
        g = S["gun"]
        if g not in self.mag:
            self.mag[g], self.res[g] = mag_size(g), mag_size(g) * 3
        return self.mag[g], self.res[g]

    def reload(self):
        if not self.reloading and self.ammo()[0] < mag_size(S["gun"]):
            self.reloading = 60

    def switch(self):
        other = [g for g in S["slots"] if g and g != S["gun"]]
        if other:
            S["gun"], self.reloading = other[0], 0

    def burst(self, x, y, color, n=6):
        for _ in range(n):
            self.fx.append([x, y, random.uniform(-2, 2), random.uniform(-3, 1), 25, color])

    def shoot(self, tx, ty):
        _, dmg, cd, count, spread, speed, color, special = GUNS[S["gun"]]
        if special == "melee":
            dmg *= (1 + .05 * S["dmg"] + bonus("dmg")) * wmult(S["gun"]) * (1.4 if self.rage > 0 else 1)
            x, y = self.p.x + 5, self.p.y + 9
            a = math.atan2(ty - y, tx - x)
            self.cd, self.swing, self.face = cd * (.6 if self.rage > 0 else 1), 10, 1 if tx > x else -1
            near = lambda px, py, r: math.hypot(px - x, py - y) < r and math.cos(math.atan2(py - y, px - x) - a) > .2
            for e in self.enemies[:]:
                if near(e.x + e.w / 2, e.y + e.h / 2, speed + e.w):
                    self.damage(e, dmg)
            self.shots = [b for b in self.shots if not (b["foe"] and near(b["x"], b["y"], speed + 8))]
            return
        if self.ammo()[0] <= 0:
            self.reload()
            return
        if self.reloading:
            return
        self.mag[S["gun"]] -= 1
        self.flash, self.face = 5, 1 if tx > self.p.x else -1
        self.fx.append([self.p.x + 5, self.p.y + 9, -self.face * 1.2, -2, 30, (230, 190, 60)])
        dmg *= (1 + .05 * S["dmg"] + bonus("dmg")) * wmult(S["gun"]) * (1.4 if self.rage > 0 else 1)
        x, y = self.p.x + 5, self.p.y + 9
        base = math.atan2(ty - y, tx - x)
        for i in range(count):
            a = base + (i - (count - 1) / 2) * spread + random.uniform(-spread, spread) / 3
            self.shots.append(dict(x=x, y=y, vx=math.cos(a) * speed, vy=math.sin(a) * speed, dmg=dmg,
                                   color=color, special=special, foe=False, life=90, g=0, hit=[]))
        self.cd = cd * (.6 if self.rage > 0 else 1)

    def hurt(self, dmg):
        if self.inv <= 0 and self.shield <= 0:
            self.hp -= dmg * (1 - bonus("armor"))
            self.shake = 8
            self.inv = 40

    def damage(self, e, dmg, can_crit=True):
        if e not in self.enemies:
            return
        front = "shield" in ENEMIES[e.kind][4]
        dmg *= .6 if front else 1
        crit = can_crit and random.random() < .1
        dmg *= 1.8 if crit else 1
        e.hp -= dmg
        e.flash = 5 if can_crit else 2
        self.nums.append([e.x + random.randint(0, 10), e.y - 14, f"{int(dmg)}{'!' if crit else ''}", 35, crit])
        self.burst(e.x + e.w / 2, e.y + 8, ENEMIES[e.kind][3], 4)
        if e.hp <= 0:
            self.enemies.remove(e)
            add_xp(15)
            cx, cy = e.x + e.w / 2, e.y + e.h / 2
            self.booms.append([cx, cy, 8])
            for i in range(36):
                a, v = i * .7, random.uniform(.4, 3)
                self.lights.append([cx, cy, math.cos(a) * v, math.sin(a) * v - .5, random.randint(20, 50),
                                    random.choice([ENEMIES[e.kind][3], (255, 255, 255), (255, 240, 150)])])
            if e.kind == "boss":
                self.dying, self.death = 150, (e.x + e.w / 2, e.y + e.h / 2)
                self.bid = (self.n // 5 - 1) % 6
            roll = random.random()
            kind = "heart" if roll < .3 or e.kind == "boss" else "ammo" if roll < .65 else "coin"
            self.drops.append([e.x, e.y, kind])
            if e.kind == "boss" or random.random() < .08:
                tier = min(9, (self.n - 1) // 10)
                self.drops.append([e.x + 14, e.y, random.randint(max(0, tier - 1), tier) * 3 + random.randrange(3)])

    def update(self, keys, mouse, firing):
        if self.state != "play":
            return
        p = self.p
        if self.cut > 0:
            self.cut -= 1
            if not self.cut:
                self.cast_ultimate()
            return
        self.cool = [max(0, c - 1) for c in self.cool]
        self.freeze -= 1
        self.note_time -= 1
        if self.note_time == 0:
            self.note = ""
        for f in self.lights[:]:
            f[0] += f[2]
            f[1] += f[3]
            f[4] -= 1
            if f[4] <= 0:
                self.lights.remove(f)
        self.swing -= 1
        if self.dying > 0:
            self.dying -= 1
            if self.dying % 15 == 0:
                self.shake = 6
        for e in self.enemies:
            key = "boss" if e.kind == "boss" else "intro"
            if key not in self.talked and abs(e.x - p.x) < 240 and (key == "boss" or self.n % 5 == 1):
                self.talked.add(key)
                name = self.theme[0]
                foe = f"{name} {BOSSES[(self.n // 5 - 1) % 6][0]}" if key == "boss" else e.kind.title()
                self.foe, self.line, self.state = e.kind, 0, "talk"
                self.lines = [(1, f"So you reached the {name}, little one."), (0, "I'm not turning back."),
                              (1, "Then fall here like the rest!"), (0, "Come and try!")] if key == "boss" else [
                              (1, f"This is {name}. You don't belong here!"), (0, "Watch me.")]
                self.foe_name = foe
                return
        run = keys[pygame.K_LSHIFT] and not self.tired and (keys[pygame.K_a] or keys[pygame.K_d])
        self.stam = max(0, self.stam - .6) if run else min(100, self.stam + .25)
        self.tired = self.stam < 1 or (self.tired and self.stam < 25)
        if run and self.tick % 4 == 0:
            self.burst(p.x + 5, p.y + 17, (200, 200, 210), 1)
        for num in self.nums[:]:
            num[1] -= .6
            num[3] -= 1
            if num[3] <= 0:
                self.nums.remove(num)
        speed = (1.6 + .2 * S["spd"]) * (1 + bonus("spd")) * (1.6 if run else 1) * (1.25 if self.rage > 0 else 1) * (.75 if self.theme[4] == "slow" else 1)
        effect = self.theme[4]
        want = (keys[pygame.K_d] - keys[pygame.K_a]) * speed
        self.vx += (want - self.vx) * (.07 if effect == "ice" else 1)
        p.x += self.vx + (.35 if effect == "wind" and self.tick % 400 < 150 else 0)
        if want:
            self.face = 1 if want > 0 else -1
        self.tick += 1
        self.flash -= 1
        if self.reloading:
            self.reloading -= 1
            if not self.reloading:
                g, size = S["gun"], mag_size(S["gun"])
                have, spare = self.ammo()
                got = max(min(size - have, spare), size // 3 - have, 0)  # never fully empty
                self.mag[g] += got
                self.res[g] = max(0, spare - got)
        if effect == "meteor" and self.tick % 100 == 0:
            self.shots.append(dict(x=p.x + random.randint(-120, 120), y=0, vx=0, vy=1, dmg=10, color=(255, 130, 40),
                                   special="boom", foe=True, life=200, g=.04, hit=[]))
        for saw in self.saws:
            saw[0] = saw[1] + math.sin(self.tick / 50) * 60
            if pygame.Rect(int(saw[0]) - 7, GROUND - 10, 14, 10).colliderect(p.rect()):
                self.hurt(10)
        for f in self.fx[:]:
            f[0] += f[2]
            f[1] += f[3]
            f[3] += .15
            f[4] -= 1
            if f[4] <= 0:
                self.fx.remove(f)
        p.x = max(0, min(self.width - p.w, p.x))
        if (keys[pygame.K_SPACE] or keys[pygame.K_w]) and p.ground:
            p.vy = -6.2
            self.burst(p.x + 5, p.y + 18, (220, 220, 220), 5)
        if effect == "low" and p.vy < 6:
            p.vy -= .08
        if effect == "zero":
            p.vy = (keys[pygame.K_s] - (keys[pygame.K_w] or keys[pygame.K_SPACE])) * 2.5 - .3
        if effect == "pulse" and self.tick % 300 < 150:
            p.vy -= .17
        if effect == "belt" and p.ground:
            p.x -= .6
        fall = p.vy
        self.traps()
        p.physics(self.plats)
        p.y = max(0, p.y)
        if effect == "bounce" and p.ground and fall > 3:
            p.vy = -fall * .9
        self.cam = max(0, min(self.width - W, p.x - W / 2))
        self.cd -= 1
        self.inv -= 1
        if firing and self.cd <= 0:
            self.shoot(mouse[0] + self.cam, mouse[1])
        if p.rect().collidelist(self.spikes) >= 0:
            self.hurt(10)
        for e in [] if self.freeze > 0 else self.enemies[:]:
            _, spd, dmg, color, can = ENEMIES[e.kind]
            if e.stun > 0:
                e.flash -= 1
                if "fly" not in can:
                    e.physics(self.plats)
                continue
            if e.slow > 0:
                spd *= .45
            dmg *= 1.35 + .012 * min(self.n - 1, 150) + .004 * max(0, self.n - 151)
            rage = e.kind == "boss" and e.hp < e.maxhp / 2
            if self.n >= 40 and e.kind != "boss" and (self.tick + int(e.maxhp)) % 160 < 20:
                spd *= 2.2  # elite dash
            dx, dy = p.x - e.x, p.y - e.y
            e.cd -= 1
            e.flash -= 1
            fly = "fly" in can
            if e.kind == "boss" and BOSSES[(self.n // 5 - 1) % 6][3]:  # flying boss
                fly = True
                if abs(dx) < 300:
                    e.x += max(-1.3, min(1.3, (p.x + math.sin(self.tick / 60) * 110 - e.x) / 40))
                    e.y += (max(40, p.y - 75) - e.y) / 50 + math.sin(self.tick / 20)
                spd = 0
            if not fly:
                e.physics(self.plats)
            if abs(dx) > 300:
                continue
            touch = e.rect().inflate(6, 2).colliderect(p.rect())
            if fly:
                d = math.hypot(dx, dy) or 1
                way = -1 if e.cd > 60 else 0 if "shoot" in can and d < 110 else 1
                e.x += dx / d * spd * way
                e.y = max(30, e.y + dy / d * spd * way + math.sin((self.tick + e.maxhp) / 12) * .6)
            elif "shoot" not in can or abs(dx) > 150:
                rush = 2.8 if "dash" in can and e.cd % 100 < 25 else 1
                e.x += spd * rush * (1 if dx > 0 else -1)
            if not fly and e.ground and (("jump" in can and self.tick % 70 == 0) or (dy < -30 and abs(dx) < 90)):
                e.vy = -6.2
            if touch:
                self.hurt(dmg)
                if fly:
                    e.cd = 100
                if "boom" in can and e in self.enemies:
                    self.booms.append([e.x, e.y, 10])
                    self.enemies.remove(e)
                    continue
            if "shoot" in can and e.cd <= 0:
                mode = (self.n // 5 - 1) % 5 if e.kind == "boss" else -1
                t = max(20, math.hypot(dx, dy) / 3.5)
                g = .08 if "arc" in can else 0
                aim = [(dx / t, dy / t - g * t / 2)]
                if mode == 0:  # fan
                    aim = [(dx / t, dy / t + o * .5) for o in range(-2, 3)]
                elif mode == 1:  # ring
                    aim = [(math.cos(a * .628) * 2.5, math.sin(a * .628) * 2.5) for a in range(10)]
                elif mode == 4:  # summon
                    if len(self.enemies) < 6:
                        self.add("wasp", e.x)
                if self.n >= 20:  # elite double shot
                    aim += [(vx, vy - .5) for vx, vy in aim]
                for vx, vy in aim:
                    self.shots.append(dict(x=e.x + 5, y=e.y + 8, vx=vx, vy=vy, dmg=dmg, color=self.theme[3],
                                           special="", foe=True, life=150, g=g, hit=[]))
                if mode == 2:  # sky rain
                    for o in range(-2, 3):
                        self.shots.append(dict(x=p.x + o * 45, y=0, vx=0, vy=1.5, dmg=dmg, color=self.theme[3],
                                               special="", foe=True, life=200, g=.02, hit=[]))
                if mode == 3:  # leap
                    e.vy = -7
                    e.x += max(-60, min(60, dx))
                e.cd = 60 if rage else max(70, 110 - self.n // 3)
                if rage:
                    self.shots += [dict(x=e.x + 11, y=e.y + 10, vx=math.cos(a) * 2, vy=math.sin(a) * 2, dmg=dmg, color=(255, 60, 60),
                                        special="", foe=True, life=120, g=0, hit=[]) for a in (0, 1.57, 3.14, 4.71)]
        for s in self.shots[:]:
            if s["special"] == "homing" and self.enemies:
                e = min(self.enemies, key=lambda e: math.hypot(e.x - s["x"], e.y - s["y"]))
                a = math.atan2(e.y + 8 - s["y"], e.x + 5 - s["x"])
                s["vx"] = s["vx"] * .88 + math.cos(a)
                s["vy"] = s["vy"] * .88 + math.sin(a)
            s["vy"] += s["g"]
            s["life"] -= 1
            dead = s["life"] <= 0
            for _ in range(3):  # sub-steps so fast bullets don't skip enemies
                s["x"] += s["vx"] / 3
                s["y"] += s["vy"] / 3
                r = pygame.Rect(int(s["x"]) - 2, int(s["y"]) - 2, 4, 4)
                if s["foe"]:
                    if r.colliderect(p.rect()):
                        self.hurt(s["dmg"])
                        dead = True
                else:
                    for e in self.enemies[:]:
                        if r.colliderect(e.rect()) and e not in s["hit"]:
                            s["hit"].append(e)
                            if s["special"] == "boom":
                                self.booms.append([s["x"], s["y"], 10])
                                for o in self.enemies[:]:
                                    if math.hypot(o.x - s["x"], o.y - s["y"]) < 45:
                                        if "elem" in s:
                                            self.hit(o, s["dmg"], s["elem"], s["pct"])
                                        else:
                                            self.damage(o, s["dmg"])
                            elif "elem" in s:
                                self.hit(e, s["dmg"], s["elem"], s["pct"])
                            else:
                                self.damage(e, s["dmg"])
                            dead = s["special"] != "pierce"
                            if dead:
                                break
                if dead or s["y"] > GROUND:
                    dead = True
                    break
            if dead:
                self.shots.remove(s)
        self.update_effects()
        for d in self.drops[:]:
            d[1] = min(GROUND - 6, d[1] + 3)
            if math.hypot(d[0] - p.x, d[1] - p.y - 9) < 40:
                if isinstance(d[2], int):
                    if d[2] not in S["armor"]:
                        S["armor"].append(d[2])
                    else:
                        S["coins"] += 40
                    self.note = "Got " + gear(d[2])[0]
                    self.note_time = 150
                elif d[2] == "ammo":
                    self.ammo()
                    self.res[S["gun"]] += mag_size(S["gun"])
                elif d[2] == "heart":
                    self.hp = min(self.maxhp, self.hp + 25)
                else:
                    self.earned += 4
                    S["coins"] += 4
                self.drops.remove(d)
        if self.hp <= 0:
            self.state = "lose"
            save()
        elif not self.enemies and self.dying <= 0:
            self.state = "win"
            for d in self.drops:  # keep uncollected gear
                if isinstance(d[2], int) and d[2] not in S["armor"]:
                    S["armor"].append(d[2])
            first = self.n == S["unlocked"]
            prize = 80 + self.n * 12 if first else 25
            S["coins"] += prize
            self.earned += prize + 4 * sum(d[2] == "coin" for d in self.drops)
            S["coins"] += 4 * sum(d[2] == "coin" for d in self.drops)
            add_xp(60 + self.n * 20 if first else 30)
            S["points"] += first and self.n % 5 == 0  # boss bonus point
            if first and self.n < LEVELS:
                S["unlocked"] += 1
            save()



# ───────────────────────── برنامه و منوها ─────────────────────────
RARITY_DARK = {1: (90, 90, 90), 2: (30, 120, 40), 3: (30, 80, 170), 4: (120, 40, 170), 5: (170, 110, 0)}


class App:
    def __init__(self):
        pygame.init()
        self.screen = open_display()
        pygame.display.set_caption("Pixel Shooter")
        self.fonts = {s: pygame.font.Font(None, s * SS) for s in (14, 16, 22, 40)}
        self.scene, self.game, self.click, self.msg = "menu", None, False, []
        self.t, self.anim = 0, None
        self.ripples, self.trans = [], 0
        self.intro, self.page, self.slot, self.auto, self.buffer = 0, 0, 0, False, 0
        self.paused, self.hold_fire = False, False

    # ── ابزارها ──
    @property
    def ink(self):
        return THEME_UI[S["theme"]][1]

    def rarity(self, stars):
        return (RARITY_DARK if S["theme"] == 1 else SCOL)[stars]

    def text(self, t, x, y, size=16, color=None, shadow=False):
        color = color or self.ink
        img = self.fonts[size].render(t, True, color)
        r = img.get_rect(center=(int(x * SS), int(y * SS)))
        if shadow:
            self.screen.blit(self.fonts[size].render(t, True, (14, 8, 22)), r.move(SS, SS))
        self.screen.blit(img, r)

    def button(self, label, x, y, w=110, on=True, color=None, h=20):
        sc, th = self.screen, S["theme"]
        _, ink, accent, fill, hov, _ = THEME_UI[th]
        color = color or ink
        left, top = x - w / 2, y - h / 2
        mx, my = mouse_pos()
        hover = on and left <= mx <= left + w and top <= my <= top + h
        face = hov if hover else fill
        if not on:
            face = mix(face, (128, 128, 128), .35)
        if th == 0:  # کهکشان: شش‌ضلعی درخشان
            pts = [(left, y), (left + 8, top), (left + w - 8, top), (left + w, y), (left + w - 8, top + h), (left + 8, top + h)]
            D.polygon(sc, face, pts)
            D.polygon(sc, accent if on else (80, 80, 96), pts, 2 if hover else 1)
            if on:
                sx = left + 8 + (self.t * 2 + x) % max(1, w - 22)
                D.line(sc, (230, 220, 255), (sx, top + 1), (sx + 7, top + 1), 1.5)
        elif th == 1:  # ژاپنی: برگه‌ی کاغذی با مُهر قرمز
            D.rect(sc, (206, 192, 170), (left + 2, top + 2, w, h), radius=2)
            D.rect(sc, face, (left, top, w, h), radius=2)
            D.line(sc, accent if on else (150, 140, 130), (left, top + h - 1), (left + w, top + h - 1), 2 if hover else 1.2)
            if on and w >= 60:
                D.rect(sc, accent, (left + 4, y - 3, 6, 6))
                D.rect(sc, face, (left + 6, y - 1, 2, 2))
        else:  # نئون: متوازی‌الاضلاع
            pts = [(left + 6, top), (left + w, top), (left + w - 6, top + h), (left, top + h)]
            if hover:
                D.polygon(sc, (255, 40, 180), [(px + 3, py + 3) for px, py in pts])
            D.polygon(sc, face, pts)
            D.polygon(sc, accent if on else (100, 70, 110), pts, 1.5)
            if on:
                D.line(sc, (255, 40, 180), (left + 3, top + h + 2), (left + 3 + (w - 9) * (.5 + .5 * math.sin(self.t / 20 + x)), top + h + 2), 1)
        self.text(label, x, y, 16, color if on else (128, 122, 134))
        if hover and self.click:
            self.click = False
            return True
        return False

    def panel(self, x, y, w, h, border=None, alpha=215):
        _, _, accent, _, _, fill = THEME_UI[S["theme"]]
        s = pygame.Surface((int(w * SS), int(h * SS)), pygame.SRCALPHA)
        pygame.draw.rect(s, fill + (alpha,), (0, 0, int(w * SS), int(h * SS)), border_radius=12)
        pygame.draw.rect(s, (border or accent) + (255,), (0, 0, int(w * SS), int(h * SS)), 2, border_radius=12)
        self.screen.blit(s, (int(x * SS), int(y * SS)))

    def put(self, img, x, y):
        """قرار دادن تصویر با مرکز (x,y) منطقی"""
        self.screen.blit(img, img.get_rect(center=(int(x * SS), int(y * SS))))

    def icon(self, name, x, y, w=30, h=18):
        self.put(gun_icon(name, int(w * SS), int(h * SS)), x, y)

    def hero(self, x, y, name, scale=1.0, walk=None, face=1):
        """x مرکز و y کف پای کاراکتر (مختصات منطقی)"""
        frame = 12 + (self.t // 40) % 2 if walk is None else int(walk * 2) % 12
        if SKIN_DATA[name].get("aura"):
            c = SKIN_DATA[name]["aura"]
            for j in range(10):
                a = self.t / 18 + j * .628
                up = (self.t * .6 + j * 9) % 34
                D.circle(self.screen, c, (x + math.cos(a) * 13 * scale, y - up * scale), max(.6, (1 - up / 34) * 1.8 * scale))
        img = skin_image(name, frame, face, scale)
        self.screen.blit(img, (int(x * SS - img.get_width() / 2), int(y * SS - 76 * scale)))

    def backdrop(self):
        ui_backdrop(self.screen, S["theme"], self.t)

    def title(self):
        th = S["theme"]
        for i, ch in enumerate("PIXEL SHOOTER"):
            x, y = 90 + i * 25, 42 + math.sin(self.t / 18 + i / 2) * (4 if th != 1 else 1.5)
            hue = .5 + .5 * math.sin(self.t / 25 - i / 3)
            if th == 0:
                for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                    self.text(ch, x + dx, y + dy, 40, (int(70 + 80 * hue), 50, 200))
                self.text(ch, x, y, 40, (int(200 + 55 * hue), int(220 - 60 * hue), 255))
            elif th == 1:
                self.text(ch, x + 1.5, y + 1.5, 40, (214, 196, 176))
                self.text(ch, x, y, 40, (190, 40, 40) if i >= 6 else (44, 32, 34))
            else:
                self.text(ch, x - 2, y, 40, (255, 30, 170))
                self.text(ch, x + 2, y, 40, (0, 240, 255))
                self.text(ch, x, y, 40, (255, 255, 255) if (self.t // 4 + i * 7) % 90 else (120, 60, 140))
        if th == 1:
            D.line(self.screen, (190, 40, 40), (150, 60), (330, 60), 1.5)

    def traps_art(self, g, cam, t):
        sc = self.screen
        for px in g.pads:
            h = 4 + abs(math.sin(t / 10)) * 3
            D.rect(sc, (90, 255, 220), (px - cam - 11, GROUND - h, 22, 3))
            D.lines(sc, (200, 200, 210), False, [(px - cam - 7, GROUND), (px - cam + 7, GROUND - h / 2), (px - cam - 7, GROUND - h)], 2)
        for ax in g.axes:
            a = math.sin(g.tick / 40 + ax) * 1.1
            end = (ax - cam + math.sin(a) * 90, 120 + math.cos(a) * 90)
            D.line(sc, (150, 150, 160), (ax - cam, 120), end, 2)
            D.circle(sc, (220, 220, 235), end, 11)
            D.circle(sc, (200, 40, 40), end, 4)
        for jx in g.jets:
            D.rect(sc, (70, 70, 80), (jx - cam - 8, GROUND - 5, 16, 5))
            if (g.tick + jx) % 180 > 120:
                for i in range(12):
                    D.circle(sc, (255, 60 + i * 15, 20), (jx - cam + math.sin(t + i) * 4, GROUND - 6 - i * 3.5), 7 - i // 2)

    def creature(self, e, x, y, t):
        sc = self.screen
        arm, body = e.kind.split()
        color = (255, 255, 255) if e.flash > 0 else ENEMIES[e.kind][3]
        dark, eye = [c // 2 for c in color], (255, 40, 40)
        cx, w = x + e.w / 2, math.sin(t / 6 + e.maxhp) * 3
        d = 1 if self.game.p.x > e.x else -1
        def C(c, px, py, r):
            D.circle(sc, c, (px, py), r)
        def L(c, a, b, width=2):
            D.line(sc, c, a, b, width)
        def R(c, *r):
            D.rect(sc, c, r)
        if body == "Beast":
            R(color, x - 4, y + 7, 18, 7)
            C(color, cx + d * 10, y + 7, 5)
            for i in range(4):
                L(dark, (x - 2 + i * 4, y + 13), (x - 2 + i * 4 + w * (-1) ** i, y + 18))
            L(dark, (cx - d * 9, y + 8), (cx - d * 15, y + 3 + w))
        elif body == "Spider":
            for side in (-1, 1):
                for i in range(3):
                    knee = (cx + side * (8 + i * 2), y + 6 + i * 3 + w)
                    L(dark, (cx, y + 11), knee)
                    L(dark, knee, (cx + side * (12 + i * 2), y + 18))
            C(color, cx, y + 11, 7)
        elif body == "Mech":
            R(color, x - 1, y + 2, 12, 11)
            R(dark, x, y + 13 + w / 2, 4, 5 - w / 2)
            R(dark, x + 7, y + 13, 4, 5)
            L(dark, (cx, y + 2), (cx, y - 4))
            C(eye if t % 30 < 15 else (255, 255, 0), cx, y - 4, 2)
        elif body == "Orc":
            R(color, x - 2, y + 7, 14, 8)
            C(color, cx, y + 4, 6)
            R(dark, x, y + 15, 4, 3)
            R(dark, x + 7, y + 15, 4, 3)
            for side in (-1, 1):
                L((250, 250, 230), (cx + side * 3, y + 8), (cx + side * 5, y + 4))
        elif body == "Skeleton":
            C(color, cx, y + 4, 5)
            L(color, (cx, y + 8), (cx, y + 14))
            for i in range(3):
                L(color, (cx - 4, y + 9 + i * 2), (cx + 4, y + 9 + i * 2), 1)
            L(color, (cx, y + 14), (cx - 3 - w, y + 18))
            L(color, (cx, y + 14), (cx + 3 + w, y + 18))
        elif body == "Plant":
            L((40, 110, 40), (cx, y + 18), (cx + w, y + 6), 3)
            for side in (-1, 1):
                D.polygon(sc, color, [(cx + w, y + 6), (cx + w + side * 10, y - 3), (cx + w + side * 8, y + 10)])
            C((230, 60, 90), cx + w, y + 5, 4)
        elif body == "Jelly":
            D.ellipse(sc, color, (x - 3, y - 2, 20, 13 + w))
            for i in range(4):
                L(dark, (x + i * 4 + 1, y + 9), (x + i * 4 + 1 + math.sin(t / 5 + i) * 4, y + 19), 1)
        else:  # Raven
            for side in (-1, 1):
                D.polygon(sc, dark, [(cx, y + 5), (cx + side * 18, y + w * 3), (cx + side * 9, y + 11)])
            C(color, cx, y + 6, 6)
            D.polygon(sc, (255, 180, 30), [(cx + d * 5, y + 5), (cx + d * 12, y + 7), (cx + d * 5, y + 9)])
        for off in (-2, 2):
            C(eye, cx + off + d * (10 if body == "Beast" else 0), y + (5 if body != "Spider" else 9), 1)
        hx, hy = cx + d * 9, y + 10
        if arm == "Claw":
            for i in range(3):
                L((240, 240, 250), (hx, hy + i * 2), (hx + d * 5, hy - 2 + i * 3), 1)
        elif arm == "Spear":
            L((140, 100, 60), (hx - d * 8, hy + 3), (hx + d * 12, hy - 3))
            C((230, 230, 240), hx + d * 12, hy - 3, 2)
        elif arm == "Bow":
            D.arc(sc, (190, 130, 60), (hx - 5, hy - 8, 10, 16), -1.5 if d > 0 else 1.6, 1.5 if d > 0 else 4.7, 2)
        elif arm == "Staff":
            L((110, 70, 40), (hx, hy + 8), (hx, hy - 9))
            C((120, 220, 255), hx, hy - 11, 3 + (t // 8) % 2)
        else:
            C((20, 20, 25), hx, hy, 4)
            C((255, 200, 40), hx + 2, hy - 5 + w / 2, 2)

    def death_anim(self, g, x, y, u):
        sc, color, glow, bid = self.screen, g.theme[2], g.theme[3], g.bid
        def C(c, px, py, r, width=0):
            D.circle(sc, c, (px, py), max(1, r), width)
        if bid == 0:  # eye: implodes then flashes
            if u < 90:
                C(color, x, y, 30 - u / 4)
                D.ellipse(sc, (240, 235, 220), (x - 20, y - 20 + u / 5, 40, max(2, 40 - u / 2.3)))
                for i in range(3):
                    C(glow, x, y, 90 - (u * 3 + i * 30) % 90, 2)
            else:
                C((255, 255, 255), x, y, (u - 90) * 5, 8)
        elif bid == 1:  # slime: splats into bouncing drops
            D.ellipse(sc, color, (x - 30 - u / 3, GROUND - max(3, 24 - u / 4), 60 + u / 1.5, max(3, 24 - u / 4)))
            for i in range(24):
                C(color, x + math.cos(i * 2.4) * u * (.6 + i % 3 * .3), GROUND - abs(math.sin(u / 12 + i)) * max(0, 80 - u / 2), 5 - u // 40)
        elif bid == 2:  # golem: crumbles into rocks
            for i in range(20):
                rx = x + (i % 5 - 2) * 11 + (i % 5 - 2) * u / 4
                ry = min(GROUND - 8, y - 30 + i // 5 * 14 + max(0, u - i * 3) ** 2 / 40)
                D.rect(sc, color, (rx, ry, 10, 9))
                D.rect(sc, glow, (rx, ry, 10, 9), 1)
        elif bid == 3:  # wyrm: segments burst one by one
            for i in range(10):
                px, py = x + i * 13, y + math.sin(u / 5 - i * .7) * 14
                age = u - i * 12
                if age < 0:
                    C(color, px, py, 16 - i)
                elif age < 20:
                    C((255, 220, 90), px, py, age * 2, 3)
        elif bid == 4:  # skull: cracks, soul rises
            gap = min(30, u / 3)
            for d in (-1, 1):
                C((240, 235, 220), x + d * gap, min(GROUND - 14, y + max(0, u - 40)), 18 - u // 20)
            C(glow, x + math.sin(u / 8) * 12, y - u, 10)
            for i in range(8):
                C(glow, x + math.sin((u - i * 4) / 8) * 12, y - u + i * 7, 7 - i)
        else:  # dragon: falls burning, fire pillar
            fy = min(GROUND - 12, y + u * u / 50)
            C(color, x, fy, 18 - u // 12)
            for i in range(30):
                C((255, 80 + i * 5, 20), x + math.sin(u / 3 + i) * (6 + u / 8), fy - (u * 3 + i * 9) % 130, 5 - i // 8)
            if u > 80:
                D.rect(sc, (255, 200, 80), (x - (150 - u) / 3, 0, (150 - u) / 1.5, GROUND))

    def boss(self, e, x, y, theme, t):
        sc, bid = self.screen, (self.game.n // 5 - 1) % 6
        main = (255, 255, 255) if e.flash > 0 else theme[2]
        dark, glow, white = [c // 2 for c in theme[2]], theme[3], (240, 235, 220)
        cx, cy = x + e.w / 2, y + e.h / 2
        def C(c, px, py, r, w=0):
            D.circle(sc, c, (px, py), r, w)
        def L(c, a, b, w):
            D.line(sc, c, a, b, w)
        def P(c, *pts):
            D.polygon(sc, c, pts)
        for i in range(10):  # aura
            a = t / 25 + i * .628
            C(glow, cx + math.cos(a) * e.w * .8, cy + math.sin(a) * e.h * .7, 2)
        if bid == 0:  # giant eye with tentacles
            for i in range(6):
                px, py = cx - 20 + i * 8, cy + 18
                for j in range(6):
                    nx, ny = px + math.sin(t / 9 + i + j) * 5, py + 7
                    L(dark, (px, py), (nx, ny), 6 - j)
                    px, py = nx, ny
            C(main, cx, cy, 30)
            C(white, cx, cy, 23)
            look = math.atan2(self.game.p.y - cy, self.game.p.x - self.game.cam - cx)
            ex, ey = cx + math.cos(look) * 9, cy + math.sin(look) * 9
            C(glow, ex, ey, 12)
            C((0, 0, 0), ex, ey, 6)
            C(white, ex - 3, ey - 3, 2)
            for i in range(6):
                L((200, 40, 40), (cx + math.cos(i) * 23, cy + math.sin(i) * 23), (cx + math.cos(i) * 15, cy + math.sin(i) * 15), 1)
        elif bid == 1:  # slime king
            q = math.sin(t / 10) * 5
            D.ellipse(sc, main, (x - q, y + 14 + q, e.w + q * 2, e.h - 14 - q))
            D.ellipse(sc, white, (x + 10, y + 20 + q, 14, 7))
            for d in (-1, 1):
                C((20, 20, 30), cx + d * 12, cy + 8 + q, 6)
                C(white, cx + d * 12 - 2, cy + 6 + q, 2)
            P((255, 210, 40), (cx - 18, y + 18 + q), (cx - 18, y + q), (cx - 8, y + 10 + q), (cx, y - 5 + q),
              (cx + 8, y + 10 + q), (cx + 18, y + q), (cx + 18, y + 18 + q))
            C((230, 30, 80), cx, y + 12 + q, 3)
        elif bid == 2:  # four-armed golem
            for d in (-1, 1):
                for row in (0, 1):
                    sx, sy = cx + d * 18, y + 22 + row * 16
                    hx, hy = sx + d * (20 + math.sin(t / 12 + row * 3) * 6), sy - 14 + row * 26 + math.cos(t / 9 + d) * 7
                    L(dark, (sx, sy), (hx, hy), 9)
                    C(main, hx, hy, 8)
                    L(white, (hx, hy), (hx + d * 8, hy - 20), 3)
                D.rect(sc, dark, (cx + d * 6 - 6, y + e.h - 16, 12, 16))
            D.rect(sc, main, (cx - 21, y + 16, 42, 38))
            D.rect(sc, main, (cx - 13, y, 26, 18))
            for d in (-1, 1):
                C((255, 60, 30), cx + d * 6, y + 8, 3)
                P(white, (cx + d * 11, y + 2), (cx + d * 24, y - 10), (cx + d * 13, y + 10))
            C(glow, cx, y + 34, 7 + math.sin(t / 7) * 2)
            C(white, cx, y + 34, 3)
        elif bid == 3:  # bone wyrm
            for i in range(9, 0, -1):
                px, py = cx + i * 13, cy + math.sin(t / 10 - i * .7) * 14
                L(white, (px, py - 16 + i), (px, py + 16 - i), 2)
                C(main, px, py, 14 - i)
                C(glow, px, py, 3)
            C(main, cx, cy, 20)
            for d in (-1, 1):
                P(white, (cx - 8, cy + d * 14), (cx - 34, cy + d * (8 + math.sin(t / 6) * 6)), (cx - 14, cy + d * 4))
                C((255, 40, 40), cx - 8, cy + d * 7, 4)
        elif bid == 4:  # skull lord with floating hands
            for d in (-1, 1):
                hx, hy = cx + d * 48, cy + 10 + math.sin(t / 11 + d) * 14
                C(white, hx, hy, 9)
                for i in range(4):
                    L(white, (hx, hy), (hx - 9 + i * 6, hy + 17 + math.sin(t / 5 + i) * 3), 3)
            C(white, cx, cy - 5, 27)
            D.rect(sc, white, (cx - 16, cy + 12, 32, 18))
            for d in (-1, 1):
                C((0, 0, 0), cx + d * 11, cy - 5, 8)
                C(glow, cx + d * 11, cy - 5, 3 + math.sin(t / 5))
                P(main, (cx + d * 12, cy - 28), (cx + d * 40, cy - 42), (cx + d * 25, cy - 14))
            for i in range(5):
                L((40, 30, 30), (cx - 12 + i * 6, cy + 17), (cx - 12 + i * 6, cy + 29), 2)
        else:  # dragon
            flap = math.sin(t / 9) * 22
            for d in (-1, 1):
                P(dark, (cx, cy), (cx + d * 34, cy - 30 + flap), (cx + d * 66, cy - 10 + flap), (cx + d * 46, cy), (cx + d * 34, cy + 12))
                L(white, (cx, cy), (cx + d * 34, cy - 30 + flap), 2)
            for i in range(8):
                C(main, cx + math.sin(t / 12 + i / 2) * i * 2, cy + i * 5, 14 - i)
            C(main, cx, cy - 12, 15)
            for d in (-1, 1):
                P(white, (cx + d * 6, cy - 23), (cx + d * 20, cy - 40), (cx + d * 14, cy - 18))
                C((255, 230, 0), cx + d * 6, cy - 15, 3)
            for i in range(5):
                C((255, 120 + i * 25, 30), cx + math.sin(t + i) * 3, cy - 2 + i * 3, 4 - i // 2)

    def person(self, x, y, shirt, hat, k=1, step=0, face=1):
        lift = math.sin(step) * 2
        for rx, ry, rw, rh, c in ((2, 0, 7, 3, hat), (0 if face > 0 else 7, 2, 4, 2, hat), (2, 3, 7, 5, (240, 190, 150)),
                                  (7 if face > 0 else 2, 4, 2, 2, (20, 20, 20)), (1, 8, 9, 6, shirt), (1, 12, 9, 1, hat),
                                  (2, 14 - max(0, lift), 3, 4, (50, 40, 40)), (6, 14 - max(0, -lift), 3, 4, (50, 40, 40))):
            D.rect(self.screen, c, (x + rx * k, y + ry * k, rw * k, rh * k))

    def enemy(self, e, x, y, theme, t):
        sc = self.screen
        if e.kind == "boss":
            return self.boss(e, x, y, theme, t)
        if e.kind in EXTRA:
            return self.creature(e, x, y, t)
        _, _, _, color, can = ENEMIES[e.kind]
        if e.kind == "boss":
            color = theme[2]
        if e.flash > 0:
            color = (255, 255, 255)
        cx, k = x + e.w / 2, 2 if e.kind == "boss" else 1
        if "fly" in can:
            flap = math.sin(t / 4 + e.maxhp) * 7
            for d in (-1, 1):
                D.polygon(sc, theme[3], [(cx, y + 6), (cx + d * 18, y + flap), (cx + d * 11, y + 11)])
            D.circle(sc, color, (cx, y + 6), 7)
            D.circle(sc, (255, 255, 255), (cx, y + 5), 4)
            D.circle(sc, (220, 20, 20), (cx, y + 5), 2)
        elif "blob" in can:
            q = math.sin(t / 8) * 2
            D.ellipse(sc, color, (x - 3 - q, y + 6 + q, 16 + q * 2, 12 - q))
            D.rect(sc, (20, 20, 20), (x + 1, y + 10, 2, 2))
            D.rect(sc, (20, 20, 20), (x + 7, y + 10, 2, 2))
        else:
            self.person(x, y, color, theme[3], k, e.x / 4, 1 if self.game.p.x > e.x else -1)
        kind = e.kind
        if kind == "archer":
            D.arc(sc, (150, 90, 40), (x - 7, y + 4, 10, 14), 1.5, 4.8, 2)
        if kind == "gunner":
            D.rect(sc, (25, 25, 25), (x - 7, y + 10, 11, 3))
        if kind == "knife":
            D.rect(sc, (255, 40, 40), (x, y + 2, 11, 2))
        if kind == "sword":
            D.rect(sc, (190, 190, 200), (x, y - 3, 11, 5))
        if kind == "ninja":
            D.line(sc, (255, 40, 40), (x + 9, y + 3), (x + 19, y + math.sin(t / 4) * 4), 2)
        if kind == "lancer":
            D.polygon(sc, (255, 80, 80), [(cx, y - 8), (cx - 3, y), (cx + 3, y)])
        if kind == "wasp":
            D.line(sc, (20, 20, 20), (x + 2, y + 6), (x + 12, y + 6), 2)
            D.line(sc, (20, 20, 20), (cx, y + 12), (cx, y + 17), 2)
        if kind == "ghost":
            for i in range(3):
                D.circle(sc, (200, 220, 240), (x + 2 + i * 5, y + 13 + math.sin(t / 5 + i) * 2), 3)
        if kind == "drone":
            D.line(sc, (230, 230, 230), (cx - 12 * math.cos(t), y - 3), (cx + 12 * math.cos(t), y - 3), 2)
        if kind == "imp":
            for d in (-1, 1):
                D.polygon(sc, (255, 210, 60), [(cx + d * 3, y), (cx + d * 8, y - 6), (cx + d * 7, y + 3)])
        if kind in ("knife", "sword", "lancer"):
            D.line(sc, (230, 230, 240), (x, y + 11), (x - {"knife": 6, "sword": 12, "lancer": 19}[kind], y + 6), 2)
        if kind == "shield":
            D.rect(sc, (200, 200, 220), (x - 4, y + 6, 4, 12))
        if kind == "bomber":
            D.circle(sc, (255, 40, 40) if t % 20 < 10 else (30, 30, 30), (cx, y - 1), 4)
        if kind == "mage":
            D.polygon(sc, color, [(x, y + 1), (cx, y - 9), (x + 11, y + 1)])
        if kind == "boss":
            v = (self.game.n // 5 - 1) % 5
            for d in (-1, 1):
                D.polygon(sc, theme[3], [(cx + d * 4, y), (cx + d * (10 + v * 2), y - 6 - v * 2), (cx + d * 10, y + 4)])
            for i in range(v + 1):
                a = t / 20 + i * 6.28 / (v + 1)
                D.circle(sc, theme[3], (cx + math.cos(a) * 22, y + 16 + math.sin(a) * 10), 3)

    def portrait(self, who, x, y):
        art = pygame.Surface((32, 40))
        art.fill((35, 30, 55))
        def R(c, *r):
            pygame.draw.rect(art, c, r)
        def P(c, *pts):
            pygame.draw.polygon(art, c, pts)
        g = self.game
        if who == 0:
            full = skin_image(S["skin"], 12)
            head = full.subsurface(pygame.Rect(full.get_width() // 2 - 32, 0, 64, 62))
            pygame.draw.rect(self.screen, (35, 30, 55), (x * SS, y * SS, 128 * SS, 124 * SS), border_radius=12)
            self.screen.blit(pygame.transform.scale(head, (256, 248)), (x * SS, y * SS))
            g.tick += 1
            return
        shirt = hair = g.theme[3] if g.foe == "boss" else ENEMIES[g.foe][3]
        face, eye = (170, 150, 175), (255, 30, 30)
        R(shirt, 5, 32, 22, 8)
        R(face, 9, 11, 14, 19)
        R(face, 11, 30, 10, 2)
        P(hair, (6, 20), (4, 8), (11, 10), (10, 2), (17, 7), (23, 1), (23, 9), (29, 7), (26, 22), (22, 12), (18, 16), (15, 11), (11, 17), (9, 13))
        for ex in (11, 18):
            R((255, 255, 255), ex, 18, 4, 5)
            R(eye, ex + 1, 19, 3, 4)
            R((255, 255, 255), ex + 1, 19, 1, 1)
            R((40, 20, 20), ex, 17, 4, 1)
        R((150, 60, 70), 14, 26, 4, 2 if g.tick // 8 % 2 else 1)
        g.tick += 1
        if who == 1:
            v = (g.n // 5 - 1) % 5
            for d in (-1, 1):
                P((235, 225, 200), (16 + d * 6, 9), (16 + d * (13 + v % 3), v), (16 + d * 10, 12))
            R((255, 255, 255), 14, 26, 1, 3)
            R((255, 255, 255), 17, 26, 1, 3)
        self.screen.blit(pygame.transform.scale(art, (128 * SS, 160 * SS)), (x * SS, y * SS))

    def gacha_anim(self):
        sc, a = self.screen, self.anim
        best = max(st for _, st in self.msg)
        color, t = SCOL[best], a[0]
        a[0] += 1
        sc.fill((8, 6, 20))
        charge = {5: 130, 4: 90}.get(best, 45)
        white = (255, 255, 255)
        if t < charge:
            k = t / charge
            for i in range(20 + best * 16):
                ang, r = i * 2.4 + t / 20, (1 - (k * 2 + i * .07) % 1) * 260
                D.circle(sc, color, (240 + math.cos(ang) * r, 135 + math.sin(ang) * r * .6), 2)
            for i in range(best):
                D.circle(sc, color, (240, 135), 10 + k * 40 + i * 9 + math.sin(t / 3 + i) * 3, 2)
            mx, my = 480 - k * 240, -20 + k * k * 155
            for i in range(14):
                D.circle(sc, color, (mx + i * 7, my - i * 4 * k), max(1, 10 - i * .7))
        else:
            u = t - charge
            if u < 10:
                sc.fill(white if u < 5 else color)
            if best >= 4:
                for i in range(best * 4):
                    ang = i * 6.283 / (best * 4) + t / 60
                    D.polygon(sc, [c // 3 for c in color], [(240, 135), (240 + math.cos(ang) * 400, 135 + math.sin(ang) * 400),
                                   (240 + math.cos(ang + .09) * 400, 135 + math.sin(ang + .09) * 400)])
                for i in range(best * 30):
                    ang, r = i * 1.7, (u * (2 + i % 5)) % 300
                    c = [(255, 90, 90), (255, 220, 80), (90, 255, 160), (100, 180, 255), (220, 120, 255)][i % 5] if best == 5 else color
                    D.rect(sc, c, (240 + math.cos(ang) * r, 135 + math.sin(ang) * r, 3, 3))
                for i in range(3):
                    D.circle(sc, color, (240, 135), (u * 6 + i * 70) % 320 + 1, 3)
            if best == 5:
                self.text("LEGENDARY!", 240 + random.randint(-2, 2), 30, 40, color)
            for i, (name, st) in enumerate(self.msg[:max(0, u // 8)]):
                x, y = (240, 135) if len(self.msg) == 1 else (60 + i % 5 * 90, 90 + i // 5 * 90)
                D.rect(sc, (20, 18, 40), (x - 43, y - 40, 86, 80), radius=5)
                D.rect(sc, SCOL[st], (x - 43, y - 40, 86, 80), 3 if st >= 4 else 1, radius=5)
                if name in GUNS:
                    self.icon(name, x, y - 9, 70, 40)
                elif name in SKINS:
                    self.hero(x, y + 14, name, .75)
                self.text(name, x, y + 22, 14, white)
                self.text("*" * st, x, y + 33, 22, SCOL[st])
            self.text("tap to continue", 240, 255, 16, white)
        if self.click:
            self.click = False
            if t < charge:
                a[0] = charge
            else:
                self.anim = None

    def go(self, scene):
        self.scene, self.msg, self.paused = scene, [], False
        self.trans = 18
        self.page = (S["unlocked"] - 1) // 10 if scene == "levels" else 0

    def turn_page(self, d):
        last = {"levels": (LEVELS - 1) // 10, "guns": (len(GUNS) - 1) // 10, "skins": (len(SKINS) - 1) // 10}.get(self.scene)
        if last is not None and 0 <= self.page + d <= last:
            self.page += d
            self.trans = 10

    def start(self, level):
        self.game = Game(level)
        self.go("play")
        self.buffer, self.hold_fire = 0, True

    def talk(self):
        g = self.game
        who, line = g.lines[g.line]
        white = (255, 255, 255)
        D.rect(self.screen, (0, 0, 0), (0, 0, W, 26))
        self.portrait(who, 330 if who else 22, 40 if who else 74)
        D.rect(self.screen, (15, 12, 30), (10, 200, 460, 62), radius=6)
        D.rect(self.screen, SCOL[5], (10, 200, 460, 62), 2, radius=6)
        self.text(g.foe_name if who else S["skin"], 240, 212, 22, SCOL[5])
        self.text(line, 240, 232, 22, white)
        self.text("tap to continue", 240, 252, 16, (170, 170, 190))
        if self.click:
            self.click, self.buffer = False, 0
            g.line += 1
            if g.line >= len(g.lines):
                g.state, g.inv = "play", 60
                self.hold_fire = True

    # ── صحنه‌ی بازی ──
    def draw_game(self):
        g, sc = self.game, self.screen
        name, sky_, soil, grass, effect = g.theme
        moving = not self.paused
        cam, t = g.cam + (random.randint(-2, 2) if g.shake > 0 and moving else 0), g.tick
        g.shake -= moving
        draw_scene(sc, g.theme, t, cam)
        self.traps_art(g, cam, t)
        for r in g.plats:
            rx = r.x - cam
            if rx > W or rx + r.w < 0:
                continue
            D.rect(sc, soil, (rx, r.y, r.w, r.h))
            D.rect(sc, shade(soil, .7), (rx, r.y + r.h - 2, r.w, 2))
            D.rect(sc, grass, (rx, r.y, r.w, 3))
            D.line(sc, shade(grass, 1.5), (rx, r.y), (rx + r.w, r.y), .5)
            for x in range(r.x, r.right, 7):
                if -5 < x - cam < W:
                    D.line(sc, grass, (x - cam, r.y), (x - cam + math.sin(t / 20 + x) * 2, r.y - 3 - x % 3), .5)
                    D.rect(sc, shade(soil, .55), (x - cam, r.y + 5 + x % 4, 2, 2))
                    D.rect(sc, shade(soil, 1.25), (x - cam + 3, r.y + 4 + x * 3 % 5, 1.5, 1))
        for r in g.spikes:
            for i in range(0, r.w, 8):
                x = r.x - cam + i
                D.polygon(sc, (225, 225, 235), [(x, GROUND), (x + 4, r.y), (x + 8, GROUND)])
                D.polygon(sc, (150, 150, 170), [(x + 4, r.y), (x + 8, GROUND), (x + 4, GROUND)])
        for saw in g.saws:
            for i in range(8):
                a = t / 5 + i * .785
                D.line(sc, (210, 210, 220), (saw[0] - cam, GROUND - 4), (saw[0] - cam + math.cos(a) * 10, GROUND - 4 + math.sin(a) * 10), 2)
            D.circle(sc, (120, 120, 135), (saw[0] - cam, GROUND - 4), 5)
        for d in g.drops:
            x, y = d[0] - cam + 4, d[1] + math.sin(t / 8) * 2
            col = (80, 255, 255) if isinstance(d[2], int) else {"heart": (255, 70, 90), "ammo": (120, 230, 80), "coin": (255, 215, 0)}[d[2]]
            for i in range(3):
                D.circle(sc, col, (x, y), 8 + i * 4 + math.sin(t / 6 + i) * 2, .5)
            D.line(sc, col, (x, y - 8), (x, y - 30 - math.sin(t / 5) * 8), 1)
            D.circle(sc, col, (x, y), 4)
            D.circle(sc, (255, 255, 255), (x, y), 5, 1)
        for e in g.enemies:
            x, y = e.x - cam, e.y
            if not -90 < x < W + 90:
                continue
            self.enemy(e, x, y, g.theme, t)
            D.rect(sc, (60, 0, 0), (x, y - 12, e.w, 3))
            D.rect(sc, (240, 60, 60), (x, y - 12, e.w * max(0, e.hp) / e.maxhp, 3))
            if e.burn > 0:
                for i in range(3):
                    D.circle(sc, (255, 150, 40), (x + 3 + i * 4, y + e.h - (t + i * 7) % e.h), 1.5)
            if e.slow > 0:
                D.line(sc, (150, 230, 255), (x - 2, y + e.h), (x + e.w + 2, y + e.h), 2)
            if e.stun > 0:
                for i in range(3):
                    D.circle(sc, (255, 240, 80), (x + e.w / 2 + math.cos(t / 5 + i * 2.1) * 8, y - 4 + math.sin(t / 5 + i * 2.1) * 3), 1.5)
        p = g.p
        tx, ty = aim_point(self)
        mouse = (tx, ty)
        x, y = p.x - cam, p.y
        melee = GUNS[S["gun"]][7] == "melee"
        hold = None
        if g.inv <= 0 or g.inv % 8 < 4:
            moving_x = abs(g.vx) > .2 and p.ground
            frame = 14 if not p.ground or getattr(g, 'dash', 0) else int(p.x / 3.5) % 12 if moving_x else 12 + (self.t // 40) % 2
            hold = rig_in_game(self, sc, g, frame, x, y, mouse)
        for i, idx in enumerate(S["worn"]):
            if idx >= 0:
                col = GUNS[list(GUNS)[idx // 3 % len(GUNS)]][6]
                D.rect(sc, col, (x + 3, y + (-9, 9, 16)[i], 5, 1.5))
        if SKIN_DATA[S["skin"]].get("aura"):
            for j in range(5):
                up = (t * .5 + j * 7) % 28
                D.circle(sc, SKIN_DATA[S["skin"]]["aura"], (x + 5 + math.sin(t / 14 + j * 2) * 9, y + 18 - up), 1)

        # سلاح در دست
        gun = GUNS[S["gun"]]
        a = math.atan2(mouse[1] - y - 9, mouse[0] - x - 5)
        hx, hy = hold["grip"] if hold else (x + 5 + 4 * g.face, y + 8)
        if hold and hold.get("angle") is not None and not melee:
            a = hold["angle"]  # سلاحِ پایین‌گرفته هنگام ایستادن
        if melee:
            swing = (5 - g.swing) * .34 if g.swing > 0 else -1.1 + math.sin(t / 15) * .12
            angles = [a + (swing - i * .35) * g.face for i in (2, 1, 0)] if g.swing > 0 else [a + swing * g.face]
        else:
            kick = max(0, g.flash)
            angles = [a + (g.reloading * .42 if g.reloading else -kick * .07 * g.face)]
            if not hold:
                hx, hy = hx - math.cos(a) * kick, hy - math.sin(a) * kick
        src = gun_image(S["gun"], .72)
        gx, gy = (GRIP[0] + 1) * .72, (GRIP[1] + 1) * .72
        art_ = pygame.Surface((int((src.get_width() - gx) * 2), int(gy * 2)), pygame.SRCALPHA)
        art_.blit(src, (art_.get_width() / 2 - gx, 0))
        if math.cos(a) < 0:
            art_ = pygame.transform.flip(art_, False, True)
        for i, ang in enumerate(angles):
            rot = pygame.transform.rotate(art_, -math.degrees(ang))
            rot.set_alpha(255 if i == len(angles) - 1 else 80 + i * 50)
            if not hold:
                sc.blit(rot, rot.get_rect(center=(int(hx * SS), int(hy * SS))))
        if hold:
            hold["front"](angles)
        reach = hold["reach"] / SS if hold else (src.get_bounding_rect().right - gx) / SS
        tip = (hx + math.cos(a) * reach, hy + math.sin(a) * reach)
        if gun[0] >= 4:
            for i in range(3):
                D.circle(sc, gun[6], (tip[0] + math.cos(t / 5 + i * 2) * 5, tip[1] + math.sin(t / 5 + i * 2) * 5), .8)
        if g.flash > 0 and not melee:
            for i in range(6):
                v = i * 1.05 + t
                D.line(sc, (255, 240, 150), tip, (tip[0] + math.cos(v) * g.flash * 2, tip[1] + math.sin(v) * g.flash * 2), 1.5)
            D.circle(sc, gun[6], tip, g.flash)
        for s in g.shots:
            pos = (s["x"] - cam, s["y"])
            D.line(sc, s["color"], (pos[0] - s["vx"] * 1.8, pos[1] - s["vy"] * 1.8), pos, 2)
            D.circle(sc, s["color"], pos, 4 if s["special"] == "boom" else 2.5)
            D.circle(sc, shade(s["color"], 1.7), pos, 1.2)
            D.circle(sc, s["color"], pos, 5 + t % 3, .5)
        for f in g.fx:
            D.rect(sc, f[5], (f[0] - cam, f[1], 2, 2))
        for b in g.booms[:]:
            D.circle(sc, (255, 170, 40), (b[0] - cam, b[1]), 45 - b[2] * 3, 3)
            D.circle(sc, (255, 240, 170), (b[0] - cam, b[1]), max(0, 30 - b[2] * 2), 1)
            if moving:
                b[2] -= 1
                if b[2] <= 0:
                    g.booms.remove(b)
        g.draw_effects(sc, cam)
        if g.dying > 0:
            self.death_anim(g, g.death[0] - cam, g.death[1], 150 - g.dying)
        for f in g.lights:
            D.circle(sc, f[5], (f[0] - cam, f[1]), 1 + f[4] // 18)
        if effect == "dark":
            veil = pygame.Surface((W * SS, H * SS))
            veil.fill((0, 0, 0))
            veil.set_colorkey((255, 0, 255))
            D.circle(veil, (255, 0, 255), (x + 5, y + 9), 125)
            veil.set_alpha(190)
            sc.blit(veil, (0, 0))
        if melee and g.swing > 0:
            for j in range(3):
                rad = 18 + gun[0] * 3 - j * 5
                D.arc(sc, (255, 255, 255) if j == 0 else gun[6], (x + 5 - rad, y + 10 - rad, rad * 2, rad * 2), -a - 1.2, -a + 1.2, 3 - j * .7)
        for nx, ny, txt, life, crit in g.nums[-30:]:
            self.text(txt, nx - cam, ny, 22 if crit else 16, (255, 220, 40) if crit else (255, 255, 255), True)
        self.draw_hud()
        if g.cut > 0:
            self.draw_cutin()
        D.circle(sc, (255, 255, 255), mouse, 5, 1)

    def draw_hud(self):
        g, sc, p = self.game, self.screen, self.game.p
        white = (255, 255, 255)
        melee = GUNS[S["gun"]][7] == "melee"
        D.rect(sc, (20, 8, 14), (6, 6, 104, 18), radius=4)
        D.rect(sc, (60, 0, 0), (8, 8, 100, 8), radius=2)
        D.rect(sc, (230, 50, 60), (8, 8, max(0, g.hp) * 100 / g.maxhp, 8), radius=2)
        D.rect(sc, (30, 30, 30), (8, 18, 100, 4))
        D.rect(sc, (255, 90, 60) if g.tired else (80, 220, 255), (8, 18, g.stam, 4))
        have, spare = g.ammo()
        label = "RELOADING..." if g.reloading else S["gun"] if melee else f"{S['gun']}  {have}/{spare}"
        self.icon(S["gun"], 22, 34, 30, 16)
        self.text(label, 74, 34, 16, white, True)
        self.text(getattr(g, "title", "") or f"{g.n}. {g.theme[0]}   Enemies {len(g.enemies)}   Coins {S['coins']}", W // 2 + 38, 12, 16, white, True)
        self.text(g.note or ("AUTO FIRE" if self.auto else ""), W // 2, 56, 16, white, True)
        if g.enemies and all(abs(e.x - p.x) > 260 for e in g.enemies):
            self.text(">>>" if g.enemies[0].x > p.x else "<<<", W // 2, 40, 22, white, True)
    PAUSE_RECT = (452, 5, 22, 19)

    def over_pause_button(self, pos):
        x, y, w, h = self.PAUSE_RECT
        return x - 3 <= pos[0] <= x + w + 3 and y - 3 <= pos[1] <= y + h + 3

    def draw_cutin(self):
        g, sc = self.game, self.screen
        name, kind, elem, _ = g.pending
        col = ELEMENTS[elem]
        k = min(1, (75 - g.cut) / 14)
        D.polygon(sc, (8, 6, 16), [(0, 72), (W, 46), (W, 196), (0, 222)])
        D.line(sc, col, (0, 72), (W, 46), 3)
        D.line(sc, col, (0, 222), (W, 196), 3)
        for i in range(34):
            x = (i * 71 - g.cut * 34) % (W + 80) - 40
            y = 78 + i * 37 % 112
            D.line(sc, col if i % 2 else shade(col, 1.6), (x, y), (x + 40 + i % 5 * 9, y - 2), 1)
        hero = skin_image(S["skin"], 12, 1, 2.4)
        sc.blit(hero, (int((-90 + k * 100) * SS), int(58 * SS)))
        self.icon(S["gun"], 400 - (1 - k) * 120, 172, 130, 52)
        self.text("ULTIMATE", 260 + (1 - k) * 200, 92, 22, SCOL[5], True)
        self.text(name.upper(), 270 + (1 - k) * 260, 123, 40, col, True)
        self.text(f"{elem.title()} - {ELEMENT_INFO[elem]}", 270 + (1 - k) * 320, 148, 16, (255, 255, 255), True)

    def draw_pause(self):
        g, sc = self.game, self.screen
        self.panel(130, 24, 220, 226, alpha=245)
        self.text("PAUSED", 240, 46, 40)
        self.text(f"Level {g.n} - {g.theme[0]}", 240, 68)
        for i, (nm, kind, elem) in enumerate(WEAPON_SKILLS[S["gun"]]):
            self.text(f"{i + 1}. {nm}  ({ELEMENT_INFO[elem]})", 240, 85 + i * 12, 14)
        if self.button("Resume", 240, 136, 150):
            self.paused, self.hold_fire = False, True
        if self.button("Restart", 240, 161, 150):
            self.start(g.n)
        if self.button("Levels", 240, 186, 150):
            save()
            self.go("levels")
        if self.button("Main Menu", 240, 211, 150):
            save()
            self.go("menu")

    def intro_frame(self):
        sc, t = self.screen, self.intro
        sc.fill((12, 10, 28))
        for i in range(60):
            D.rect(sc, (120, 120, 200), ((i * 97 - t * (1 + i % 4)) % W, i * 41 % H, 1 + i % 4, 1))
        for i, ch in enumerate("PIXEL SHOOTER"):
            k = max(0, min(1, (t - i * 5) / 30))
            y = -30 + 140 * k + (math.sin((t - i * 5) / 5) * 4 if k == 1 else 0)
            self.text(ch, 138 + i * 17, y, 40, SCOL[5])
        x = t * 3 - 30
        self.hero(x, 222, S["skin"], 1.5, t / 5)
        for i in range(3):
            D.circle(sc, (255, 200, 80), (x + 30 + (t * 9 + i * 60) % 200, 200), 3)
        self.text("tap to skip", 240, 255, 16, (255, 255, 255))
        self.intro += 1
        if self.intro > 180 or self.click:
            self.intro, self.click = 999, False

    def play_frame(self):
        g = self.game
        pressed = pygame.mouse.get_pressed()[0]
        if self.paused:
            self.draw_game()
            self.draw_pause()
            return
        if g.state == "play" and self.click and self.over_pause_button(mouse_pos()):
            self.paused, self.click, self.buffer = True, False, 0
            self.draw_game()
            return
        self.hold_fire = self.hold_fire and pressed
        self.buffer -= 1
        firing = not self.hold_fire and (self.auto or self.buffer > 0 or (pressed and not self.over_pause_button(mouse_pos())))
        g.update(pygame.key.get_pressed(), mouse_pos(), firing)
        self.draw_game()
        if g.state == "talk":
            self.talk()
        elif g.state != "play":
            win = g.state == "win"
            self.panel(90, 55, 300, 140, alpha=240)
            self.text("VICTORY!" if win else "YOU DIED", 240, 80, 40)
            self.text(f"Coins earned: {g.earned}   Player Lv {S['level']}", 240, 110)
            if S["points"] and self.button(f"LEVEL UP! ({S['points']})", 240, 135, color=self.rarity(5)):
                self.go("upgrade")
            if self.button("Retry", 145, 170, 90):
                self.start(g.n)
            if win and g.n < LEVELS:
                if self.button("Next", 240, 170, 90):
                    self.start(g.n + 1)
            elif self.button("Levels", 240, 170, 90):
                self.go("levels")
            if self.button("Menu", 335, 170, 90):
                self.go("menu")

    # ── منوها ──
    def levels_screen(self):
        sc, white = self.screen, (255, 255, 255)
        last = (LEVELS - 1) // 10
        halves = THEMES[self.page * 2:self.page * 2 + 2]
        for side, th in enumerate(halves):
            layer = pygame.Surface((W * SS, H * SS))
            draw_scene(layer, th, self.t, self.t * .5)
            D.rect(layer, th[2], (0, GROUND, W, H - GROUND))
            D.rect(layer, th[3], (0, GROUND, W, 3))
            # هر نیمه مرکز منظره را نشان می‌دهد
            sc.blit(layer, (side * W // 2 * SS, 0), pygame.Rect(W // 4 * SS, 0, W // 2 * SS, H * SS))
        D.line(sc, white, (240, 0), (240, H), 2)
        for side, th in enumerate(halves):
            cx = 120 + side * 240
            D.rect(sc, (14, 10, 26), (cx - 72, 24, 144, 22), radius=8)
            D.rect(sc, th[3], (cx - 72, 24, 144, 22), 1.5, radius=8)
            self.text(th[0], cx, 35, 22, white)
            for j in range(5):
                i = self.page * 10 + side * 5 + j
                if i >= LEVELS:
                    break
                on = i < S["unlocked"]
                x, y = cx, 62 + j * 29
                left, top, w, h = x - 55, y - 11, 110, 22
                mx, my = mouse_pos()
                hover = on and left <= mx <= left + w and top <= my <= top + h
                face = shade(th[2], 1.25) if hover else shade(th[2], .55) if on else (44, 42, 52)
                D.rect(sc, face, (left, top, w, h), radius=7)
                D.rect(sc, th[3] if on else (110, 108, 120), (left, top, w, h), 2 if i % 5 == 4 else 1, radius=7)
                label = f"Level {i + 1}" + ("  BOSS" if i % 5 == 4 else "") if on else f"{i + 1}  LOCKED"
                self.text(label, x, y, 16, (white if i % 5 != 4 else (255, 220, 90)) if on else (140, 138, 150), True)
                if hover and self.click:
                    self.click = False
                    return self.start(i + 1)
        D.rect(sc, (14, 10, 26), (196, 218, 88, 18), radius=8)
        self.text(f"Page {self.page + 1}/{last + 1}", 240, 227, 16, white)
        if self.button("<", 166, 227, 34, self.page > 0):
            self.turn_page(-1)
        if self.button(">", 314, 227, 34, self.page < last):
            self.turn_page(1)
        D.rect(sc, (14, 10, 26), (150, 3, 180, 17), radius=8)
        self.text(f"Coins {S['coins']}   Lv {S['level']}", 240, 12, 16, white)

    def frame(self):
        sc = self.screen
        self.t += 1
        if self.intro <= 180:
            return self.intro_frame()
        if self.anim:
            return self.gacha_anim()
        if self.scene == "play":
            return self.play_frame()
        if self.scene == "menu":
            self.backdrop()
            self.title()
            self.text(f"Coins {S['coins']}   Lv {S['level']}", 240, 12)
            for label, scene, x, y, w in (("PLAY", "levels", 130, 100, 190), ("Weapons", "guns", 80, 140, 92), ("Skins", "skins", 180, 140, 92),
                                          ("Invoke", "gacha", 80, 175, 92), ("Upgrade", "upgrade", 180, 175, 92), ("Inventory", "inv", 80, 210, 92), ("Forge", "forge", 180, 210, 92)):
                if self.button(label, x, y + math.sin(self.t / 25 + x) * 2, w):
                    self.go(scene)
            if self.button(f"Theme: {THEME_UI[S['theme']][0]}", 130, 248, 140):
                S["theme"] = (S["theme"] + 1) % len(THEME_UI)
                self.trans = 18
                save()
            self.panel(264, 70, 200, 180, alpha=150)
            self.hero(364, 205, S["skin"], 2)
            self.icon(S["gun"], 364, 224, 120, 30)
            self.text(S["skin"], 364, 82, 22)
            return
        if self.scene == "levels":
            self.levels_screen()
        else:
            self.backdrop()
            self.text(f"Coins {S['coins']}   Lv {S['level']}  XP {S['xp']}/{xp_need()}", 240, 10)
            getattr(self, self.scene + "_screen")()
        if self.scene != "menu" and self.button("Back", 240, 254, 80, h=18):
            self.go("menu")

    def upgrade_screen(self):
        self.text(f"Skill points: {S['points']}", 240, 50, 22)
        for i, (key, label) in enumerate((("hp", "Max HP +20"), ("dmg", "Damage +5%"), ("spd", "Speed +"))):
            if self.button(f"{label}  [{S[key]}]", 240, 90 + i * 35, 180, S["points"] > 0):
                S[key] += 1
                S["points"] -= 1
                save()

    def guns_screen(self):
        self.text(f"WEAPONS - slot {self.slot + 1}", 240, 23, 22)
        self.panel(6, 32, 468, 19)
        sk = WEAPON_SKILLS[S["gun"]]
        self.text(f"{S['gun']}:  " + "  |  ".join(("ULT " if i == 2 else "") + f"{n} ({ELEMENT_INFO[e]})" for i, (n, _, e) in enumerate(sk)), 240, 42, 14)
        last = (len(GUNS) - 1) // 10
        if self.button("<", 100, 254, 34, self.page > 0, h=18):
            self.turn_page(-1)
        if self.button(">", 380, 254, 34, self.page < last, h=18):
            self.turn_page(1)
        for i, (name, gun) in enumerate(list(GUNS.items())[self.page * 10:self.page * 10 + 10]):
            left, y, lvl = 6 + i % 2 * 236, 72 + i // 2 * 37, S["guns"].get(name, 0)
            price = PRICE.get(gun[0])
            self.panel(left, y - 17, 232, 34, SCOL[gun[0]], 205)
            self.icon(name, left + 35, y, 62, 30)
            label = f"{name} {gun[0]}* " + (f"Lv{lvl}" if lvl else f"${price}" if price else "Invoke")
            if name in S["slots"]:
                label = f"[{S['slots'].index(name) + 1}] " + label
            if self.button(label, left + 121, y, 108, bool(lvl) or bool(price and S["coins"] >= price), self.rarity(gun[0]), 24):
                if not lvl:
                    S["coins"] -= price
                    S["guns"][name] = 1
                if name not in S["slots"]:
                    S["slots"][self.slot] = name
                S["gun"] = name
                save()
            cost = lvl * gun[0] * 120
            if 0 < lvl < 5 and self.button(f"UP ${cost}", left + 203, y, 52, S["coins"] >= cost):
                S["coins"] -= cost
                S["guns"][name] += 1
                save()

    def inv_screen(self):
        for i in range(2):
            mark = "> " if self.slot == i else ""
            if self.button(f"{mark}Slot {i + 1}: {S['slots'][i] or 'empty'}", 130 + i * 220, 28, 200):
                self.slot = i
                self.go("guns")
        self.text(f"Armor -{bonus('armor'):.0%}   Damage +{bonus('dmg'):.0%}   Speed +{bonus('spd'):.0%}", 240, 49)
        for i in range(30):
            name, kind, val = gear(i)
            own, on = i in S["armor"], i in S["worn"]
            label = ("> " if on else "") + (name if own else "???")
            if self.button(label, 50 + i % 5 * 95, 70 + i // 5 * 28, 92, own, self.rarity(1 + i // 6)):
                S["worn"][i % 3] = -1 if on else i
                save()

    def skins_screen(self):
        last = (len(SKINS) - 1) // 10
        owned = sum(n in S["skins"] for n in SKINS)
        self.text(f"SKINS  {owned}/{len(SKINS)}   -   page {self.page + 1}/{last + 1}", 240, 23, 22)
        if self.button("<", 100, 254, 34, self.page > 0, h=18):
            self.turn_page(-1)
        if self.button(">", 380, 254, 34, self.page < last, h=18):
            self.turn_page(1)
        for i, (name, skin) in enumerate(list(SKINS.items())[self.page * 10:self.page * 10 + 10]):
            x, own, price = 48 + i % 5 * 96, name in S["skins"], PRICE.get(skin[0])
            y = 33 + i // 5 * 106
            self.panel(x - 46, y, 92, 104, SCOL[skin[0]], 205)
            self.hero(x, y + 57, name, 1.3, self.t / 9 if S["skin"] == name else None)
            self.text(f"{name} {skin[0]}*", x, y + 65, 16, self.rarity(skin[0]))
            self.text(f"dmg+{BONUS[name][0]} spd+{BONUS[name][1]}", x, y + 76, 14)
            label = "Equipped" if S["skin"] == name else "Equip" if own else f"${price}" if price else "Gacha"
            if self.button(label, x, y + 91, 76, own or bool(price and S["coins"] >= price), h=18):
                if not own:
                    S["coins"] -= price
                    S["skins"].append(name)
                S["skin"] = name
                save()

    def gacha_screen(self):
        sc = self.screen
        for i, banner in enumerate(BANNERS):
            x, color = 85 + i * 155, ((90, 180, 255), (255, 110, 90), (200, 120, 255))[i]
            self.panel(x - 70, 35, 140, 195, color, 225)
            self.text(("GUN", "BLADE", "SKIN")[i] + " BANNER", x, 50, 22, color if S["theme"] != 1 else shade(color, .6))
            bob = math.sin(self.t / 18 + i * 2) * 4
            for j in range(8):
                ang = self.t / 40 + j * .785
                D.circle(sc, color, (x + math.cos(ang) * 50, 100 + math.sin(ang) * 34), 2)
            if banner == "skin":
                self.hero(x, 128 + bob, "Angel", 1.6)
            else:
                self.icon("Galaxy" if banner == "gun" else "Excalibur", x, 100 + bob, 104, 56)
            self.text(f"5* in {90 - S['pities'].get(banner, 0)}", x, 145, 16, self.rarity(5))
            for count, y in ((1, 175), (10, 207)):
                if self.button(f"x{count}  ${count * 100}", x, y, 110, S["coins"] >= count * 100):
                    S["coins"] -= count * 100
                    self.msg = [spin(banner) for _ in range(count)]
                    self.anim = [0]
                    save()
        self.text("  ".join(f"{s}*:{r}%" for s, r in RATES.items()), 240, 24)

    def effects(self):
        sc, accent = self.screen, THEME_UI[S["theme"]][2]
        for r in self.ripples[:]:
            r[2] += 1
            x, y, a = r
            D.circle(sc, accent, (x, y), a * 2, max(1, 4 - a // 4))
            for i in range(8):
                D.rect(sc, (255, 255, 255), (x + math.cos(i * .785) * a * 3, y + math.sin(i * .785) * a * 3, 2, 2))
            if a > 14:
                self.ripples.remove(r)
        if self.trans:
            self.trans -= 1
            for i in range(9):
                D.rect(sc, (10, 8, 24), (0, i * 30, W * self.trans / 18, 30) if i % 2 else (W - W * self.trans / 18, i * 30, W, 30))

    def run(self):
        clock, running = pygame.time.Clock(), True
        while running:
            self.click = False
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    self.click = True
                    self.ripples.append([ev.pos[0] / SS, ev.pos[1] / SS, 0])
                    self.buffer = 8 if self.scene == "play" and not self.paused else 0
                elif ev.type == pygame.KEYDOWN:
                    self.key(ev.key)
                elif ev.type == pygame.MOUSEWHEEL:
                    if self.scene == "play" and not self.paused:
                        self.game.switch()
                    elif self.scene != "play" and ev.y:
                        self.turn_page(-1 if ev.y > 0 else 1)
            self.frame()
            self.effects()
            pygame.display.flip()
            clock.tick(60)
        save()
        pygame.quit()


# ═════════════════════ آپدیت: سرها، دشمن‌ها، باس‌ها، کات‌سین و Dash ═════════════════════
BLINK = False
INK = (22, 14, 30)
# شکل صورت‌ها (مختصات نسبت به x=40 و بالای سر)
SHAPES = {
    "square": [(-11, 4), (12, 4), (13, 21), (8, 27), (-7, 27), (-11, 20)],
    "vchin": [(-11, 6), (-4, 2), (8, 2), (13, 8), (12, 18), (4, 28), (-8, 20)],
    "long": [(-8, 2), (9, 2), (11, 22), (7, 30), (-3, 30), (-9, 22)],
    "wide": [(-13, 8), (-8, 4), (10, 4), (14, 10), (14, 21), (7, 26), (-7, 26), (-13, 20)],
    "hex": [(-6, 2), (7, 2), (13, 13), (7, 27), (-4, 27), (-11, 13)],
    "soft": [(-10, 7), (-5, 3), (7, 3), (12, 8), (12, 20), (6, 26), (-3, 26), (-10, 19)],
}
# نام: شکل، چشم، رنگ چشم، دهان، مو، رنگ مو، تزئینات
HEADS = """Hero|vchin|big|50,120,220|grin|spiky|120,70,36|band
Forest|soft|big|60,170,80|smile|long|170,100,40|ears leafcrown
Ninja|hex|slit|220,40,60|none|none|0,0,0|hood mask band
Robot|square|visor|0,230,255|grid|none|0,0,0|antenna bolts
King|wide|calm|60,80,160|flat|short|205,195,185|crown beard
Miner|wide|dot|80,50,30|grin|short|96,60,34|helmetlamp beard
Pirate|square|patch|90,60,30|gold|long|40,26,20|tricorn scar beard
Samurai|hex|angry|200,120,30|none|none|0,0,0|kabuto mask
Phoenix|vchin|glow|255,230,80|smile|flame|255,120,20|gem
Void|long|glow|200,110,255|none|none|0,0,0|hood darkface horns3
Knight|square|slit|120,200,255|none|none|0,0,0|greathelm plume
Viking|wide|angry|80,160,220|grit|braids|230,130,40|hornhelm beard
Wizard|long|calm|90,90,220|none|long|236,236,242|wizhat longbeard
Cowboy|square|calm|110,70,40|smirk|short|150,90,40|cowhat scarfmask
Astronaut|soft|big|40,110,200|smile|short|80,50,30|bubble
Pharaoh|vchin|kohl|40,150,160|flat|none|0,0,0|nemes goatee
Archer|soft|calm|100,130,60|flat|bob|180,130,60|featherhat ears
Spartan|square|angry|130,80,30|grit|none|0,0,0|spartan
Ronin|long|closed|60,40,40|smirk|long|40,34,38|kasa scar
Kunoichi|vchin|lash|230,60,140|none|tail|34,24,46|flower mask
Geisha|soft|lash|80,40,40|lips|bun|26,20,30|pins blush
Vampire|vchin|glow|230,20,40|fangs|slick|22,16,26|ears
Necromancer|long|glow|110,255,140|skull|long|200,210,200|skullcap
Paladin|soft|big|60,110,220|smile|long|250,214,110|wingcirclet
Gladiator|wide|dot|60,40,20|grit|mohawk|60,34,20|scar glad
Cyberpunk|hex|visor|255,40,170|smirk|mohawk|255,40,170|headset
Hacker|long|glasses|70,255,110|flat|bob|40,60,44|hood
Diver|wide|big|40,150,170|flat|short|90,60,30|divehelm
Firefighter|square|dot|70,45,30|grin|short|160,80,30|firehat soot
Soldier|square|angry|80,110,60|flat|short|70,54,30|armyhelm warpaint
Pahlevan|wide|angry|60,40,24|smile|short|40,24,20|zurkhane bigstache
Detective|long|calm|70,90,100|smirk|short|90,60,36|fedora bigstache
Santa|wide|closed|40,80,140|none|short|250,250,255|santahat longbeard blush
Frost Queen|vchin|lash|90,200,255|lips|long|224,242,255|icecrown
Druid|hex|calm|130,200,60|none|long|130,150,90|antlers longbeard
Monk|soft|closed|80,40,20|smile|none|0,0,0|dots beads
Assassin|hex|slit|200,30,40|none|none|0,0,0|hood darkface mask
Steampunk|soft|monocle|170,110,40|smirk|bob|170,80,36|tophat
Demon|hex|glow|255,200,30|fangs|flame|90,10,20|bighorns ears
Angel|soft|closed|90,140,230|smile|long|255,222,130|halo blush"""
HEADS = {r.split("|")[0]: r.split("|")[1:] for r in HEADS.split("\n")}


def new_head(s, name, y, wave):
    d = SKIN_DATA[name]
    shape, eye, ec, mouth, hair, hc, extra = HEADS[name]
    ec, hc = tuple(map(int, ec.split(","))), tuple(map(int, hc.split(",")))
    ex_ = extra.split()
    skin, acc, main = d.get("skin", FAIR), d["accent"], d["shirt"]
    if name == "Robot":
        skin = (170, 182, 204)

    def P(c, *pts, w=0):
        pygame.draw.polygon(s, c, [(40 + a, y + b) for a, b in pts], w)

    def R(c, a, b, w, h, rad=0):
        pygame.draw.rect(s, c, (40 + a, y + b, w, h), border_radius=rad)

    def C(c, a, b, r, w=0):
        pygame.draw.circle(s, c, (40 + a, y + b), r, w)

    def L(c, a, b, w=1):
        pygame.draw.line(s, c, (40 + a[0], y + a[1]), (40 + b[0], y + b[1]), w)

    if hair == "long":
        P(shade(hc, .75), (-12, 6), (6, 4), (-2, 22), (-6, 34 + wave), (-11, 29), (-16, 33 + wave), (-14, 14))
    elif hair == "tail":
        P(hc, (-8, 5), (-18, 8), (-24 - wave, 24), (-18, 34 + wave), (-15, 18), (-8, 13))
        R(acc, -13, 6, 4, 7)
    R(shade(skin, .7), -3, 24, 8, 8)
    pts = SHAPES[shape]
    P(skin, *pts)
    P(shade(skin, .82), pts[-1], pts[-2], (-5, 17), (-9, 10))
    P(INK, *pts, w=1)
    if "ears" in ex_:
        P(skin, (-8, 13), (-17, 6), (-9, 20))
        L(shade(skin, .7), (-14, 9), (-9, 16))
    else:
        R(shade(skin, .88), -9, 14, 4, 7, 2)
        R(shade(skin, .65), -8, 16, 1, 3)
    if "darkface" in ex_:
        P((14, 8, 24), (-7, 8), (12, 8), (12, 22), (-5, 22))
    # چشم‌ها
    for a, w in ((0, 6), (8, 4)):
        brow = shade(hc if sum(hc) else skin, .5)
        if eye == "visor":
            continue
        if eye == "patch" and a == 8:
            R(INK, a - 1, 11, 7, 8, 2)
            L(INK, (-10, 5), (13, 17))
        elif BLINK or eye == "closed":
            L(INK, (a, 16), (a + w // 2, 17 if eye == "closed" else 16))
            L(INK, (a + w // 2, 17 if eye == "closed" else 16), (a + w - 1, 16))
        elif eye == "glow":
            R(ec, a, 14, w, 3)
            R((255, 255, 255), a + w - 2, 15, 2, 1)
        elif eye == "slit":
            R(INK, a - 1, 13, w + 2, 4)
            R(ec, a + 1, 14, w - 2, 2)
        elif eye == "dot":
            R(INK, a + 1, 13, 3, 5, 1)
            R((255, 255, 255), a + 2, 14, 1, 1)
        else:
            h = {"big": 7, "lash": 6, "angry": 4}.get(eye, 4)
            top = 16 - h // 2 - (1 if eye == "big" else 0)
            R((250, 250, 255), a, top, w, h, 1)
            R(ec, a + w - 3, top, 3, h)
            R(INK, a + w - 2, top + 1, 2, max(2, h - 3))
            R((255, 255, 255), a + w - 2, top + 1, 1, 1)
            L(INK, (a, top - 1), (a + w, top - 1))
            if eye == "lash":
                L(INK, (a + w - 1, top), (a + w + 2, top - 3))
            if eye == "kohl":
                L(INK, (a - 3, top + h + 1), (a + w, top), 2)
        L(brow, (a - 1, 9 if eye != "angry" else 8), (a + w, 9 if eye != "angry" else 12), 2)
    if eye == "visor":
        R(INK, -5, 11, 19, 8, 2)
        R(ec, -3, 13, 16, 4)
        R((255, 255, 255), (pygame.time.get_ticks() // 90) % 12 - 2 if BLINK else 8, 13, 3, 2)
    elif eye in ("glasses", "monocle"):
        for a in ((-1, 8) if eye == "glasses" else (8,)):
            pygame.draw.rect(s, BRASS if eye == "monocle" else ec, (40 + a - 1, y + 11, 8, 9), 1, 3)
        L(BRASS, (6, 14), (8, 14))
    L(shade(skin, .7), (8, 17), (10, 20))
    lip = (150, 60, 70)
    if mouth == "smile":
        L(lip, (3, 22), (6, 24)), L(lip, (6, 24), (10, 22))
    elif mouth in ("grin", "grit", "gold", "fangs"):
        R(INK, 2, 21, 9, 4, 1)
        R((250, 250, 250), 3, 22, 7, 1 if mouth == "fangs" else 2)
        if mouth == "grit":
            L(INK, (6, 21), (6, 24))
        if mouth == "gold":
            R(GOLD, 7, 22, 2, 2)
        if mouth == "fangs":
            R((255, 255, 255), 3, 22, 1, 4), R((255, 255, 255), 9, 22, 1, 4)
    elif mouth == "lips":
        P((200, 30, 70), (4, 22), (7, 21), (10, 22), (7, 24))
    elif mouth in ("flat", "smirk"):
        L(lip, (3, 23), (10, 23 if mouth == "flat" else 21))
    elif mouth in ("grid", "skull"):
        R((60, 70, 90) if mouth == "grid" else (230, 232, 214), 0, 21, 11, 5)
        for a in range(2, 11, 3):
            L(INK, (a, 21), (a, 25))
    # مو
    hl = shade(hc, 1.35)
    cap = [(-12, 15), (-13, 4), (-5, -2), (7, -2), (14, 5), (13, 10), (6, 5), (-3, 8), (-7, 17)]
    if hair == "spiky":
        P(hc, (-11, 18), (-19, 9), (-11, 8), (-16, -2), (-5, 0), (-2, -8), (4, -1), (13, -6), (11, 2), (19, 6), (11, 8), (5, 5), (1, 11), (-4, 8), (-7, 17))
    elif hair == "flame":
        for i in range(5):
            a = -12 + i * 6
            P(mix(hc, (255, 230, 90), (i % 2) * .5), (a - 3, 7), (a - 4 + wave, -7 - (i % 2) * 5), (a + 6, 6))
    elif hair == "mohawk":
        P(hc, (-10, 5), (-13, -7), (-4, -3), (-1, -12), (4, -3), (11, -9), (11, 5))
    elif hair != "none":
        P(hc, *cap)
        if hair == "bob":
            P(hc, (-12, 6), (-4, 8), (-6, 27), (-14, 24))
        if hair == "bun":
            C(hc, -3, -5, 8), C(hl, -5, -7, 2)
        if hair == "slick":
            P(hc, (2, 4), (8, 10), (9, 3))
        if hair == "braids":
            for i in range(5):
                C(shade(hc, 1 - .2 * (i % 2)), -10 - i // 2, 13 + i * 5, 4)
            R(GOLD, -15, 35, 6, 3)
    if hair != "none":
        L(hl, (-6, 1), (5, 0), 2)
    steel, red = (168, 178, 198), (200, 36, 46)
    for x in ex_:
        if x == "band":
            R(acc, -13, 4, 27, 4), R((255, 255, 255), 3, 5, 5, 2)
            P(acc, (-12, 4), (-23, 6 + wave), (-21, 12 + wave), (-12, 8))
        elif x == "leafcrown":
            for i in range(6):
                P((60 + i * 15, 160, 60), (-12 + i * 5, 5), (-9 + i * 5, -4 - i % 2 * 3), (-6 + i * 5, 5))
        elif x == "hood":
            P(main, (-15, 29), (-15, 6), (-5, -5), (9, -4), (16, 7), (16, 14), (10, 7), (-4, 7), (-7, 24))
            L(acc, (-7, 23), (-4, 7)), L(acc, (-4, 7), (10, 7)), L(shade(main, 1.5), (-11, 6), (-3, -2), 2)
        elif x == "mask":
            P(shade(main, .8) if name != "Kunoichi" else acc, (-8, 19), (14, 18), (11, 28), (-4, 29))
            L(INK, (-6, 22), (12, 21))
        elif x in ("antenna", "headset"):
            L(steel, (-6, 3), (-10, -8), 2), C(ec, -10, -9, 3)
            if x == "headset":
                R(INK, -12, 11, 8, 12, 3), R(ec, -10, 14, 3, 6), L(INK, (-7, 22), (3, 27), 2)
        elif x == "bolts":
            for a, b in ((-8, 7), (10, 7), (-8, 23)):
                C((90, 100, 124), a, b, 2)
        elif x == "crown":
            P(GOLD, (-11, 4), (-13, -9), (-6, -2), (0, -11), (6, -2), (14, -9), (12, 4))
            R(shade(GOLD, .7), -11, 1, 23, 3)
            for a, c in ((-7, red), (0, (60, 120, 230)), (7, red)):
                C(c, a, 1, 2)
        elif x in ("beard", "longbeard"):
            bc = d.get("beard", hc)
            n = 41 if x == "longbeard" else 33
            P(bc, (-7, 18), (1, 21), (7, 19), (14, 17), (13, 27), (7, n), (2, n - 4), (-3, n - 3))
            L(shade(bc, .75), (2, 24), (5, n - 3)), L((150, 60, 70), (4, 22), (9, 22))
        elif x == "goatee":
            R(GOLD, 3, 26, 5, 10, 2), R((30, 60, 150), 3, 29, 5, 2)
        elif x == "bigstache":
            P(hc, (6, 19), (14, 19), (17, 16), (15, 23), (6, 22), (-3, 24), (-4, 17), (0, 20))
        elif x == "scar":
            L((150, 70, 70), (10, 5), (13, 22)), L((150, 70, 70), (9, 9), (14, 8))
        elif x == "blush":
            C((244, 140, 150), -2, 21, 2), C((244, 140, 150), 12, 20, 2)
        elif x == "soot":
            R((90, 80, 70), -5, 19, 5, 2), R((90, 80, 70), 10, 9, 3, 2)
        elif x == "warpaint":
            L((50, 80, 40), (-4, 19), (3, 21), 2), L((50, 80, 40), (9, 20), (13, 18), 2)
        elif x == "gem":
            P((255, 240, 120), (6, 3), (9, 7), (6, 11), (3, 7))
        elif x == "horns3":
            for a, h in ((-9, -10), (1, -14), (10, -10)):
                P(acc, (a - 3, 0), (a, h), (a + 3, 0))
        elif x == "bighorns":
            for k in (-1, 1):
                P((236, 222, 190), (k * 6, 3), (k * 17, -2), (k * 19, -13), (k * 12, -5), (k * 4, -1))
        elif x == "helmetlamp" or x == "firehat" or x == "armyhelm":
            c = {"helmetlamp": (240, 196, 30), "firehat": red, "armyhelm": (90, 108, 62)}[x]
            P(c, (-14, 7), (-11, -3), (-3, -7), (7, -6), (13, 0), (17, 8))
            R(shade(c, .7), -16, 6, 34, 3)
            if x == "helmetlamp":
                C((255, 255, 200), 11, 0, 4), C(INK, 11, 0, 4, 1)
            elif x == "firehat":
                P(GOLD, (3, -3), (10, -3), (6, 5))
            else:
                for a, b in ((-8, 0), (2, -4), (9, 2)):
                    C((60, 76, 44), a, b, 2)
        elif x == "tricorn":
            P((30, 26, 34), (-19, 7), (-9, -8), (1, -3), (11, -9), (20, 7)), L(GOLD, (-19, 7), (20, 7), 2), C((240, 240, 230), 1, 1, 3)
        elif x == "kabuto":
            P((70, 28, 40), (-15, 14), (-12, -3), (0, -8), (12, -3), (15, 9), (10, 6), (-8, 7))
            P(GOLD, (1, -5), (-12, -16), (-3, -2)), P(GOLD, (1, -5), (15, -16), (6, -2)), C(red, 1, -2, 3)
        elif x in ("greathelm", "spartan", "glad"):
            c = steel if x == "greathelm" else (206, 150, 66)
            P(c, (-13, 26), (-13, 3), (-4, -5), (8, -4), (15, 5), (15, 11), (-2, 11), (-4, 27))
            P(c, (6, 11), (9, 11), (8, 23))
            L(shade(c, 1.4), (-9, 1), (1, -3), 2)
            if x == "greathelm":
                P(c, (-4, 19), (15, 19), (12, 28), (-4, 28))
                for a in (0, 4, 8):
                    L(INK, (a, 21), (a, 26))
            elif x == "spartan":
                P(red, (-17, 8), (-14, -9), (-2, -14), (14, -9), (11, -3), (-3, -5), (-11, 2))
            else:
                L(shade(c, .6), (-1, -5), (0, -12), 4), R(red, -6, -13, 12, 4)
        elif x == "plume":
            P(acc, (0, -4), (-6, -15), (-18, -11 + wave), (-23, 1 + wave), (-12, -5), (-5, -2))
        elif x == "hornhelm":
            P(steel, (-13, 8), (-9, -4), (2, -7), (11, -3), (14, 8)), R((110, 116, 134), -13, 6, 28, 4), L(steel, (6, 9), (8, 17), 3)
            for k in (-1, 1):
                P((236, 222, 190), (k * 9, 1), (k * 20, -3), (k * 20, -15), (k * 13, -7), (k * 8, -5))
        elif x == "wizhat":
            P((52, 66, 166), (-13, 6), (-4, -10), (-12 + wave, -20), (5, -13), (14, 6))
            R((34, 44, 120), -19, 5, 38, 4, 2), C(GOLD, -1, -2, 2), C(GOLD, 6, 1, 1), C(GOLD, -5, -12, 1)
        elif x in ("cowhat", "fedora", "featherhat", "tophat"):
            c = {"cowhat": (130, 82, 44), "fedora": (110, 84, 60), "featherhat": (70, 110, 50), "tophat": (56, 40, 36)}[x]
            h = -15 if x == "tophat" else -6
            P(c, (-10, 5), (-9, h), (-2, h - 1 if x != "cowhat" else h + 3), (9, h), (11, 5))
            R(shade(c, .75), -18 if x != "featherhat" else -14, 4, 37 if x != "featherhat" else 30, 4, 2)
            R(acc, -10, 1, 21, 3)
            if x == "featherhat":
                P(red, (-7, 1), (-22, -11 + wave), (-12, -8), (-3, -1))
            if x == "tophat":
                for a in (-3, 6):
                    C(BRASS, a, -5, 4), C((150, 230, 230), a, -5, 2)
        elif x == "scarfmask":
            P(red, (-9, 24), (13, 24), (4, 35))
        elif x == "bubble":
            C((220, 232, 255), 1, 14, 20, 2), L((255, 255, 255), (-13, 6), (-7, -1), 2), R((200, 206, 220), -13, 29, 29, 5, 2), C((255, 140, 30), -12, 32, 2)
        elif x == "nemes":
            P(GOLD, (-13, 4), (-4, -5), (8, -5), (14, 6), (-3, 7), (-4, 29), (-15, 29))
            for i in range(5):
                L((30, 70, 170), (-13, 9 + i * 4), (-5, 9 + i * 4), 2)
            L((30, 70, 170), (-5, -2), (9, -2), 2), C(red, 8, 0, 2)
        elif x == "kasa":
            P((196, 164, 96), (-22, 9), (1, -10), (23, 9))
            for a in (-12, 0, 12):
                L((140, 110, 60), (1, -9), (a, 8))
        elif x == "flower" or x == "pins":
            for i in range(5):
                C((255, 160, 200), -10 + math.cos(i * 1.26) * 3, 1 + math.sin(i * 1.26) * 3, 2)
            C(GOLD, -10, 1, 2)
            if x == "pins":
                L(GOLD, (-6, -8), (-17, -14), 2), L(GOLD, (1, -10), (10, -16), 2), C(red, 10, -16, 2), C(red, -17, -14, 2)
        elif x == "skullcap":
            P((226, 230, 214), (-12, 8), (-9, -5), (4, -8), (13, -2), (14, 8), (9, 5), (5, 9), (1, 4))
            C(INK, -3, 0, 3), C(INK, 7, 0, 3), C(ec, -3, 0, 1), C(ec, 7, 0, 1)
        elif x == "wingcirclet":
            R(GOLD, -13, 4, 27, 3), C((60, 120, 240), 5, 5, 2)
            for i in range(3):
                P((250, 250, 255), (-9, 7), (-21 + i * 3, -9 + i * 5), (-5, 3))
        elif x == "divehelm":
            C((222, 172, 70), 1, 13, 20, 5), C((150, 110, 40), 1, 13, 20, 1)
            for a, b in ((-17, 13), (1, -5), (19, 13)):
                C((150, 110, 40), a, b, 2)
        elif x == "zurkhane":
            R(acc, -12, -1, 25, 7, 3), C((40, 200, 200), 3, 2, 3), P((40, 190, 190), (-6, -1), (-13, -13 + wave), (-1, -6))
        elif x == "santahat":
            P(red, (-13, 5), (-6, -9), (8, -8), (-12 + wave, -12), (-21, 6 + wave), (-12, -2))
            P(red, (-13, 5), (-6, -10), (13, 4)), R((250, 250, 255), -14, 2, 29, 6, 3), C((250, 250, 255), -20, 7 + wave, 4)
        elif x == "icecrown":
            for a, h in ((-10, -7), (-4, -11), (2, -15), (8, -9)):
                P((190, 236, 255), (a - 3, 3), (a, h), (a + 3, 3))
            C((60, 140, 255), 2, 0, 2)
        elif x == "antlers":
            for k in (-1, 1):
                for a, b in (((k * 5, 2), (k * 13, -10)), ((k * 9, -4), (k * 20, -6)), ((k * 13, -10), (k * 11, -18))):
                    L((160, 120, 80), a, b, 3)
        elif x == "dots":
            for a in (0, 5, 10):
                C((110, 60, 40), a, 6, 1)
        elif x == "beads":
            for i in range(8):
                C((110, 60, 30), -9 + i * 3, 29 + math.sin(i / 7 * math.pi) * 6, 2)
        elif x == "halo":
            pygame.draw.ellipse(s, GOLD, (29, y - 10 + wave, 24, 7), 2)


# ───── دشمن‌ها: لباس بر اساس تم + سلاح اختصاصی ─────
# لباس: رنگ اصلی، رنگ فرعی، نوع سرپوش
OUTFITS = {
    "leaf": ((70, 130, 60), (150, 100, 50), "leaf"), "frost": ((110, 160, 220), (240, 248, 255), "fur"),
    "sand": ((200, 160, 100), (150, 60, 40), "turban"), "fire": ((90, 30, 26), (255, 130, 30), "horns"),
    "astro": ((190, 200, 220), (0, 220, 200), "helmet"), "grave": ((70, 66, 84), (130, 255, 150), "hood"),
    "tech": ((50, 52, 76), (0, 240, 220), "visor"), "sea": ((30, 110, 130), (240, 130, 110), "fin"),
    "royal": ((110, 40, 70), (240, 196, 70), "crown"), "persia": ((40, 100, 150), (232, 180, 70), "turban"),
    "candy": ((240, 110, 170), (255, 250, 250), "cone"), "gear": ((130, 90, 54), (230, 180, 70), "goggles"),
}
THEME_OUTFIT = dict(zip([t[0] for t in LEVEL_THEMES], (
    "leaf frost sand fire astro leaf grave tech candy grave leaf frost grave sea gear leaf tech frost royal fire astro "
    "astro tech sea grave leaf persia leaf frost sea gear sea tech sand persia royal candy fire leaf persia royal royal").split()))
_foe_cache = {}


def foe_sprite(kind, theme, frame, blink):
    """بوم 64x72، پاها روی y=68، رو به راست"""
    key = (kind, theme, frame, blink)
    if key in _foe_cache:
        return _foe_cache[key]
    s = pygame.Surface((64, 72), pygame.SRCALPHA)
    main, trim, hat = OUTFITS[THEME_OUTFIT[theme]]
    own = ENEMIES[kind][3]
    main, can = mix(main, own, .35), ENEMIES[kind][4]
    dark = shade(main, .6)

    def P(c, *p):
        pygame.draw.polygon(s, c, p)

    def R(c, x, y, w, h, r=0):
        pygame.draw.rect(s, c, (x, y, w, h), border_radius=r)

    def C(c, x, y, r, w=0):
        pygame.draw.circle(s, c, (x, y), r, w)

    def L(c, a, b, w=1):
        pygame.draw.line(s, c, a, b, w)

    def eyes(x, y, c=(255, 220, 40)):
        for ex in (x, x + 8):
            R(INK, ex - 1, y - 1, 6, 5)
            R(c, ex, y + (1 if blink else 0), 4, 1 if blink else 3)

    ph = frame * math.pi / 4
    sw, b = math.sin(ph) * 7, abs(math.cos(ph)) * -2
    arm, body = kind.split() if kind in EXTRA else (None, None)
    if body == "Spider":
        for i in range(4):
            for k in (-1, 1):
                lift = math.sin(ph + i * 1.6 + k) * 4
                kx = 32 + k * (13 + i * 4)
                L(dark, (32, 50), (kx, 38 + i * 4 + lift), 3), L(dark, (kx, 38 + i * 4 + lift), (kx + k * 4, 68), 2)
        pygame.draw.ellipse(s, main, (12, 36 + b, 32, 24)), P(trim, (20, 40 + b), (28, 48 + b), (20, 56 + b), (24, 48 + b))
        C(shade(main, 1.2), 43, 48, 11), eyes(38, 44, (255, 50, 50)), C((255, 90, 90), 44, 40, 2)
        L((240, 240, 230), (44, 56), (46, 62), 2), L((240, 240, 230), (50, 55), (53, 60), 2)
    elif body == "Jelly":
        for i in range(5):
            x = 18 + i * 7
            for j in range(4):
                L(shade(main, 1.2 - j * .15), (x + math.sin(ph + i + j) * 3, 40 + j * 7), (x + math.sin(ph + i + j + 1) * 3, 47 + j * 7), 4 - j)
        pygame.draw.ellipse(s, main, (12, 12 + b, 40, 34)), R(trim, 14, 36 + b, 36, 4, 2)
        pygame.draw.ellipse(s, shade(main, 1.5), (18, 16 + b, 14, 8)), eyes(28, 27 + b, (255, 255, 255))
    elif body == "Raven" or (not body and "fly" in can):
        flap = math.sin(ph) * 14
        for k in (-1, 1):
            P(dark, (32, 36), (32 + k * 18, 18 + flap), (32 + k * 31, 24 + flap), (32 + k * 22, 32 + flap / 2), (32 + k * 25, 42), (32 + k * 14, 40), (32 + k * 10, 48))
            L(trim, (32, 36), (32 + k * 18, 18 + flap), 2)
        if kind == "ghost":
            P(main, (20, 30), (32, 18 + b), (45, 30), (46, 62), (40, 54), (35, 64), (30, 55), (23, 63))
        elif kind == "drone":
            R(main, 19, 28 + b, 28, 20, 6), R(trim, 19, 42 + b, 28, 3), L(trim, (16, 22), (48, 22), 2), L(dark, (32, 28), (32, 22), 3)
        else:
            pygame.draw.ellipse(s, main, (20, 24 + b, 25, 32))
            if kind == "wasp":
                for y in (40, 47):
                    R(INK, 22, y + b, 21, 3)
                P(trim, (28, 54), (37, 54), (32, 67))
            else:
                for k in (-1, 1):
                    P(main, (32 + k * 5, 27), (32 + k * 13, 12), (32 + k * 12, 32))
        if body == "Raven":
            P((240, 180, 40), (43, 34 + b), (56, 38 + b), (43, 43 + b))
        eyes(30, 33 + b, (255, 60, 60)), C(trim, 32, 49 + b, 3)
    elif body == "Plant":
        for k in (-1, 1):
            P((50, 130, 60), (32, 60), (32 + k * 25, 52 + sw / 2), (32 + k * 18, 68))
        L((60, 140, 60), (32, 66), (32 + sw / 2, 40), 7)
        cx = 34 + sw / 2
        for i in range(8):
            a = i * .785 + .39
            P(trim, (cx + math.cos(a - .4) * 12, 30 + math.sin(a - .4) * 12), (cx + math.cos(a) * 22, 30 + math.sin(a) * 22), (cx + math.cos(a + .4) * 12, 30 + math.sin(a + .4) * 12))
        C(main, cx, 30, 15), eyes(cx - 5, 23)
        P(INK, (cx - 8, 34), (cx + 14, 32), (cx + 4, 42))
        for x in range(-5, 11, 5):
            P((245, 245, 230), (cx + x, 33), (cx + x + 2, 38), (cx + x + 4, 33))
    elif kind == "slime" or kind == "bomber":
        q = math.sin(ph) * 3
        if kind == "slime":
            pygame.draw.ellipse(s, main, (14 - q, 40 + q, 36 + q * 2, 28 - q)), pygame.draw.ellipse(s, shade(main, 1.5), (20, 45 + q, 10, 6))
            eyes(30, 52 + q, (255, 255, 255)), P(trim, (26, 42 + q), (31, 32 + q), (36, 42 + q))
        else:
            for k in (-1, 1):
                L(dark, (32 + k * 6, 56), (32 + k * sw, 68), 5)
            C((40, 36, 50), 32, 46 + b, 16), R(trim, 18, 46 + b, 29, 5), C((90, 86, 110), 25, 38 + b, 4)
            eyes(29, 38 + b, (255, 80, 40)), L(BRASS, (32, 30 + b), (38, 20), 3), C((255, 220, 60) if frame % 2 else (255, 90, 30), 39, 19, 4)
    else:  # انسان‌نما (شامل Beast, Mech, Orc, Skeleton)
        skin = {"Beast": (176, 112, 70), "Orc": (110, 170, 80), "Skeleton": (228, 224, 204), "Mech": (150, 170, 190), "imp": (210, 70, 50)}.get(body or kind, (214, 160, 124))
        wide = 3 if body in ("Orc", "Mech") or kind in ("sword", "shield") else 0
        if kind not in ("knife", "archer"):
            P(shade(trim, .55), (24, 32), (34, 32), (26 - abs(sw), 60), (16 - abs(sw), 58 + sw / 3))
        for k, c in ((-1, shade(dark, .75)), (1, dark)):
            fx, lift = 32 + sw * k, max(0, math.cos(ph) * k * 5)
            L(c, (32 + k * 3, 50), (33 + sw * k * .5 + 2, 58 - lift / 2), 7), L(c, (33 + sw * k * .5 + 2, 58 - lift / 2), (fx, 65 - lift), 6)
            R(INK, fx - 4, 63 - lift, 12, 6, 2), R(trim, fx - 3, 63 - lift, 7, 2)
        L(shade(skin, .7), (25, 36 + b), (22 - sw * .5, 48 + b), 6)
        P(main, (22 - wide, 31 + b), (42 + wide, 31 + b), (40, 52 + b), (24, 52 + b))
        P(shade(main, 1.25), (34, 32 + b), (41 + wide, 32 + b), (39, 48 + b))
        if body == "Skeleton":
            for y in (35, 39, 43):
                L(skin, (27, y + b), (38, y + b), 2)
        elif body == "Mech":
            C(INK, 33, 40 + b, 5), C(trim, 33, 40 + b, 3)
        else:
            L(trim, (25, 33 + b), (39, 48 + b), 3)
        R(shade(trim, .7), 23, 49 + b, 19, 4), R(GOLD, 34, 49 + b, 4, 4)
        for x in (23 - wide, 41 + wide):
            C(trim, x, 33 + b, 5), C(shade(trim, 1.4), x - 1, 31 + b, 2)
        y = 8 + b
        P(skin, (23, y + 5), (41, y + 5), (43, y + 18), (37, y + 24), (27, y + 23), (22, y + 16))
        eyes(29, y + 12, (255, 60, 40) if body in ("Orc", "Skeleton", "Mech") else (255, 220, 60))
        L(INK, (31, y + 20), (39, y + 19), 2)
        if body in ("Orc", "Beast"):
            for x in (31, 39):
                P((250, 246, 220), (x - 2, y + 21), (x, y + 15), (x + 2, y + 21))
        if body == "Beast":
            for k in (-1, 1):
                P(skin, (32 + k * 6, y + 7), (32 + k * 15, y - 4), (32 + k * 11, y + 12))
        if hat == "turban":
            pygame.draw.ellipse(s, trim, (19, y - 1, 27, 13)), L(main, (21, y + 8), (42, y + 1), 3), C((80, 220, 230), 39, y + 5, 3), P(trim, (22, y + 8), (15, y + 22), (25, y + 14))
        elif hat == "helmet":
            C(main, 32, y + 13, 16, 3), R(trim, 19, y + 5, 27, 3), L(trim, (24, y), (20, y - 6), 2), C((255, 80, 80), 20, y - 6, 2)
        elif hat == "horns":
            P(dark, (21, y + 10), (24, y + 1), (40, y + 1), (44, y + 10))
            for k in (-1, 1):
                P(trim, (32 + k * 7, y + 3), (32 + k * 17, y - 7), (32 + k * 11, y + 9))
        elif hat == "crown":
            P(trim, (22, y + 8), (21, y - 4), (27, y + 2), (32, y - 6), (37, y + 2), (43, y - 4), (42, y + 8)), C((220, 40, 60), 32, y + 4, 2)
        elif hat == "cone":
            P(trim, (21, y + 8), (32, y - 8), (44, y + 8)), L(main, (26, y + 2), (39, y + 2), 3), C((255, 60, 100), 32, y - 8, 3)
        else:
            P(main, (20, y + 17), (21, y + 3), (30, y - 3), (41, y + 1), (45, y + 9), (27, y + 9), (25, y + 21))
            if hat == "leaf":
                for i in range(4):
                    P((110, 190, 70), (23 + i * 5, y + 3), (25 + i * 5, y - 8), (30 + i * 5, y + 2))
            elif hat == "fur":
                for x in range(22, 46, 4):
                    C(trim, x, y + 9, 3)
            elif hat == "visor":
                R(INK, 27, y + 10, 18, 7, 2), R(trim, 29, y + 12, 15, 1 if blink else 3)
            elif hat == "goggles":
                for x in (31, 40):
                    C(trim, x, y + 7, 4), C((150, 230, 240), x, y + 7, 2)
            elif hat == "fin":
                P(trim, (24, y + 2), (26, y - 9), (38, y))
            elif hat == "hood":
                C(trim, 33, y + 4, 2)
    # سلاح
    weapon = arm or {"knife": "Dagger", "sword": "Sword", "archer": "Bow", "gunner": "Gun", "mage": "Staff", "lancer": "Spear",
                     "shield": "Shield", "ninja": "Katana", "imp": "Trident"}.get(kind)
    hx, hy = 44 - sw * .4, 45 + b
    steel = (210, 220, 236)
    if weapon:
        L(dark, (40, 36 + b), (hx, hy), 6)
    if weapon == "Claw":
        for i in range(3):
            P(steel, (hx, hy - 4 + i * 4), (hx + 15, hy - 3 + i * 5), (hx + 2, hy + i * 4))
    elif weapon == "Dagger":
        P(steel, (hx, hy - 2), (hx + 15, hy - 7), (hx + 3, hy + 2)), L(trim, (hx - 1, hy - 5), (hx + 3, hy + 5), 3)
    elif weapon in ("Sword", "Katana"):
        tip = (hx + 17, hy - 30)
        L(INK, (hx, hy), tip, 8 if weapon == "Sword" else 5), L(steel, (hx, hy), tip, 5 if weapon == "Sword" else 2)
        L(trim, (hx - 4, hy - 6), (hx + 7, hy + 1), 3)
    elif weapon in ("Spear", "Trident"):
        L(WOOD, (hx - 14, hy + 8), (hx + 13, hy - 27), 3)
        for k in ((-6, 0, 6) if weapon == "Trident" else (0,)):
            P(steel, (hx + 9 + k, hy - 23 + k / 2), (hx + 19 + k, hy - 39 + k / 2), (hx + 16 + k, hy - 21 + k / 2))
        P(trim, (hx + 9, hy - 23), (hx + 1, hy - 19), (hx + 6, hy - 14))
    elif weapon == "Bow":
        pygame.draw.arc(s, WOOD, (hx - 12, hy - 20, 22, 40), -1.45, 1.45, 3)
        L((240, 240, 240), (hx, hy - 20), (hx - 6, hy)), L((240, 240, 240), (hx - 6, hy), (hx, hy + 20))
        L(steel, (hx - 6, hy), (hx + 16, hy), 2), P(trim, (hx + 14, hy - 3), (hx + 19, hy), (hx + 14, hy + 3))
    elif weapon == "Staff":
        L(WOOD, (hx, hy + 20), (hx + 4, hy - 24), 4), C(trim, hx + 4, hy - 28, 7), C((255, 255, 255), hx + 2, hy - 30, 2 + frame % 3)
        C(trim, hx + 4, hy - 28, 10, 1)
    elif weapon == "Gun":
        R(DARK, hx - 4, hy - 5, 22, 7, 2), R(IRON, hx + 8, hy - 8, 6, 3), R(WOOD, hx - 3, hy, 5, 9), R(trim, hx + 2, hy - 3, 10, 2)
    elif weapon == "Bomb":
        C((36, 34, 46), hx + 5, hy - 2, 9), R(trim, hx + 1, hy - 13, 8, 4), C((255, 200, 50), hx + 9, hy - 16, 2 + frame % 2)
    elif weapon == "Shield":
        P(trim, (38, 30), (55, 33), (53, 52), (46, 62), (39, 52)), P(main, (41, 34), (52, 36), (50, 50), (46, 56), (42, 50)), C(GOLD, 47, 43, 4)
    out = _foe_cache[key] = outline(s)
    return out


# ───── کات‌سین‌ها: برای هر تم یک دشمن و یک باس تازه ─────
STORY = """Thorn Scout|Lost, traveler? These flowers bite.|Then I'll mind my step.|Old Bramblehorn|I grew this meadow over heroes' graves.|Time it grew something kinder.
Rime Watcher|Your breath is freezing already.|I run warm. Move.|Hailfang the Pale|Every heart here ends up as glass.|Mine's too stubborn to freeze.
Dune Stalker|The sand remembers every intruder.|It can forget me after I leave.|Sultan Scorch|I buried an army for less than this.|Then dig one more hole. Yours.
Ash Imp|Hot enough for you?|I've had worse tea.|Magma Tyrant Korr|The mountain obeys my heartbeat.|So I'll aim for the heart.
Star Drifter|No one can hear you out here.|Good. No one hears you lose.|The Void Admiral|I have conquered nine silent worlds.|You won't get a tenth.
Vine Hunter|The jungle smells you.|Hope it likes gunpowder.|Mother Fang|My children are so very hungry.|Send them to bed early.
Bog Lurker|Sink with us... it's cozy.|I brought dry socks for a reason.|The Mire Baron|All that sinks belongs to me.|I don't sink. I jump.
Neon Runner|Your face is on every screen.|Then they can watch me win.|CEO Blackwire|I own this city, lights and all.|Consider this a power cut.
Gum Guard|No sour faces allowed!|This is my happy face.|Queen Caramella|Stay and be sweet forever.|I'm more on the salty side.
Echo Crawler|...side... side... side...|Even the echo is nervous.|The Deep Warden|Light has never left this cave.|It's leaving with me today.
Leaf Reaper|Everything falls in autumn.|Not me. Not today.|The Harvest King|I reap what others dared to sow.|You sowed trouble. Here it is.
Summit Raider|The air is thin. So are your chances.|I've beaten thinner.|Yeti Lord Brum|WHO STOMPS ON MY MOUNTAIN?|Just passing through. Loudly.
Grave Digger|I saved you a nice plot.|Return it. I'm not using it.|Count Morrow|Death is merely my doorman.|Tell him I'm not coming in.
Tide Raider|The current pulls everyone down.|I'm a strong swimmer.|Leviathan Priest|Kneel before the drowned god!|Tell it to come up and ask.
Rust Welder|Scrap goes on the belt.|I'm not scrap. You're next.|Foreman Ironjaw|Production never stops!|Call this a strike.
Petal Blade|The blossoms fall as you will.|Pretty words. Show me.|Lady Shinobu|One cut, and spring ends.|Then I'll dodge one cut.
Sludge Brute|Breathe deep, friend.|I'll pass, thanks.|Dr. Venomus|You're my finest experiment yet.|The experiment fights back.
Shard Sentry|Your reflection surrendered already.|It never was the brave one.|The Prism Monarch|I am a thousand kings in one stone.|One good crack should do it.
Temple Acolyte|Mortals may not climb so high.|I took the stairs anyway.|High Seraph Oriel|Prove your soul is worthy.|I brought references.
Cinder Fiend|Fresh soul! Hand it over.|Still using it.|Archdemon Vex|Every road you walk ends in my fire.|Then I'll make a new road.
Null Drone|GRAVITY: OFF. MERCY: OFF.|Aim: still on.|Overseer AXIOM|Calculated survival: zero percent.|You forgot to carry the hero.
Crater Scavenger|Finders keepers. I found you.|Bad find.|The Lunar Regent|The dark side has waited for you.|Sorry I'm late.
Glitch Walker|You were here tomorrow. You lost.|Then today I'll fix it.|Paradox Jack|I've beaten you a hundred times!|Let's see the hundred and first.
Gale Rider|The wind says go home.|The wind talks too much.|Stormcaller Zara|I'll write your end in lightning.|Spell my name right.
Hollow One|There is nothing down here.|Then who's talking?|The Nameless Maw|Give me your name. Give me all.|Take this instead.
Reed Assassin|You step too loudly.|I want you to hear me coming.|Master Iron Panda|Patience beats strength, child.|I'm patiently going to win.
Fallen Guard|These gates have been shut for ages.|Time someone knocked.|The Stone Immortal|Empires rose and fell before me.|So will you.
Spore Dancer|One sniff and you'll dream forever.|I already slept.|Elder Morel|The grove thinks with one mind. Join.|I like my own, thanks.
Frost Wisp|The sky lights are souls. Join them.|I shine fine down here.|The Aurora Witch|I painted the night with the lost.|Then I'll bring them home.
Deck Thug|Hand over your coins, landlubber!|Come and count them.|Captain Redtide|No treasure leaves my bay.|I'm leaving with all of it.
Cog Sentinel|Tick. Your time. Tock.|I've got plenty.|The Grand Horologist|I can stop every clock, and you.|You can't stop momentum.
Reef Prowler|Bubbles are all you'll say soon.|Blub. That means no.|Empress Coralina|The reef will grow over your bones.|My bones have other plans.
Pixel Punk|INSERT COIN TO CONTINUE.|I never need to continue.|HIGH-SCORE KING|My record has never been broken!|Records are made for that.
Mane Hunter|The plains have no hiding places.|I wasn't going to hide.|Warlord Zuberi|Only the strongest drink from this river.|I'm feeling thirsty.
Paper Shade|Blow out your lantern. Stay a while.|My light stays on.|The Lantern Oni|Each flame here was a brave fool.|Not adding mine.
Rusty Squire|Halt! Password?|Out of my way.|The Hollow King|My throne outlived my flesh.|It won't outlive me.
Color Thief|Such a bright soul. I want it.|Get your own.|Prism Jester|Laugh! It's your final show!|I hate clowns.
Whelp Keeper|Shh! You'll wake the master.|GOOD MORNING!|Ignis the Ancient|I have feasted on a thousand knights.|Hope you're full.
Scarecrow Grunt|Trespassers feed the crows.|The crows can wait.|The Iron Miller|I grind bone as easily as wheat.|Jam your gears on this.
Blue Tile Rogue|At night, the bridge belongs to us.|I'll just borrow it.|Div-e Sepid|Even Rostam struggled to fell me!|Then I'll learn from him.
Halo Sentry|Turn back. This is holy ground.|I wiped my boots.|The Fallen Archon|Heaven cast me out. I took it back.|I'm here to evict you.
Royal Executioner|The king awaits your head.|He'll meet my whole body.|The Pixel Emperor|I wrote every level you survived.|Then I'll write the ending."""
STORY = dict(zip([t[0] for t in LEVEL_THEMES], [r.split("|") for r in STORY.split("\n")]))
BOSS_SCALE = 1.4


def _talk(self):
    g = self.game
    who, line = g.lines[g.line]
    key = (id(g), g.foe, g.line)
    if getattr(self, "cs_key", None) != key:
        self.cs_key, self.cs_t = key, 0
    self.cs_t += 1
    t, sc = self.cs_t, self.screen
    in_ = min(1, t / 18) if g.line == 0 else 1
    accent = g.theme[3]
    draw_scene(sc, g.theme, self.t, g.cam)
    veil = pygame.Surface(sc.get_size(), pygame.SRCALPHA)
    veil.fill((8, 5, 18, 150))
    sc.blit(veil, (0, 0))
    D.polygon(sc, shade(accent, .35), [(W, 34), (W - 210 * in_, 34), (W - 150 * in_, 200), (W, 200)] if who else [(0, 34), (210 * in_, 34), (150 * in_, 200), (0, 200)])
    for i in range(14):
        D.line(sc, accent, ((i * 73 - self.t * 3) % W, 40 + i * 11), ((i * 73 - self.t * 3) % W + 26, 40 + i * 11), .5)
    self.hero(-60 + 160 * in_, 200 if who else 196 + math.sin(t / 6) * 2, S["skin"], 1.9 if not who else 1.6)
    if g.foe == "boss":
        e = Body(0, 0, *BOSSES[(g.n // 5 - 1) % 6][1:3])
        e.kind, e.flash, e.hp, e.maxhp = "boss", 0, 1, 1
        self.boss(e, W + 90 - 200 * in_ - e.w / 2, 105 - e.h / 2, g.theme, self.t)
    else:
        img = foe_sprite(g.foe, g.theme[0], (self.t // 10) % 8 if who else 0, self.t % 160 < 8)
        k = 2.4 if who else 2
        img = pygame.transform.flip(pygame.transform.scale(img, (int(img.get_width() * k), int(img.get_height() * k))), True, False)
        sc.blit(img, img.get_rect(midbottom=(int((W + 90 - 200 * in_) * SS), 200 * SS)))
    D.rect(sc, (0, 0, 0), (0, 0, W, 34 * in_))
    D.rect(sc, (0, 0, 0), (0, H - 70 * in_, W, 70))
    D.rect(sc, (20, 14, 36), (14, 202, 452, 58), radius=8)
    D.rect(sc, accent if who else SCOL[5], (14, 202, 452, 58), 2, radius=8)
    self.text(f"Stage {g.n}  -  {g.theme[0]}", 240, 16, 22, accent)
    self.text(g.foe_name if who else S["skin"], 350 if who else 130, 213, 22, accent if who else SCOL[5])
    shown = line[:int(t * 1.2)]
    self.text(shown, 240, 233, 22, (255, 255, 255))
    if len(shown) == len(line) and t % 40 < 28:
        self.text("tap to continue  >>", 240, 251, 16, (170, 170, 190))
    if self.click:
        self.click, self.buffer = False, 0
        if len(shown) < len(line):
            self.cs_t = 999
        else:
            g.line += 1
            if g.line >= len(g.lines):
                g.state, g.inv, self.hold_fire = "play", 60, True


# ───── دشمن در بازی ─────
def _enemy(self, e, x, y, theme, t):
    if e.kind == "boss":
        return self.boss(e, x, y, theme, t)
    face = 1 if self.game.p.x > e.x else -1
    img = foe_sprite(e.kind, theme[0], int(t / 5 + e.maxhp) % 8, (t + int(e.maxhp * 7)) % 170 < 7)
    if face < 0:
        img = pygame.transform.flip(img, True, False)
    if e.flash > 0:
        img = img.copy()
        img.fill((180, 180, 180), special_flags=pygame.BLEND_RGB_ADD)
    bob = math.sin(t / 9 + e.maxhp) * 2 if "fly" in ENEMIES[e.kind][4] else 0
    self.screen.blit(img, img.get_rect(midbottom=(int((x + e.w / 2) * SS), int((y + e.h + 2 + bob) * SS))))


_boss_art = App.boss


def _boss(self, e, x, y, theme, t):
    """باس قدیمی روی لایه‌ی جدا کشیده، بزرگ‌تر و با زره و افکت خشم نمایش داده می‌شود"""
    real = self.screen
    if not hasattr(self, "boss_layer"):
        self.boss_layer = pygame.Surface((320 * SS, 240 * SS), pygame.SRCALPHA)
    layer = self.boss_layer
    layer.fill((0, 0, 0, 0))
    bw, bh = e.w, e.h
    e.w, e.h = BOSSES[(self.game.n // 5 - 1) % 6][1:3]
    self.screen = layer
    ax, ay = 160 - e.w / 2, 130 - e.h / 2
    _boss_art(self, e, ax, ay, theme, t)
    self.screen = real
    cx, cy = x + bw / 2, y + bh / 2
    rage = e.hp < e.maxhp / 2
    glow = (255, 50, 30) if rage else theme[3]
    r = bw * .75
    for i in range(12):
        a = t / (18 if rage else 34) + i * math.pi / 6
        ux, uy = math.cos(a), math.sin(a)
        tip = r + 14 + math.sin(t / 5 + i) * 5
        D.polygon(real, glow if i % 2 else shade(glow, .5), [(cx + ux * r - uy * 4, cy + uy * r + ux * 4), (cx + ux * tip, cy + uy * tip), (cx + ux * r + uy * 4, cy + uy * r - ux * 4)])
    D.circle(real, glow, (cx, cy), r, 1)
    rect = layer.get_bounding_rect()
    if rect.w and rect.h:
        part = outline(layer.subsurface(rect).copy())
        big = pygame.transform.scale(part, (int(part.get_width() * BOSS_SCALE), int(part.get_height() * BOSS_SCALE)))
        ox, oy = (ax + e.w / 2) * SS, (ay + e.h / 2) * SS
        real.blit(big, (int(cx * SS + (rect.x - ox) * BOSS_SCALE), int(cy * SS + (rect.y - oy) * BOSS_SCALE)))
    top = cy - bh / 2 - 6
    D.polygon(real, GOLD, [(cx - 14, top), (cx - 17, top - 13), (cx - 7, top - 6), (cx, top - 17), (cx + 7, top - 6), (cx + 17, top - 13), (cx + 14, top)])
    D.circle(real, glow, (cx, top - 5), 3)
    e.w, e.h = bw, bh


_add, _update, _draw_game = Game.add, Game.update, App.draw_game


def _add2(self, kind, x):
    _add(self, kind, x)
    e = self.enemies[-1]
    if kind == "boss":
        e.w, e.h = int(e.w * BOSS_SCALE), int(e.h * BOSS_SCALE)


DASH_FRAMES, DASH_CD, DASH_BTN = 11, 45, (262, 250, 13)


def _start_dash(self):
    if self.state != "play" or self.cut > 0 or getattr(self, "dash_cd", 0) > 0:
        return
    self.dash, self.dash_cd = DASH_FRAMES, DASH_CD
    self.inv = max(self.inv, DASH_FRAMES + 4)
    self.burst(self.p.x + 5 - self.face * 6, self.p.y + 14, (210, 240, 255), 14)
    self.shake = 3


def _update2(self, keys, mouse, firing):
    before, p = self.state, self.p
    n_lines = len(self.talked)
    _update(self, keys, mouse, firing)
    if self.state == "talk" and before == "play" and len(self.talked) > n_lines:
        foe, line, reply, boss, bline, breply = STORY[self.theme[0]]
        if self.foe == "boss":
            self.foe_name = boss
            self.lines = [(1, bline), (0, breply)]
        else:
            self.foe_name = foe
            self.lines = [(1, line), (0, reply)]
    if self.state != "play" or self.cut > 0:
        return
    self.dash_cd = max(0, getattr(self, "dash_cd", 0) - 1)
    trail = self.trail = getattr(self, "trail", [])
    for tr in trail:
        tr[3] -= 1
    trail[:] = [tr for tr in trail if tr[3] > 0]
    if getattr(self, "dash", 0) > 0:
        self.dash -= 1
        step = 3 + self.dash * .65  # پرتاب اولیه و بعد ترمز
        p.x = max(0, min(self.width - p.w, p.x + self.face * step))
        p.vy = min(p.vy, 0)
        trail.append([p.x, p.y, self.face, 14])


def _draw2(self):
    g, sc = self.game, self.screen
    _draw_game(self)
    cam = g.cam
    for x, y, face, life in getattr(g, "trail", [])[:-1]:
        ghost = skin_image(S["skin"], 14, face, 1.05).copy()
        ghost.fill((90, 200, 255, 255), special_flags=pygame.BLEND_RGB_MULT)
        ghost.set_alpha(life * 12)
        sc.blit(ghost, ghost.get_rect(midbottom=(int((x - cam + 5) * SS), int((y + 21) * SS))))
    if getattr(g, "dash", 0) > 0:
        for i in range(6):
            y = g.p.y - 6 + i * 5
            sx = g.p.x - cam + 5 - g.face * (16 + i * 7 % 13)
            D.line(sc, (230, 250, 255), (sx, y), (sx - g.face * 26, y), 1)


def _over_dash(pos):
    return math.hypot(pos[0] - DASH_BTN[0], pos[1] - DASH_BTN[1]) <= DASH_BTN[2] + 3


_over_pause, _play = App.over_pause_button, App.play_frame


def _play2(self):
    g = self.game
    clicked_dash = g.state == "play" and not self.paused and _over_dash(mouse_pos())
    if clicked_dash:
        if self.click:
            g.start_dash()
        self.click, self.buffer, self.hold_fire = False, 0, True
    _play(self)


Game.add, Game.update, Game.start_dash = _add2, _update2, _start_dash
App.talk, App.enemy, App.boss, App.draw_game, App.play_frame = _talk, _enemy, _boss, _draw2, _play2


# ═════════════════ آپدیت ۳: Astralite، مهر آسمانی، Forge و Refine ═════════════════
WISH_COST = 160
MAXLV = 20
CORES = (("Dim Ember", 3, 100), ("Comet Shard", 4, 400), ("Nova Heart", 5, 1600))
FEED_XP = {1: 200, 2: 400, 3: 800, 4: 2000, 5: 5000}
DASH_BTN = (228, 250, 13)  # تا روی اسم مهارت اول نیفتد
SKILL_REQ = (1, 8, 15)
NEW.update({"astral": 1600, "seals": 0, "wxp": {}, "ref": {}, "spares": {}, "cores": [5, 1, 0], "cycle": {}})
# نام: (پایه، افزایش هر Refine، توضیح)
PASSIVES = {
    "Might": (8, 4, "Weapon damage +{}%"),
    "Focus": (8, 4, "Skill cooldown -{}%"),
    "Precision": (6, 3, "Extra crit chance +{}%"),
    "Leech": (2, 1, "Heal {} HP on each kill"),
    "Vigor": (20, 10, "Stamina recovery +{}%"),
    "Fortune": (20, 20, "Astralite from kills +{}%"),
}


def passive_of(gun):
    return list(PASSIVES)[list(GUNS).index(gun) % len(PASSIVES)]


def refine_of(gun):
    return S["ref"].get(gun, 1)


def passive_value(gun, kind=None, r=None):
    k = passive_of(gun)
    if kind and k != kind:
        return 0
    base, step, _ = PASSIVES[k]
    return base + step * ((r or refine_of(gun)) - 1)


def xp_for(gun, lv):
    """XP لازم برای رفتن از lv به lv+1"""
    return int(100 * lv * (1 + .15 * (GUNS[gun][0] - 1)))


def weapon_level(gun):
    """(لول، XP همین لول، XP لازم)"""
    xp, lv = S["wxp"].get(gun, 0), 1
    while lv < MAXLV and xp >= xp_for(gun, lv):
        xp -= xp_for(gun, lv)
        lv += 1
    return lv, xp, xp_for(gun, lv)


def max_xp(gun):
    return sum(xp_for(gun, i) for i in range(1, MAXLV))


def add_weapon_xp(gun, n):
    S["wxp"][gun] = min(max_xp(gun), S["wxp"].get(gun, 0) + n)


def wmult(gun):
    return (1 + .035 * (weapon_level(gun)[0] - 1)) * (1 + passive_value(gun, "Might") / 100)


def migrate():
    """سیو قدیمی: لول ۱ تا ۵ سکه‌ای به لول جدید تبدیل می‌شود"""
    if S.get("v", 1) >= 2:
        return
    for gun, old in S["guns"].items():
        if gun in GUNS and old > 1:
            S["wxp"][gun] = max(S["wxp"].get(gun, 0), sum(xp_for(gun, i) for i in range(1, 1 + (old - 1) * 3)))
    S["v"] = 2


def new_cycle():
    return {"pos": 0, "four": sorted(random.sample(range(10), 2 if random.random() < .1 else 1))}


def spin(banner):
    """در هر ۱۰ ویش دقیقاً ۱ یا ۲ چهارستاره؛ ۵ ستاره ۰٫۶٪ با تضمین حدود ۹۰"""
    c = S["cycle"].get(banner)
    if not c or c["pos"] >= 10:
        c = S["cycle"][banner] = new_cycle()
    pos = c["pos"]
    c["pos"] += 1
    p = S["pities"].get(banner, 0) + 1
    # خانه‌ی چهارستاره هیچ‌وقت ۵ ستاره نمی‌شود؛ آستانه ۸۸ تا سقف واقعی ۹۰ بماند
    five = pos not in c["four"] and (p >= 88 or random.random() < .004 + max(0, p - 73) * .06)
    if five:
        stars, p = 5, 0
    elif pos in c["four"]:
        stars = 4
    else:
        stars = random.choices((1, 2, 3), (42, 36, 22))[0]
    S["pities"][banner] = p
    if banner == "skin":
        name = random.choice([n for n in SKINS if SKINS[n][0] == stars and n != "Hero"])
        if name in S["skins"]:
            S["astral"] += (20, 40, 80, 200, 400)[stars - 1]
        else:
            S["skins"].append(name)
    else:
        name = random.choice([n for n in GUNS if GUNS[n][0] == stars and (GUNS[n][7] == "melee") == (banner == "melee")])
        if S["guns"].get(name):
            S["spares"][name] = S["spares"].get(name, 0) + 1
        else:
            S["guns"][name] = 1
    return name, stars


def forge_seals(n):
    n = min(n, S["astral"] // WISH_COST)
    S["astral"] -= n * WISH_COST
    S["seals"] += n


def wish(banner, count):
    if S["seals"] + S["astral"] // WISH_COST < count:
        return None
    forge_seals(max(0, count - S["seals"]))
    S["seals"] -= count
    out = [spin(banner) for _ in range(count)]
    bump("wishes", count)
    save()
    return out


def refine(gun):
    if S["spares"].get(gun, 0) < 1 or refine_of(gun) >= 5:
        return False
    S["spares"][gun] -= 1
    S["ref"][gun] = refine_of(gun) + 1
    save()
    return True


def use_core(gun, i):
    if S["cores"][i] < 1 or weapon_level(gun)[0] >= MAXLV:
        return False
    S["cores"][i] -= 1
    add_weapon_xp(gun, CORES[i][2])
    save()
    return True


def feed(gun, other):
    if S["spares"].get(other, 0) < 1 or weapon_level(gun)[0] >= MAXLV:
        return False
    S["spares"][other] -= 1
    add_weapon_xp(gun, FEED_XP[GUNS[other][0]])
    save()
    return True


# ───── شکل آیتم‌ها ─────
def draw_astral(s, x, y, r, t=0):
    """Astralite: بلور شش‌ضلعی فیروزه‌ای با هلال صورتی"""
    D.polygon(s, (40, 30, 90), [(x, y - r - 1), (x + r * .8 + 1, y - r * .3), (x + r * .5, y + r * .7), (x, y + r + 1), (x - r * .5, y + r * .7), (x - r * .8 - 1, y - r * .3)])
    D.polygon(s, (90, 225, 235), [(x, y - r), (x + r * .7, y - r * .25), (x, y + r * .85), (x - r * .7, y - r * .25)])
    D.polygon(s, (210, 250, 255), [(x, y - r), (x, y + r * .85), (x - r * .7, y - r * .25)])
    D.arc(s, (255, 130, 210), (x - r * 1.2, y - r * .5, r * 2.4, r * 1.3), 3.4, 6.0, 1)
    if t % 60 < 12:
        D.line(s, (255, 255, 255), (x + r * .5, y - r), (x + r * 1.1, y - r * .4), .5)


def draw_seal(s, x, y, r, t=0):
    """Celestial Seal: ستاره‌ی هشت‌پر طلایی داخل حلقه"""
    D.circle(s, (60, 36, 110), (x, y), r)
    D.circle(s, (255, 204, 64), (x, y), r, 1)
    pts = []
    for i in range(16):
        a, k = i * math.pi / 8 + t / 90, (.95 if i % 4 == 0 else .65) if i % 2 == 0 else .28
        pts.append((x + math.cos(a) * r * k, y + math.sin(a) * r * k))
    D.polygon(s, (255, 230, 130), pts)
    D.circle(s, (255, 255, 255), (x, y), max(1, r * .18))


def draw_core(s, x, y, i, r=6, t=0):
    col = SCOL[CORES[i][1]]
    D.circle(s, shade(col, .35), (x, y), r + 1)
    D.polygon(s, col, [(x, y - r), (x + r, y), (x, y + r), (x - r, y)])
    D.circle(s, (255, 255, 255), (x, y), r * (.3 + .08 * math.sin(t / 9)))
    for k in range(i + 1):
        a = t / 20 + k * 6.283 / (i + 1)
        D.circle(s, shade(col, 1.5), (x + math.cos(a) * (r + 2), y + math.sin(a) * (r + 2)), 1)


# ───── مبارزه: غنیمت‌ها، پسیوها و قفل مهارت ─────
_dmg3, _upd3, _skill3 = Game.damage, Game.update, SkillSystem.skill


def _damage3(self, e, dmg, can_crit=True):
    if e not in self.enemies:
        return
    gun = S["gun"]
    if can_crit and random.random() < passive_value(gun, "Precision") / 100:
        dmg *= 1.8
    _dmg3(self, e, dmg, can_crit)
    if e in self.enemies:
        return
    self.hp = min(self.maxhp, self.hp + passive_value(gun, "Leech"))
    boss = e.kind == "boss"
    gain = int((160 if boss else 5) * (1 + passive_value(gun, "Fortune") / 100))
    S["astral"] += gain
    self.got_astral = getattr(self, "got_astral", 0) + gain
    loot = [1, 1, 2] if boss else random.choices((0, 1, 2), (80, 18, 2)) if random.random() < .35 else []
    self.loot = getattr(self, "loot", [])
    for j, i in enumerate(loot):
        self.loot.append([e.x + j * 16 - 8, e.y, i, -3.0])


def _collect(g, item):
    S["cores"][item[2]] += 1
    g.got_cores = getattr(g, "got_cores", 0) + 1
    g.note, g.note_time = f"+1 {CORES[item[2]][0]}", 70


def _update3(self, keys, mouse, firing):
    before, first = self.state, self.n == S["unlocked"]
    stam = self.stam
    _upd3(self, keys, mouse, firing)
    if before == "play" and self.stam > stam:
        self.stam = min(100, self.stam + (self.stam - stam) * passive_value(S["gun"], "Vigor") / 100)
    loot = self.loot = getattr(self, "loot", [])
    p = self.p
    for it in loot[:]:
        it[3] += .2
        it[1] = min(GROUND - 6, it[1] + it[3])
        dx, dy = p.x + 5 - it[0], p.y + 9 - it[1]
        if math.hypot(dx, dy) < 80:
            it[0] += dx * .12
            it[1] += dy * .12
        if math.hypot(dx, dy) < 14:
            loot.remove(it)
            _collect(self, it)
    if before == "play" and self.state != "play" and self.state != "talk":
        if self.state == "win":
            bonus_ = (320 if self.n % 5 == 0 else 40) if first else 10
            S["astral"] += bonus_
            self.got_astral = getattr(self, "got_astral", 0) + bonus_
            for it in loot:  # غنیمت‌های جامانده هم جمع می‌شوند
                _collect(self, it)
            loot.clear()
        save()


def _skill_locked(self, k, target):
    if weapon_level(S["gun"])[0] < SKILL_REQ[k]:
        self.note, self.note_time = f"Locked: weapon Lv {SKILL_REQ[k]} (Forge)", 90
        return
    ready = self.cool[k] == 0
    _skill3(self, k, target)
    if ready and self.cool[k]:
        self.cool[k] = int(self.cool[k] * (1 - passive_value(S["gun"], "Focus") / 100))


Game.damage, Game.update, SkillSystem.skill = _damage3, _update3, _skill_locked

_dg3, _pf3, _guns3, _go3, _turn3 = App.draw_game, App.play_frame, App.guns_screen, App.go, App.turn_page


def _draw3(self):
    g, sc = self.game, self.screen
    _dg3(self)
    for x, y, i, _ in getattr(g, "loot", []):
        x -= g.cam
        D.line(sc, SCOL[CORES[i][1]], (x, y - 6), (x, y - 20), 1)
        draw_core(sc, x, y, i, 4, g.tick)


def _play3(self):
    g = self.game
    _pf3(self)
    if self.scene == "play" and self.game is g and g.state in ("win", "dead", "lose"):
        draw_astral(self.screen, 165, 153, 6, self.t)
        self.text(f"+{getattr(g, 'got_astral', 0)} Astralite    +{getattr(g, 'got_cores', 0)} XP cores", 250, 153, 16)


# ───── منوی Forge ─────
def _wallet(self, y=23):
    draw_astral(self.screen, 150, y, 6, self.t)
    self.text(str(S["astral"]), 180, y, 16)
    draw_seal(self.screen, 290, y, 7, self.t)
    self.text(f"{S['seals']} Seals", 325, y, 16)


def _forge_screen(self):
    sc, white = self.screen, (255, 255, 255)
    owned = sorted((n for n in GUNS if S["guns"].get(n)), key=lambda n: (-GUNS[n][0], -weapon_level(n)[0]))
    sel = getattr(self, "sel", S["gun"])
    if sel not in owned:
        sel = S["gun"]
    self.sel = sel
    feeding = getattr(self, "feeding", False)
    items = [n for n in GUNS if S["spares"].get(n, 0) > 0] if feeding else owned
    self.page = min(self.page, max(0, (len(items) - 1) // 12))
    self.text("FEED SPARE COPIES (tap to use)" if feeding else "FORGE", 110, 26, 16)
    self.panel(4, 36, 214, 204, None, 190)
    for i, n in enumerate(items[self.page * 12:self.page * 12 + 12]):
        x, y, st = 40 + i % 3 * 70, 61 + i // 3 * 50, GUNS[n][0]
        mx, my = mouse_pos()
        hover = abs(mx - x) < 33 and abs(my - y) < 23
        D.rect(sc, shade(SCOL[st], .55 if hover else .3), (x - 33, y - 23, 66, 46), radius=6)
        D.rect(sc, white if n == sel and not feeding else SCOL[st], (x - 33, y - 23, 66, 46), 2 if n == sel else 1, radius=6)
        self.icon(n, x, y - 5, 56, 26)
        self.text(f"x{S['spares'][n]}  +{FEED_XP[st]}" if feeding else f"Lv{weapon_level(n)[0]}  R{refine_of(n)}", x, y + 15, 14, white, True)
        if hover and self.click:
            self.click = False
            if feeding:
                feed(sel, n)
            else:
                self.sel = n
    if not items:
        self.text("No spare copies yet", 111, 130, 16)
    last = max(0, (len(items) - 1) // 12)
    if self.button("<", 30, 254, 34, self.page > 0, h=18):
        self.page -= 1
    if self.button(">", 68, 254, 34, self.page < last, h=18):
        self.page += 1

    st, (lv, xp, need), r = GUNS[sel][0], weapon_level(sel), refine_of(sel)
    D.rect(sc, (22, 17, 40), (222, 36, 254, 204), radius=8)
    D.rect(sc, SCOL[st], (222, 36, 254, 204), 2, radius=8)
    for i in range(8):
        a = self.t / 60 + i * .785
        D.line(sc, shade(SCOL[st], .45), (268, 68), (268 + math.cos(a) * 38, 68 + math.sin(a) * 26), 1)
    self.icon(sel, 268, 68 + math.sin(self.t / 20) * 2, 80, 44)
    self.text(sel, 392, 49, 22, white)
    self.text("*" * st, 392, 66, 22, SCOL[st])
    for i in range(5):
        x = 364 + i * 14
        D.polygon(sc, (255, 210, 90) if i < r else (80, 74, 100), [(x, 76), (x + 5, 82), (x, 88), (x - 5, 82)])
    D.rect(sc, (60, 54, 80), (232, 97, 234, 6), radius=3)
    D.rect(sc, (90, 220, 255), (232, 97, 234 * (1 if lv >= MAXLV else xp / need), 6), radius=3)
    self.text(f"Lv {lv} / {MAXLV}    " + ("MAX" if lv >= MAXLV else f"XP {xp} / {need}"), 349, 111, 14, white)
    name = passive_of(sel)
    self.text(f"{name} (R{r}):  " + PASSIVES[name][2].format(passive_value(sel)), 349, 126, 14, (255, 220, 120))
    for k, (skill_name, _, elem) in enumerate(WEAPON_SKILLS[sel]):
        ok, y = lv >= SKILL_REQ[k], 140 + k * 12
        D.circle(sc, ELEMENTS[elem] if ok else (90, 90, 100), (240, y), 4)
        self.text(("ULT  " if k == 2 else "") + skill_name + ("" if ok else f"  - unlocks Lv {SKILL_REQ[k]}"), 355, y, 14, white if ok else (140, 134, 160))
    for i, (cname, stars, val) in enumerate(CORES):
        x = 262 + i * 87
        if self.button(f"x{S['cores'][i]}  +{val}", x + 7, 187, 66, S["cores"][i] > 0 and lv < MAXLV, SCOL[stars], 20):
            use_core(sel, i)
        draw_core(sc, x - 34, 187, i, 5, self.t)
        self.text(cname, x, 203, 14, SCOL[stars])
    spare = S["spares"].get(sel, 0)
    if self.button("MAX R5" if r >= 5 else f"Refine ({spare})", 282, 224, 100, spare > 0 and r < 5, (255, 210, 90), 22):
        refine(sel)
    if self.button("Done feeding" if feeding else "Feed weapons", 410, 224, 116, True, (150, 220, 255), 22):
        self.feeding, self.page = not feeding, 0


def _gacha3(self):
    sc, white = self.screen, (255, 255, 255)
    _wallet(self)
    for i, banner in enumerate(BANNERS):
        x, color = 85 + i * 155, ((90, 180, 255), (255, 110, 90), (200, 120, 255))[i]
        D.rect(sc, (20, 14, 40), (x - 72, 34, 144, 180), radius=10)
        D.rect(sc, color, (x - 72, 34, 144, 180), 2, radius=10)
        for j in range(14):
            sx, sy = x - 64 + (j * 47) % 128, 60 + (j * 29) % 80
            D.circle(sc, shade(color, .5 + .5 * abs(math.sin(self.t / 25 + j))), (sx, sy), 1)
        self.text(("ARSENAL", "BLADE", "WARDROBE")[i], x, 47, 22, color)
        D.ellipse(sc, color, (x - 46, 112, 92, 18), 1)
        bob = math.sin(self.t / 18 + i * 2) * 4
        if banner == "skin":
            self.hero(x, 122 + bob, "Angel", 1.5)
        else:
            self.icon("Galaxy" if banner == "gun" else "Excalibur", x, 90 + bob, 108, 58)
        c, p = S["cycle"].get(banner), S["pities"].get(banner, 0)
        nxt = next((j - c["pos"] + 1 for j in c["four"] if j >= c["pos"]), None) if c else None
        self.text(f"4* within {nxt}" if nxt else "4* within next 10", x, 140, 14, SCOL[4])
        self.text(f"5* within {max(1, 90 - p)}", x, 152, 14, SCOL[5])
        for count, y in ((1, 173), (10, 198)):
            ok = S["seals"] + S["astral"] // WISH_COST >= count
            if self.button(f"Invoke x{count}", x + 8, y, 108, ok, color, 20):
                out = wish(banner, count)
                if out:
                    self.msg, self.anim = out, [0]
            draw_seal(sc, x - 58, y, 7, self.t)
    for n, x in ((1, 130), (10, 350)):
        if self.button(f"Forge {n} Seal = {n * WISH_COST}", x, 228, 170, S["astral"] >= n * WISH_COST):
            forge_seals(n)
            save()
        draw_astral(sc, x + 76, 228, 5, self.t)


def _guns4(self):
    real = self.button

    def button(label, *a, **k):  # دکمه‌ی قدیمی ارتقا با سکه حذف شده
        if label.startswith("UP $"):
            return False
        return real(label.split(" Lv")[0] + f"  Lv{weapon_level(name_of(label))[0]}" if " Lv" in label else label, *a, **k)

    def name_of(label):
        return label.split("] ")[-1].rsplit(" ", 2)[0]

    self.button = button
    try:
        _guns3(self)
    finally:
        del self.button
    for i, name in enumerate(list(GUNS)[self.page * 10:self.page * 10 + 10]):
        if S["guns"].get(name) and self.button("Forge", 6 + i % 2 * 236 + 203, 72 + i // 2 * 37, 52):
            self.go("forge")
            self.sel = name


def _go4(self, scene):
    _go3(self, scene)
    self.feeding = False
    if scene == "forge":
        self.sel = S["gun"]


App.draw_game, App.play_frame, App.forge_screen, App.gacha_screen, App.guns_screen, App.go = _draw3, _play3, _forge_screen, _gacha3, _guns4, _go4


# ═════════════════════ آپدیت ۴ (۱): ۳۵۰ مرحله، ۵۰ سلاح و ۱۵۰ اسکیل ═════════════════════
import datetime, time as _time

LEVELS = 350
FINAL_BOSS = "Astraeon, the World Devourer"

# نام|آسمان|افق|خاک|چمن|افکت|پس‌زمینه|لباس دشمن|دشمن|باس
_NEW_THEMES = """Crystal Cavern|20,18,60|80,60,150|60,50,100|130,220,255||space|astro|Geode Sprite|Quartz Colossus
Sakura Night|30,20,60|160,90,140|80,50,70|255,150,190|wind|meadow|persia|Blossom Blade|Lady Hanami
Sky Islands|90,170,250|210,240,255|150,120,90|120,220,120|low|meadow|royal|Cloud Raider|Roc the Sky King
Bone Desert|120,70,60|230,180,130|150,120,90|225,215,190|wind|desert|grave|Fossil Hunter|The Bone Pharaoh
Coral Abyss|4,30,70|20,100,140|40,70,90|255,120,110|slow|space|sea|Trench Diver|Kraken Matriarch
Clockwork City|60,40,30|190,130,70|90,70,50|220,170,70||city|gear|Brass Guard|The Mainspring
Ember Forge|30,10,10|130,50,20|50,40,40|255,140,40|meteor|volcano|fire|Forge Imp|Anvil Titan
Frozen Throne|20,40,90|130,180,230|90,120,170|220,245,255|ice|iceland|frost|Frost Squire|King Everwinter
Toxic Lab|10,30,20|60,120,60|50,60,50|160,255,60|slow|city|tech|Lab Mutant|Patient Zero
Moon Garden|12,10,40|70,60,130|70,60,90|170,200,255|low|space|leaf|Moon Gardener|Selene's Shadow
Thunder Plateau|30,34,60|110,110,150|80,75,90|170,180,120|wind|desert|astro|Spark Shaman|Raijin Prime
Haunted Manor|18,8,30|80,40,90|50,40,60|90,130,90|dark|city|grave|Portrait Ghoul|Madame Noir
Golden Temple|240,150,60|255,230,150|160,120,60|255,210,80||desert|royal|Sun Monk|The Gilded Idol
Neon Ocean|6,4,30|60,20,110|30,30,70|0,255,210|slow|city|tech|Data Surfer|LEVIATHAN.EXE
Mushroom Deep|24,10,44|100,60,130|70,50,80|230,110,200|bounce|jungle|leaf|Cap Warrior|The Mycelium Mind
Storm Sea|20,30,50|90,120,140|60,70,80|120,190,200|wind|iceland|sea|Storm Sailor|Admiral Tempest
Lava Palace|50,6,16|200,70,30|70,30,30|255,180,50|meteor|volcano|fire|Palace Flame|Empress Pyra
Stardust Road|8,6,30|50,30,100|60,50,100|255,220,140|low|space|astro|Comet Child|The Star Shepherd
Jade Forest|20,70,60|150,220,170|70,70,50|80,200,130||jungle|persia|Jade Sentinel|Dragon Sage Lung
Shadow Capital|8,6,16|50,30,60|40,36,50|120,80,160|dark|city|grave|Night Assassin|The Shadow Regent
Mirror Lake|100,150,200|220,230,250|110,120,140|190,220,230|ice|iceland|royal|Mirror Knight|Narcissus Rex
Sugar Volcano|120,40,90|255,150,170|120,60,80|255,200,120|bounce|candy|candy|Toffee Brute|Baron Von Fudge
Ancient Library|40,26,16|150,110,70|90,60,40|190,150,90|dark|city|royal|Living Tome|The Archivist
War Ruins|80,50,50|190,130,100|90,75,65|120,110,80|meteor|desert|gear|Last Soldier|General Ashfall
Aurora Peaks|6,16,44|40,140,130|70,90,130|170,255,220|ice|iceland|frost|Aurora Ranger|The Sky Serpent
Void Rift|4,0,12|60,10,90|36,20,56|200,90,255|zero|space|astro|Rift Stalker|Nyx the Unmade
Celestial Gate|130,140,230|255,230,200|170,160,200|255,240,170|low|meadow|royal|Gate Seraph|Arbiter Solael
The World's End|2,0,8|90,0,40|30,10,30|255,60,100|meteor|space|fire|Herald of the End|Astraeon, the World Devourer"""

_c3 = lambda s: tuple(map(int, s.split(",")))
_NT = [r.split("|") for r in _NEW_THEMES.split("\n")]
_LINES = (("Turn back. {n} has no mercy.", "Good thing I didn't ask for any.", "You walked into {n} to die.", "I walked in to get through."),
          ("None pass through {n}.", "Then I'll be the first.", "I have ruled here for a thousand years.", "That's long enough."),
          ("Your light ends at {n}.", "It's only getting brighter.", "Kneel, little wanderer.", "My knees are busy running."),
          ("Another challenger? How dull.", "You won't be bored for long.", "Every hero before you is dust.", "Then I'll sweep them up."))
for _i, r in enumerate(_NT):
    n = r[0]
    LEVEL_THEMES.append((n, _c3(r[1]), _c3(r[2]), _c3(r[3]), _c3(r[4]), r[5], r[6]))
    THEMES.append((n, _c3(r[1]), _c3(r[3]), _c3(r[4]), r[5]))
    THEME_BG[n] = (_c3(r[2]), r[6])
    THEME_OUTFIT[n] = r[7]
    a, b, c, d = _LINES[_i % 4]
    STORY[n] = [r[8], a.format(n=n), b, r[9], c, d]
STORY["The World's End"] = ["Herald of the End", "The last star is about to fall.", "Not while I'm still standing.",
                            FINAL_BOSS, "I have swallowed 349 worlds of your courage.", "Then choke on the 350th."]

# ───── ۵۰ سلاح جدید ─────
_NEW_GUNS = ("Viper Comet Howler Blizzard Sunshot Reaper Nova Hornet Cyclone Mirage Basilisk Aurora Titan Specter Ember "
             "Quasar Widow Tempest Oracle Leviathan Zenith Eclipse Seraph Ragnar Genesis").split()
_NEW_BLADES = ("Moonfang Thornblade Sunspear Nightedge Tidecutter Ashbrand Starcleaver Wyrmtooth Skyrender Frostfang Bloodmoon "
               "Stormbrand Jadeblade Hexreaper Dawnbreaker Duskpiercer Ironwill Soulkeeper Voidfang Pheonixwing Kingsbane "
               "Astralis Oathkeeper Worldsplitter Infinity").replace("Pheonix", "Phoenix").split()
_RC = [(255, 90, 90), (90, 220, 255), (255, 214, 80), (190, 110, 255), (110, 240, 160), (255, 140, 210), (240, 244, 255)]
NEW_WEAPONS = []
for i in range(50):
    melee = i >= 25
    n = (_NEW_BLADES if melee else _NEW_GUNS)[i % 25]
    st = 1 + (i % 25) // 5
    col = _RC[(i * 3 + 1) % 7]
    if melee:
        GUNS[n] = (st, 18 + st * 13 + i % 4 * 3, 13 + i % 5 * 3, 0, 0, 30 + st * 6, col, "melee")
    else:
        count = (1, 1, 3, 2, 5)[i % 5]
        cd = 7 + (i % 6) * 4
        dmg = max(4, int((st * 7 + 8) * cd / 14 / count ** .8))
        GUNS[n] = (st, dmg, cd, count, 0 if count == 1 else .1 + i % 3 * .04, 8 + i % 5, col,
                   ("", "pierce", "", "boom" if st > 2 else "", "")[(i // 2) % 5])
    NEW_WEAPONS.append(n)


def _gen_gun(name, i):
    def art(a):
        s, col, st = a.s, GUNS[name][6], GUNS[name][0]
        rng = random.Random(i * 77 + 5)
        body = shade(col, .45) if i % 2 else (58, 60, 76)
        hi = shade(body, 1.4)

        def R(c, x, y, w, h, r=1):
            pygame.draw.rect(s, c, (x, y, w, h), border_radius=r)

        def P(c, *p):
            pygame.draw.polygon(s, c, p)
        x, y = 0, 0
        # GRIP: مختصات دست از Art گرفته می‌شود
        gx, gy = GRIP
        ln = 22 + st * 5 + rng.randint(0, 10)
        for k in range(1 + (i % 3 == 0) + (i % 7 == 3)):
            R((40, 42, 54), gx + 10, gy - 9 + k * 5, ln, 4)
            R(hi, gx + 10, gy - 9 + k * 5, ln, 1)
            R(col, gx + 8 + ln, gy - 10 + k * 5, 4, 6)
        P(body, (gx - 8, gy - 12), (gx + 16 + i % 9, gy - 12), (gx + 20 + i % 9, gy - 4), (gx + 8, gy + 1), (gx - 6, gy + 1))
        R(hi, gx - 6, gy - 11, 20, 2)
        P((92, 62, 44), (gx - 3, gy), (gx + 5, gy), (gx + 2, gy + 11), (gx - 7, gy + 11))
        if i % 4 == 0:  # قنداق
            P(body, (gx - 8, gy - 10), (gx - 24, gy - 8), (gx - 24, gy + 3), (gx - 18, gy + 3), (gx - 8, gy - 2))
        if i % 3 == 1:  # خشاب گرد
            pygame.draw.circle(s, shade(col, .7), (gx + 13, gy + 5), 7)
            pygame.draw.circle(s, col, (gx + 13, gy + 5), 3)
        else:
            P(shade(col, .65), (gx + 8, gy), (gx + 15, gy), (gx + 19, gy + 10), (gx + 12, gy + 11))
        if i % 5 in (1, 4):  # دوربین
            R((30, 32, 44), gx - 2, gy - 18, 18, 5, 2)
            pygame.draw.circle(s, col, (gx + 16, gy - 16), 3)
        for k in range(st):
            pygame.draw.circle(s, shade(col, 1.5), (gx - 3 + k * 5, gy - 6), 1)
        if st >= 4:  # بال و بلور برای افسانه‌ای‌ها
            P(col, (gx - 6, gy - 12), (gx - 20, gy - 22), (gx + 2, gy - 16), (gx + 6, gy - 25), (gx + 12, gy - 12))
            P((255, 255, 255), (gx + 6, gy - 10), (gx + 10, gy - 7), (gx + 6, gy - 4), (gx + 2, gy - 7))
    return art


def _gen_blade(name, i):
    def art(a):
        s, col, st = a.s, GUNS[name][6], GUNS[name][0]
        gx, gy = GRIP
        ln = 24 + st * 6 + i % 4 * 3

        def P(c, *p):
            pygame.draw.polygon(s, c, [(gx + x, gy + y) for x, y in p])

        def L(c, a_, b_, w=1):
            pygame.draw.line(s, c, (gx + a_[0], gy + a_[1]), (gx + b_[0], gy + b_[1]), w)
        steel, edge = mix(col, (225, 232, 245), .6), mix(col, (255, 255, 255), .8)
        L((86, 56, 40), (-10, 0), (4, 0), 5)
        kind = i % 6
        if kind == 0:      # پهن
            P(steel, (6, -6), (ln, -5), (ln + 9, 0), (ln, 5), (6, 6))
        elif kind == 1:    # خمیده
            P(steel, (6, -3), (ln * .6, -6), (ln + 8, -16), (ln * .75, 1), (6, 4))
        elif kind == 2:    # موج‌دار
            top = [(6 + k * ln / 6, -4 - (k % 2) * 4) for k in range(7)]
            P(steel, *top, (ln + 14, 0), *[(x, -y - 1) for x, y in reversed(top)])
        elif kind == 3:    # نیزه
            L((120, 90, 60), (-18, 0), (ln - 4, 0), 4)
            P(steel, (ln - 8, -8), (ln + 14, 0), (ln - 8, 8), (ln - 2, 0))
        elif kind == 4:    # داس
            L((90, 70, 90), (-14, 0), (ln, 0), 4)
            P(steel, (ln - 3, -3), (ln + 6, 4), (ln, 22), (ln - 16, 27), (ln - 6, 12))
        else:              # دولبه‌ی بلوری
            P(steel, (6, -3), (ln * .5, -9), (ln * .55, -3), (ln + 12, 0), (ln * .55, 3), (ln * .5, 9), (6, 3))
        if kind < 3 or kind == 5:
            L(edge, (9, -1), (ln, -1), 1)
            P(shade(col, .8), (3, -10), (8, -10), (7, 0), (8, 10), (3, 10), (5, 0))
        pygame.draw.circle(s, col, (gx - 11, gy), 3)
        pygame.draw.circle(s, (255, 255, 255), (gx + 5, gy), 2)
        for k in range(max(0, st - 2)):
            pygame.draw.circle(s, shade(col, 1.6), (gx + 16 + k * 10, gy), 2)
    return art


for _i, n in enumerate(NEW_WEAPONS):
    GUN_ART[n] = (_gen_blade if _i >= 25 else _gen_gun)(n, _i)

# ───── ۱۵۰ اسکیل جدید (ترکیب «نوع+عنصر» تکراری نیست) ─────
NEW_KINDS = ("spiral", "cross", "quake", "lotus", "storm", "prism", "phantom", "comet")
_ULT_STYLES = ("meteor", "judgment", "army", "megabeam", "bigsword", "supernova", "dragon", "blackhole", "timeslash", "blizzard",
               "tsunami", "blades", "swarm")
_PRE = {"fire": "Ember", "ice": "Frost", "volt": "Volt", "poison": "Venom", "void": "Umbral", "holy": "Sacred", "blood": "Crimson", "wind": "Gale", "steel": "Iron"}
_NOUN = dict(spiral="Spiral", cross="Cross Cut", quake="Earthsplitter", lotus="Lotus", storm="Tempest", prism="Prism", phantom="Phantom", comet="Comet",
             nova="Nova", fan="Fan", heal="Grace", judgment="Verdict", meteor="Meteor", wall="Bastion", blink="Step", beam="Ray", mines="Mines",
             army="Legion", freeze="Stasis", drone="Familiar", megabeam="Cataclysm", orbit="Halo", supernova="Supernova", rain="Downpour",
             shield="Aegis", bigsword="Colossus Blade", field="Domain", trail="Wake", dragon="Wyrm", swarm="Swarm", timeslash="Time Rend",
             cloud="Mist", wave="Wave", tornado="Cyclone", turret="Sentinel", blackhole="Singularity", blizzard="Whiteout", pillar="Pillars",
             chain="Chain", rage="Fury", dash="Rush", boomerang="Return", saw="Wheel", tsunami="Deluge", blades="Blade Rain")
_used = {(k, e) for v in WEAPON_SKILLS.values() for _, k, e in v}
_rng = random.Random(350)
_small = [(k, e) for k in NEW_KINDS for e in ELEMENTS]
_old = [(k, e) for k in _NOUN if k not in NEW_KINDS and k not in _ULT_STYLES for e in ELEMENTS if (k, e) not in _used]
_ults = [(k, e) for k in _ULT_STYLES for e in ELEMENTS if (k, e) not in _used]
_rng.shuffle(_small), _rng.shuffle(_old), _rng.shuffle(_ults)
for n in NEW_WEAPONS:
    trio = [_small.pop() if _small else _old.pop(), _old.pop(), _ults.pop()]
    WEAPON_SKILLS[n] = tuple((f"{n} {_NOUN[k]}" if j == 2 else f"{_PRE[e]} {_NOUN[k]}", k, e) for j, (k, e) in enumerate(trio))

MAXLV = 50


def xp_for(gun, lv):
    return int(60 * lv * (1 + .15 * (GUNS[gun][0] - 1)))


def wmult(gun):
    return (1 + .025 * (weapon_level(gun)[0] - 1)) * (1 + passive_value(gun, "Might") / 100)

# ═════════════════════ آپدیت ۴ (۲): ۷۰ اسکین جدید، باد در مو و لباس، ۵۰ اکسسوری ═════════════════════
WIND = 0


def draw_anime(name, frame):
    """کاراکتر باریک‌اندام به سبک انیمه روی بوم 80x80 (پاها y=74، مرکز x=40، رو به راست)"""
    d = SKIN_DATA[name]
    a = d["anime"]
    s = pygame.Surface((80, 80), pygame.SRCALPHA)

    def P(c, *p):
        pygame.draw.polygon(s, c, p)

    def L(c, a_, b_, w=1):
        pygame.draw.line(s, c, a_, b_, w)

    def C(c, x, y, r, w=0):
        pygame.draw.circle(s, c, (x, y), r, w)

    def R(c, x, y, w, h, r=0):
        pygame.draw.rect(s, c, (x, y, w, h), border_radius=r)
    hc, main, acc = a["hairc"], a["top_c"], a["acc"]
    skin, bot, btc = a.get("skin", FAIR), a["bottom"], a.get("bot_c", (30, 28, 40))
    hair, top, extra = a["hair"], a["top"], a.get("extra", "")
    walking = frame < 12
    ph = frame * math.pi / 6 if walking else 0
    stride = math.sin(ph) * 7 if walking else 0
    y = (round(-abs(math.cos(ph)) * 2) + 1) if walking else 1 if frame == 13 else 0
    w1 = math.sin(WIND * math.pi / 2 + (ph if walking else 0)) * 3
    w2 = math.sin(WIND * math.pi / 2 + 1.7 + (ph if walking else 0)) * 3
    trail = 6 if walking or frame == 14 else 0
    hx, hy = 41, 22 + y
    dark = shade(main, .6)

    # ── پشت: بال، دم، موی بلند، دنباله‌ی کت ──
    if "wings" in extra:
        for k in (-1, 1):
            for i in range(4):
                P(mix(acc, (255, 255, 255), .5 - i * .1), (38, 38 + y), (38 + k * (30 - i * 4), 20 + y + i * 9 + w1 * k), (38 + k * (16 - i * 2), 40 + y + i * 6))
    if "cat" in extra:
        pts = [(35, 50 + y), (26, 56), (19, 54 + w1), (16, 46 + w2), (20, 40 + w1)]
        pygame.draw.lines(s, hc, False, pts, 4)
    if hair in ("long", "pony", "veryLong"):
        end = 72 if hair == "veryLong" else 60
        root = 19 + y
        P(shade(hc, .72), (36, root), (30, root + 8), (25 - trail + w1, 46), (18 - trail + w2, end), (25 - trail, end - 6), (28 - trail / 2 + w1, end + 2), (33, end - 12), (39, 40 + y), (44, 26 + y))
        P(hc, (36, root), (31, root + 10), (28 - trail + w2, 44), (24 - trail + w1, end - 8), (31 - trail / 2, end - 16), (35, 40 + y))
        L(shade(hc, 1.35), (33, root + 8), (27 - trail + w1, end - 16), 1)
    if top in ("coat", "robe", "kimono", "veil", "jacket", "longcoat"):
        low = 66 if top != "jacket" else 58
        tail = (232, 232, 245) if top == "veil" else main if top != "jacket" else main
        for k, c in ((0, shade(a.get("lining", tail), .8)), (5, tail)):
            P(c, (35 + k, 36 + y), (45, 36 + y), (43, 52 + y), (36 - trail / 2 + k, low), (22 - trail + w2 + k, low + 6), (26 - trail / 2 + k, low - 8), (31 + k, 48 + y))
        if top == "robe":  # نوارهای طلایی شناور
            for off, ww in ((0, w1), (8, w2)):
                pts = [(36, 46 + y + off), (24, 50 + off + ww), (12, 46 + off - ww), (4, 56 + off + ww)]
                pygame.draw.lines(s, main, False, pts, 6)
                pygame.draw.lines(s, acc, False, [(x_, y_ + 3) for x_, y_ in pts], 2)
            C(acc, 14, 52 + w1, 3)
    # ── پاها ──
    hip = 49 + y
    for k in (-1, 1):
        sw = stride * k
        lift = max(0, math.cos(ph) * k * 5) if walking else 0
        if frame == 14:
            sw, lift = k * 4, 7 if k > 0 else 3
        hxp, fx = 40 + k * 3, 40 + k * 4 + sw
        knee, foot = (hxp + sw * .6 + 1, 61 - lift / 2 + y / 2), (fx, 71 - lift)
        shade_k = 1 if k > 0 else .75
        legc = shade(skin if bot in ("skirt", "shorts", "slit", "none") else btc, shade_k)
        if bot == "tights":
            legc = shade((62, 48, 56), shade_k)
        if bot in ("baggy", "hakama"):
            P(shade(btc, shade_k), (hxp - 4, hip), (hxp + 4, hip), (foot[0] + 6, foot[1]), (foot[0] - 5 - (2 if k < 0 else 0), foot[1]), (knee[0] - 5, knee[1]))
            L(shade(btc, 1.5 * shade_k), (hxp, hip + 3), (foot[0] + 1, foot[1] - 2), 1)
        else:
            L(legc, (hxp, hip), knee, 5)
            L(legc, knee, foot, 4)
            if bot == "shorts":
                L(shade(btc, shade_k), (hxp, hip), ((hxp + knee[0]) / 2, (hip + knee[1]) / 2), 7)
        feet = a.get("feet", "boots")
        if feet == "bare":
            R(shade(skin, shade_k), foot[0] - 2, foot[1], 7, 3, 1)
        else:
            fc = (236, 236, 244) if feet == "sneaker" else (28, 24, 34)
            R(shade(fc, shade_k), foot[0] - 3, foot[1] - (5 if feet == "boots" else 1), 6, 8 if feet == "boots" else 4, 2)
            R(shade(fc, shade_k), foot[0] - 2, foot[1] + 1, 9, 3, 1)
            L(acc, (foot[0] - 2, foot[1] - 2), (foot[0] + 2, foot[1] - 2), 1)
    # ── دست پشتی ──
    swing = -stride * .8
    bare_arm = top in ("tank", "crop", "none", "dress", "off", "corset")
    arm_c = skin if bare_arm else main
    L(shade(arm_c, .72), (37, 35 + y), (33 - swing * .4, 43 + y), 4)
    L(shade(skin if top in ("tshirt",) else arm_c, .72), (33 - swing * .4, 43 + y), (33 - swing, 51 + y), 3)
    # ── بالاتنه ──
    torso = [(35, 33 + y), (47, 33 + y), (45, 42 + y), (44, 46 + y), (46, 50 + y), (35, 50 + y), (37, 45 + y), (35, 40 + y)]
    P(skin, *torso)
    if top in ("tshirt", "hoodie", "shirt", "coat", "jacket", "longcoat", "kimono", "armor"):
        P(main, *torso)
    if top in ("tank", "dress", "corset", "veil", "off"):
        P(main, (35, 37 + y), (41, 39 + y), (47, 37 + y), (45, 42 + y), (44, 46 + y), (46, 50 + y), (35, 50 + y), (37, 45 + y))
        if top == "tank":
            L(main, (37, 37 + y), (38, 33 + y), 2), L(main, (44, 37 + y), (43, 33 + y), 2)
        if top in ("corset", "veil"):
            for i in range(3):
                L(acc, (39, 40 + i * 3 + y), (44, 40 + i * 3 + y), 1)
    if top == "crop":
        P(main, (35, 34 + y), (47, 34 + y), (45, 41 + y), (36, 41 + y))
        C(shade(skin, .75), 42, 46 + y, 1)
    if top == "off":
        P(main, (31, 38 + y), (50, 38 + y), (48, 51 + y), (33, 51 + y))
        L(skin, (37, 35 + y), (45, 35 + y), 3)
    if top == "tshirt":
        L(shade(main, .8), (38, 49 + y), (45, 49 + y), 1)
        L(shade(skin, .8), (39, 33 + y), (43, 33 + y), 2)
    if top == "hoodie":
        P(main, (32, 34 + y), (50, 34 + y), (49, 52 + y), (33, 52 + y))
        P(shade(main, .85), (33, 31 + y), (41, 37 + y), (49, 31 + y), (46, 35 + y), (36, 35 + y))
        L(acc, (39, 36 + y), (39, 43 + y)), L(acc, (43, 36 + y), (43, 42 + y))
        L(shade(main, .75), (36, 46 + y), (46, 46 + y), 1)
    if top == "shirt":
        P(acc, (40, 34 + y), (43, 34 + y), (42, 45 + y), (41, 45 + y))
        L(shade(main, .7), (35, 33 + y), (40, 36 + y), 2), L(shade(main, .7), (47, 33 + y), (43, 36 + y), 2)
    if top in ("coat", "jacket", "longcoat"):
        P(a.get("inner", (26, 22, 32)), (39, 33 + y), (45, 33 + y), (42, 50 + y))
        L(shade(main, 1.5), (39, 33 + y), (42, 45 + y), 2), L(shade(main, 1.5), (45, 33 + y), (42, 45 + y), 2)
        L(acc, (36, 48 + y), (46, 48 + y), 2)
        if top == "longcoat":
            P(shade(main, 1.2), (33, 31 + y), (38, 29 + y), (39, 35 + y)), P(shade(main, 1.2), (49, 31 + y), (45, 29 + y), (44, 35 + y))
    if top == "robe":
        P(main, (33, 33 + y), (39, 33 + y), (41, 49 + y), (34, 50 + y))
        P(main, (48, 33 + y), (44, 33 + y), (43, 49 + y), (48, 50 + y))
        L(shade(skin, .72), (41, 37 + y), (42, 46 + y))
        for yy in (39, 42, 45):
            L(shade(skin, .78), (39, yy + y), (44, yy + y))
        L(acc, (39, 33 + y), (41, 49 + y), 2), L(acc, (44, 33 + y), (43, 49 + y), 2)
    if top == "kimono":
        L(acc, (37, 33 + y), (45, 45 + y), 3), R(acc, 35, 45 + y, 12, 5)
        for px_, py_ in ((37, 38), (44, 36), (39, 55), (30, 62), (35, 66)):
            C((255, 170, 190), px_, py_ + y, 1)
    if top == "armor":
        P(shade(main, 1.35), (36, 34 + y), (46, 34 + y), (44, 43 + y), (37, 43 + y)), C(acc, 41, 38 + y, 2)
        C(shade(main, 1.2), 34, 35 + y, 4), C(shade(main, 1.2), 48, 35 + y, 4)
    if top == "none":
        L(shade(skin, .72), (41, 36 + y), (41, 47 + y))
        for yy in (40, 43, 46):
            L(shade(skin, .78), (38, yy + y), (44, yy + y))
        L(shade(skin, .7), (36, 39 + y), (41, 38 + y)), L(shade(skin, .7), (41, 38 + y), (46, 39 + y))
    # دامن‌ها
    if bot == "skirt":
        P(btc, (36, 47 + y), (45, 47 + y), (50 + w1 / 2, 58 + y), (31 - trail / 2 + w2, 58 + y))
        for i in (37, 41, 45):
            L(shade(btc, 1.4), (i, 49 + y), (i + w1 / 3, 57 + y))
    if bot == "slit" or top == "veil":
        c = main if bot == "slit" else (236, 236, 248)
        P(c, (36, 47 + y), (41, 47 + y), (38 - trail / 2 + w1, 70), (28 - trail + w2, 72), (31 - trail / 2, 60))
        P(shade(c, .85), (44, 47 + y), (47, 47 + y), (52 + w1, 70), (48 + w2, 68))
        L(acc, (41, 47 + y), (38 - trail / 2 + w1, 70), 1)
    if bot in ("baggy", "shorts", "pants"):
        R(btc, 35, 47 + y, 12, 5, 1)
    R(acc, 36, 47 + y, 10, 2)
    if top in ("robe", "kimono"):
        P(acc, (37, 49 + y), (41, 49 + y), (35 - trail / 2 + w1, 66), (31 - trail / 2 + w1, 63))
    if "chain" in extra:
        pygame.draw.arc(s, (210, 214, 230), (30, 45 + y, 12, 14), 3.3, 6.1, 1)
    # ── سر ──
    R(shade(skin, .8), 39, 29 + y, 5, 5)
    P(skin, (hx - 9, hy - 6), (hx + 9, hy - 6), (hx + 10, hy + 2), (hx + 6, hy + 8), (hx + 2, hy + 10), (hx - 6, hy + 6), (hx - 9, hy + 1))
    eye = a["eye"]
    blink = BLINK
    for ex, w in ((hx - 1, 4), (hx + 6, 3)):
        if blink or "closed" in extra:
            L((60, 30, 40), (ex, hy + 2), (ex + w - 1, hy + 2))
        else:
            R((250, 250, 255), ex, hy, w, 4)
            R(eye, ex + w - 3, hy, 3, 4)
            R((20, 12, 30), ex + w - 2, hy + 1, 1, 2)
            s.set_at((ex + w - 3, hy), (255, 255, 255))
            L((45, 24, 36), (ex - 1, hy - 1), (ex + w, hy - 1), 1)
        L(shade(hc, .55), (ex, hy - 4), (ex + w - 1, hy - 3 if "stern" in extra else hy - 4))
    L((168, 80, 90), (hx + 3, hy + 7), (hx + 6, hy + 7 - ("smirk" in extra)))
    s.set_at((hx - 3, hy + 5), mix(skin, (255, 110, 120), .5))
    s.set_at((hx + 8, hy + 5), mix(skin, (255, 110, 120), .5))
    hl = shade(hc, 1.4) if sum(hc) < 660 else (255, 255, 255)
    cap = [(hx - 11, hy + 3), (hx - 12, hy - 6), (hx - 7, hy - 12), (hx + 2, hy - 14), (hx + 9, hy - 11), (hx + 12, hy - 4),
           (hx + 10, hy - 2), (hx + 8, hy - 5), (hx + 6, hy + 1), (hx + 2, hy - 5), (hx - 1, hy - 1), (hx - 4, hy - 4), (hx - 6, hy + 6)]
    if hair in ("fluffy", "spiky", "short"):
        P(hc, *cap)
        if hair != "short":
            for dx, dy, lx, ly in ((-9, -8, -16, -9), (-4, -12, -8, -19), (3, -12, 4, -19), (9, -9, 16, -13), (-11, 0, -16, 4), (11, -3, 15, 2)):
                k = 1.0 if hair == "spiky" else .7
                P(hc, (hx + dx - 3, hy + dy + 2), (hx + lx * k + dx * (1 - k) + w1 * .5, hy + ly * k + dy * (1 - k)), (hx + dx + 4, hy + dy + 1))
        L(hc, (hx + 1, hy - 13), (hx + 3 + w2 * .6, hy - 18), 2)
    elif hair != "bald":
        P(hc, *cap)
        P(hc, (hx - 11, hy - 2), (hx - 5, hy - 2), (hx - 6 + w1 * .4, hy + 15), (hx - 11 + w2 * .4, hy + 11))
        P(hc, (hx + 9, hy - 5), (hx + 12, hy - 4), (hx + 11 + w2 * .4, hy + 12), (hx + 9, hy + 6))
        if hair == "pony":
            P(hc, (hx - 4, hy - 12), (hx - 9, hy - 16), (hx - 15, hy - 15), (hx - 19 + w1, hy - 8), (hx - 19 + w2, hy + 9), (hx - 15, hy - 1), (hx - 10, hy - 7))
            R(acc, hx - 9, hy - 13, 4, 5)
        if hair == "updo":
            C(hc, hx - 8, hy - 11, 7), C(hl, hx - 10, hy - 13, 2)
            L(hc, (hx - 12, hy - 14), (hx - 19 + w1, hy - 8), 3)
        if hair == "braid":
            for i in range(7):
                C(shade(hc, 1 - .18 * (i % 2)), hx - 11 - i + (w1 * i / 6), hy + 6 + i * 4, 4)
        if hair == "twin":
            for k in (-1, 1):
                P(hc, (hx + k * 10, hy - 8), (hx + k * 18, hy - 4), (hx + k * (18 + trail / 3) + w1, hy + 26), (hx + k * 12 + w1, hy + 18))
                C(acc, hx + k * 11, hy - 7, 2)
    if hair != "bald":
        L(hl, (hx - 6, hy - 10), (hx + 3, hy - 11), 2)
    # ── دست جلو ──
    elbow, hand = (48 + swing * .4, 43 + y), (48 + swing, 51 + y)
    L(arm_c, (45, 35 + y), elbow, 4)
    L(skin if top == "tshirt" else arm_c, elbow, hand, 3)
    if top in ("robe", "kimono", "off", "coat"):
        P(main, (44, 37 + y), (elbow[0] + 3, elbow[1]), (hand[0] + 4 + w1, hand[1] + 2), (elbow[0] - 6 - trail, hand[1] + 5 + w2 / 2))
        L(acc, (hand[0] + 4 + w1, hand[1] + 2), (elbow[0] - 6 - trail, hand[1] + 5 + w2 / 2), 1)
    if "sun" in extra:
        C(acc, 46, 39 + y, 2)
        for i in range(8):
            L(acc, (46 + math.cos(i * .785) * 3, 39 + y + math.sin(i * .785) * 3), (46 + math.cos(i * .785) * 5, 39 + y + math.sin(i * .785) * 5))
    C(a.get("glove", skin), hand[0], hand[1] + 1, 2)
    # ── اضافه‌ها ──
    if "cat" in extra:
        for dx in (-9, 5):
            P(hc, (hx + dx - 1, hy - 9), (hx + dx + 1, hy - 20), (hx + dx + 8, hy - 11))
            P((255, 150, 170), (hx + dx + 2, hy - 11), (hx + dx + 2, hy - 16), (hx + dx + 5, hy - 12))
    if "horns" in extra:
        for k in (-1, 1):
            P(acc, (hx + k * 5, hy - 11), (hx + k * 13, hy - 20), (hx + k * 10, hy - 9))
    if "halo" in extra:
        pygame.draw.ellipse(s, GOLD, (hx - 11, hy - 22 + w1 * .3, 22, 6), 2)
    if "crown" in extra:
        P(GOLD, (hx - 7, hy - 11), (hx - 8, hy - 19), (hx - 3, hy - 14), (hx + 1, hy - 21), (hx + 4, hy - 14), (hx + 9, hy - 19), (hx + 8, hy - 11))
    if "scarf" in extra:
        R(acc, 35, 31 + y, 13, 5, 2)
        P(acc, (36, 33 + y), (26 - trail + w1, 40 + y), (22 - trail + w2, 48 + y), (36, 37 + y))
    if "mask" in extra:
        P((24, 22, 34), (hx - 5, hy + 4), (hx + 10, hy + 4), (hx + 3, hy + 11))
    if "flower" in extra:
        for i in range(5):
            C((255, 160, 200), hx - 7 + math.cos(i * 1.26) * 3, hy - 9 + math.sin(i * 1.26) * 3, 2)
        C(GOLD, hx - 7, hy - 9, 1)
    return s


def _anime(name, stars, hair, hairc, eye, top, top_c, bottom, bot_c, acc, **kw):
    spec = dict(hair=hair, hairc=hairc, eye=eye, top=top, top_c=top_c, bottom=bottom, bot_c=bot_c, acc=acc, **kw)
    d = _s(stars, top_c, acc, (0, 2, 6, 12, 22, 34)[stars] + len(name) % 4, (0, 2, 4, 7, 11, 16)[stars], anime=spec)
    if stars == 5:
        d["aura"] = shade(acc, 1.25)
    SKIN_DATA[name] = d
    HERO_NAMES.append(name)


HERO_NAMES = []
WH_, BLK, RED, GLD = (240, 240, 246), (34, 30, 42), (206, 24, 36), (232, 184, 80)
# Tenny — موی سفید
_anime("Tenny", 3, "fluffy", WH_, (130, 100, 200), "tshirt", (244, 244, 250), "baggy", BLK, (150, 150, 170), feet="sneaker")
_anime("Tenny Solar Sovereign", 5, "fluffy", WH_, (240, 176, 40), "robe", (246, 242, 236), "baggy", (232, 230, 232), GLD, feet="bare", extra="sun smirk")
_anime("Tenny Cozy Hoodie", 2, "fluffy", WH_, (130, 100, 200), "hoodie", (240, 240, 248), "shorts", (48, 46, 60), (170, 170, 190), feet="sneaker", extra="chain")
_anime("Tenny Midnight Cloak", 4, "veryLong", WH_, (150, 110, 230), "longcoat", (32, 28, 46), "pants", BLK, (130, 110, 190), extra="scarf stern", lining=(60, 40, 90))
_anime("Tenny Astral Prince", 5, "fluffy", (226, 232, 255), (80, 210, 255), "coat", (36, 44, 108), "pants", (24, 26, 56), GLD, extra="crown sun", lining=(90, 190, 255))
_anime("Tenny Frost Fang", 4, "spiky", (214, 240, 255), (60, 190, 255), "jacket", (90, 150, 200), "pants", (34, 40, 60), (210, 245, 255), extra="scarf", lining=(230, 245, 255))
# Braille — موی سرخ (ده لباس)
_br = lambda n, st, top, tc, bot, bc, ac, **kw: _anime(n, st, kw.pop("hair", "pony"), RED, (190, 30, 40), top, tc, bot, bc, ac, **kw)
_br("Braille", 4, "jacket", (122, 26, 36), "tights", BLK, GLD, inner=(20, 16, 24), lining=(150, 20, 30), extra="stern")
_br("Braille Streetwear", 2, "crop", (30, 26, 36), "baggy", (36, 32, 44), (200, 200, 215), hair="updo", feet="sneaker", extra="chain")
_br("Braille Crimson Gown", 5, "dress", (110, 16, 34), "slit", (110, 16, 34), (240, 190, 90), glove=(28, 20, 28), extra="smirk")
_br("Braille Off Duty", 2, "off", (32, 28, 38), "skirt", (44, 36, 48), (190, 40, 50))
_br("Braille Executive", 3, "shirt", (244, 242, 246), "baggy", (28, 24, 32), (20, 18, 26))
_br("Braille Night Dress", 3, "corset", (30, 24, 34), "skirt", (28, 22, 32), (200, 36, 50), glove=(30, 24, 34))
_br("Braille Wanderer", 4, "coat", (34, 24, 30), "pants", (28, 24, 32), (190, 30, 40), lining=(150, 18, 30), extra="chain")
_br("Braille Duelist", 5, "longcoat", (40, 22, 30), "pants", (22, 20, 28), (226, 40, 46), lining=(180, 16, 30), glove=(20, 16, 22), extra="stern")
_br("Braille Sakura Kimono", 4, "kimono", (32, 22, 34), "slit", (32, 22, 34), (206, 28, 44), extra="flower")
_br("Braille Moon Bride", 5, "veil", (236, 232, 244), "tights", BLK, (220, 40, 60), lining=(200, 200, 224), extra="smirk")
# مدل‌های پایه‌ی عکس اول
_anime("Raven", 2, "spiky", (26, 22, 34), (170, 60, 80), "tank", BLK, "shorts", BLK, (120, 120, 140))
_anime("Snow Dancer", 3, "short", WH_, (120, 110, 190), "crop", BLK, "baggy", (238, 238, 246), (60, 56, 76), feet="sneaker", glove=BLK)
_anime("Iron Fist", 3, "spiky", (30, 24, 30), (120, 70, 40), "none", BLK, "baggy", BLK, (90, 120, 170), feet="bare", skin=(236, 180, 140), extra="stern")
_anime("Yuki", 2, "veryLong", (28, 22, 36), (90, 70, 130), "dress", WH_, "skirt", WH_, (190, 190, 220), feet="bare")
_anime("Scarlet Rogue", 3, "long", (150, 16, 30), (220, 50, 60), "crop", BLK, "baggy", BLK, (200, 200, 216), extra="chain")
_anime("Azure Maiden", 4, "veryLong", (130, 196, 255), (40, 120, 230), "coat", (238, 244, 255), "slit", (238, 244, 255), (90, 160, 240), lining=(180, 214, 255))
_anime("Nyx the Catboy", 4, "spiky", (26, 22, 34), (240, 180, 40), "crop", BLK, "shorts", BLK, (210, 180, 90), extra="cat smirk")
# ۴۷ اسکین اصلی دیگر
_NAMES = ("Ember Witch,Sea Captain,Moss Ranger,Neon Idol,Desert Rose,Storm Caller,Ivory Knight,Night Courier,Peach Blossom,Gearsmith,"
          "Lunar Priestess,Ash Wanderer,Coral Diver,Violet Phantom,Sun Guardian,Winter Scout,Jade Disciple,Blood Countess,Sky Pilot,Honey Baker,"
          "Onyx Reaper,Lotus Dancer,Rust Mechanic,Star Sailor,Thorn Queen,Cobalt Agent,Maple Traveler,Ghost Bride,Tiger Brawler,Rain Poet,"
          "Crystal Sage,Comet Racer,Shadow Heiress,Dune Nomad,Mint Alchemist,Royal Falconer,Cyber Oni,Dream Weaver,Flame Dancer,Abyss Scholar,"
          "Golden Valkyrie,Frost Hunter,Petal Samurai,Void Emperor,Aurora Singer,Dragon Princess,Celestial Judge").split(",")
_HAIRS = ("fluffy", "long", "pony", "updo", "braid", "twin", "short", "spiky", "veryLong", "pony")
_TOPS = ("tshirt", "tank", "hoodie", "shirt", "coat", "jacket", "longcoat", "kimono", "armor", "robe", "dress", "corset")
_HC = ((250, 210, 100), (40, 30, 44), (130, 70, 40), (240, 120, 160), (90, 200, 190), (170, 120, 240), (236, 236, 244), (230, 110, 40), (60, 90, 190), (90, 160, 80))
_TC = ((180, 50, 60), (40, 110, 180), (60, 130, 80), (120, 70, 170), (220, 150, 50), (50, 54, 70), (230, 226, 232), (30, 140, 140), (190, 80, 130), (110, 80, 60), (30, 30, 80))
_AC = ((255, 210, 80), (90, 230, 255), (255, 90, 120), (160, 255, 140), (220, 150, 255), (255, 160, 60), (240, 244, 255))
_EX = ("", "horns", "halo", "scarf", "mask", "crown", "flower", "wings", "cat", "chain", "sun", "smirk", "stern")
for _i, n in enumerate(_NAMES):
    st = (2, 2, 3, 2, 3, 4, 3, 1, 2, 3)[_i % 10] if _i < 40 else 5 if _i % 2 else 4
    top = _TOPS[(_i * 5 + 3) % 12]
    bot = "slit" if top == "dress" else ("baggy", "pants", "skirt", "shorts", "hakama", "tights")[(_i * 7 // 2) % 6]
    _anime(n, st, _HAIRS[(_i * 3) % 10], _HC[(_i * 7 + 1) % 10], _AC[(_i * 3) % 7], top, _TC[(_i * 4) % 11], bot,
           shade(_TC[(_i * 9 + 2) % 11], .6), _AC[(_i * 5 + 2) % 7], extra=_EX[(_i * 6 + 1) % 13],
           skin=(FAIR, FAIR, TAN, PALE, BROWN)[_i % 5], feet=("boots", "boots", "sneaker", "bare")[(_i // 3) % 4])
SKINS.update({n: (SKIN_DATA[n]["stars"], SKIN_DATA[n]["shirt"], SKIN_DATA[n]["accent"]) for n in HERO_NAMES})
BONUS.update({n: SKIN_DATA[n]["bonus"] for n in HERO_NAMES})

# ───── ۵۰ اکسسوری (۲۵ مدل در ۲ رنگ) ─────
_ACC_KINDS = dict(head=("Witch Hat", "Crown", "Cat Ears", "Bunny Ears", "Demon Horns", "Halo", "Top Hat", "Santa Cap", "Viking Helm", "Flower Wreath"),
                  face=("Glasses", "Shades", "Fox Mask", "Eyepatch", "Scarf"),
                  back=("Angel Wings", "Bat Wings", "Hero Cape", "Backpack", "Great Sword"),
                  aura=("Hearts Aura", "Spark Aura", "Leaf Aura", "Bubble Aura", "Flame Aura"))
_ACC_COL = (("Ruby", (232, 50, 70)), ("Azure", (70, 180, 255)))
ACCESSORIES = {}
for _slot, _kinds in _ACC_KINDS.items():
    for _k in _kinds:
        for _j, (_cn, _cc) in enumerate(_ACC_COL):
            _i = len(ACCESSORIES)
            ACCESSORIES[f"{_cn} {_k}"] = dict(slot=_slot, kind=_k, color=_cc, price=600 + _i % 10 * 250 + _j * 300,
                                               stat=("dmg", "spd", "armor", "crit")[_i % 4], val=2 + _i % 5)


def draw_accessory(s, item, hx, top, t=0):
    """hx مرکز سر، top بالای سر (روی بوم 80x80)"""
    a = ACCESSORIES[item]
    c, k = a["color"], a["kind"]

    def P(col, *p):
        pygame.draw.polygon(s, col, [(hx + x, top + y) for x, y in p])

    def C(col, x, y, r, w=0):
        pygame.draw.circle(s, col, (hx + x, top + y), r, w)

    def R(col, x, y, w, h, r=1):
        pygame.draw.rect(s, col, (hx + x, top + y, w, h), border_radius=r)
    if k == "Witch Hat":
        R(shade(c, .5), -15, 3, 30, 4), P(c, (-9, 4), (-2, -9), (-10, -14), (4, -11), (9, 4)), R(GOLD, -8, 0, 17, 3)
    elif k == "Crown":
        P(GOLD, (-8, 3), (-9, -7), (-4, -2), (0, -9), (4, -2), (9, -7), (8, 3)), C(c, 0, 0, 2)
    elif k in ("Cat Ears", "Bunny Ears", "Demon Horns"):
        h = -16 if k == "Bunny Ears" else -8
        for m in (-1, 1):
            P(c, (m * 3, 3), (m * 9, h), (m * 11, 4))
            if k != "Demon Horns":
                P((255, 214, 220), (m * 5, 1), (m * 8, h + 5), (m * 9, 2))
    elif k == "Halo":
        pygame.draw.ellipse(s, c, (hx - 11, top - 9, 22, 6), 2)
    elif k == "Top Hat":
        R((30, 26, 38), -8, -11, 16, 14), R(c, -8, -2, 16, 3), R((30, 26, 38), -13, 2, 26, 3)
    elif k == "Santa Cap":
        P(c, (-10, 4), (-2, -9), (-15, -6), (9, -3), (10, 4)), R(WH_, -11, 2, 22, 4, 2), C(WH_, -15, -5, 3)
    elif k == "Viking Helm":
        P((150, 160, 180), (-10, 5), (-7, -4), (6, -4), (10, 5)), R(c, -10, 2, 21, 3)
        for m in (-1, 1):
            P((240, 230, 200), (m * 8, 0), (m * 16, -10), (m * 11, 3))
    elif k == "Flower Wreath":
        for i in range(6):
            C(c if i % 2 else (255, 240, 200), -10 + i * 4, 2 - abs(i - 2.5) * -1, 3)
    elif k in ("Glasses", "Shades"):
        for x in (-1, 7):
            if k == "Shades":
                R((20, 18, 30), x - 1, 10, 7, 5), R(c, x, 11, 2, 1)
            else:
                pygame.draw.rect(s, c, (hx + x - 1, top + 10, 7, 6), 1)
    elif k == "Fox Mask":
        P(WH_, (-11, 4), (-13, -6), (-7, -1), (-2, -5), (-3, 8), (-8, 11)), P(c, (-10, 1), (-7, 4), (-4, 1), (-7, 7))
    elif k == "Eyepatch":
        R((24, 20, 30), 5, 10, 7, 6, 2), pygame.draw.line(s, c, (hx - 10, top + 6), (hx + 12, top + 14))
    elif k == "Scarf":
        R(c, -7, 20, 15, 5), P(c, (-6, 23), (-19, 29), (-20, 34), (-4, 26))
    elif k in ("Angel Wings", "Bat Wings"):
        for m in (-1, 1):
            if k == "Angel Wings":
                for i in range(4):
                    P(mix(c, WH_, .7 - i * .12), (m * 2, 28), (m * (28 - i * 4), 8 + i * 9), (m * (16 - i * 3), 32 + i * 5))
            else:
                P(shade(c, .55), (m * 2, 28), (m * 16, 12), (m * 30, 16), (m * 25, 27), (m * 28, 40), (m * 18, 33), (m * 14, 44), (m * 8, 34))
    elif k == "Hero Cape":
        P(c, (-4, 24), (6, 24), (-4, 56), (-20, 60 + t % 3), (-15, 42))
    elif k == "Backpack":
        R(shade(c, .7), -18, 25, 12, 20, 4), R(c, -16, 30, 8, 6, 2)
    elif k == "Great Sword":
        pygame.draw.line(s, (200, 210, 230), (hx - 18, top + 6), (hx + 6, top + 48), 5)
        pygame.draw.line(s, c, (hx - 20, top + 12), (hx - 10, top + 6), 4)


_draw_base = draw_character


def draw_character(name, frame):
    worn = S["acc"] if "S" in globals() and name == S["skin"] else {}
    anime = "anime" in SKIN_DATA[name]
    body = draw_anime(name, frame) if anime else _draw_base(name, frame)
    hx, top = (41, 9) if anime else (40, 6)
    s = pygame.Surface((80, 80), pygame.SRCALPHA)
    if worn.get("back") in ACCESSORIES:
        draw_accessory(s, worn["back"], hx, top, frame)
    s.blit(body, (0, 0))
    for slot in ("face", "head"):
        if worn.get(slot) in ACCESSORIES:
            draw_accessory(s, worn[slot], hx, top + (1 if frame == 13 else 0), frame)
    return s


def skin_image(name, frame, face=1, scale=1.0):
    global BLINK, WIND
    ticks = pygame.time.get_ticks()
    blink = (ticks + len(name) * 370) % 2800 < 140
    wind = (ticks // 170) % 4
    key = (name, frame, face, scale, blink, wind)
    if key not in _skin_cache:
        if len(_skin_cache) > 1800:
            _skin_cache.clear()
        BLINK, WIND = blink, wind
        img = outline(draw_character(name, frame))
        if face < 0:
            img = pygame.transform.flip(img, True, False)
        if scale != 1:
            img = pygame.transform.scale(img, (int(img.get_width() * scale), int(img.get_height() * scale)))
        _skin_cache[key] = img
    return _skin_cache[key]

# ═════════════════ آپدیت ۴ (۳): مبارزه، باس‌ها، چاله و اتاق مخفی، پت‌ها ═════════════════
NEW.update({"stats": {}, "potions": 3, "pets": [], "pet": "", "acc_owned": [], "acc": {}, "abil": [], "seen": {}, "ach": [],
            "daily": {}, "weekly": {}, "quests": {}, "shop_bought": [], "tower_best": 0})


def bump(key, n=1):
    S["stats"][key] = S["stats"].get(key, 0) + n


def peak(key, v):
    if v > S["stats"].get(key, 0):
        S["stats"][key] = int(v)


def has(ability):
    return ability in S["abil"]


# ───── ۵۰ پت ─────
_SPECIES = ("Fox", "Dragon", "Cat", "Owl", "Bunny", "Wolf", "Phoenix", "Turtle", "Fairy", "Slime")
_PETCOL = (("Ember", (240, 120, 50), (255, 230, 190)), ("Frost", (130, 200, 250), (240, 250, 255)), ("Shadow", (90, 70, 130), (220, 130, 255)),
           ("Jade", (90, 200, 130), (230, 255, 220)), ("Celestial", (250, 240, 210), (255, 200, 60)))
_PETBONUS = dict(Fox="crit", Dragon="dmg", Cat="spd", Owl="astral", Bunny="spd", Wolf="dmg", Phoenix="regen", Turtle="armor", Fairy="regen", Slime="coin")
PETS = {}
for _sp in _SPECIES:
    for _j, (_pre, _c1, _c2) in enumerate(_PETCOL):
        _n = f"{_pre} {_sp}"
        if _sp == "Fox" and _j in (0, 4):
            _n = f"{_pre} Nine-Tail Fox"
        if _sp == "Dragon":
            _n = f"{_pre} Dragonling"
        PETS[_n] = dict(sp=_sp, c=_c1, c2=_c2, stars=2 + (_j > 1) + (_j == 4) + (_sp in ("Dragon", "Phoenix", "Fox") and _j in (0, 4)) * (_j == 0),
                        stat=_PETBONUS[_sp], val=3 + _j * 2)
_pet_cache = {}


def pet_image(name, t, face=1, scale=1.0):
    f = (t // 8) % 4
    key = (name, f, face, scale)
    if key in _pet_cache:
        return _pet_cache[key]
    d = PETS[name]
    c, c2, sp = d["c"], d["c2"], d["sp"]
    s = pygame.Surface((64, 56), pygame.SRCALPHA)
    w = math.sin(f * math.pi / 2)

    def P(col, *p):
        pygame.draw.polygon(s, col, p)

    def C(col, x, y, r):
        pygame.draw.circle(s, col, (x, y), r)

    def E(col, x, y, wd, h):
        pygame.draw.ellipse(s, col, (x, y, wd, h))

    def L(col, a, b, wd=1):
        pygame.draw.line(s, col, a, b, wd)
    if sp == "Fox" and "Nine" in name:
        for i in range(9):
            a = 2.0 + i * .29 + w * .08 * (1 if i % 2 else -1)
            tip = (26 + math.cos(a) * 24, 36 - math.sin(a) * 26)
            L(shade(c, .8 + i % 3 * .12), (26, 38), tip, 6), C(c2, tip[0], tip[1], 4)
    elif sp in ("Fox", "Cat", "Wolf"):
        L(c, (22, 40), (10, 34 + w * 4), 7 if sp != "Cat" else 4), C(c2, 10, 34 + w * 4, 4 if sp != "Cat" else 2)
    if sp in ("Dragon", "Phoenix", "Fairy", "Owl"):
        for k, x in ((-1, 22), (1, 40)):
            tip = (x + k * 18, 18 + w * 9)
            col = (210, 245, 255) if sp == "Fairy" else shade(c, .75)
            P(col, (x, 32), tip, (x + k * 16, 34 + w * 4), (x + k * 9, 33), (x + k * 10, 42))
            L(c2, (x, 32), tip, 2)
    if sp == "Phoenix":
        for i in range(3):
            L((255, 200, 60) if i % 2 else c, (26, 40), (6 + i * 3, 44 + i * 5 + w * 3), 4)
    if sp == "Dragon":
        L(c, (24, 42), (10, 46 + w * 3), 6), P(c2, (10, 46 + w * 3), (3, 40 + w * 3), (6, 50 + w * 3))
    if sp == "Slime":
        E(c, 14 - w * 2, 24 + w * 3, 38 + w * 4, 28 - w * 3), E(c2, 20, 29 + w * 3, 10, 6)
    elif sp == "Turtle":
        for x in (18, 40):
            E(shade(c2, .8), x, 42 + (w if x < 30 else -w) * 2, 9, 9)
        E(shade(c, .7), 12, 24, 36, 26), E(c, 16, 26, 28, 18)
        for x, y in ((24, 31), (34, 29), (30, 39)):
            C(c2, x, y, 3)
        C(c2, 49, 36, 8)
    else:
        E(c, 20, 30 + w, 24, 18)
        E(c2, 28, 36 + w, 14, 11)
        for x in (22, 28, 34, 39):
            E(shade(c, .65), x, 45 + (w if x % 3 else -w) * 2, 6, 7)
    hx, hy = (49, 36) if sp == "Turtle" else (34, 36) if sp == "Slime" else (40, 24 + w)
    if sp not in ("Slime", "Turtle"):
        C(c, hx, hy, 11)
        if sp in ("Fox", "Wolf", "Cat"):
            for k in (-1, 1):
                P(c, (hx + k * 3, hy - 8), (hx + k * 11, hy - 19), (hx + k * 11, hy - 4)), P(c2, (hx + k * 6, hy - 9), (hx + k * 9, hy - 15), (hx + k * 9, hy - 7))
            E(c2, hx - 2, hy + 1, 14, 9), C(INK, hx + 11, hy + 3, 2)
        elif sp == "Bunny":
            for k in (-1, 1):
                E(c, hx + k * 5 - 3, hy - 24 + k * w * 2, 7, 18), E((255, 180, 200), hx + k * 5 - 1, hy - 21 + k * w * 2, 3, 12)
            C(c2, 19, 38, 5)
        elif sp == "Dragon":
            for k in (-1, 1):
                P(c2, (hx + k * 4, hy - 8), (hx + k * 10, hy - 18), (hx + k * 9, hy - 6))
            E(c, hx, hy - 1, 17, 12), C(INK, hx + 13, hy + 2, 1)
            if f == 1:
                P((255, 160, 40), (hx + 17, hy + 5), (hx + 23, hy + 3), (hx + 21, hy + 9))
        elif sp in ("Owl", "Phoenix"):
            P((250, 180, 40), (hx + 6, hy + 2), (hx + 15, hy + 5), (hx + 6, hy + 8))
            for i in range(3):
                P(c2, (hx - 4 + i * 4, hy - 9), (hx - 8 + i * 6 + w, hy - 19), (hx + i * 4, hy - 9))
        elif sp == "Fairy":
            P(c2, (hx - 12, hy - 2), (hx - 8, hy - 13), (hx + 8, hy - 13), (hx + 12, hy - 2), (hx, hy - 7))
    for ex in (hx - 1, hx + 6):
        E(INK, ex, hy - 4, 4, 6), s.set_at((int(ex + 1), int(hy - 3)), (255, 255, 255))
    if d["stars"] >= 5:
        for i in range(3):
            C((255, 250, 180), 12 + i * 20 + w * 3, 8 + i % 2 * 6, 1)
    img = outline(s)
    if face < 0:
        img = pygame.transform.flip(img, True, False)
    if scale != 1:
        img = pygame.transform.scale(img, (int(img.get_width() * scale), int(img.get_height() * scale)))
    _pet_cache[key] = img
    return img


def pet_bonus(stat):
    p = PETS.get(S["pet"])
    return p["val"] / 100 if p and p["stat"] == stat else 0


def acc_bonus(stat):
    return sum(ACCESSORIES[i]["val"] for i in S["acc"].values() if i in ACCESSORIES and ACCESSORIES[i]["stat"] == stat) / 100


_bonus0 = bonus


def bonus(kind):
    return min(.8 if kind == "armor" else 9, _bonus0(kind) + pet_bonus(kind) + acc_bonus(kind))


# ───── مرحله: چاله، در مخفی و وضعیت جدید ─────
_init4, _add4, _dmg4, _upd4, _cast4, _hurt4, _hit4 = Game.__init__, Game.add, Game.damage, Game.update, SkillSystem.cast, Game.hurt, SkillSystem.hit


def _init(self, n):
    self.forms = 3 if n == LEVELS or n % 50 == 0 else 2 if n >= 25 else 1
    _init4(self, n)
    rng = random.Random(n * 991)
    self.combo = self.combo_t = self.parry = self.parry_cd = self.finisher = self.potion_cd = 0
    self.fin_target = self.room = self.door = self.elem_now = None
    self.fx2, self.banner, self.revived, self.jumps, self.jheld = [], ["", 0], False, 0, False
    self.safe, self.petx, self.pety = 30, 0.0, 0.0
    self.pits = []
    if n >= 3:
        for x in range(520 + rng.randint(0, 120), self.width - 320, max(380, 640 - n)):
            self.pits.append(pygame.Rect(x, GROUND, rng.randint(46, 66), 40))
    if self.pits:
        floor, left = [], 0
        for r in self.pits:
            floor.append(pygame.Rect(left, GROUND, r.x - left, 40))
            left = r.right
        floor.append(pygame.Rect(left, GROUND, self.width - left, 40))
        self.plats[0:1] = floor

        def clear(x, m=30):
            return all(not (r.x - m < x < r.right + m) for r in self.pits)
        self.spikes = [r for r in self.spikes if clear(r.x, 40)]
        self.saws = [s for s in self.saws if clear(s[0], 75)]
        self.pads = [x for x in self.pads if clear(x)]
        self.jets = [x for x in self.jets if clear(x)]
    if n >= 2 and rng.random() < .65:
        for _ in range(30):
            x = rng.randint(330, self.width - 260)
            if all(not (r.x - 50 < x < r.right + 30) for r in self.pits + self.spikes):
                self.door = x
                break


def _add_e(self, kind, x):
    _add4(self, kind, x)
    e = self.enemies[-1]
    e.form, e.morph = 1, 0
    if kind == "boss" and self.n == LEVELS:
        e.w, e.h, e.y = 110, 112, 60
        e.hp = e.maxhp = e.maxhp * 3.5


Game.__init__, Game.add = _init, _add_e


# ───── آسیب، کمبو، فرم باس، غنیمت ─────
def _morph(g, e):
    e.form += 1
    e.maxhp *= 1.2
    e.hp, e.morph = e.maxhp, 110
    g.banner = [("SECOND FORM", "FINAL FORM")[e.form - 2], 130]
    g.shake, g.inv = 30, max(g.inv, 110)
    g.shots = [b for b in g.shots if not b["foe"]]
    for i in range(70):
        g.burst(e.x + e.w / 2, e.y + e.h / 2, random.choice([(255, 60, 60), (255, 220, 120), (255, 255, 255)]), 2)


def _damage(self, e, dmg, can_crit=True):
    if e not in self.enemies or e.morph > 0:
        return
    boss = e.kind == "boss"
    dmg *= (1 + min(self.combo, 50) * .01)
    before = e.hp
    if can_crit and random.random() < pet_bonus("crit") + acc_bonus("crit"):
        dmg *= 1.6
    if boss and e.form < self.forms and dmg * 2 >= e.hp:
        e.hp -= dmg
        e.flash = 5
        self.nums.append([e.x, e.y - 14, str(int(dmg)), 35, False])
        if e.hp <= 0:
            _morph(self, e)
    else:
        count = len(self.nums)
        _dmg4(self, e, dmg, can_crit)
        if self.elem_now and len(self.nums) > count:
            self.nums[-1].append(ELEMENTS[self.elem_now])
    dealt = max(0, before - e.hp)
    bump("damage", int(dealt))
    peak("max_hit", dealt)
    if can_crit:
        self.combo += 1
        self.combo_t = 160
        peak("combo", self.combo)
        if self.nums and self.nums[-1][4]:
            bump("crits")
        if self.combo % 10 == 0:  # ضربه‌ی ویژه‌ی خودکار
            x, y = e.x + e.w / 2, e.y + e.h / 2
            self.fx2.append(["shock", x, y, (255, 220, 90), 0, 26, 1])
            for o in self.enemies[:]:
                if o is not e and math.hypot(o.x - x, o.y - y) < 70:
                    _damage(self, o, dmg * .8, False)
    if e not in self.enemies:
        bump("kills")
        S["seen"].setdefault(e.kind if not boss else f"boss:{self.theme[0]}", 0)
        S["seen"][e.kind if not boss else f"boss:{self.theme[0]}"] += 1
        if boss:
            bump("bosses")
        if (boss or random.random() < .1) and S["potions"] < 5:
            self.drops.append([e.x - 12, e.y, "potion"])
        if pet_bonus("coin"):
            S["coins"] += int(100 * pet_bonus("coin"))
        if pet_bonus("astral"):
            S["astral"] += int(40 * pet_bonus("astral"))


def _hit(self, e, dmg, elem, pct=0):
    self.elem_now = elem
    try:
        _hit4(self, e, dmg, elem, pct)
    finally:
        self.elem_now = None


def _hurt(self, dmg):
    if self.parry > 0:
        return
    before = self.hp
    _hurt4(self, dmg)
    if self.hp < before:
        self.combo = 0


Game.damage, Game.hit, Game.hurt = _damage, _hit, _hurt


# ───── اعمال بازیکن ─────
def _parry(self):
    if self.state == "play" and self.parry_cd <= 0:
        self.parry, self.parry_cd = 22 if has("Counter Surge") else 14, 40


def _parried(self, x, y):
    bump("parries")
    self.combo += 3
    self.combo_t = 160
    self.stam = min(100, self.stam + 15)
    self.shake = 6
    self.fx2.append(["parry", x, y, (255, 255, 200), 0, 18, 1])
    self.note, self.note_time = "PARRY!", 50


def _heal(self):
    if self.state == "play" and S["potions"] > 0 and self.potion_cd <= 0 and self.hp < self.maxhp:
        S["potions"] -= 1
        self.potion_cd = 90
        self.hp = min(self.maxhp, self.hp + self.maxhp * (.5 if has("Phoenix Flask") else .35))
        self.fx2.append(["heal", self.p.x + 5, self.p.y + 9, (120, 255, 150), 0, 40, 1])
        bump("potions_used")


def _special(self):
    if self.state != "play" or self.combo < 15:
        return
    x, y = self.p.x + 5, self.p.y + 9
    power = (60 + GUNS[S["gun"]][0] * 30) * wmult(S["gun"]) * (1 + self.combo * .02)
    self.fx2 += [["shock", x, y, (120, 220, 255), -i * 6, 34, 1] for i in range(3)]
    self.fx2.append(["cross", x + self.face * 60, y, (255, 255, 255), 0, 24, 1])
    for e in self.on_screen(170):
        _damage(self, e, power + e.maxhp * (.04 if e.kind == "boss" else .15), False)
    self.shots = [b for b in self.shots if not b["foe"]]
    self.combo, self.shake, self.inv = 0, 16, max(self.inv, 40)
    bump("specials")


def _find_finisher(self):
    p = self.p
    for e in self.enemies:
        boss = e.kind == "boss"
        if boss and e.form < self.forms:
            continue
        if e.hp < e.maxhp * (.1 if boss else .3) and abs(e.x + e.w / 2 - p.x) < 80 + e.w / 2 and abs(e.y - p.y) < 90:
            return e
    return None


def _act(self):
    """کلید T: ضربه‌ی نهایی، ورود به اتاق مخفی و باز کردن صندوق"""
    if self.room is not None:
        r = self.room
        if abs(r["x"] - 300) < 40 and not r["open"]:
            r["open"] = True
            _open_chest(self)
        elif r["x"] < 80:
            self.room, self.inv = None, 60
    elif self.state == "play" and self.fin_target in self.enemies:
        self.finisher, self.inv = 46, 120
        self.fin_victim = self.fin_target
    elif self.state == "play" and self.door is not None and abs(self.p.x - self.door) < 30:
        self.room = {"x": 60.0, "open": self.door == -1, "loot": [], "t": 0}
        bump("rooms")


def _open_chest(g):
    coins, astral = 300 + g.n * 8, 120 + g.n
    S["coins"] += coins
    S["astral"] += astral
    S["cores"][1] += 2
    loot = [f"+{coins} coins", f"+{astral} Astralite", "+2 Comet Shard"]
    roll = random.random()
    left = [i for i in ACCESSORIES if i not in S["acc_owned"]]
    pets = [i for i in PETS if i not in S["pets"]]
    if roll < .2 and left:
        it = random.choice(left)
        S["acc_owned"].append(it)
        loot.append("NEW: " + it)
    elif roll < .28 and pets:
        it = random.choice(pets)
        S["pets"].append(it)
        loot.append("NEW PET: " + it)
    g.room["loot"] = loot
    bump("chests")
    save()


Game.start_parry, Game.heal, Game.special, Game.act = _parry, _heal, _special, _act


def _boss_patterns(g, e):
    p, t = g.p, g.tick
    final = g.n == LEVELS
    if (e.form < 2 and not final) or e.morph or abs(e.x - p.x) > 320:
        return
    cx, cy = e.x + e.w / 2, e.y + e.h / 2
    dmg = 10 + g.n / 25

    def shot(x, y, vx, vy, col, grav=0, life=170):
        g.shots.append(dict(x=x, y=y, vx=vx, vy=vy, dmg=dmg, color=col, special="", foe=True, life=life, g=grav, hit=[]))
    if t % (190 if e.form < 3 else 150) == 0:  # حلقه‌ی مارپیچ
        for i in range(10 + e.form * 2):
            a = i * math.tau / (10 + e.form * 2) + t / 50
            shot(cx, cy, math.cos(a) * 1.8, math.sin(a) * 1.8, (255, 90, 150))
    if (e.form >= 3 or final) and t % 260 == 130:  # باران شهاب
        for i in range(-4, 5):
            shot(p.x + i * 38 + random.randint(-10, 10), -10 - abs(i) * 14, 0, 1.2, (255, 170, 60), .025, 230)
    if final and t % 90 == 45:  # نیزه‌های نشانه‌گیر
        a = math.atan2(p.y - cy, p.x - cx)
        for o in (-.3, -.1, .1, .3):
            shot(cx, cy, math.cos(a + o) * 3.2, math.sin(a + o) * 3.2, (170, 120, 255))
    if final and e.form == 3 and t % 340 == 0:  # دیوار زمینی با شکاف برای پرش
        for side in (-1, 1):
            shot(p.x + side * 250, GROUND - 8, -side * 2.4, 0, (255, 60, 60), 0, 220)


def _update_p(self, keys, mouse, firing):
    if self.room is not None:
        r = self.room
        r["x"] = max(40, min(420, r["x"] + (keys[pygame.K_d] - keys[pygame.K_a]) * 2.4))
        r["t"] += 1
        return
    if self.state != "play":
        return _upd4(self, keys, mouse, firing)
    if self.finisher > 0:
        self.finisher -= 1
        self.shake = 3 if self.finisher > 12 else 14
        if self.finisher == 12 and self.fin_victim in self.enemies:
            e = self.fin_victim
            self.fx2.append(["cross", e.x + e.w / 2, e.y + e.h / 2, (255, 80, 80), 0, 30, 1])
            _damage(self, e, e.maxhp * 2 + 999, False)
            bump("finishers")
            self.hp = min(self.maxhp, self.hp + self.maxhp * .08)
            S["coins"] += 20
        if self.finisher == 0:
            self.inv = 40
        return
    p, hp0 = self.p, self.hp
    for k in ("parry", "parry_cd", "potion_cd"):
        setattr(self, k, max(0, getattr(self, k) - 1))
    self.combo_t -= 1
    if self.combo_t <= 0:
        self.combo = 0
    self.banner[1] -= 1
    for e in self.enemies:
        if e.morph > 0:
            e.morph -= 1
            e.stun = max(e.stun, 2)
    if self.parry > 0:
        guard = p.rect().inflate(30, 24)
        for b in self.shots:
            if b["foe"] and guard.collidepoint(int(b["x"]), int(b["y"])):
                b.update(foe=False, vx=-b["vx"] * 2 or self.face * 4, vy=-b["vy"] * 2, g=0, dmg=b["dmg"] * 6, life=90,
                         color=(255, 255, 160), hit=[], special="pierce")
                _parried(self, b["x"], b["y"])
        for e in self.enemies:
            if e.stun <= 0 and guard.colliderect(e.rect()):
                e.stun = 90
                if e.kind != "boss":
                    e.x += 40 if e.x > p.x else -40
                _damage(self, e, 20 * wmult(S["gun"]) + e.maxhp * .05, False)
                _parried(self, e.x, e.y + 8)
    jump = keys[pygame.K_SPACE] or keys[pygame.K_w]
    if p.ground:
        self.jumps = 0
    elif has("Double Jump") and jump and not self.jheld and self.jumps == 0:
        self.jumps, p.vy = 1, -5.6
        self.burst(p.x + 5, p.y + 18, (150, 220, 255), 12)
    self.jheld = jump
    if has("Magnet"):
        for d in self.drops:
            if abs(d[0] - p.x) < 130:
                d[0] += (p.x - d[0]) * .09
    if pet_bonus("regen") and self.tick % 60 == 0:
        self.hp = min(self.maxhp, self.hp + self.maxhp * pet_bonus("regen") / 8)
    for d in self.drops[:]:
        if d[2] == "potion" and math.hypot(d[0] - p.x, d[1] - p.y - 9) < 40:
            S["potions"] = min(5, S["potions"] + 1)
            self.drops.remove(d)
            self.note, self.note_time = f"Healing Flask {S['potions']}/5", 80
    held = [d for d in self.drops if d[2] == "potion"]
    for d in held:  # حلقه‌ی اصلی بازی این نوع غنیمت را نمی‌شناسد
        self.drops.remove(d)
        d[1] = min(GROUND - 6, d[1] + 3)
    _upd4(self, keys, mouse, firing)
    self.drops += held
    for e in self.enemies[:]:
        if e.kind == "boss":
            _boss_patterns(self, e)
        if e.y > H + 20:  # دشمنی که در چاله افتاده
            e.x, e.y, e.vy = max(self.safe + 200, e.x - 80), 80, 0
            for r in self.pits:
                if r.x - 20 < e.x < r.right:
                    e.x = r.right + 10
    if p.ground and all(not (r.x - 16 < p.x + 5 < r.right + 16) for r in self.pits):
        self.safe = p.x
    if p.y > H + 10:
        p.x, p.y, p.vy = self.safe, GROUND - 40, 0
        self.hp -= self.maxhp * .12
        self.inv, self.shake, self.combo = 70, 10, 0
        bump("falls")
    if self.hp <= 0 and has("Second Wind") and not self.revived:
        self.revived, self.hp, self.inv, self.state = True, self.maxhp * .5, 150, "play"
        self.banner = ["SECOND WIND", 100]
    elif self.hp <= 0 and self.state != "lose":
        self.state = "lose"
    self.fin_target = _find_finisher(self)
    if S["pet"] in PETS:
        tx, ty = p.x - self.face * 20, p.y - 14 + math.sin(self.tick / 18) * 4
        self.petx, self.pety = (tx, ty) if not self.petx else (self.petx + (tx - self.petx) * .08, self.pety + (ty - self.pety) * .08)
        if self.tick % (120 - PETS[S["pet"]]["stars"] * 10) == 0:
            e = self.nearest(self.petx, self.pety)
            if e and abs(e.x - p.x) < 260:
                self.fx2.append(["petzap", self.petx, self.pety, PETS[S["pet"]]["c2"], 0, 12, (e.x + e.w / 2, e.y + e.h / 2)])
                _damage(self, e, (6 + PETS[S["pet"]]["stars"] * 3) * wmult(S["gun"]), False)
    if self.state == "win":
        bump("clears")
        S["coins"] += self.n * 2
        save()
    elif self.state == "lose" and hp0 > 0:
        bump("deaths")
        save()


Game.update = _update_p


# ───── ۸ نوع اسکیل تازه ─────
def _cast(self, kind, elem, power, target):
    bump("skills")
    if kind not in NEW_KINDS:
        return _cast4(self, kind, elem, power, target)
    x, y = self.p.x + 5, self.p.y + 9
    d = 1 if target[0] >= x else -1
    self.face = d
    col = ELEMENTS[elem]
    self.burst(x, y, col, 30)
    fx = self.fx2.append
    if kind == "spiral":
        for i in range(30):
            self.bolt(x, y, i * .55, 2.5 + i * .16, power * .42, elem)
        fx(["spiral", x, y, col, 0, 50, 1])
    elif kind == "cross":
        for k in (1, 2):
            cx = x + d * 55 * k
            fx(["cross", cx, y, col, -(k - 1) * 8, 30, d])
            self.area(cx, y, 45, power * 1.1, elem, .05)
    elif kind == "quake":
        for i in range(1, 7):
            for k in (-1, 1):
                fx(["spike", x + k * i * 30, GROUND, col, -i * 4, 30, k])
                self.area(x + k * i * 30, GROUND - 15, 24, power * .7, elem, .03)
        self.shake = 14
    elif kind == "lotus":
        fx(["lotus", x, y, col, 0, 60, 1])
        self.area(x, y, 90, power * 1.3, elem, .08)
        self.hp = min(self.maxhp, self.hp + self.maxhp * .06)
        self.clear_bullets(x, y, 100)
    elif kind == "storm":
        for i, e in enumerate(self.on_screen(260)[:8]):
            fx(["bolt", e.x + e.w / 2, e.y + e.h / 2, col, -i * 4, 22, 1])
            self.hit(e, power * 1.2, elem, .07)
    elif kind == "prism":
        for i in range(-3, 4):
            self.bolt(x, y, math.atan2(target[1] - y, target[0] - x) + i * .16, 12, power * .5, elem)
        fx(["prism", x, y, col, 0, 30, d])
    elif kind == "phantom":
        for i in range(3):
            fx(["phantom", x, self.p.y, col, -i * 7, 34, d])
        for e in self.on_screen(230):
            if (e.x - x) * d > -20:
                self.hit(e, power * 1.1, elem, .07)
    elif kind == "comet":
        tx = target[0]
        fx(["comet", tx, GROUND - 14, col, 0, 36, d])
        self.area(tx, GROUND - 30, 80, power * 1.8, elem, .1)
        self.shake = 18


SkillSystem.cast = _cast


def draw_fx2(app, g, cam):
    sc = app.screen
    for f in g.fx2[:]:
        kind, x, y, col, t, life, extra = f
        if not app.paused:
            f[4] += 1
        if t >= life:
            g.fx2.remove(f)
            continue
        if t < 0:
            continue
        x, k, lt = x - cam, t / life, shade(col, 1.6)
        if kind in ("shock", "parry", "heal"):
            r = 8 + k * (90 if kind == "shock" else 30)
            D.circle(sc, col, (x, y), r, max(.5, 4 * (1 - k)))
            for i in range(10):
                a = i * .628 + t / 8
                D.line(sc, lt, (x + math.cos(a) * r, y + math.sin(a) * r), (x + math.cos(a) * r * 1.3, y + math.sin(a) * r * 1.3), 1)
                if kind == "heal":
                    hx, hy = x + math.cos(a) * 16, y + 14 - (t + i * 9) % 34
                    D.rect(sc, col, (hx - 1, hy - 3, 2, 6)), D.rect(sc, col, (hx - 3, hy - 1, 6, 2))
        elif kind == "cross":
            ln = 55 * min(1, k * 3)
            for dx, dy in ((1, .8), (1, -.8)):
                D.line(sc, col, (x - ln * dx, y - ln * dy), (x + ln * dx, y + ln * dy), 8 * (1 - k) + .5)
                D.line(sc, (255, 255, 255), (x - ln * dx, y - ln * dy), (x + ln * dx, y + ln * dy), 3 * (1 - k) + .5)
        elif kind == "spike":
            h = 60 * math.sin(k * math.pi)
            D.polygon(sc, col, [(x - 11, y), (x + extra * 6, y - h), (x + 11, y)]), D.polygon(sc, lt, [(x - 4, y), (x + extra * 5, y - h * .8), (x + 3, y)])
        elif kind == "lotus":
            r = 80 * min(1, k * 2)
            for i in range(12):
                a = i * .524 + t / 30
                D.polygon(sc, col if i % 2 else lt, [(x, y), (x + math.cos(a - .2) * r * .6, y + math.sin(a - .2) * r * .45),
                                                      (x + math.cos(a) * r, y + math.sin(a) * r * .7), (x + math.cos(a + .2) * r * .6, y + math.sin(a + .2) * r * .45)])
            D.circle(sc, (255, 255, 255), (x, y), 8 * (1 - k))
        elif kind == "spiral":
            for i in range(36):
                a, r = i * .5 + t / 4, i * 3 * min(1, k * 2)
                D.circle(sc, col if i % 3 else lt, (x + math.cos(a) * r, y + math.sin(a) * r * .7), 3.5 * (1 - k))
        elif kind == "bolt":
            pts = [(x, -5)] + [(x + random.randint(-12, 12), y * i / 6) for i in range(1, 6)] + [(x, y)]
            D.lines(sc, col, False, pts, 5 * (1 - k) + 1), D.lines(sc, (255, 255, 255), False, pts, 1.5)
            D.circle(sc, lt, (x, y), 16 * (1 - k))
        elif kind == "prism":
            for i, c in enumerate(((255, 90, 90), (255, 190, 70), (255, 240, 90), (110, 240, 140), (90, 200, 255), (130, 130, 255), (220, 120, 255))):
                a = (i - 3) * .16
                D.line(sc, c, (x, y), (x + extra * math.cos(a) * 420 * min(1, k * 3), y + math.sin(a) * 420 * min(1, k * 3)), 5 * (1 - k) + .5)
        elif kind == "phantom":
            img = skin_image(S["skin"], 14, extra, .95).copy()
            img.fill(col + (255,), special_flags=pygame.BLEND_RGB_MULT)
            img.set_alpha(int(210 * (1 - k)))
            sc.blit(img, (int((x + extra * 220 * k) * SS - img.get_width() / 2), int((y + 18) * SS - 72)))
        elif kind == "comet":
            px, py = x - extra * 180 * max(0, 1 - k * 2), y - 240 * max(0, 1 - k * 2)
            if k < .5:
                for i in range(12):
                    D.circle(sc, col if i % 2 else lt, (px - extra * i * 8, py - i * 11), 17 - i)
                D.circle(sc, (255, 255, 255), (px, py), 9)
            else:
                for i in range(3):
                    D.circle(sc, col if i else (255, 255, 255), (x, y), (k - .5) * (260 - i * 60), 6 * (1 - k))
        elif kind == "petzap":
            tx, ty = extra[0] - cam, extra[1]
            mx, my = x + (tx - x) * k, y + (ty - y) * k
            D.line(sc, col, (x + (tx - x) * max(0, k - .3), y + (ty - y) * max(0, k - .3)), (mx, my), 3)
            D.circle(sc, (255, 255, 255), (mx, my), 3)


# ───── ظاهر: آب‌وهوا، چاله، در، اتاق، باس نهایی ─────
def ambient(sc, kind, t, cam):
    style = dict(iceland="snow", volcano="ember", jungle="leaf", swamp="fly", space="star", city="rain", candy="petal",
                 meadow="petal", desert="sand").get(kind, "fly")
    for i in range(34):
        sp = 1 + i % 3
        x = (i * 137 - cam * .6 + math.sin(t / 30 + i) * 14) % (W + 20) - 10
        y = (i * 71 + t * sp * .45) % GROUND
        if style == "snow":
            D.circle(sc, (245, 250, 255), (x, y), .6 + i % 3 * .5)
        elif style == "ember":
            D.rect(sc, (255, 120 + i % 4 * 30, 40), (x, GROUND - y, 1.5, 2))
        elif style in ("leaf", "petal"):
            a = t / 14 + i
            c = (110, 190, 70) if style == "leaf" else (255, 180, 205)
            D.polygon(sc, c, [(x + math.cos(a) * 3, y + math.sin(a) * 3), (x + math.cos(a + 2) * 1.5, y + math.sin(a + 2) * 1.5), (x - math.cos(a) * 3, y - math.sin(a) * 3)])
        elif style == "rain":
            y2 = (i * 71 + t * 6) % GROUND
            D.line(sc, (150, 180, 230), (x, y2), (x - 2, y2 + 7), .5)
        elif style == "sand":
            D.line(sc, (255, 225, 160), ((i * 97 + t * (2 + sp)) % W, i * 37 % GROUND), ((i * 97 + t * (2 + sp)) % W + 6, i * 37 % GROUND), .5)
        else:
            yy = i * 53 % (GROUND - 20) + math.sin(t / 25 + i) * 8
            D.circle(sc, (255, 250, 170) if math.sin(t / 12 + i * 2) > 0 else (150, 150, 110), (x, yy), 1 if style == "fly" else .6)


_traps4 = App.traps_art


def _traps_art(self, g, cam, t):
    sc = self.screen
    for r in g.pits:
        x = r.x - cam
        if -80 < x < W + 10:
            for i in range(6):
                D.rect(sc, shade((60, 30, 70), 1 - i * .17), (x, GROUND - 2 + i * 6, r.w, H - GROUND))
            for i in range(5):
                D.circle(sc, (170, 90, 230), (x + 6 + i * 11 % r.w, GROUND + 30 - (t + i * 13) % 34), 1)
    if g.door is not None and -60 < g.door - cam < W + 60:
        x = g.door - cam
        D.rect(sc, (92, 84, 104), (x - 18, GROUND - 42, 36, 42), radius=14)
        D.rect(sc, (44, 34, 52), (x - 11, GROUND - 32, 22, 32), radius=9)
        for i in range(7):
            D.line(sc, (70, 130, 60), (x - 16 + i * 5, GROUND - 40 + i % 3 * 2), (x - 16 + i * 5 + math.sin(t / 30 + i) * 2, GROUND - 20 + i % 4 * 4), 1.5)
        D.circle(sc, (255, 225, 120), (x + 5, GROUND - 16), 1.5 + math.sin(t / 10))
    _traps4(self, g, cam, t)


App.traps_art = _traps_art


def draw_room(app, g):
    sc, r = app.screen, g.room
    t = r["t"]
    sc.fill((28, 20, 36))
    for row in range(12):
        for i in range(-1, 13):
            D.rect(sc, shade((74, 60, 88), .8 + (i * 7 + row * 3) % 5 * .08), (i * 42 + row % 2 * 21, row * 20, 40, 18), radius=2)
    D.rect(sc, (50, 38, 44), (0, GROUND, W, H - GROUND)), D.rect(sc, (150, 40, 60), (40, GROUND, 400, 5))
    for x in (130, 400):
        D.rect(sc, (110, 80, 50), (x - 2, 96, 4, 20))
        for i in range(4):
            D.circle(sc, ((255, 90, 30), (255, 150, 40), (255, 210, 80), (255, 250, 200))[i], (x + math.sin(t / 4 + i + x) * 2, 94 - i * 3), 9 - i * 2)
    D.rect(sc, (60, 40, 30), (24, GROUND - 52, 36, 52), radius=12)
    open_ = r["open"]
    D.rect(sc, (130, 80, 40), (276, GROUND - 26, 48, 26), radius=3), D.rect(sc, GOLD, (276, GROUND - 16, 48, 3)), D.rect(sc, GOLD, (296, GROUND - 20, 8, 10))
    D.rect(sc, (150, 96, 48), (274, GROUND - (52 if open_ else 38), 52, 13), radius=6)
    if open_:
        for i in range(14):
            a = -i / 13 * math.pi
            D.line(sc, (255, 230, 130), (300, GROUND - 28), (300 + math.cos(a) * (40 + i % 3 * 12), GROUND - 28 + math.sin(a) * 60), 1)
        for i, line in enumerate(r["loot"]):
            app.text(line, 300, 50 + i * 18, 22, (255, 230, 140), True)
    app.hero(r["x"], GROUND, S["skin"], .9)
    app.text("SECRET ROOM", 120, 20, 22, (255, 220, 140), True)
    app.text("Stick: move     Act: open chest / leave at the left door", 240, 252, 16, (230, 220, 240), True)


def draw_final_boss(app, e, x, y, t):
    """Astraeon: تایتان کیهانی با سه فرم"""
    sc, f = app.screen, getattr(e, "form", 1)
    cx, cy = x + e.w / 2, y + e.h / 2 + math.sin(t / 26) * 4
    core, glow = (((60, 20, 110), (190, 110, 255)), ((110, 10, 40), (255, 80, 100)), ((24, 16, 40), (255, 220, 110)))[f - 1]
    white = (255, 255, 255)
    for i in range(3):
        D.circle(sc, shade(glow, .35 + i * .15), (cx, cy - 6), 92 - i * 12 + math.sin(t / 14 + i) * 3, 2)
    for k in (-1, 1):  # بال‌ها
        for i in range(2 + f):
            flap = math.sin(t / 17 + i * .6) * 14
            tip = (cx + k * (130 - i * 14), cy - 70 + i * 30 + flap)
            D.polygon(sc, shade(core, 1.1 + i * .08), [(cx + k * 30, cy - 10 + i * 8), tip, (cx + k * (98 - i * 12), cy - 30 + i * 32 + flap), (cx + k * (82 - i * 10), cy - 8 + i * 22), (cx + k * 30, cy + 12 + i * 7)])
            D.line(sc, glow, (cx + k * 30, cy - 10 + i * 8), tip, 2)
            D.circle(sc, white, tip, 2)
    for i in range(9):  # دم مارپیچ
        px, py = cx + math.sin(t / 20 + i * .7) * (6 + i * 3), cy + 34 + i * 7
        D.circle(sc, shade(core, 1.5 - i * .08), (px, py), 24 - i * 2.3)
        D.circle(sc, glow, (px, py), 2.5)
    D.polygon(sc, shade(core, 1.35), [(cx - 52, cy - 18), (cx - 20, cy - 34), (cx + 20, cy - 34), (cx + 52, cy - 18), (cx + 30, cy + 34), (cx, cy + 50), (cx - 30, cy + 34)])
    D.polygon(sc, core, [(cx - 36, cy - 14), (cx + 36, cy - 14), (cx + 18, cy + 30), (cx, cy + 40), (cx - 18, cy + 30)])
    for i in range(14):
        D.circle(sc, white if (t // 9 + i) % 5 == 0 else glow, (cx - 30 + i * 23 % 60, cy - 14 + i * 17 % 44), 1)
    for k in (-1, 1):
        ax, ay = cx + k * 62, cy + 12 + math.sin(t / 15 + k) * 10
        D.line(sc, shade(core, 1.4), (cx + k * 46, cy - 14), (ax, ay), 13)
        D.circle(sc, shade(core, 1.7), (ax, ay), 12)
        for i in range(4):
            D.polygon(sc, glow, [(ax - 7 + i * 4, ay + 6), (ax - 8 + i * 5 + k * 6, ay + 27), (ax - 3 + i * 4, ay + 8)])
        D.circle(sc, white, (ax, ay), 4 + math.sin(t / 6) * 1.5)
    r = 14 + math.sin(t / 8) * 2  # هسته
    D.circle(sc, glow, (cx, cy + 4), r), D.circle(sc, shade(glow, 1.6), (cx, cy + 4), r * .6), D.circle(sc, white, (cx, cy + 4), r * .25)
    hy = cy - 46
    D.polygon(sc, shade(core, 1.8), [(cx - 22, hy - 10), (cx + 22, hy - 10), (cx + 17, hy + 14), (cx, hy + 26), (cx - 17, hy + 14)])
    for k in (-1, 1):
        D.polygon(sc, (235, 225, 200), [(cx + k * 16, hy - 6), (cx + k * 48, hy - 20), (cx + k * 56, hy - 52), (cx + k * 36, hy - 30), (cx + k * 9, hy - 12)])
        D.polygon(sc, glow, [(cx + k * 4, hy + 2), (cx + k * 18, hy - 4), (cx + k * 13, hy + 7)])
        D.circle(sc, white, (cx + k * 11, hy + 1), 2)
        D.polygon(sc, white, [(cx + k * 5, hy + 16), (cx + k * 10, hy + 16), (cx + k * 7, hy + 25)])
    D.polygon(sc, white if f == 3 else glow, [(cx, hy - 16), (cx + 6, hy - 3), (cx, hy + 7), (cx - 6, hy - 3)])
    for i in range(5):  # تاج و سیاره‌ها
        a = math.pi * (1.15 + i * .175)
        D.polygon(sc, (255, 225, 110), [(cx + math.cos(a - .05) * 40, hy + math.sin(a - .05) * 34), (cx + math.cos(a) * 58, hy + math.sin(a) * 52), (cx + math.cos(a + .05) * 40, hy + math.sin(a + .05) * 34)])
        o = t / 40 + i * 1.256
        px, py = cx + math.cos(o) * 108, cy + math.sin(o) * 30
        D.circle(sc, ((255, 140, 90), (120, 210, 255), (170, 255, 150), (240, 130, 220), (255, 220, 120))[i], (px, py), 6)
        D.ellipse(sc, white, (px - 10, py - 2, 20, 4), .5)
    if e.flash > 0:
        D.circle(sc, white, (cx, cy), 60, 2)


_boss4 = App.boss


def _boss_forms(self, e, x, y, theme, t):
    g = self.game
    if g.n == LEVELS:
        return draw_final_boss(self, e, x, y, t)
    f = getattr(e, "form", 1)
    cx, cy = x + e.w / 2, y + e.h / 2
    if f >= 2:
        col = (255, 60, 90) if f == 2 else (255, 220, 110)
        for k in (-1, 1):
            for i in range(f + 1):
                flap = math.sin(t / 12 + i) * 8
                D.polygon(self.screen, shade(col, .5 + i * .14), [(cx + k * 10, cy - 6 + i * 6), (cx + k * (e.w - i * 8 + 16), cy - e.h * .7 + i * 18 + flap), (cx + k * (e.w * .6), cy + i * 12)])
        for i in range(12):
            up = (t * 1.2 + i * 11) % (e.h + 30)
            D.circle(self.screen, col, (cx - e.w * .7 + i * e.w * .128, y + e.h + 10 - up), 3 * (1 - up / (e.h + 30)) + .5)
    _boss4(self, e, x, y, theme, t)
    if f >= 2:
        for k in (-1, 1):
            D.polygon(self.screen, (255, 80, 60) if f == 2 else GOLD, [(cx + k * 14, y - 4), (cx + k * 34, y - 34 - f * 3), (cx + k * 26, y - 2)])


App.boss = _boss_forms

# ═════════════════ آپدیت ۴ (۴): اچیومنت، مأموریت، فروشگاه، آرشیو و منوها ═════════════════
STAT_NAMES = {
    "kills": "Enemies defeated", "bosses": "Bosses defeated", "clears": "Stages cleared", "unlocked": "Highest stage",
    "damage": "Total damage", "max_hit": "Biggest hit", "combo": "Best combo", "crits": "Critical hits", "parries": "Parries",
    "finishers": "Finishers", "specials": "Special strikes", "skills": "Skills used", "potions_used": "Flasks used",
    "chests": "Secret chests", "rooms": "Secret rooms", "falls": "Pit falls", "deaths": "Deaths", "wishes": "Invocations",
    "weapons": "Weapons owned", "skins": "Skins owned", "pets_n": "Pets owned", "acc_n": "Accessories owned",
    "weapon_lv": "Best weapon level", "refine": "Best refine rank", "quests": "Quests completed", "tower_best": "Tower floor",
    "tower_kills": "Slimes defeated", "kings": "King Slimes defeated", "dailies": "Daily missions", "weeklies": "Weekly missions",
    "coins_now": "Coins held", "astral_now": "Astralite held", "talks": "Town conversations", "player_lv": "Player level",
    "shop_buys": "Shop purchases",
}
_TIERS = {
    "kills": (1, 25, 100, 250, 500, 1000, 2500, 5000, 7500, 10000, 15000, 25000), "bosses": (1, 3, 5, 10, 20, 30, 50, 70, 100, 150),
    "clears": (1, 5, 10, 25, 50, 100, 150, 200, 300, 500), "unlocked": (2, 10, 25, 50, 100, 150, 200, 250, 300, 350),
    "damage": tuple(10 ** 3 * v for v in (1, 10, 50, 100, 500, 1000, 5000, 10000, 50000, 100000)),
    "max_hit": (50, 100, 250, 500, 1000, 2500, 5000, 10000, 25000), "combo": (5, 10, 20, 30, 50, 75, 100, 150, 200),
    "weapons": (2, 5, 10, 20, 30, 45, 60, 75, 90), "skins": (2, 5, 10, 20, 30, 50, 70, 90, 110), "pets_n": (1, 3, 5, 10, 15, 20, 30, 40, 50),
    "acc_n": (1, 3, 5, 10, 15, 20, 30, 40, 50), "weapon_lv": (2, 5, 10, 15, 20, 25, 30, 40, 50), "refine": (2, 3, 4, 5),
    "tower_best": (1, 3, 5, 10, 15, 20, 30, 40, 50, 75, 100), "coins_now": (1000, 5000, 10000, 25000, 50000, 100000, 250000, 500000),
    "astral_now": (320, 1600, 3200, 8000, 16000, 32000, 64000), "player_lv": (2, 5, 10, 20, 30, 40, 50, 75, 100),
    "quests": (1, 3, 5, 10, 15, 25, 40, 60, 100),
}
_DEF_TIERS = (1, 5, 15, 30, 60, 120, 250, 500, 1000, 2500)
ACHIEVEMENTS = []
for _k, _label in STAT_NAMES.items():
    for _i, _goal in enumerate(_TIERS.get(_k, _DEF_TIERS)):
        ACHIEVEMENTS.append(dict(id=f"{_k}{_i}", stat=_k, goal=_goal, tier=_i + 1,
                                 title=f"{_label} {('I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII')[_i]}"))


def stat(key):
    d = dict(unlocked=lambda: S["unlocked"], weapons=lambda: sum(n in GUNS for n in S["guns"]), skins=lambda: len(S["skins"]),
             pets_n=lambda: len(S["pets"]), acc_n=lambda: len(S["acc_owned"]), coins_now=lambda: S["coins"],
             astral_now=lambda: S["astral"], player_lv=lambda: S["level"], tower_best=lambda: S["tower_best"],
             weapon_lv=lambda: max([weapon_level(n)[0] for n in S["guns"] if n in GUNS] or [1]),
             refine=lambda: max(list(S["ref"].values()) or [1]))
    return d[key]() if key in d else S["stats"].get(key, 0)


def reward_of(a):
    t = a["tier"]
    return dict(astral=20 + 20 * t, coins=100 * t, seals=1 if t >= 6 else 0)


def give(r):
    for k, v in r.items():
        if k == "cores":
            S["cores"][1] += v
        else:
            S[k] += v


def reward_text(r):
    return "  ".join(f"+{v} {dict(astral='Astralite', coins='coins', seals='Seal', cores='Comet')[k]}" for k, v in r.items() if v)


def claimable():
    return [a for a in ACHIEVEMENTS if a["id"] not in S["ach"] and stat(a["stat"]) >= a["goal"]]


def claim(a):
    if a["id"] not in S["ach"] and stat(a["stat"]) >= a["goal"]:
        S["ach"].append(a["id"])
        give(reward_of(a))


# ───── مأموریت روزانه و هفتگی ─────
_DAILY = (("kills", 40), ("clears", 3), ("bosses", 1), ("parries", 8), ("finishers", 4), ("skills", 15), ("chests", 1),
          ("wishes", 5), ("potions_used", 2), ("specials", 3), ("tower_kills", 30), ("crits", 25), ("talks", 3))


def missions(kind):
    today = datetime.date.today()
    key = str(today) if kind == "daily" else "{}-W{}".format(*today.isocalendar()[:2])
    m = S[kind]
    if m.get("key") != key:
        rng = random.Random(kind + key)
        mul = 1 if kind == "daily" else 8
        rew = dict(astral=80, coins=300) if kind == "daily" else dict(astral=400, coins=2000, seals=2)
        m = S[kind] = dict(key=key, items=[[s, g * mul, rew, stat(s), False] for s, g in rng.sample(_DAILY, 5)])
        save()
    return m["items"]


# ───── فروشگاه ۲۴ ساعته ─────
SHOP_PRICE = {1: 2500, 2: 5000, 3: 12000, 4: 30000, 5: 75000}


def shop_stock():
    day = int(_time.time() // 86400)
    rng = random.Random(day * 7919)
    pool = [n for n in SKINS if n != "Hero"]
    return rng.sample([n for n in pool if SKINS[n][0] >= 4], 2) + rng.sample([n for n in pool if SKINS[n][0] < 4], 4), 86400 - int(_time.time() % 86400)


# ───── صفحه‌ها ─────
def _pager(app, total, per):
    last = max(0, (total - 1) // per)
    app.page = max(0, min(app.page, last))
    if app.button("<", 120, 254, 34, app.page > 0, h=18):
        app.page -= 1
    if app.button(">", 360, 254, 34, app.page < last, h=18):
        app.page += 1
    app.text(f"{app.page + 1}/{last + 1}", 410, 254, 16)
    return app.page * per


def _ach_screen(self):
    ready = claimable()
    items = sorted(ACHIEVEMENTS, key=lambda a: (a["id"] in S["ach"], stat(a["stat"]) < a["goal"]))
    self.text(f"ACHIEVEMENTS  {len(S['ach'])}/{len(ACHIEVEMENTS)}", 160, 25, 22)
    if self.button(f"Claim all ({len(ready)})", 400, 25, 120, bool(ready), GOLD):
        for a in ready:
            claim(a)
        save()
    start = _pager(self, len(items), 6)
    for i, a in enumerate(items[start:start + 6]):
        y, have, done = 56 + i * 32, stat(a["stat"]), a["id"] in S["ach"]
        self.panel(8, y - 15, 464, 30, GOLD if have >= a["goal"] and not done else None, 200)
        self.text(a["title"], 100, y - 6, 16)
        self.text(f"{min(have, a['goal'])} / {a['goal']}", 100, y + 7, 14)
        D.rect(self.screen, (70, 65, 90), (195, y - 2, 100, 5), radius=2)
        D.rect(self.screen, (110, 230, 150), (195, y - 2, 100 * min(1, have / a["goal"]), 5), radius=2)
        self.text(reward_text(reward_of(a)), 362, y - 6, 14)
        if done:
            self.text("Claimed", 440, y + 6, 14, (120, 230, 140))
        elif self.button("Claim", 440, y + 4, 52, have >= a["goal"], h=18):
            claim(a)
            save()


def _missions_screen(self):
    left = 86400 - (datetime.datetime.now() - datetime.datetime.combine(datetime.date.today(), datetime.time())).seconds
    for col, kind in enumerate(("daily", "weekly")):
        x = 122 + col * 236
        self.panel(x - 114, 20, 228, 222, None, 205)
        self.text("DAILY" if not col else "WEEKLY", x, 33, 22, GOLD)
        for i, m in enumerate(missions(kind)):
            s, goal, rew, base, done = m
            have, y = max(0, stat(s) - base), 56 + i * 37
            self.text(f"{STAT_NAMES[s]}: {min(have, goal)}/{goal}", x - 22, y - 5, 14)
            self.text(reward_text(rew), x - 22, y + 9, 14, self.rarity(5))
            if done:
                self.text("Done", x + 85, y, 16, (120, 230, 140))
            elif self.button("Claim", x + 85, y, 46, have >= goal, h=20):
                m[4] = True
                give(rew)
                bump("dailies" if kind == "daily" else "weeklies")
                save()
    self.text(f"Daily reset in {left // 3600}h {left % 3600 // 60}m", 122, 254, 14)


def _records_screen(self):
    self.text("PLAYER RECORDS", 240, 25, 22)
    keys = list(STAT_NAMES)
    for i, k in enumerate(keys):
        col, row = i // 12, i % 12
        x, y = 86 + col * 156, 46 + row * 16
        self.panel(x - 76, y - 7, 152, 14, None, 170)
        self.text(f"{STAT_NAMES[k]}: {stat(k)}", x, y, 14)


def _foe_list():
    return [(k, False) for k in list(ENEMIES)[:-1]] + [(t[0], True) for t in THEMES]


def _bestiary_screen(self):
    items = _foe_list()
    seen = sum((f"boss:{k}" if b else k) in S["seen"] for k, b in items)
    self.text(f"BESTIARY  {seen}/{len(items)}", 240, 23, 22)
    start = _pager(self, len(items), 10)
    for i, (k, boss) in enumerate(items[start:start + 10]):
        x, y = 50 + i % 5 * 95, 90 + i // 5 * 104
        n = S["seen"].get(f"boss:{k}" if boss else k, 0)
        sc = self.screen
        D.rect(sc, (214, 190, 140), (x - 43, y - 55, 86, 100), radius=4)
        D.rect(sc, (110, 76, 44), (x - 43, y - 55, 86, 100), 2, radius=4)
        D.circle(sc, (180, 40, 40), (x, y - 51), 2.5)
        ink = (50, 30, 20)
        self.text("WANTED", x, y - 43, 16, ink)
        if not n:
            self.text("?", x, y - 6, 40, ink)
            self.text("Not met yet", x, y + 32, 14, ink)
            continue
        idx = [t[0] for t in THEMES].index(k) if boss else 0
        kind = list(ENEMIES)[idx % 15] if boss else k
        img = foe_sprite(kind, k if boss else "Meadow", (self.t // 9) % 8, False)
        size = 1.25 if boss else 1
        img = pygame.transform.scale(img, (int(img.get_width() * size), int(img.get_height() * size)))
        sc.blit(img, img.get_rect(midbottom=(x * SS, (y + 20) * SS)))
        name = STORY[k][3] if boss else k.title()
        self.text(name if len(name) < 20 else name[:18] + ".", x, y + 27, 14, ink)
        self.text(("BOSS  " if boss else f"HP {ENEMIES[k][0]}  ") + f"x{n}", x, y + 38, 14, (150, 40, 30))


def _pets_screen(self):
    names = list(PETS)
    self.text(f"PETS  {len(S['pets'])}/{len(names)}   -   get them at the town Pet Keeper or in secret chests", 240, 23, 16)
    start = _pager(self, len(names), 10)
    for i, n in enumerate(names[start:start + 10]):
        x, y, p = 48 + i % 5 * 96, 36 + i // 5 * 104, PETS[n]
        own = n in S["pets"]
        self.panel(x - 46, y, 92, 101, SCOL[p["stars"]], 210)
        img = pet_image(n, self.t, 1, 1.15)
        if not own:
            img = img.copy()
            img.fill((40, 40, 60, 255), special_flags=pygame.BLEND_RGB_MULT)
        self.screen.blit(img, img.get_rect(midbottom=(x * SS, (y + 50) * SS)))
        self.text(n if own else "???", x, y + 58, 14, self.rarity(p["stars"]))
        self.text(f"{p['stat']} +{p['val']}%", x, y + 70, 14)
        if self.button("Active" if S["pet"] == n else "Select" if own else "Locked", x, y + 87, 70, own, h=18):
            S["pet"] = "" if S["pet"] == n else n
            save()


def _wardrobe_screen(self):
    names = list(ACCESSORIES)
    self.text(f"WARDROBE  {len(S['acc_owned'])}/50", 240, 23, 22)
    self.panel(4, 40, 96, 200)
    self.hero(52, 190, S["skin"], 1.6)
    self.text(f"dmg+{acc_bonus('dmg'):.0%} spd+{acc_bonus('spd'):.0%}", 52, 205, 14)
    self.text(f"arm+{acc_bonus('armor'):.0%} crit+{acc_bonus('crit'):.0%}", 52, 220, 14)
    start = _pager(self, len(names), 10)
    for i, n in enumerate(names[start:start + 10]):
        a = ACCESSORIES[n]
        x, y = 152 + i % 2 * 190, 54 + i // 2 * 40
        own, on = n in S["acc_owned"], S["acc"].get(a["slot"]) == n
        self.panel(x - 48, y - 18, 184, 36, a["color"], 205)
        icon = pygame.Surface((80, 80), pygame.SRCALPHA)
        draw_accessory(icon, n, 40, 22)
        r = icon.get_bounding_rect()
        if r.w:
            part = icon.subsurface(r).copy()
            k = min(1.2, 60 / part.get_width(), 56 / part.get_height())
            self.put(pygame.transform.scale(part, (int(part.get_width() * k), int(part.get_height() * k))), x - 28, y)
        self.text(n, x + 34, y - 9, 14)
        self.text(f"{a['stat']}+{a['val']}%  ({a['slot']})", x + 34, y + 2, 14)
        label = "Remove" if on else "Wear" if own else f"Buy {a['price']}"
        if self.button(label, x + 105, y + 6, 56, own or S["coins"] >= a["price"], h=18):
            if not own:
                S["coins"] -= a["price"]
                S["acc_owned"].append(n)
                bump("shop_buys")
            if on:
                del S["acc"][a["slot"]]
            else:
                S["acc"][a["slot"]] = n
            _skin_cache.clear()
            save()


def _shop_screen(self):
    stock, left = shop_stock()
    self.text(f"SKIN BOUTIQUE  -  new stock in {left // 3600:02}:{left % 3600 // 60:02}:{left % 60:02}", 240, 23, 22)
    for i, n in enumerate(stock):
        x, y, st = 84 + i % 3 * 156, 36 + i // 3 * 106, SKINS[n][0]
        self.panel(x - 74, y, 148, 103, SCOL[st], 215)
        self.hero(x - 36, y + 86, n, 1.25)
        self.text(n[:20], x, y + 10, 14, self.rarity(st))
        self.text("*" * st, x + 34, y + 34, 22, SCOL[st])
        own = n in S["skins"]
        if self.button("Owned" if own else f"{SHOP_PRICE[st]}", x + 34, y + 70, 66, not own and S["coins"] >= SHOP_PRICE[st], h=22):
            S["coins"] -= SHOP_PRICE[st]
            S["skins"].append(n)
            bump("shop_buys")
            save()


def _skins_screen(self):
    order = sorted(SKINS, key=lambda n: (n not in HERO_NAMES, n not in S["skins"] and False))
    self.text(f"SKINS  {sum(n in S['skins'] for n in SKINS)}/{len(SKINS)}", 240, 23, 22)
    start = _pager(self, len(order), 10)
    for i, name in enumerate(order[start:start + 10]):
        x, own, st = 48 + i % 5 * 96, name in S["skins"], SKINS[name][0]
        y, price = 33 + i // 5 * 106, PRICE.get(st)
        self.panel(x - 46, y, 92, 104, SCOL[st], 205)
        self.hero(x, y + 60, name, 1.3, self.t / 9 if S["skin"] == name else None)
        short = name.replace("Braille ", "B. ").replace("Tenny ", "T. ")
        self.text(f"{short} {st}*", x, y + 68, 14, self.rarity(st))
        self.text(f"dmg+{BONUS[name][0]} spd+{BONUS[name][1]}", x, y + 78, 14)
        label = "Equipped" if S["skin"] == name else "Equip" if own else f"${price}" if price else "Invoke"
        if self.button(label, x, y + 92, 76, own or bool(price and S["coins"] >= price), h=18):
            if not own:
                S["coins"] -= price
                S["skins"].append(name)
            S["skin"] = name
            save()


App.ach_screen, App.missions_screen, App.records_screen, App.bestiary_screen = _ach_screen, _missions_screen, _records_screen, _bestiary_screen
App.pets_screen, App.wardrobe_screen, App.shop_screen, App.skins_screen = _pets_screen, _wardrobe_screen, _shop_screen, _skins_screen

# ───── HUD، دکمه‌ها، اعداد آسیب و ضربه‌ی نهایی ─────
BTNS = {"heal": (182, 250, "H", (110, 255, 140)), "parry": (150, 250, "V", (255, 240, 130)),
        "special": (118, 250, "C", (120, 220, 255)), "act": (240, 214, "T", (255, 120, 120))}


def _visible(g):
    out = ["heal", "parry", "special"]
    if g.fin_target is not None or (g.door is not None and abs(g.p.x - g.door) < 30):
        out.append("act")
    return out


def _do(g, name):
    getattr(g, dict(heal="heal", parry="start_parry", special="special", act="act")[name])()


def _btn_at(g, pos):
    for n in _visible(g):
        x, y = BTNS[n][:2]
        if math.hypot(pos[0] - x, pos[1] - y) <= 15:
            return n
    return None


_dg4, _pf4, _frame4, _go5, _turn4 = App.draw_game, App.play_frame, App.frame, App.go, App.turn_page


def _draw_play(self):
    g, sc = self.game, self.screen
    if g.room is not None:
        return draw_room(self, g)
    nums, g.nums = g.nums, []
    drops = g.drops
    g.drops = [d for d in drops if d[2] != "potion"]  # تصویر فلاسک جدا کشیده می‌شود
    _dg4(self)
    g.nums, g.drops = nums, drops
    cam, t = g.cam, g.tick
    for d in drops:
        if d[2] == "potion":
            x, y = d[0] - cam + 4, d[1] + math.sin(t / 8) * 2
            D.circle(sc, (130, 255, 170), (x, y), 9 + math.sin(t / 6), .5)
            D.circle(sc, (230, 60, 90), (x, y + 1), 5), D.rect(sc, (220, 230, 255), (x - 2, y - 8, 4, 5)), D.rect(sc, (150, 100, 60), (x - 2, y - 10, 4, 3))
            D.circle(sc, (255, 255, 255), (x - 2, y - 1), 1.3)
    ambient(sc, THEME_BG[g.theme[0]][1], t, cam)
    if S["pet"] in PETS and g.petx:
        img = pet_image(S["pet"], t, g.face, .8)
        sc.blit(img, img.get_rect(center=(int((g.petx - cam) * SS), int(g.pety * SS))))
    draw_fx2(self, g, cam)
    if g.parry > 0:
        x, y = g.p.x - cam + 5, g.p.y + 7
        D.circle(sc, (255, 250, 180), (x, y), 19, 1.5)
        D.arc(sc, (255, 255, 255), (x - 23, y - 23, 46, 46), -1 if g.face > 0 else 2.1, 1 if g.face > 0 else 4.1, 2)
    for x, y, text, life, crit, *col in nums:  # اعداد آسیب
        pop = 1 + max(0, life - 27) / 14
        color = col[0] if col else (255, 215, 60) if crit else (255, 255, 255)
        size = 40 if crit and life > 29 else 22 if crit or col or pop > 1.2 else 16
        self.text(text, x - cam, y, size, color, True)
    if g.state == "play":
        if g.cut > 0:
            for i in range(26):
                y = (i * 41 + t * 3 + g.cut * 17) % H
                D.line(sc, (255, 255, 255), ((i * 97 + g.cut * 31) % W, y), ((i * 97 + g.cut * 31) % W + 60, y), .5 + i % 3 * .5)
        if g.combo > 1:
            col = (255, 90, 90) if g.combo >= 30 else (255, 210, 70) if g.combo >= 10 else (255, 255, 255)
            self.text(f"{g.combo} COMBO", W - 60, 56, 40 if g.combo % 10 < 2 else 22, col, True)
            D.rect(sc, col, (W - 90, 68, 60 * max(0, g.combo_t) / 160, 3))
            if g.combo >= 15:
                self.text("SPECIAL READY", W - 60, 80, 14, (120, 220, 255), True)
        if g.fin_target in g.enemies:
            e = g.fin_target
            x, y = e.x - cam + e.w / 2, e.y - 20 + math.sin(t / 5) * 2
            D.polygon(sc, (255, 50, 50), [(x, y + 8), (x - 6, y), (x, y - 6), (x + 6, y)])
    if g.finisher > 0:
        D.rect(sc, (0, 0, 0), (0, 0, W, 34)), D.rect(sc, (0, 0, 0), (0, H - 34, W, 34))
        self.text("F I N I S H E R", W // 2, 17, 22, (255, 80, 80))
        if 4 < g.finisher < 20:
            D.line(sc, (255, 255, 255), (0, 40 + g.finisher * 9), (W, 230 - g.finisher * 9), 7)
            D.line(sc, (255, 60, 60), (0, 46 + g.finisher * 9), (W, 236 - g.finisher * 9), 3)
    if g.banner[1] > 0:
        D.rect(sc, (20, 6, 20), (0, 92, W, 30))
        D.line(sc, (255, 70, 90), (0, 92), (W, 92), 2), D.line(sc, (255, 70, 90), (0, 122), (W, 122), 2)
        self.text(g.banner[0], W // 2 + random.randint(-1, 1), 107, 40, (255, 220, 120), True)
    if g.n == LEVELS:
        boss = next((e for e in g.enemies if e.kind == "boss"), None)
        if boss:
            D.rect(sc, (20, 8, 30), (W // 2 - 110, 34, 220, 11), radius=4)
            D.rect(sc, (255, 70, 110), (W // 2 - 108, 36, 216 * max(0, boss.hp) / boss.maxhp, 7), radius=3)
            self.text(f"{FINAL_BOSS}  -  Form {boss.form}/3", W // 2, 53, 16, (255, 230, 150), True)


def _play_frame(self):
    g = self.game
    if not self.paused and g.state == "play" and self.click and g.room is None:
        name = _btn_at(g, mouse_pos())
        if name:
            _do(g, name)
            self.click, self.buffer, self.hold_fire = False, 0, True
    if g.room is not None and g.state == "play":
        g.update(pygame.key.get_pressed(), mouse_pos(), False)
        self.draw_game()
        return
    if g.state == "play" and _btn_at(g, mouse_pos()):
        self.hold_fire = True
    _pf4(self)


App.draw_game, App.play_frame = _draw_play, _play_frame

# ───── منوی اصلی و جابه‌جایی بین صفحه‌ها ─────
MENU = (("Weapons", "guns"), ("Skins", "skins"), ("Invoke", "gacha"), ("Forge", "forge"), ("Upgrade", "upgrade"), ("Inventory", "inv"),
        ("Endless Tower", "tower"), ("Pets", "pets"), ("Wardrobe", "wardrobe"), ("Missions", "missions"), ("Achievements", "ach"),
        ("Records", "records"), ("Bestiary", "bestiary"))


def _back_to(self):
    return "town" if getattr(self, "from_town", False) and self.scene not in ("town", "map") else "map" if self.scene == "town" else "menu"


def _go(self, scene):
    if scene == "menu":
        self.from_town = False
    _go5(self, scene)
    if scene == "tower":
        pass
    if scene in ("skins", "pets", "wardrobe", "ach", "bestiary", "guns"):
        self.page = 0


def _turn(self, d):
    if self.scene in ("skins", "pets", "wardrobe", "ach", "bestiary"):
        self.page = max(0, self.page + d)
        self.trans = 6
    elif self.scene == "guns":
        if 0 <= self.page + d <= (len(GUNS) - 1) // 10:
            self.page += d
    else:
        _turn4(self, d)


def map_icon(app, x, y):
    sc, t = app.screen, app.t
    mx, my = mouse_pos()
    hover = abs(mx - x) < 24 and abs(my - y) < 20
    D.rect(sc, (60, 44, 100) if hover else (30, 22, 56), (x - 24, y - 20, 48, 40), radius=8)
    D.rect(sc, GOLD, (x - 24, y - 20, 48, 40), 1.5, radius=8)
    for i, c in enumerate(((222, 196, 140), (240, 218, 165), (222, 196, 140))):
        x0 = x - 17 + i * 11
        D.polygon(sc, c, [(x0, y - 11 + i % 2 * 3), (x0 + 11, y - 11 + (i + 1) % 2 * 3), (x0 + 11, y + 7 + (i + 1) % 2 * 3), (x0, y + 7 + i % 2 * 3)])
    D.lines(sc, (90, 140, 90), False, [(x - 14, y + 4), (x - 6, y - 4), (x + 3, y + 2), (x + 10, y - 3)], 1.5)
    py = y - 8 + math.sin(t / 10) * 2
    D.circle(sc, (235, 60, 70), (x + 8, py - 2), 4), D.polygon(sc, (235, 60, 70), [(x + 5, py), (x + 11, py), (x + 8, py + 6)])
    app.text("MAP", x, y + 15, 14, (255, 240, 200))
    return hover


def _menu(self):
    self.backdrop()
    self.title()
    self.text(f"Coins {S['coins']}   Astralite {S['astral']}   Lv {S['level']}", 240, 12)
    if map_icon(self, 450, 30) and self.click:
        self.click = False
        return self.go("map")
    if self.button("PLAY", 130, 72, 192, color=GOLD, h=24):
        return self.go("levels")
    ready = len(claimable())
    for i, (label, scene) in enumerate(MENU):
        if self.button(label + (f" ({ready})" if scene == "ach" and ready else ""), 82 + i % 2 * 96, 98 + i // 2 * 22, 92, h=19):
            return self.go(scene)
    if self.button(f"Theme: {THEME_UI[S['theme']][0]}", 178, 98 + 6 * 22, 92, h=19):
        S["theme"] = (S["theme"] + 1) % len(THEME_UI)
        save()
    self.panel(280, 68, 188, 188, alpha=150)
    self.hero(366, 224, S["skin"], 3.1)
    if S["pet"] in PETS:
        img = pet_image(S["pet"], self.t)
        self.screen.blit(img, img.get_rect(center=(430 * SS, int((190 + math.sin(self.t / 20) * 4) * SS))))
    self.text(S["skin"], 374, 82, 22)


def _frame(self):
    if self.intro <= 180 or self.anim:
        return _frame4(self)
    sc = self.scene
    if sc == "play":
        return _frame4(self)
    self.t += 1
    if sc == "menu":
        return _menu(self)
    if sc == "town":
        return town_frame(self)
    if sc == "tower":
        return tower_frame(self)
    if sc == "map":
        return map_frame(self)
    if sc == "levels":
        self.levels_screen()
    else:
        self.backdrop()
        self.text(f"Coins {S['coins']}   Lv {S['level']}  XP {S['xp']}/{xp_need()}", 240, 9)
        getattr(self, sc + "_screen")()
    if self.scene == sc and self.button("Back", 40 if sc != "levels" else 240, 254, 66, h=18):
        self.go(self.back_to())


App.back_to, App.go, App.turn_page, App.frame = _back_to, _go, _turn, _frame

# ═════════════════ آپدیت ۴ (۵): شهر Lumina، نقشه‌ی جهان و برج بی‌پایان ═════════════════
TW, TH = 1200, 760
_npc_cache = {}


def npc_image(look, frame, face=1, scale=.8):
    global BLINK, WIND
    t = pygame.time.get_ticks()
    BLINK, WIND = (t + len(look) * 911) % 3100 < 140, (t // 190 + len(look)) % 4
    key = (look, frame, face, scale, BLINK, WIND)
    if key not in _npc_cache:
        if len(_npc_cache) > 1200:
            _npc_cache.clear()
        img = outline(draw_anime(look, frame))
        if face < 0:
            img = pygame.transform.flip(img, True, False)
        _npc_cache[key] = pygame.transform.scale(img, (int(img.get_width() * scale), int(img.get_height() * scale)))
    return _npc_cache[key]


# نام، ظاهر، x، y، نقش، حرف
NPCS = [
    ("Mira the Guide", "Azure Maiden", 560, 450, "guide", "Welcome to Lumina! Use the stick or tap the ground. Tap Talk near people."),
    ("Captain Rook", "Iron Fist", 420, 360, "quest", "The wilds are crawling. Lend me your blade."),
    ("Elder Wen", "Moss Ranger", 760, 300, "quest", "Old roads hide old treasures."),
    ("Pip", "Honey Baker", 330, 520, "quest", "I bake, you fight. Fair trade?"),
    ("Sister Nyra", "Lunar Priestess", 1040, 420, "quest", "The moon asks a favour of you."),
    ("Kael the Duelist", "Scarlet Rogue", 690, 560, "quest", "Show me you can parry."),
    ("Professor Quill", "Crystal Sage", 180, 330, "quest", "For science! Mostly."),
    ("Madame Vivi", "Desert Rose", 440, 215, "shop", "New skins every day, darling. Not cheap."),
    ("Borin the Smith", "Gearsmith", 800, 510, "smith", "Coins for materials. Good materials."),
    ("Luna the Keeper", "Nyx the Catboy", 230, 590, "pets", "Every egg holds a friend."),
    ("Tailor Sen", "Peach Blossom", 650, 215, "tailor", "A hat changes everything."),
    ("Archivist Ivo", "Abyss Scholar", 270, 215, "archive", "Every monster you meet goes on my board."),
    ("Sage Orin", "Celestial Judge", 1080, 200, "sage", "Power is earned. And occasionally bought."),
    ("Healer Ama", "Snow Dancer", 560, 650, "healer", "Sit. You look terrible."),
    ("Gatekeeper Zed", "Void Emperor", 1070, 620, "tower", "The Endless Tower has no roof. Climb anyway."),
    ("Old Fisher", "Sea Captain", 885, 640, "talk", "River's calm. Suspiciously calm."),
    ("Little Sol", "Sun Guardian", 610, 370, "talk", "I saw a nine-tailed fox at Luna's! Really!"),
    ("Bard Elio", "Rain Poet", 500, 540, "talk", "A hundred lands, three hundred fifty stages, one hero..."),
]
# x, y, عرض، ارتفاع دیوار، رنگ دیوار، رنگ سقف، تابلو
HOUSES = [(120, 190, 120, 70, (206, 186, 150), (90, 70, 150), "ARCHIVE"), (390, 160, 110, 70, (240, 200, 210), (190, 60, 110), "BOUTIQUE"),
          (600, 160, 110, 66, (210, 224, 236), (60, 120, 170), "TAILOR"), (850, 180, 140, 84, (226, 206, 170), (170, 70, 50), "GUILD"),
          (110, 470, 120, 76, (214, 196, 160), (60, 130, 90), "PET HOUSE"), (760, 450, 120, 64, (150, 130, 120), (70, 60, 70), "SMITHY"),
          (330, 690, 130, 74, (232, 214, 186), (200, 130, 50), "BAKERY"), (640, 700, 120, 68, (220, 232, 220), (70, 150, 130), "CLINIC"),
          (1060, 140, 90, 110, (170, 160, 200), (80, 50, 140), "SHRINE"), (1100, 560, 100, 190, (110, 100, 140), (50, 30, 80), "TOWER")]
_QUEST_POOL = (("kills", 15), ("clears", 1), ("bosses", 1), ("parries", 3), ("finishers", 2), ("skills", 6), ("chests", 1),
               ("tower_kills", 15), ("specials", 1), ("crits", 10), ("potions_used", 1), ("wishes", 1))
ABILITIES = {"Double Jump": (4000, "Jump again in mid-air"), "Magnet": (3000, "Loot flies to you"), "Counter Surge": (6000, "Longer parry window"),
             "Phoenix Flask": (9000, "Flasks heal 50%"), "Second Wind": (15000, "Revive once per stage")}


def quest_of(name):
    q = S["quests"].setdefault(name, {"i": 0, "base": None})
    rng = random.Random(f"{name}:{q['i']}")
    st, goal = rng.choice(_QUEST_POOL)
    goal = goal * (1 + q["i"] // 2)
    reward = dict(coins=400 + q["i"] * 200, astral=100 + q["i"] * 30, cores=1 + q["i"] // 3, seals=1 if q["i"] % 3 == 2 else 0)
    return q, st, goal, reward


def _town_ground():
    s = pygame.Surface((TW * SS, TH * SS))
    rng = random.Random(8)
    s.fill((104, 168, 92))
    for _ in range(2600):
        x, y = rng.randrange(TW), rng.randrange(TH)
        D.line(s, rng.choice(((86, 148, 80), (128, 190, 104), (92, 156, 84))), (x, y), (x + rng.randint(-2, 2), y - rng.randint(2, 5)), 1)
    paths = [(0, 390, TW, 46), (560, 0, 50, TH), (140, 240, 860, 30), (140, 540, 260, 26), (380, 700, 340, 28), (1020, 420, 34, 220), (1020, 620, 130, 30)]
    for r in paths:
        D.rect(s, (176, 160, 140), (r[0] - 3, r[1] - 3, r[2] + 6, r[3] + 6), radius=8)
    for r in paths:
        D.rect(s, (204, 190, 166), r)
        for _ in range(r[2] * r[3] // 130):
            x, y = r[0] + rng.randrange(max(1, r[2] - 9)), r[1] + rng.randrange(max(1, r[3] - 6))
            D.rect(s, rng.choice(((188, 172, 148), (218, 206, 184))), (x, y, 8, 5), radius=2)
    D.circle(s, (170, 156, 138), (585, 412), 112)
    for i in range(5):
        D.circle(s, (212, 200, 180) if i % 2 else (192, 178, 158), (585, 412), 104 - i * 17)
    D.rect(s, (206, 190, 150), (924, 0, 80, TH))
    D.rect(s, (66, 144, 208), (934, 0, 60, TH))
    for _ in range(260):
        x, y = rng.randrange(TW), rng.randrange(TH)
        if not (920 < x < 1010 or 470 < x < 700 and 300 < y < 530):
            c = rng.choice(((255, 140, 170), (255, 230, 100), (240, 244, 255), (180, 140, 255)))
            for k in range(4):
                D.circle(s, c, (x + math.cos(k * 1.57) * 2, y + math.sin(k * 1.57) * 2), 1.5)
            D.circle(s, (255, 200, 60), (x, y), 1)
    return s


def _house(app, h, cx, cy, t):
    x, y, w, wh, wall, roof, sign = h
    sc = app.screen
    x, y = x - cx, y - cy
    D.ellipse(sc, (78, 126, 74), (x - w / 2 - 8, y - 9, w + 16, 18))
    D.rect(sc, wall, (x - w / 2, y - wh, w, wh), radius=3)
    for i in range(int(wh // 9)):
        D.line(sc, shade(wall, .88), (x - w / 2, y - i * 9 - 5), (x + w / 2, y - i * 9 - 5), .5)
    D.rect(sc, shade(wall, .7), (x - w / 2, y - 6, w, 6))
    top = y - wh - 44
    D.rect(sc, shade(roof, .6), (x + w * .22, top + 2, 13, 26))
    for i in range(4):
        k = (t * .4 + i * 12) % 48
        D.circle(sc, (228, 228, 238), (x + w * .22 + 7 + math.sin((t + i * 20) / 25) * 5, top - k), 2 + k / 10, 1)
    D.polygon(sc, roof, [(x - w / 2 - 12, y - wh + 4), (x - w * .28, top), (x + w * .28, top), (x + w / 2 + 12, y - wh + 4)])
    for i in range(1, 5):
        k = i / 5
        ry = top + (y - wh + 4 - top) * k
        half = w * .28 + (w * .22 + 12) * k
        D.line(sc, shade(roof, 1.3), (x - half, ry), (x + half, ry), 1)
    D.rect(sc, (96, 62, 44), (x - 11, y - 30, 22, 30), radius=9), D.circle(sc, GOLD, (x + 5, y - 14), 1.8)
    for dx in (-w / 2 + 12, w / 2 - 32):
        for row in range(max(1, int((wh - 30) // 32) + (wh > 56))):
            wy = y - wh + 10 + row * 34
            if wy > y - 24:
                break
            D.rect(sc, (90, 70, 60), (x + dx - 2, wy - 2, 24, 22), radius=3)
            D.rect(sc, mix((255, 214, 120), (255, 244, 190), .5 + .5 * math.sin(t / 30 + x + row)), (x + dx, wy, 20, 18))
            D.line(sc, (90, 70, 60), (x + dx + 10, wy), (x + dx + 10, wy + 18), 1), D.line(sc, (90, 70, 60), (x + dx, wy + 9), (x + dx + 20, wy + 9), 1)
            D.rect(sc, (150, 90, 60), (x + dx - 1, wy + 19, 22, 4))
            for i in range(4):
                D.circle(sc, (240, 90, 130), (x + dx + 3 + i * 5, wy + 19), 2)
    D.rect(sc, (60, 40, 30), (x - 34, y - wh - 6, 68, 14), radius=3), D.rect(sc, GOLD, (x - 34, y - wh - 6, 68, 14), 1, radius=3)
    app.text(sign, x, y - wh + 1, 14, (255, 236, 190))
    if sign == "TOWER":
        for i in range(8):
            D.circle(sc, (200, 140, 255), (x + math.cos(t / 30 + i * .785) * 40, top - 8 + math.sin(t / 30 + i * .785) * 10), 2)
        D.polygon(sc, (190, 130, 255), [(x, top - 34 + math.sin(t / 20) * 4), (x + 9, top - 16), (x, top), (x - 9, top - 16)])


def _tree4(sc, x, y, t, i):
    D.ellipse(sc, (78, 126, 74), (x - 18, y - 5, 36, 10))
    D.rect(sc, (110, 76, 52), (x - 4, y - 26, 8, 26))
    sway = math.sin(t / 34 + i) * 2
    leaf = ((56, 130, 70), (70, 150, 80), (230, 130, 170), (214, 140, 60))[i % 4]
    for dx, dy, r, k in ((-13, -32, 14, .85), (13, -33, 14, .92), (0, -46, 19, 1), (-6, -52, 9, 1.25), (9, -40, 7, 1.15)):
        D.circle(sc, shade(leaf, k), (x + dx + sway, y + dy), r)


TREES = [(40, 120), (260, 90), (330, 120), (500, 90), (700, 100), (770, 140), (60, 330), (330, 330), (870, 330), (45, 640), (190, 710),
         (270, 660), (520, 735), (790, 620), (860, 720), (1150, 340), (1040, 320), (1165, 720), (740, 340), (400, 600), (90, 740), (990 + 45, 80)]
STALLS = [(470, 320, (220, 70, 80)), (700, 320, (60, 130, 200)), (470, 520, (90, 170, 90)), (710, 520, (190, 90, 190))]


def _blocked(x, y):
    if 930 < x < 998 and not 380 < y < 446:
        return True
    if abs(x - 585) < 36 and abs(y - 412) < 20:
        return True
    return any(abs(x - h[0]) < h[2] / 2 + 6 and h[1] - 40 < y < h[1] + 4 for h in HOUSES)


def _town_init(app):
    if not hasattr(app, "tpos"):
        app.tpos, app.tgoal, app.tface, app.tpet = [585.0, 480.0], None, 1, [560.0, 470.0]
    app.dlg, app.dmsg = None, ""


def town_frame(app):
    global _ground_cache
    if not hasattr(app, "dlg"):
        _town_init(app)
    if "_ground_cache" not in globals():
        _ground_cache = _town_ground()
    sc, t = app.screen, app.t
    px, py = app.tpos
    dx, dy = PAD["joy"]
    if dx or dy:
        app.tgoal = None
    elif app.tgoal:
        gx, gy = app.tgoal
        d = math.hypot(gx - px, gy - py)
        if d < 3:
            app.tgoal = None
        else:
            dx, dy = (gx - px) / d, (gy - py) / d
    moving = False
    if app.dlg is None and (dx or dy):
        sp = 2.4 * (1 + bonus("spd")) * getattr(app, "steps", 1)
        nx, ny = max(12, min(TW - 12, px + dx * sp)), max(60, min(TH - 8, py + dy * sp))
        if not _blocked(nx, py):
            px, moving = nx, True
        if not _blocked(px, ny):
            py, moving = ny, True
        if abs(dx) > .2:
            app.tface = 1 if dx > 0 else -1
        if not moving:
            app.tgoal = None
    app.tpos = [px, py]
    cx, cy = int(max(0, min(TW - W, px - W / 2))), int(max(0, min(TH - H, py - H / 2 - 10)))
    sc.blit(_ground_cache, (0, 0), pygame.Rect(cx * SS, cy * SS, W * SS, H * SS))
    for i in range(34):  # موج رودخانه
        y = (i * 53 + t * .8) % TH - cy
        x = 940 + i * 29 % 44 - cx
        D.line(sc, (170, 224, 255), (x, y), (x + 9, y + math.sin(t / 12 + i)), 1)
    D.rect(sc, (150, 100, 60), (922 - cx, 382 - cy, 84, 62), radius=4)
    for i in range(10):
        D.line(sc, (110, 70, 44), (924 - cx + i * 8.5, 384 - cy), (924 - cx + i * 8.5, 442 - cy), 1)
    D.rect(sc, (180, 126, 76), (920 - cx, 378 - cy, 88, 7)), D.rect(sc, (180, 126, 76), (920 - cx, 440 - cy, 88, 7))
    for i in range(3):  # اردک‌ها
        x, y = 950 + i * 14 + math.sin(t / 60 + i) * 8 - cx, 200 + i * 190 + math.sin(t / 90 + i) * 40 - cy
        D.ellipse(sc, (255, 240, 200), (x - 7, y - 4, 14, 9)), D.circle(sc, (255, 240, 200), (x + 6, y - 5), 4), D.rect(sc, (250, 150, 40), (x + 9, y - 5, 4, 2))
    items = []
    items += [(h[1], "house", h) for h in HOUSES]
    items += [(y, "tree", (x, y, i)) for i, (x, y) in enumerate(TREES)]
    items += [(y, "stall", (x, y, c)) for x, y, c in STALLS]
    items += [(y, "lamp", (x, y)) for x in (180, 450, 720, 880) for y in (385, 462)]
    items.append((430, "fountain", None))
    mouse = mouse_pos()
    near, clicked = None, None
    for i, n in enumerate(NPCS):
        name, look, x, y, role, _ = n
        wander = role in ("talk",) or name.startswith("Little")
        ox = math.sin(t / 90 + i) * 26 if wander and app.dlg is not n else 0
        items.append((y, "npc", (n, x + ox, y, i, wander)))
        if math.hypot(x + ox - px, y - py) < 40:
            near = n
        if app.click and abs(mouse[0] + cx - x - ox) < 16 and -50 < mouse[1] + cy - y < 6:
            clicked = n
    items.append((py, "me", None))
    if S["pet"] in PETS:
        app.tpet[0] += (px - app.tface * 24 - app.tpet[0]) * .06
        app.tpet[1] += (py + 3 - app.tpet[1]) * .06
        items.append((app.tpet[1], "pet", None))
    for y_, kind, v in sorted(items, key=lambda i: i[0]):
        if kind == "house":
            if -100 < v[0] - cx < W + 100 and -40 < v[1] - cy < H + 260:
                _house(app, v, cx, cy, t)
        elif kind == "tree":
            _tree4(sc, v[0] - cx, v[1] - cy, t, v[2])
        elif kind == "stall":
            x, y, c = v[0] - cx, v[1] - cy, v[2]
            D.rect(sc, (140, 96, 60), (x - 26, y - 14, 52, 14))
            for k in range(5):
                D.circle(sc, ((255, 90, 70), (255, 190, 50), (130, 220, 90), (210, 120, 240), (255, 140, 60))[k], (x - 18 + k * 9, y - 17), 4)
            D.line(sc, (90, 60, 40), (x - 24, y - 14), (x - 24, y - 46), 2), D.line(sc, (90, 60, 40), (x + 24, y - 14), (x + 24, y - 46), 2)
            for k in range(6):
                D.polygon(sc, c if k % 2 else (250, 244, 235), [(x - 30 + k * 10, y - 46), (x - 20 + k * 10, y - 46), (x - 25 + k * 10, y - 36 + math.sin(t / 15 + k))])
                D.rect(sc, c if k % 2 else (250, 244, 235), (x - 30 + k * 10, y - 54, 10, 8))
        elif kind == "lamp":
            x, y = v[0] - cx, v[1] - cy
            D.rect(sc, (60, 56, 80), (x - 2, y - 38, 4, 38))
            D.circle(sc, (255, 232, 150), (x, y - 41), 9 + math.sin(t / 20 + x) * 1.5, 1)
            D.circle(sc, (255, 244, 190), (x, y - 41), 5)
        elif kind == "fountain":
            x, y = 585 - cx, 412 - cy
            D.ellipse(sc, (150, 144, 160), (x - 46, y - 12, 92, 38)), D.ellipse(sc, (90, 180, 240), (x - 39, y - 8, 78, 27))
            for k in range(3):
                r = (t * .5 + k * 13) % 38
                D.ellipse(sc, (210, 244, 255), (x - r, y + 6 - r * .32, r * 2, r * .64), .5)
            D.rect(sc, (176, 170, 188), (x - 7, y - 34, 14, 40)), D.ellipse(sc, (176, 170, 188), (x - 19, y - 40, 38, 13))
            for k in range(22):
                p_ = ((t + k * 7) % 40) / 40
                side = (k % 11 - 5) * 6
                D.circle(sc, (200, 240, 255), (x + side * p_, y - 40 - math.sin(p_ * 3.14) * 26 + p_ * 44), 1.4)
            D.polygon(sc, (120, 240, 255), [(x, y - 62 + math.sin(t / 25) * 3), (x + 6, y - 52), (x, y - 43), (x - 6, y - 52)])
        elif kind == "npc":
            n, x, y, i, wander = v
            x, y = x - cx, y - cy
            if not (-40 < x < W + 40 and -10 < y < H + 70):
                continue
            face = (1 if math.cos(t / 90 + i) > 0 else -1) if wander else 1 if px - cx > x else -1
            img = npc_image(n[1], (t // 6) % 12 if wander else 12 + (t + i * 17) // 40 % 2, face)
            D.ellipse(sc, (70, 100, 70), (x - 11, y - 4, 22, 7))
            sc.blit(img, (int(x * SS - img.get_width() / 2), int(y * SS - 76 * .8)))
            npc_dress(app, n, x, y, t, face)
            if n[4] == "quest":
                q, st, goal, _ = quest_of(n[0])
                mark = "!" if q["base"] is None else "?" if stat(st) - q["base"] >= goal else "..."
                app.text(mark, x, y - 62 + math.sin(t / 10) * 2, 22, (255, 220, 60), True)
        elif kind == "me":
            x, y = px - cx, py - cy
            D.ellipse(sc, (70, 100, 70), (x - 11, y - 4, 22, 7))
            img = skin_image(S["skin"], (t // 4) % 12 if moving else 12 + (t // 40) % 2, app.tface, 1.6)
            sc.blit(img, (int(x * SS - img.get_width() / 2), int(y * SS - 76 * 1.6)))
        else:
            img = pet_image(S["pet"], t, app.tface, .7)
            sc.blit(img, img.get_rect(midbottom=(int((app.tpet[0] - cx) * SS), int((app.tpet[1] - cy + math.sin(t / 15) * 3) * SS))))
    for i in range(7):  # پرنده‌ها و پروانه‌ها
        x, y = (i * 190 + t * (1.2 + i % 3 * .3)) % (W + 80) - 40, 30 + i * 13 + math.sin(t / 40 + i) * 10
        if i < 4:
            f = math.sin(t / 6 + i) * 3
            D.lines(sc, (50, 50, 70), False, [(x - 6, y - f), (x, y), (x + 6, y - f)], 1)
        else:
            bx, by = 200 + i * 90 + math.sin(t / 33 + i * 2) * 50 - cx, 500 + math.cos(t / 27 + i) * 40 - cy
            w_ = abs(math.sin(t / 4 + i)) * 4 + 1
            D.ellipse(sc, (255, 160, 80), (bx - w_, by - 2, w_, 5)), D.ellipse(sc, (255, 200, 90), (bx, by - 2, w_, 5))
    _town_ui(app, near, clicked, cx, cy)


def _say(app, npc):
    app.dlg, app.dmsg, app.tgoal = npc, "", None
    bump("talks")


def _options(app, npc):
    name, role = npc[0], npc[4]
    out = []

    def buy(cost, fn, msg):
        def run():
            if S["coins"] >= cost:
                S["coins"] -= cost
                fn()
                bump("shop_buys")
                app.dmsg = msg
                save()
            else:
                app.dmsg = "Not enough coins."
        return run

    def open_(scene):
        def run():
            app.from_town, app.dlg = True, None
            app.go(scene)
        return run
    if role == "quest":
        q, st, goal, rew = quest_of(name)
        have = 0 if q["base"] is None else max(0, stat(st) - q["base"])
        app.quest_text = f"Quest {q['i'] + 1}: {STAT_NAMES[st]}  {min(have, goal)}/{goal}   Reward: {reward_text(rew)}"

        def accept():
            q["base"] = stat(st)
            app.dmsg = "Quest accepted."
            save()

        def turn_in():
            give(rew)
            bump("quests")
            app.dmsg = "Well done! " + reward_text(rew)
            if q["i"] % 4 == 3:
                left = [a for a in ACCESSORIES if a not in S["acc_owned"]]
                if left:
                    it = random.choice(left)
                    S["acc_owned"].append(it)
                    app.dmsg = "Here, take this: " + it
            q["i"], q["base"] = q["i"] + 1, None
            save()
        if q["base"] is None:
            out.append(("Accept quest", accept))
        elif have >= goal:
            out.append(("Turn in", turn_in))
    elif role == "shop":
        out.append(("Browse skins", open_("shop")))
    elif role == "smith":
        for i, price in enumerate((150, 550, 2100)):
            out.append((f"{CORES[i][0]} - {price}", buy(price, lambda i=i: S["cores"].__setitem__(i, S["cores"][i] + 1), f"+1 {CORES[i][0]}")))
        out.append(("Open Forge", open_("forge")))
    elif role == "pets":
        def hatch():
            weights = [{2: 50, 3: 30, 4: 15, 5: 5}[PETS[p]["stars"]] for p in PETS]
            pet = random.choices(list(PETS), weights)[0]
            if pet in S["pets"]:
                S["coins"] += 1000
                app.dmsg = f"{pet} again... 1000 coins back."
            else:
                S["pets"].append(pet)
                S["pet"] = S["pet"] or pet
                app.dmsg = f"Hatched: {pet} ({PETS[pet]['stars']} stars)!"
        out.append(("Hatch egg - 2500", buy(2500, hatch, "")))
        out[-1] = ("Hatch egg - 2500", _keep_msg(app, hatch, 2500))
        out.append(("My pets", open_("pets")))
    elif role == "tailor":
        out.append(("Wardrobe", open_("wardrobe")))
    elif role == "archive":
        out += [("Poster board", open_("bestiary")), ("My records", open_("records"))]
    elif role == "sage":
        for ab, (cost, desc) in ABILITIES.items():
            if not has(ab):
                out.append((f"{ab} - {cost}", buy(cost, lambda ab=ab: S["abil"].append(ab), f"Learned {ab}: {desc}")))
        out = out[:3]
    elif role == "healer":
        if S["potions"] < 5:
            out.append(("Healing flask - 200", buy(200, lambda: S.__setitem__("potions", S["potions"] + 1), "+1 flask")))
    elif role == "tower":
        out.append(("Enter the Tower", open_("tower")))
    elif role == "guide":
        out += [("Daily missions", open_("missions")), ("World map", open_("map"))]
    return out


def _keep_msg(app, fn, cost):
    def run():
        if S["coins"] < cost:
            app.dmsg = "Not enough coins."
            return
        S["coins"] -= cost
        fn()
        bump("shop_buys")
        save()
    return run


def _town_ui(app, near, clicked, cx, cy):
    sc = app.screen
    D.rect(sc, (20, 14, 40), (4, 4, 196, 28), radius=8)
    app.text("LUMINA CITY", 102, 12, 16, (255, 220, 120))
    app.text(f"Coins {S['coins']}  Astralite {S['astral']}", 102, 24, 14, (255, 255, 255))
    if app.dlg is None:
        if app.button("World Map", W - 42, 14, 76, h=18):
            return app.go("map")
        if app.button("Menu", W - 112, 14, 52, h=18):
            return app.go("menu")
        if near:
            if app.button(f"Talk to {near[0]}", W // 2, 250, 170, color=GOLD, h=22):
                return _say(app, near)
        if app.click:
            app.click = False
            m = mouse_pos()
            if clicked and math.hypot(clicked[2] - app.tpos[0], clicked[3] - app.tpos[1]) < 70:
                return _say(app, clicked)
            app.tgoal = (m[0] + cx, m[1] + cy + 6)
        return
    with centered(app):
        _dialog(app)


def _dialog(app):
    sc = app.screen
    name, look, _, _, role, line = app.dlg
    opts = _options(app, app.dlg)
    D.rect(sc, (16, 11, 34), (8, 150, 464, 114), radius=10), D.rect(sc, GOLD, (8, 150, 464, 114), 1.5, radius=10)
    app.hero(48, 250, look, 1.4)
    app.text(name, 270, 162, 22, (255, 220, 120))
    app.text(line, 280, 178, 14, (255, 255, 255))
    if role == "quest":
        app.text(app.quest_text, 280, 192, 14, (170, 230, 255))
    if app.dmsg:
        app.text(app.dmsg, 270, 207, 14, (140, 255, 160))
    for i, (label, fn) in enumerate(opts[:4]):
        if app.button(label, 160 + i % 2 * 160, 224 + i // 2 * 19, 150, h=17):
            fn()
            return
    if app.button("Bye", 440, 250, 48, h=18):
        app.dlg = None
    app.click = False


# ───── نقشه‌ی جهان ─────
def _regions():
    out, i = [], 0
    for count, rx, ry in ((16, 80, 48), (24, 148, 80), (30, 216, 108)):
        for k in range(count):
            a = -math.pi / 2 + k * math.tau / count
            out.append((i, 240 + math.cos(a) * rx, 136 + math.sin(a) * ry))
            i += 1
    return out


SLIMES = {"Green": (30, .7, 6, (100, 220, 110), 9), "Blue": (22, 1.4, 6, (90, 170, 255), 8), "Red": (90, .5, 14, (240, 80, 80), 13),
          "Purple": (45, .6, 9, (190, 100, 240), 10), "Gold": (60, 1.6, 4, (255, 210, 60), 9), "King": (900, .55, 20, (90, 230, 200), 30)}


# ═════════════════ نسخه‌ی اندروید: تمام‌صفحه، کنترل لمسی، لودینگ و NPCها ═════════════════
os.environ["SDL_TOUCH_MOUSE_EVENTS"] = "0"
os.environ["SDL_IOS_ORIENTATIONS"] = "LandscapeLeft LandscapeRight"  # روی اندروید هم خوانده می‌شود

VIEW = dict(real=None, canvas=None, size=None, k=1.0, fw=480, fh=270, ox=0, oy=0, dx=0, wide=False, filled=False)
PAD = dict(app=None, fingers={}, joy=(0.0, 0.0), base=None, aim=None, held=set(), tap=(0, 0))


def immersive():
    """قفل افقی، پنهان‌کردن نوار وضعیت و دکمه‌های سیستم و استفاده از ناحیه‌ی ناچ"""
    if "ANDROID_ARGUMENT" not in os.environ:
        return
    try:
        from jnius import autoclass
        from android.runnable import run_on_ui_thread
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        sdk = autoclass("android.os.Build$VERSION").SDK_INT

        @run_on_ui_thread
        def apply():
            activity.setRequestedOrientation(6)  # SENSOR_LANDSCAPE
            win = activity.getWindow()
            win.addFlags(1024 | 128)  # FULLSCREEN | KEEP_SCREEN_ON
            if sdk >= 28:
                attrs = win.getAttributes()
                attrs.layoutInDisplayCutoutMode = 1
                win.setAttributes(attrs)
            win.getDecorView().setSystemUiVisibility(256 | 512 | 1024 | 2 | 4 | 4096)
        apply()
    except Exception as e:  # اگر pyjnius در بیلد نباشد بازی بدون آن ادامه می‌دهد
        print("immersive:", e)


def layout():
    """اندازه‌ی بوم را با نسبت تصویر گوشی/تبلت هماهنگ می‌کند (بدون نوار سیاه و بدون کشیدگی)"""
    if VIEW.get("gpu"):
        return
    size = VIEW["real"].get_size()
    if size == VIEW["size"]:
        return
    sw, sh = size
    k = min(sw / W0, sh / H)
    fw, fh = max(W0, math.ceil(sw / k)), max(H, math.ceil(sh / k))
    VIEW.update(size=size, k=k, fw=fw, fh=fh, ox=(fw - W0) // 2, oy=(fh - H) // 2,
                canvas=pygame.Surface((fw * SS, fh * SS)).convert())


def open_display():
    """بوم هم‌نسبت با صفحه؛ بزرگ‌کردنش را کارت گرافیک گوشی انجام می‌دهد (خیلی سریع‌تر)"""
    pygame.display.init()
    VIEW["size"] = None
    try:
        sw, sh = pygame.display.get_desktop_sizes()[0]
        sw, sh = max(sw, sh), min(sw, sh)
        k = min(sw / W0, sh / H)
        fw, fh = max(W0, round(sw / k)), max(H, round(sh / k))
        ratio = sh / (fh * SS)
        os.environ["SDL_RENDER_SCALE_QUALITY"] = "0" if abs(ratio - round(ratio)) < .03 else "1"
        real = pygame.display.set_mode((fw * SS, fh * SS), pygame.SCALED | pygame.FULLSCREEN)
        VIEW.update(gpu=True, real=real, canvas=real, size=(fw * SS, fh * SS), k=float(SS), fw=fw, fh=fh, ox=(fw - W0) // 2, oy=(fh - H) // 2)
    except pygame.error as e:  # اگر GPU در دسترس نبود، مقیاس‌دهی نرم‌افزاری
        print("gpu scaling off:", e)
        VIEW["gpu"] = False
        VIEW["real"] = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    immersive()
    layout()
    return set_mode_view(False)


def set_mode_view(wide):
    """wide: صحنه‌ی بازی کل عرض را می‌گیرد؛ در غیر این صورت منو وسط صفحه است"""
    global W
    W = VIEW["fw"] if wide else W0
    VIEW["wide"], VIEW["dx"] = wide, 0 if wide else VIEW["ox"]
    return VIEW["canvas"].subsurface(pygame.Rect(VIEW["dx"] * SS, VIEW["oy"] * SS, W * SS, H * SS))


@contextmanager
def centered(app):
    """پنجره‌ها (توقف، پیروزی، گفتگو) را وسط صفحه‌ی عریض می‌کشد"""
    global W
    if not VIEW["wide"]:
        yield
        return
    old, width = app.screen, W
    W, VIEW["dx"] = W0, VIEW["ox"]
    app.screen = VIEW["canvas"].subsurface(pygame.Rect(VIEW["ox"] * SS, VIEW["oy"] * SS, W0 * SS, H * SS))
    try:
        yield
    finally:
        app.screen, W, VIEW["dx"] = old, width, 0


def fill_margins():
    """حاشیه‌ی باقی‌مانده را با ادامه‌ی لبه‌ی تصویر پر می‌کند"""
    c, fw, fh = VIEW["canvas"], VIEW["fw"] * SS, VIEW["fh"] * SS
    x0, y0 = VIEW["dx"] * SS, VIEW["oy"] * SS
    w, h = (VIEW["fw"] if VIEW["wide"] else W0) * SS, H * SS

    def stretch(src, dst):
        if dst[2] > 0 and dst[3] > 0:
            c.blit(pygame.transform.scale(c.subsurface(src).copy(), dst[2:]), dst[:2])
    stretch((x0, y0, 1, h), (0, y0, x0, h))
    stretch((x0 + w - 1, y0, 1, h), (x0 + w, y0, fw - x0 - w, h))
    for row, top, size in ((y0, 0, y0), (y0 + h - 1, y0 + h, fh - y0 - h)):
        if size > 0:  # رنگ میانگین لبه، تا ذرات کش نیایند
            c.fill(pygame.transform.average_color(c, pygame.Rect(0, row, fw, 1)), (0, top, fw, size))


def present(app):
    if not VIEW["filled"]:
        fill_margins()
    real, k = VIEW["real"], VIEW["k"]
    out = (round(VIEW["fw"] * k), round(VIEW["fh"] * k))
    if VIEW.get("gpu"):
        pass
    elif out == real.get_size():
        pygame.transform.scale(VIEW["canvas"], out, real)
    else:
        real.blit(pygame.transform.scale(VIEW["canvas"], out), (0, 0))
    if app is not None:
        draw_controls(app)
    pygame.display.flip()


def mouse_pos():
    """آخرین محل لمس، در مختصات منطقی صفحه‌ی فعلی"""
    x, y = PAD["tap"]
    return (x - VIEW["dx"], y - VIEW["oy"])


def screen_down():
    return any(f["kind"] == "screen" for f in PAD["fingers"].values())


# ───── دکمه‌ها ─────
def ui_size():
    sw, sh = VIEW["size"]
    return sw / VIEW["k"], sh / VIEW["k"]


def play_mode(app):
    """کدام دسته‌ی کنترل الان لازم است"""
    if app.anim:
        return None
    if app.scene == "play" and not app.paused and app.game.state == "play":
        return "room" if app.game.room is not None else "play"
    if app.scene == "town" and getattr(app, "dlg", None) is None:
        return "town"
    if app.scene == "tower" and hasattr(app, "tower") and app.tower.state == "play" and not app.paused:
        return "tower"
    return None


def buttons(app):
    """نام -> (x, y, شعاع) در واحدهای رابط کاربری؛ همه به گوشه‌های واقعی صفحه چسبیده‌اند"""
    mode = play_mode(app)
    uw, uh = ui_size()
    if mode in (None, "town"):
        return {}
    if mode == "room":
        return {"act": (uw - 50, uh - 60, 26)}
    out = {"fire": (uw - 82, uh - 62, 31), "jump": (uw - 29, uh - 40, 22), "dash": (uw - 28, uh - 94, 19),
           "s0": (uw - 143, uh - 34, 19), "s1": (uw - 138, uh - 84, 19), "s2": (uw - 91, uh - 119, 22)}
    if mode == "tower":
        out["heal"] = (uw / 2, uh - 24, 17)
        return out
    out.update(reload=(uw - 27, uh - 141, 15), swap=(uw - 27, uh - 177, 15), pause=(uw - 20, 19, 13),
               parry=(uw / 2 - 42, uh - 22, 16), heal=(uw / 2, uh - 22, 16), special=(uw / 2 + 42, uh - 22, 16))
    if "act" in _visible(app.game):
        out["act"] = (uw / 2, uh - 66, 21)
    return out


_btn_cache, _ui_fonts = {}, {}


def ui_text(surf, text, x, y, size, color=(255, 255, 255)):
    k = VIEW["k"]
    px = max(8, int(size * k))
    font = _ui_fonts.get(px) or _ui_fonts.setdefault(px, pygame.font.Font(None, px))
    for off, col in ((max(1, int(k / 2)), (10, 6, 20)), (0, color)):
        img = font.render(text, True, col)
        surf.blit(img, img.get_rect(center=(int(x * k) + off, int(y * k) + off)))


def icon_art(s, name, c, u, col):
    """نماد دکمه؛ u = یک‌صدم شعاع"""
    def P(*pts):
        pygame.draw.polygon(s, col, [(c + x * u, c + y * u) for x, y in pts])

    def L(a, b, w=9):
        pygame.draw.line(s, col, (c + a[0] * u, c + a[1] * u), (c + b[0] * u, c + b[1] * u), max(2, int(w * u)))
        for p in (a, b):
            pygame.draw.circle(s, col, (c + p[0] * u, c + p[1] * u), w * u / 2)

    def O(x, y, r, w=0):
        pygame.draw.circle(s, col, (c + x * u, c + y * u), r * u, int(w * u))
    if name == "fire":  # سه گلوله
        for x, y in ((-26, 8), (0, -8), (26, 8)):
            pygame.draw.rect(s, col, (c + (x - 9) * u, c + (y - 12) * u, 18 * u, 36 * u))
            P((x - 9, y - 12), (x, y - 36), (x + 9, y - 12))
            pygame.draw.rect(s, col, (c + (x - 11) * u, c + (y + 28) * u, 22 * u, 7 * u))
    elif name == "jump":
        for y in (-22, 16):
            L((-32, y + 14), (0, y - 18), 13)
            L((0, y - 18), (32, y + 14), 13)
    elif name == "dash":
        for x in (-28, 12):
            L((x - 12, -32), (x + 20, 0), 13)
            L((x + 20, 0), (x - 12, 32), 13)
    elif name == "reload":
        pygame.draw.arc(s, col, (c - 40 * u, c - 40 * u, 80 * u, 80 * u), 1.2, 6.0, max(2, int(12 * u)))
        P((14, -52), (50, -30), (14, -10))
    elif name == "swap":
        L((-38, -18), (24, -18), 11), P((20, -40), (48, -18), (20, 4))
        L((38, 24), (-24, 24), 11), P((-20, 2), (-48, 24), (-20, 46))
    elif name == "heal":
        O(0, 16, 32)
        pygame.draw.rect(s, col, (c - 13 * u, c - 40 * u, 26 * u, 34 * u))
        pygame.draw.rect(s, col, (c - 20 * u, c - 50 * u, 40 * u, 12 * u))
        pygame.draw.rect(s, (30, 20, 50), (c - 5 * u, c - 1 * u, 10 * u, 34 * u))
        pygame.draw.rect(s, (30, 20, 50), (c - 17 * u, c + 11 * u, 34 * u, 10 * u))
    elif name == "parry":
        P((-38, -40), (0, -50), (38, -40), (32, 12), (0, 48), (-32, 12))
    elif name == "special":
        P((12, -52), (-30, 8), (-2, 8), (-14, 52), (32, -10), (4, -10))
    elif name == "pause":
        for x in (-30, 10):
            pygame.draw.rect(s, col, (c + x * u, c - 38 * u, 20 * u, 76 * u), border_radius=int(6 * u))
    elif name == "act":
        L((0, -40), (0, 10), 18), O(0, 38, 11)
    elif name == "lock":
        pygame.draw.arc(s, col, (c - 20 * u, c - 42 * u, 40 * u, 50 * u), 0, math.pi, max(2, int(10 * u)))
        pygame.draw.rect(s, col, (c - 30 * u, c - 18 * u, 60 * u, 44 * u), border_radius=int(8 * u))


def button_face(name, r, col, down, ready=True):
    """دکمه‌ی شیشه‌ای با حلقه‌ی نورانی؛ سه برابر بزرگ کشیده و نرم کوچک می‌شود"""
    px = int(r * VIEW["k"])
    key = (name, px, col, down, ready)
    if key not in _btn_cache:
        R = px * 3
        c, size = int(R * 1.25), int(R * 2.5)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        ring = col if ready else (120, 120, 135)
        if ready:
            for i in range(6):
                pygame.draw.circle(s, ring + (8 + i * 9,), (c, c), R * (1.22 - i * .035))
        for i in range(10):
            t = i / 9
            base = mix((16, 12, 34), mix((16, 12, 34), ring, .55 if down else .28), t)
            pygame.draw.circle(s, base + (200 if down else 150,), (c, c - R * .05 * t), R * (1 - t * .55))
        pygame.draw.circle(s, ring + (245,), (c, c), R, max(3, int(R * .085)))
        pygame.draw.circle(s, (255, 255, 255, 90), (c, c), R * .84, max(2, int(R * .025)))
        for i in range(4):  # نشانه‌های تزئینی دور حلقه
            a = math.pi / 4 + i * math.pi / 2
            pygame.draw.line(s, (255, 255, 255, 210), (c + math.cos(a) * R * .9, c + math.sin(a) * R * .9),
                             (c + math.cos(a) * R * 1.06, c + math.sin(a) * R * 1.06), max(2, int(R * .06)))
        pygame.draw.arc(s, (255, 255, 255, 130), (c - R * .72, c - R * .76, R * 1.44, R * 1.44), .7, 2.4, max(2, int(R * .06)))
        if name:
            icon_art(s, name, c, R / 100 * .9, (245, 244, 255) if ready else (150, 148, 165))
        out = max(2, int(px * 2.5))
        _btn_cache[key] = pygame.transform.smoothscale(s, (out, out))
    return _btn_cache[key]


def blit_button(real, name, x, y, r, col, down=False, ready=True):
    img = button_face(name, r * (.93 if down else 1), col, down, ready)
    real.blit(img, img.get_rect(center=(int(x * VIEW["k"]), int(y * VIEW["k"]))))


def cooldown_shade(real, x, y, r, frac):
    px = int(r * VIEW["k"])
    s = pygame.Surface((px * 2, px * 2), pygame.SRCALPHA)
    pts = [(px, px)] + [(px + math.sin(i / 32 * math.tau * frac) * px * .96, px - math.cos(i / 32 * math.tau * frac) * px * .96) for i in range(33)]
    pygame.draw.polygon(s, (0, 0, 0, 150), pts)
    real.blit(s, (int(x * VIEW["k"]) - px, int(y * VIEW["k"]) - px))


BTN_COL = dict(fire=(255, 92, 80), jump=(90, 205, 255), dash=(80, 240, 220), reload=(255, 196, 80), swap=(190, 150, 255),
               heal=(95, 240, 140), parry=(255, 228, 110), special=(120, 200, 255), pause=(215, 215, 240), act=(255, 170, 70))


def joy_home():
    return (72, ui_size()[1] - 66)


def draw_controls(app):
    mode = play_mode(app)
    if mode is None:
        return
    real, k = VIEW["real"], VIEW["k"]
    held = PAD["held"]
    bx, by = PAD["base"] or joy_home()
    jx, jy = PAD["joy"]
    ring = button_face("", 39, (150, 170, 255), bool(PAD["base"])).copy()
    ring.set_alpha(255 if PAD["base"] else 125)
    real.blit(ring, ring.get_rect(center=(int(bx * k), int(by * k))))
    blit_button(real, "", bx + jx * 30, by + jy * 30, 17, (235, 235, 255), True)
    for name, (x, y, r) in buttons(app).items():
        down = name in held
        if name[0] == "s" and name[1:].isdigit():
            i = int(name[1])
            nm, _, elem = WEAPON_SKILLS[S["gun"]][i]
            col, lvl = ELEMENTS[elem], weapon_level(S["gun"])[0]
            locked = lvl < SKILL_REQ[i]
            if mode == "play":
                g = app.game
                left = g.cool[i] / skill_cooldown(S["gun"], i) if g.cool[i] else 0
                secs, ready = g.cool[i] // 60 + 1, not left and g.stam >= SKILL_COST[i]
            else:
                w = app.tower
                left = (w.c1 / 300, w.c2 / 480, 0)[i]
                secs, ready = (w.c1, w.c2, 0)[i] // 60 + 1, not left and (i < 2 or w.combo >= 20)
            blit_button(real, "lock" if locked else "", x, y, r, col, down, ready and not locked)
            if locked:
                ui_text(real, f"Lv{SKILL_REQ[i]}", x, y + r * .55, 11, (255, 220, 120))
            elif left:
                cooldown_shade(real, x, y, r, min(1, left))
                ui_text(real, str(secs), x, y, 19)
            else:
                ui_text(real, ("I", "II", "ULT")[i], x, y, 20 if i < 2 else 18, col)
            ui_text(real, nm, x, y - r - 5, 10)
            continue
        ready = True
        if mode == "play":
            g = app.game
            if name == "heal":
                ready = S["potions"] > 0
            elif name == "parry":
                ready = g.parry_cd == 0
            elif name == "special":
                ready = g.combo >= 15
            elif name == "dash":
                ready = getattr(g, "dash_cd", 0) == 0
        elif name == "heal":
            ready = S["potions"] > 0
        if name == "fire":
            aim = PAD["aim"]
            blit_button(real, "fire", x, y, r, BTN_COL["fire"], down)
            if aim:  # دسته‌ی هدف‌گیری
                blit_button(real, "", x + aim[0] * 34, y + aim[1] * 34, 13, (255, 210, 200), True)
            continue
        blit_button(real, name, x, y, r, BTN_COL[name], down, ready)
        if name == "heal":
            ui_text(real, str(S["potions"]), x + r * .75, y - r * .7, 13)
    if PAD["aim"] and mode in ("play", "tower"):
        px, py = actor_pos(app)
        ax, ay = PAD["aim"]
        for i in range(2, 12):
            d = i * 11
            pygame.draw.circle(real, (255, 255, 255) if i % 2 else (255, 90, 80),
                               (int((px + ax * d) * k), int((py + VIEW["oy"] + ay * d) * k)), max(2, int(k * (2.2 - i * .12))))


def actor_pos(app):
    if app.scene == "play":
        g = app.game
        return g.p.x - g.cam + 5, g.p.y + 9
    w = app.tower
    return w.x, w.y - w.z - 9


def aim_point(app):
    """هدف: جهت دسته‌ی تیر، وگرنه نزدیک‌ترین دشمن"""
    px, py = actor_pos(app)
    if PAD["aim"]:
        return px + PAD["aim"][0] * 120, py + PAD["aim"][1] * 120
    if app.scene == "play":
        g = app.game
        near = [e for e in g.enemies if abs(e.x - g.p.x) < W * .65]
        if near:
            e = min(near, key=lambda e: math.hypot(e.x - g.p.x, e.y - g.p.y))
            return e.x + e.w / 2 - g.cam, e.y + e.h / 2
        return px + g.face * 90, py
    w = app.tower
    if w.foes:
        f = min(w.foes, key=lambda f: math.hypot(f["x"] - w.x, f["y"] - w.y))
        return f["x"], f["y"] - 8
    return px + w.face * 90, py


def press(app, name):
    mode = play_mode(app)
    if name == "pause":
        app.paused, app.buffer = True, 0
    elif mode == "room":
        app.game.act()
    elif mode == "play":
        g = app.game
        if name[0] == "s" and name[1:].isdigit():
            tx, ty = aim_point(app)
            g.skill(int(name[1]), (tx + g.cam, ty))
        elif name == "dash":
            g.start_dash()
        elif name == "reload":
            g.reload()
        elif name == "swap":
            g.switch()
        elif name in ("heal", "parry", "special", "act"):
            _do(g, name)
        elif name == "fire":
            app.buffer = 8  # یک ضربه‌ی کوتاه هم حتماً شلیک می‌کند
    elif mode == "tower":
        w = app.tower
        if name[0] == "s" and name[1:].isdigit():
            w.skill(int(name[1]))
        elif name == "dash":
            w.dash, w.inv = 9, max(w.inv, 14)
            bump("dashes")
        elif name == "heal" and S["potions"] > 0 and w.hp < w.maxhp:
            S["potions"] -= 1
            w.hp = min(w.maxhp, w.hp + w.maxhp * .4)
            bump("potions_used")


def finger_move(app, f, x, y):
    if f["kind"] == "joy":
        bx, by = PAD["base"]
        dx, dy = (x - bx) / 30, (y - by) / 30
        d = math.hypot(dx, dy)
        if d < .22:
            PAD["joy"] = (0.0, 0.0)
        else:
            PAD["joy"] = (dx / max(1, d), dy / max(1, d))
    elif f["kind"] == "fire":
        dx, dy = x - f["start"][0], y - f["start"][1]
        d = math.hypot(dx, dy)
        if d > 9:  # کشیدن انگشت = هدف‌گیری دستی
            PAD["aim"] = (dx / d, dy / d)


def finger_event(app, ev):
    sw, sh = VIEW["size"]
    x, y = ev.x * sw / VIEW["k"], ev.y * sh / VIEW["k"]
    fingers = PAD["fingers"]
    if ev.type == pygame.FINGERUP:
        f = fingers.pop(ev.finger_id, None)
        if f and f["kind"] == "joy":
            PAD["base"], PAD["joy"] = None, (0.0, 0.0)
        elif f and f["kind"] == "fire":
            PAD["aim"] = None
        elif f and f["kind"] in ("map", "scroll") and not f["moved"]:  # لمس بدون کشیدن = انتخاب
            PAD["tap"] = f["start"]
            app.click = True
        PAD["held"] = {v["name"] for v in fingers.values() if v.get("name")}
        return
    if ev.type == pygame.FINGERMOTION:
        f = fingers.get(ev.finger_id)
        if f and f["kind"] == "scroll":
            if abs(y - f["start"][1]) > 7:
                f["moved"] = True
            if f["moved"]:
                app.tm_scroll += y - f["last"]
            f["last"] = y
        elif f and f["kind"] == "map":
            if math.hypot(x - f["start"][0], y - f["start"][1]) > 6:
                f["moved"] = True
            if f["moved"] and not app.map_full and app.map_sel is None:
                app.map_cam = [app.map_cam[0] - (x - f["last"][0]), app.map_cam[1] - (y - f["last"][1])]
                map_clamp(app)
            f["last"] = (x, y)
        elif f:
            finger_move(app, f, x, y)
        return
    if ev.type == pygame.FINGERDOWN and app.scene == "tower_menu" and not app.anim:
        fingers[ev.finger_id] = dict(kind="scroll", start=(x, y), last=y, moved=False)
        PAD["tap"] = (x, y)
        return
    if ev.type == pygame.FINGERDOWN and app.scene == "map" and getattr(app, "map_cam", None) and not app.anim:
        fingers[ev.finger_id] = dict(kind="map", start=(x, y), last=(x, y), moved=False)
        PAD["tap"] = (x, y)
        return
    mode = play_mode(app)
    hit = None
    for name, (bx, by, r) in buttons(app).items():
        if math.hypot(x - bx, y - by) <= r + 4:
            hit = name
            break
    uw, uh = ui_size()
    if hit:
        fingers[ev.finger_id] = dict(kind="fire" if hit == "fire" else "button", name=hit, start=(x, y))
        PAD["held"].add(hit)
        press(app, hit)
    elif mode and x < uw * .4 and y > uh * .32 and PAD["base"] is None:
        PAD["base"] = (max(45, x), min(uh - 45, y))
        fingers[ev.finger_id] = dict(kind="joy")
    else:
        fingers[ev.finger_id] = dict(kind="screen")
        PAD["tap"] = (x, y)
        app.click = True
        if mode not in ("play", "tower"):
            app.ripples.append([x - VIEW["dx"], y - VIEW["oy"], 0])


def release_all():
    PAD.update(fingers={}, joy=(0.0, 0.0), base=None, aim=None, held=set())


def back_pressed(app):
    """دکمه‌ی برگشت اندروید"""
    if app.scene == "play" and app.game.state == "play":
        app.paused, app.buffer = not app.paused, 0
    elif app.scene == "town" and getattr(app, "dlg", None):
        app.dlg = None
    elif app.scene == "tower":
        app.go("tower")
    elif app.scene != "menu":
        app.go(app.back_to())
    release_all()


class Keys:
    """کلیدهای مجازی که منطق بازی از جوی‌استیک و دکمه‌ها می‌خواند"""
    def __init__(self):
        jx, jy = PAD["joy"]
        self.down = {key for key, on in ((pygame.K_a, jx < -.3), (pygame.K_d, jx > .3), (pygame.K_w, jy < -.85),
                                         (pygame.K_s, jy > .7), (pygame.K_LSHIFT, abs(jx) > .93),
                                         (pygame.K_SPACE, "jump" in PAD["held"])) if on}

    def __getitem__(self, k):
        return k in self.down


def _play_android(self):
    g = self.game
    if self.paused:
        self.draw_game()
        veil = pygame.Surface(self.screen.get_size())
        veil.fill((6, 4, 14))
        veil.set_alpha(170)
        self.screen.blit(veil, (0, 0))
        if isinstance(g, TowerRun):
            tower_pause(self, g)
            return
        with centered(self):
            self.draw_pause()
        return
    for _ in range(getattr(self, "steps", 1)):
        if g.state != "play":
            break
        self.buffer -= 1
        if g.room is not None:
            g.update(Keys(), aim_point(self), False)
        else:
            g.update(Keys(), aim_point(self), "fire" in PAD["held"] or self.buffer > 0 or self.auto)
    self.draw_game()
    if g.state == "talk":
        self.talk()
    elif g.state != "play" and isinstance(g, TowerRun):
        tower_overlay(self, g)
    elif g.state != "play":
        win = g.state == "win"
        with centered(self):
            self.panel(90, 55, 300, 140, alpha=240)
            self.text("VICTORY!" if win else "YOU DIED", 240, 80, 40)
            self.text(f"Coins earned: {g.earned}   Player Lv {S['level']}", 240, 110)
            if S["points"] and self.button(f"LEVEL UP! ({S['points']})", 240, 135, color=self.rarity(5)):
                self.go("upgrade")
            draw_astral(self.screen, 165, 153, 6, self.t)
            self.text(f"+{getattr(g, 'got_astral', 0)} Astralite    +{getattr(g, 'got_cores', 0)} XP cores", 250, 153, 16)
            if self.button("Retry", 145, 175, 90):
                self.start(g.n)
            if win and g.n < LEVELS:
                if self.button("Next", 240, 175, 90):
                    self.start(g.n + 1)
            elif self.button("Levels", 240, 175, 90):
                self.go("levels")
            if self.button("Menu", 335, 175, 90):
                self.go("menu")


def _backdrop_android(self):
    if VIEW["wide"]:
        ui_backdrop(self.screen, S["theme"], self.t)
        return
    global W, H
    old = H
    W, H = VIEW["fw"], VIEW["fh"]
    ui_backdrop(VIEW["canvas"], S["theme"], self.t)
    W, H, VIEW["filled"] = W0, old, True


def is_wide(app):
    if app.anim:
        return False
    if app.scene == "play":
        return app.game.state != "talk"
    return app.scene in ("town", "map", "tower", "tower_menu")


def _run_android(self):
    clock, running, frames = pygame.time.Clock(), True, 0
    mode, lag, last = None, 0.0, pygame.time.get_ticks()
    while running:
        now = pygame.time.get_ticks()
        lag, last = min(lag + now - last, 80), now
        self.steps = max(1, min(4, int(lag * .06 + .25)))  # چند گام منطقی ۶۰ هرتزی در این فریم
        lag = max(0, lag - self.steps * 1000 / 60)
        self.click = False
        layout()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
                finger_event(self, ev)
            elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_AC_BACK, pygame.K_ESCAPE):
                back_pressed(self)
            elif ev.type == getattr(pygame, "APP_WILLENTERBACKGROUND", 259):
                save()
                release_all()
                if self.scene == "play" and self.game.state == "play":
                    self.paused = True
            elif ev.type in (getattr(pygame, "APP_DIDENTERFOREGROUND", 262), getattr(pygame, "WINDOWFOCUSGAINED", -1)):
                immersive()
        if play_mode(self) != mode:  # با عوض‌شدن صحنه انگشت‌های قبلی رها می‌شوند
            mode = play_mode(self)
            PAD.update(joy=(0.0, 0.0), base=None, aim=None, held=set())
            for f in PAD["fingers"].values():
                f.update(kind="old", name=None)
        self.screen = set_mode_view(is_wide(self))
        VIEW["filled"] = False
        self.t += self.steps - 1
        self.frame()
        self.effects()
        present(self)
        frames += 1
        if frames % 240 == 1:
            immersive()
        clock.tick(60)
    save()
    pygame.quit()


# ───── صفحه‌ی بارگذاری ─────
TIPS = ("Drag the fire button to aim by hand.", "Tap the fire button for auto aim.", "Push the stick all the way to run.",
        "Visit Lumina City for daily quests.", "Parry just before a hit lands.")


def loading_screen(app):
    """انیمیشن ورود؛ هم‌زمان تصویرها را از قبل می‌سازد تا بازی بعدش گیر نکند"""
    global _ground_cache
    guns = list(GUNS)
    jobs = [lambda n=n: (gun_image(n, .75), gun_icon(n, 60, 36)) for n in guns]
    jobs += [lambda f=f, d=d: skin_image(S["skin"], f, d, .8) for f in range(15) for d in (1, -1)]
    jobs += [lambda n=n: npc_image(n[1], 12, 1) for n in NPCS]

    def ground():
        global _ground_cache
        _ground_cache = _town_ground()
    jobs.append(ground)
    builder, chunks = world_builder(), [0]

    def build():
        if next(builder, "end") != "end":
            chunks[0] += 1
            jobs.insert(0, build)
    jobs.append(build)
    jobs += [lambda th=th, k=k: foe_sprite(k, th, 0, False) for th in ("Meadow",) for k in list(ENEMIES)[:4]]
    total, done, t, frames = len(jobs) + 80, 0, 0, 170
    tip = random.choice(TIPS)
    clock = pygame.time.Clock()
    while t < frames or jobs:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
        layout()
        app.screen = set_mode_view(True)
        VIEW["filled"] = False
        start = pygame.time.get_ticks()
        while jobs and pygame.time.get_ticks() - start < 8:
            jobs.pop(0)()
            done = min(total - 1, done + 1) if jobs else total
        sc, cx = app.screen, W / 2
        app.t = t
        ui_backdrop(sc, 0, t * 2)
        for i, ch in enumerate("PIXEL SHOOTER"):
            k = max(0, min(1, (t - i * 4) / 26))
            back = 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2  # فرود با کمی جهش
            x, y = cx + (i - 6) * 24, -30 + 100 * back + (math.sin((t - i * 6) / 9) * 3 if k == 1 else 0)
            for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 3)):
                app.text(ch, x + ox, y + oy, 40, (90, 50, 200))
            app.text(ch, x, y, 40, (255, 190 + int(50 * math.sin(t / 14 - i / 2)), 255))
        p = min(done / total, t / frames)
        left, width = cx - 140, 280
        D.rect(sc, (30, 20, 60), (left - 3, 204, width + 6, 16), radius=8)
        D.rect(sc, (170, 130, 255), (left, 207, max(6, width * p), 10), radius=5)
        D.rect(sc, (245, 230, 255), (left + 3, 208, max(0, width * p - 6), 2), radius=1)
        run_x = left + width * p
        for i in range(12):
            D.circle(sc, (255, 210 - i * 10, 90 + i * 12), (run_x - 10 - i * 7 - t * 3 % 7, 196 + math.sin(t / 4 + i) * 4), max(.6, 3 - i * .22))
        app.hero(run_x, 204, S["skin"], 2.3, t / 4)
        app.text(f"{int(p * 100)}%", cx, 232, 22, (255, 230, 150), True)
        app.text(tip, cx, 252, 16, (215, 205, 245), True)
        if t < 18:
            veil = pygame.Surface(sc.get_size())
            veil.set_alpha(255 - t * 14)
            sc.blit(veil, (0, 0))
        present(None)
        if t == 1:
            try:  # وگرنه صفحه‌ی «Loading» اندروید تا ۵ ثانیه روی انیمیشن می‌ماند
                from android.loadingscreen import hide_loading_screen
                hide_loading_screen()
            except Exception as e:
                print("splash:", e)
        t += 1
        clock.tick(60)
    app.trans = 18
    release_all()


def _init_android(self):
    _init_base(self)
    self.intro = 999
    loading_screen(self)


_init_base = App.__init__
App.__init__, App.play_frame, App.run, App.backdrop = _init_android, _play_android, _run_android, _backdrop_android


# ───── NPCهای تازه و ظاهر بهتر ─────
NPCS += [
    ("Aria the Ranger", "Moss Ranger", 300, 300, "quest", "I track what hunts at night. Care to help?"),
    ("Chef Momo", "Honey Baker", 520, 330, "quest", "Fresh buns for anyone who clears the road!"),
    ("Stargazer Neo", "Celestial Judge", 1090, 300, "quest", "The stars wrote your name. Check it out."),
    ("Yuki", "Snow Dancer", 380, 450, "talk", "Dance with the dash, not against it."),
    ("Scout Finn", "Sun Guardian", 820, 370, "talk", "Secret rooms hide eggs. Look for doors!"),
    ("Rosa the Florist", "Peach Blossom", 700, 480, "talk", "A flower for the hero. Don't crush it."),
]
PROPS = {"Mira the Guide": "lantern", "Captain Rook": "banner", "Elder Wen": "staff", "Pip": "bread", "Sister Nyra": "orb",
         "Kael the Duelist": "sword", "Professor Quill": "book", "Madame Vivi": "bag", "Borin the Smith": "hammer",
         "Luna the Keeper": "egg", "Tailor Sen": "scissors", "Archivist Ivo": "book", "Sage Orin": "orb", "Healer Ama": "potion",
         "Gatekeeper Zed": "staff", "Old Fisher": "rod", "Little Sol": "balloon", "Bard Elio": "lute", "Aria the Ranger": "bow",
         "Chef Momo": "bread", "Stargazer Neo": "staff", "Yuki": "orb", "Scout Finn": "lantern", "Rosa the Florist": "flower"}
ROLE_COL = dict(quest=(255, 210, 70), shop=(255, 130, 190), smith=(255, 150, 80), pets=(130, 230, 170), tailor=(200, 150, 255),
                archive=(130, 180, 255), sage=(180, 140, 255), healer=(110, 240, 200), tower=(190, 120, 255), guide=(100, 220, 255),
                talk=(220, 220, 235))


def npc_prop(sc, kind, x, y, t, face, col):
    hx, hy = x + face * 13, y - 20
    wood, gold = (130, 88, 54), (255, 205, 80)
    bob = math.sin(t / 18 + x * .1) * 1.5
    if kind == "lantern":
        D.circle(sc, (255, 225, 140), (hx, hy + 6), 7 + bob * .5, .5), D.rect(sc, gold, (hx - 3, hy + 2, 6, 8), radius=2)
        D.line(sc, wood, (hx, hy - 3), (hx, hy + 2), 1)
    elif kind == "banner":
        D.line(sc, wood, (hx, y - 2), (hx, y - 46), 2)
        D.polygon(sc, (200, 50, 70), [(hx, y - 45), (hx + face * 16, y - 42 + bob), (hx + face * 12, y - 36), (hx + face * 16, y - 31 - bob), (hx, y - 33)])
    elif kind == "staff":
        D.line(sc, wood, (hx, y - 2), (hx, y - 36), 2), D.circle(sc, col, (hx, y - 39 + bob), 4), D.circle(sc, (255, 255, 255), (hx - 1, y - 40 + bob), 1.3)
    elif kind == "bread":
        D.ellipse(sc, (176, 110, 50), (hx - 7, hy, 14, 8)), D.ellipse(sc, (236, 180, 100), (hx - 6, hy, 12, 5))
    elif kind == "orb":
        D.circle(sc, col, (hx + face * 3, hy - 6 + bob * 2), 5), D.circle(sc, (255, 255, 255), (hx + face * 3 - 1.5, hy - 7.5 + bob * 2), 1.6)
        D.circle(sc, col, (hx + face * 3, hy - 6 + bob * 2), 8, .5)
    elif kind == "sword":
        D.line(sc, (225, 235, 250), (hx, hy), (hx + face * 9, hy - 19), 2.5), D.line(sc, gold, (hx - 3, hy - 3), (hx + 5, hy + 1), 2)
    elif kind == "book":
        D.rect(sc, (150, 50, 60), (hx - 6, hy - 2, 12, 10), radius=1), D.rect(sc, (245, 238, 220), (hx - 4, hy, 9, 6))
        D.line(sc, wood, (hx, hy), (hx, hy + 6), .5)
    elif kind == "hammer":
        D.line(sc, wood, (hx, hy + 8), (hx + face * 6, hy - 9), 2), D.rect(sc, (140, 150, 170), (hx + face * 6 - 6, hy - 15, 12, 7), radius=2)
    elif kind == "bag":
        D.rect(sc, (220, 60, 120), (hx - 5, hy + 3, 11, 10), radius=3), D.arc(sc, gold, (hx - 3, hy - 2, 7, 10), 0, 3.14, 1)
    elif kind == "egg":
        D.ellipse(sc, (245, 240, 255), (hx - 5, hy - 2, 10, 13)), D.circle(sc, (130, 220, 170), (hx - 1, hy + 2), 1.8), D.circle(sc, (255, 150, 190), (hx + 2, hy + 6), 1.4)
    elif kind == "scissors":
        for s in (-1, 1):
            D.line(sc, (210, 220, 235), (hx - 4, hy + 4 + s * 3), (hx + 6, hy + 4 - s * 3), 1), D.circle(sc, gold, (hx - 5, hy + 4 + s * 3), 2, .7)
    elif kind == "potion":
        D.circle(sc, (235, 80, 110), (hx, hy + 6), 5), D.rect(sc, (220, 235, 255), (hx - 2, hy - 2, 4, 5)), D.rect(sc, wood, (hx - 2, hy - 4, 4, 2.5))
    elif kind == "rod":
        D.line(sc, wood, (hx, hy + 6), (hx + face * 18, hy - 20), 1), D.line(sc, (230, 240, 255), (hx + face * 18, hy - 20), (hx + face * 20, hy + 6 + bob * 3), .5)
        D.circle(sc, (255, 90, 90), (hx + face * 20, hy + 7 + bob * 3), 2)
    elif kind == "balloon":
        D.line(sc, (90, 90, 110), (hx, hy), (hx + bob * 2, y - 46), .5), D.ellipse(sc, (255, 90, 110), (hx + bob * 2 - 6, y - 60, 12, 15))
    elif kind == "lute":
        D.ellipse(sc, (190, 120, 60), (hx - 8, hy, 13, 11)), D.line(sc, wood, (hx, hy + 4), (hx + face * 9, hy - 9), 2.5), D.circle(sc, (60, 34, 24), (hx - 2, hy + 5), 2)
        k = (t * .6 + x) % 40
        D.circle(sc, gold, (hx + 8 + math.sin(k / 5) * 4, hy - 8 - k * .6), 1.8)
    elif kind == "bow":
        D.arc(sc, wood, (hx - 9, hy - 14, 14, 28), -1.4, 1.4, 2) if face > 0 else D.arc(sc, wood, (hx - 5, hy - 14, 14, 28), 1.74, 4.54, 2)
        D.line(sc, (235, 235, 245), (hx - face, hy - 13), (hx - face, hy + 13), .5)
    elif kind == "flower":
        D.line(sc, (60, 150, 80), (hx, hy + 8), (hx, hy - 4), 1)
        for i in range(5):
            D.circle(sc, (255, 130, 180), (hx + math.cos(i * 1.256) * 3.5, hy - 6 + math.sin(i * 1.256) * 3.5), 2.6)
        D.circle(sc, gold, (hx, hy - 6), 2)


def npc_dress(app, n, x, y, t, face):
    """وسیله‌ی دست، هاله‌ی پا و پلاک اسم"""
    name, role = n[0], n[4]
    col = ROLE_COL[role]
    sc = app.screen
    npc_prop(sc, PROPS.get(name, "orb"), x, y, t, face, col)
    for i in range(3):  # ذره‌های درخشان
        k = (t * .5 + i * 17 + x) % 44
        D.circle(sc, col, (x + math.sin(t / 20 + i * 2.1) * 13, y - k), max(.5, 1.6 - k / 34))
    width = app.fonts[14].size(name)[0] / SS + 10
    D.rect(sc, (20, 14, 40), (x - width / 2, y - 54, width, 11), radius=5)
    D.rect(sc, col, (x - width / 2, y - 54, width, 11), .7, radius=5)
    app.text(name, x, y - 48.5, 14, (255, 255, 255))


# ═════════════════ آپدیت ۵: تعادل، جلوه‌ها، اتاق گنج، نقشه‌ی جهان و برج تازه ═════════════════
PRICE.update({1: 1500, 2: 6000, 3: 20000})
RATES.update({5: 1, 4: 5, 3: 20, 2: 34, 1: 40})
NEW["astral"] = 300

# ───── متن‌ها یک بار ساخته و دوباره استفاده می‌شوند (سرعت) ─────
_text_cache = {}


def _text_fast(self, t, x, y, size=16, color=None, shadow=False):
    color = tuple(color or self.ink)
    key = (t, size, color, shadow)
    img = _text_cache.get(key)
    if img is None:
        if len(_text_cache) > 700:
            _text_cache.clear()
        img = self.fonts[size].render(t, True, color)
        if shadow:
            both = pygame.Surface((img.get_width() + SS, img.get_height() + SS), pygame.SRCALPHA)
            both.blit(self.fonts[size].render(t, True, (14, 8, 22)), (SS, SS))
            both.blit(img, (0, 0))
            img = both
        _text_cache[key] = img
    off = SS if shadow else 0
    self.screen.blit(img, (int(x * SS - (img.get_width() - off) / 2), int(y * SS - (img.get_height() - off) / 2)))


App.text = _text_fast

_glow_cache = {}


def glow(sc, color, x, y, r, a=90):
    """هاله‌ی نرم نورانی"""
    key = (tuple(color[:3]), int(r), a)
    s = _glow_cache.get(key)
    if s is None:
        if len(_glow_cache) > 300:
            _glow_cache.clear()
        R = max(2, int(r) * SS)
        s = pygame.Surface((R * 2, R * 2), pygame.SRCALPHA)
        for i in range(8):
            pygame.draw.circle(s, key[0] + (a // 8,), (R, R), R * (1 - i / 9))
            pygame.draw.circle(s, key[0] + (min(255, a * (i + 1) // 8),), (R, R), R * (1 - i / 9))
        _glow_cache[key] = s
    sc.blit(s, (int(x * SS) - s.get_width() // 2, int(y * SS) - s.get_height() // 2))


# ───── تعادل: برد و قدرت سلاح‌ها و اسکیل‌ها ─────
def gun_range(name):
    st, _, _, count, _, speed, _, special = GUNS[name]
    if count >= 4:
        return 125
    if special == "boom":
        return 260
    if speed >= 14:
        return 380
    return 190 + st * 14


_shoot5, _bolt5, _cast5, _ult5, _hit5, _dmg5 = (Game.shoot, SkillSystem.bolt, SkillSystem.cast,
                                              SkillSystem.cast_ultimate, SkillSystem.hit, Game.damage)


def _shoot_new(self, tx, ty):
    old = {id(b) for b in self.shots}
    _shoot5(self, tx, ty)
    name = S["gun"]
    for b in self.shots:
        if id(b) not in old and not b["foe"]:
            b["life"] = max(8, int(gun_range(name) / GUNS[name][5]))
            if GUNS[name][0] >= 4:
                b["dmg"] *= .8


def _bolt_new(self, x, y, a, v, dmg, elem, pct=.03, homing=False, life=75):
    _bolt5(self, x, y, a, v, dmg, elem, pct, homing, min(life, int((230 if homing else 170) / max(2, v))))


def _new_cast(self, kind, elem, power, target):
    self.cast_id, self.cast_ult = getattr(self, "cast_id", 0) + 1, False
    _cast5(self, kind, elem, power, target)


def _new_ult(self):
    self.cast_id, self.cast_ult = getattr(self, "cast_id", 0) + 1, True
    _ult5(self)


def _hit_new(self, e, dmg, elem, pct=0):
    _hit5(self, e, dmg * .5, elem, pct * .35)


def _damage_new(self, e, dmg, can_crit=True):
    dmg *= getattr(self, "tower_dmg", 1)
    if self.elem_now:  # ضربه‌ی اسکیل: هر اسکیل سقف آسیب دارد و مرحله را یک‌جا پاک نمی‌کند
        boss, ult = e.kind == "boss", getattr(self, "cast_ult", False)
        cap = e.maxhp * ((.14 if ult else .06) if boss else (.8 if ult else .45))
        if getattr(e, "cast_id", None) != getattr(self, "cast_id", 0):
            e.cast_id, e.taken = getattr(self, "cast_id", 0), 0
        dmg = min(dmg, cap - e.taken)
        if dmg <= 0:
            return
        e.taken += dmg
        can_crit = False
    _dmg5(self, e, dmg, can_crit)


SkillSystem.bolt, SkillSystem.cast, SkillSystem.cast_ultimate = _bolt_new, _new_cast, _new_ult
Game.shoot, Game.hit, Game.damage = _shoot_new, _hit_new, _damage_new


# ───── جلوه‌های دویدن، پرش، فرود، دش و ضربه ─────
def vfx_add(g, kind, x, y, color, life, vx=0.0, vy=0.0, size=2.0):
    if len(g.vfx) < 120:
        g.vfx.append([kind, x, y, color, life, life, vx, vy, size])


_upd5 = Game.update


def _update_vfx(self, keys, mouse, firing):
    if not hasattr(self, "vfx"):
        self.vfx, self.squash = [], 0
    p = self.p
    ground, fall, x0, swing, nums = p.ground, p.vy, p.x, self.swing, len(self.nums)
    _upd5(self, keys, mouse, firing)
    for f in self.vfx:
        f[1] += f[6]
        f[2] += f[7]
        f[4] -= 1
    self.vfx = [f for f in self.vfx if f[4] > 0]
    if self.state != "play" or self.room is not None:
        return
    fx, fy = p.x + 5, p.y + p.h
    if ground and not p.ground and p.vy < -3:
        vfx_add(self, "ring", fx, fy, (225, 245, 255), 14, size=18)
        for i in range(8):
            vfx_add(self, "dust", fx, fy, (220, 214, 200), 18, (i - 3.5) * .45, .5, 3)
    elif not ground and p.ground and fall > 2.5:
        self.squash = 8
        vfx_add(self, "ring", fx, fy, (255, 240, 200), 16, size=26)
        for i in range(12):
            vfx_add(self, "dust", fx, fy, (200, 188, 168), 22, (i - 5.5) * .4, -random.random() * .9, 3.4)
    if p.ground and abs(p.x - x0) > 1.2 and self.tick % 4 == 0:
        vfx_add(self, "dust", fx - self.face * 7, fy - 1, (214, 204, 184), 20, -self.face * .5, -.35, 2.8)
    if abs(p.x - x0) > 2.4 and self.tick % 3 == 0:
        vfx_add(self, "wind", fx - self.face * 14, p.y + random.randint(0, 16), (230, 245, 255), 10, -self.face * 2.5, 0, 14)
    if getattr(self, "dash", 0) > 0:
        for _ in range(3):
            vfx_add(self, "spark", fx, p.y + random.randint(0, 18), (110, 230, 255), 16, -self.face * random.uniform(1, 3), random.uniform(-.5, .5), 2)
    if self.flash >= 4 and not getattr(self, "flashed", False):
        col = GUNS[S["gun"]][6]
        a = math.atan2(mouse[1] - (p.y + 9), mouse[0] + self.cam - fx)
        vfx_add(self, "muzzle", fx + math.cos(a) * 17, p.y + 9 + math.sin(a) * 17, col, 6, size=a)
        for _ in range(5):
            b = a + random.uniform(-.5, .5)
            v = random.uniform(1.5, 4)
            vfx_add(self, "spark", fx + math.cos(a) * 16, p.y + 9 + math.sin(a) * 16, col, 11, math.cos(b) * v, math.sin(b) * v, 1.6)
    self.flashed = self.flash >= 4
    if self.swing > swing:
        a = math.atan2(mouse[1] - (p.y + 9), mouse[0] + self.cam - fx)
        vfx_add(self, "slash", fx, p.y + 9, GUNS[S["gun"]][6], 12, size=a)
    for n in self.nums[nums:nums + 6]:
        for i in range(6):
            a = i * 1.05 + random.random()
            vfx_add(self, "spark", n[0], n[1] + 20, (255, 240, 180), 13, math.cos(a) * 2.4, math.sin(a) * 2.4, 1.8)


Game.update = _update_vfx


def draw_vfx(app, g):
    sc, cam, p = app.screen, g.cam, g.p
    for b in g.shots:  # دنباله‌ی نورانی گلوله‌ها
        if not b["foe"]:
            x, y, c = b["x"] - cam, b["y"], b["color"]
            D.line(sc, shade(c, .75), (x - b["vx"] * 2.6, y - b["vy"] * 2.6), (x, y), 2.4)
            D.line(sc, shade(c, 1.6), (x - b["vx"] * 1.2, y - b["vy"] * 1.2), (x, y), 1.2)
            glow(sc, c, x, y, 7, 110)
        else:
            glow(sc, b["color"], b["x"] - cam, b["y"], 8, 90)
    for kind, x, y, col, life, full, vx, vy, size in getattr(g, "vfx", ()):
        k, x = life / full, x - cam
        if kind == "dust":
            D.circle(sc, mix(col, (255, 255, 255), k * .3), (x, y), size * (.4 + (1 - k)) * max(.35, k) + .6)
        elif kind == "ring":
            r = size * (1 - k) + 4
            D.ellipse(sc, col, (x - r, y - r * .28, r * 2, r * .56), max(.6, 2.4 * k))
        elif kind == "spark":
            D.line(sc, col, (x, y), (x - vx * 3 * k, y - vy * 3 * k), max(.6, size * k))
        elif kind == "wind":
            D.line(sc, col, (x, y), (x - (1 if vx > 0 else -1) * size * k, y), .7)
        elif kind == "muzzle":
            glow(sc, col, x, y, 18, 170)
            pts = [(x + math.cos(size + i * .785) * (13 if not i else 7 if i % 2 == 0 else 2.5) * k,
                    y + math.sin(size + i * .785) * (13 if not i else 7 if i % 2 == 0 else 2.5) * k) for i in range(8)]
            D.polygon(sc, (255, 250, 220), pts)
        elif kind == "slash":
            sweep = (1 - k) * 2.4 - 1.2
            reach = GUNS[S["gun"]][5] + 6
            for j, (c, r) in enumerate(((shade(col, .7), 1.0), (col, .86), ((255, 255, 255), .74))):
                arc = [(x + math.cos(size + sweep - i * .11) * reach * r, y + math.sin(size + sweep - i * .11) * reach * r) for i in range(12)]
                D.lines(sc, c, False, arc, max(1, (6 - j * 2) * k + .5))
    if getattr(g, "squash", 0) > 0:
        g.squash -= 1
    if not p.ground:  # سایه‌ی زیر پا هنگام پرش
        D.ellipse(sc, (30, 24, 40), (p.x - cam - 3, GROUND - 2, 16, 4)) if not g.pits else None


_draw5 = App.draw_game


def _draw_vfx_game(self):
    _draw5(self)
    g = self.game
    if g.room is None:
        draw_vfx(self, g)


App.draw_game = _draw_vfx_game


# ───────────── اتاق گنج ─────────────
def _open_chest_new(g):
    coins, astral = 90 + g.n * 2, 20 + g.n // 10
    S["coins"] += coins
    S["astral"] += astral
    S["cores"][0] += 1
    loot = [("coin", f"+{coins} coins"), ("astral", f"+{astral} Astralite"), ("core", f"+1 {CORES[0][0]}")]
    roll = random.random()
    left = [i for i in ACCESSORIES if i not in S["acc_owned"]]
    pets = [i for i in PETS if i not in S["pets"]]
    if roll < .07 and left:
        it = random.choice(left)
        S["acc_owned"].append(it)
        loot.append(("new", it))
    elif roll < .09 and pets:
        it = random.choice(pets)
        S["pets"].append(it)
        loot.append(("new", it))
    g.room["loot"], g.room["opened_at"] = loot, g.room["t"]
    bump("chests")
    save()


_open_chest = _open_chest_new
_vault_bg = {}


def vault_background():
    key = (W, H)
    if key not in _vault_bg:
        s = pygame.Surface((W * SS, H * SS))
        rng = random.Random(41)
        for y in range(0, H, 3):
            D.rect(s, mix((12, 8, 34), (58, 30, 78), y / H), (0, y, W, 3))
        for layer, col in enumerate(((36, 24, 62), (50, 34, 76), (68, 46, 92))):
            for row in range(0, int(GROUND), 17):
                for x in range(-30 + (row // 17 % 2) * 19, W, 39):
                    if rng.random() < (.16, .2, .3)[layer] * (row / GROUND + .35):
                        D.rect(s, shade(col, rng.uniform(.85, 1.15)), (x, row, 37, 15), radius=4)
                        D.line(s, shade(col, 1.45), (x + 4, row + 1), (x + 32, row + 1), .5)
        cx = W / 2
        for r, c in ((112, (90, 62, 120)), (100, (28, 16, 56)), (86, (44, 24, 84)), (60, (66, 34, 110))):
            D.circle(s, c, (cx + 40, 130), r)
        for i in range(16):
            a = i * math.tau / 16
            D.circle(s, (176, 140, 220), (cx + 40 + math.cos(a) * 106, 130 + math.sin(a) * 106), 3)
        for x in (cx - 205, cx - 108, cx + 188):
            D.rect(s, (86, 66, 112), (x - 13, 20, 26, GROUND - 20))
            D.rect(s, (130, 106, 160), (x - 8, 20, 4, GROUND - 20))
            for y in (20, 34, GROUND - 24, GROUND - 10):
                D.rect(s, (156, 128, 184), (x - 19, y, 38, 9), radius=2)
        for i in range(int(W / 7)):  # استالاکتیت‌ها
            x, h = i * 7 + rng.randint(-3, 3), rng.randint(6, 34)
            D.polygon(s, (22, 14, 42), [(x - 5, 0), (x + 6, 0), (x, h)])
        for y in range(int(GROUND), H, 9):
            for x in range(-20 + (y % 2) * 14, W, 31):
                D.rect(s, shade((78, 58, 96), rng.uniform(.75, 1.05) - (y - GROUND) / 130), (x, y, 30, 8), radius=1)
        D.rect(s, (170, 140, 210), (0, GROUND, W, 2))
        for _ in range(170):  # تپه‌های سکه
            side = rng.choice((cx + 165, cx - 40, cx + 130))
            x = side + rng.gauss(0, 17)
            y = GROUND - rng.random() * max(1, 17 - abs(x - side) * .6)
            D.ellipse(s, (170, 110, 20), (x - 4, y - 1, 8, 5))
            D.ellipse(s, rng.choice(((255, 204, 60), (255, 226, 110), (236, 176, 40))), (x - 4, y - 2, 8, 4))
        _vault_bg.clear()
        _vault_bg[key] = s
    return _vault_bg[key]


def crystal(sc, x, y, h, col, t):
    glow(sc, col, x, y - h * .5, h * 1.1, 55 + int(25 * math.sin(t / 22 + x)))
    for dx, k, lean in ((-h * .32, .6, -5), (h * .34, .7, 6), (0, 1, 1)):
        w, hh = h * .22 * k + 2, h * k
        D.polygon(sc, shade(col, .6), [(x + dx - w, y), (x + dx - w + lean * .7, y - hh * .7), (x + dx + lean, y - hh), (x + dx + w, y)])
        D.polygon(sc, col, [(x + dx - w * .2, y), (x + dx + lean, y - hh), (x + dx + w, y - hh * .62), (x + dx + w, y)])
        D.line(sc, (255, 255, 255), (x + dx + lean, y - hh), (x + dx, y - hh * .35), .7)


def draw_room_new(app, g):
    sc, r = app.screen, g.room
    t = r["t"]
    o = (W - 480) / 2  # مختصات منطق اتاق 480 تایی است و وسط صفحه قرار می‌گیرد
    sc.blit(vault_background(), (0, 0))
    for i in range(3):  # پرتوهای نور
        x = o + 250 + i * 46 + math.sin(t / 60 + i) * 14
        s = pygame.Surface((80 * SS, int(GROUND) * SS), pygame.SRCALPHA)
        pygame.draw.polygon(s, (190, 160, 255, 20 + int(9 * math.sin(t / 30 + i * 2))), [(34 * SS, 0), (44 * SS, 0), (78 * SS, GROUND * SS), (6 * SS, GROUND * SS)])
        sc.blit(s, (int((x - 40) * SS), 0))
    for x, h, col in ((74, 34, ROOM_PAL[RP[0]][3]), (176, 20, ROOM_PAL[RP[0]][4]), (392, 26, ROOM_PAL[RP[0]][3]), (458, 46, ROOM_PAL[RP[0]][4])):
        crystal(sc, o + x, GROUND, h, col, t)
    for x in (132, 400):  # مشعل آبی
        x += o
        D.rect(sc, (60, 48, 80), (x - 3, 112, 6, 22), radius=1), D.rect(sc, (220, 176, 70), (x - 6, 108, 12, 5), radius=2)
        glow(sc, ROOM_PAL[RP[0]][4], x, 98, 34, 100)
        for i, c in enumerate((shade(ROOM_PAL[RP[0]][4], .8), ROOM_PAL[RP[0]][4], (255, 250, 235))):
            D.ellipse(sc, c, (x - 7 + i * 2 + math.sin(t / 5 + i + x) * 1.5, 88 + i * 5 - math.sin(t / 7 + x) * 2, 14 - i * 4, 22 - i * 6))
        for i in range(5):
            k = (t + i * 13) % 50
            D.circle(sc, (150, 220, 255), (x + math.sin(k / 8 + i) * 8, 90 - k), max(.5, 1.8 - k / 30))
    # در خروج
    glow(sc, (120, 255, 200), o + 42, GROUND - 26, 40, 80)
    D.rect(sc, (150, 128, 186), (o + 20, GROUND - 60, 44, 60), radius=18)
    D.rect(sc, (24, 44, 56), (o + 25, GROUND - 54, 34, 54), radius=15)
    for i in range(5):
        a = t / 25 + i * 1.256
        D.ellipse(sc, (90, 240, 190), (o + 42 - 13 + math.cos(a) * 3, GROUND - 42 + i * 7 + math.sin(a) * 3, 26, 8), .8)
    app.text("EXIT", o + 42, GROUND - 68, 14, (170, 255, 220), True)
    # حلقه‌ی جادویی زیر صندوق
    cx, opened = o + 300, r["open"]
    for i in range(3):
        rr = 46 + i * 10 + math.sin(t / 20 + i) * 3
        D.ellipse(sc, ((255, 214, 90), (190, 130, 255), (100, 200, 255))[i], (cx - rr, GROUND - rr * .16, rr * 2, rr * .32), .8)
    for i in range(10):
        a = t / 50 + i * .628
        D.circle(sc, (255, 236, 170), (cx + math.cos(a) * 58, GROUND + math.sin(a) * 9), 1.6)
    age = t - r.get("opened_at", t - 200) if opened else 0
    shake = math.sin(t * 1.7) * 1.5 if not opened and t % 90 < 18 else 0
    bx, by = cx + shake, GROUND - 4
    glow(sc, (255, 200, 80), cx, by - 22, 60 if opened else 38 + math.sin(t / 15) * 5, 130 if opened else 70)
    if opened:  # ستون نور و پرتوهای چرخان
        for i in range(10):
            a = math.pi + (i + .5) / 10 * math.pi + math.sin(t / 40) * .12
            D.polygon(sc, (255, 224, 140) if i % 2 else (255, 244, 205),
                      [(cx, by - 26), (cx + math.cos(a - .025) * min(120, age * 6), by - 26 + math.sin(a - .025) * min(100, age * 5)),
                       (cx + math.cos(a + .025) * min(120, age * 6), by - 26 + math.sin(a + .025) * min(100, age * 5))])
    D.rect(sc, (90, 44, 30), (bx - 28, by - 28, 56, 32), radius=4)
    D.rect(sc, (150, 78, 42), (bx - 26, by - 26, 52, 28), radius=3)
    for dx in (-20, -7, 6, 19):
        D.line(sc, (116, 56, 34), (bx + dx, by - 25), (bx + dx, by + 1), 1)
    for dx in (-26, 20):
        D.rect(sc, (246, 190, 60), (bx + dx, by - 27, 6, 30), radius=1)
    lift = min(20, age * 2.5) if opened else 0
    if opened:
        D.ellipse(sc, (255, 232, 130), (bx - 24, by - 32, 48, 11))
    D.rect(sc, (106, 52, 34), (bx - 29, by - 42 - lift, 58, 15), radius=7)
    D.rect(sc, (176, 94, 50), (bx - 26, by - 40 - lift, 52, 9), radius=5)
    D.rect(sc, (246, 190, 60), (bx - 29, by - 31 - lift, 58, 4), radius=1)
    if not opened:
        D.rect(sc, (255, 214, 80), (bx - 6, by - 30, 12, 13), radius=3), D.circle(sc, (80, 40, 20), (bx, by - 24), 2)
        if abs(r["x"] - 300) < 48:
            app.text("OPEN!", cx, by - 58 + math.sin(t / 8) * 3, 22, (255, 232, 130), True)
    else:
        for i in range(46):  # فوران سکه
            k = age - i * 1.3
            if 0 < k < 70:
                vx, vy = math.sin(i * 12.9) * 2.6, -4.2 - (i % 5) * .45
                x, y = cx + vx * k, by - 30 + vy * k + .13 * k * k
                if y < GROUND:
                    w = abs(math.cos(k / 4 + i)) * 7 + 1
                    D.ellipse(sc, (255, 196, 50), (x - w / 2, y - 3.5, w, 7)), D.ellipse(sc, (255, 240, 150), (x - w / 4, y - 2, w / 2, 3))
        for i, (kind, label) in enumerate(r["loot"]):  # کارت‌های جایزه یکی‌یکی بالا می‌آیند
            k = max(0, min(1, (age - 14 - i * 14) / 18))
            if k <= 0:
                continue
            n = len(r["loot"])
            x = o + 240 + (i - (n - 1) / 2) * 104
            y = 54 + (1 - k) ** 2 * 120 + math.sin(t / 18 + i) * 2
            col = dict(coin=(255, 206, 70), astral=(130, 200, 255), core=(200, 140, 255), new=(255, 120, 190))[kind]
            glow(sc, col, x, y, 46, 70)
            D.rect(sc, (30, 18, 54), (x - 48, y - 25, 96, 50), radius=9), D.rect(sc, col, (x - 48, y - 25, 96, 50), 1.6, radius=9)
            if kind == "coin":
                D.circle(sc, col, (x, y - 8), 10), D.circle(sc, (190, 130, 20), (x, y - 8), 7, 1.2)
            else:
                D.polygon(sc, col, [(x, y - 21), (x + 9, y - 8), (x, y + 4), (x - 9, y - 8)])
                D.polygon(sc, shade(col, 1.6), [(x, y - 21), (x + 3, y - 8), (x, y - 2), (x - 3, y - 8)])
            app.text(label, x, y + 15, 14, (255, 255, 255), True)
    for i in range(36):  # ذرات معلق
        x = (i * 97 + t * (.15 + i % 3 * .1)) % W
        y = (i * 53 - t * (.2 + i % 4 * .08)) % GROUND
        D.circle(sc, (255, 230, 170) if i % 3 else (170, 200, 255), (x, y), .5 + (math.sin(t / 12 + i) > .5) * .7)
    moving = abs(PAD["joy"][0]) > .3
    face = -1 if PAD["joy"][0] < -.3 else 1 if PAD["joy"][0] > .3 else r.get("face", 1)
    r["face"] = face
    D.ellipse(sc, (30, 18, 46), (o + r["x"] - 12, GROUND - 3, 24, 6))
    app.hero(o + r["x"], GROUND, S["skin"], .9, t / 5 if moving else None, face)
    app.text("TREASURE VAULT", W / 2, 16, 22, (255, 224, 130), True)


draw_room = draw_room_new


# ───────────── برج بی‌پایان تازه (با همان موتور مرحله‌ها) ─────────────
TOWER_PAL = (((24, 16, 60), (96, 56, 140), (150, 110, 230)), ((10, 30, 56), (40, 100, 130), (90, 220, 230)),
             ((46, 10, 30), (130, 44, 60), (255, 130, 90)), ((12, 40, 30), (50, 110, 80), (140, 240, 150)),
             ((48, 30, 8), (150, 104, 40), (255, 214, 100)))
BLESSINGS = (("Power", "+12% damage", (255, 110, 90)), ("Vitality", "+20% max HP", (110, 230, 140)),
             ("Recovery", "Heal 60% HP", (255, 150, 200)), ("Swiftness", "+8% move speed", (110, 220, 255)),
             ("Alchemy", "+1 healing flask", (200, 150, 255)), ("Focus", "Skills ready now", (255, 210, 90)))
THEME_BG["Tower"] = ((96, 56, 140), "tower")
THEME_OUTFIT["Tower"] = THEME_OUTFIT["Cave"]


class TowerRun(Game):
    def __init__(self, floor):
        Game.__init__(self, max(1, min(LEVELS - 9, floor * 3 - 2)))
        self.floor, self.width = floor, 820
        self.plats = [pygame.Rect(0, GROUND, self.width, 40)] + [pygame.Rect(x, y, w, 8) for x, y, w in (
            (90, 188, 100), (630, 188, 100), (250, 146, 90), (480, 146, 90), (362, 190, 96))]
        self.enemies, self.spikes, self.saws, self.movers, self.pads = [], [], [], [], []
        self.axes, self.jets, self.pits, self.door = [], [], [], None
        self.talked = {"intro", "boss"}
        self.tower_dmg, self.tower_spd, self.title = 1, 0, ""
        self.p.x = self.width / 2
        self.begin_floor()

    def begin_floor(self):
        fl = self.floor
        self.n = max(1, min(LEVELS - 9, fl * 3 - 2))
        pal = TOWER_PAL[(fl - 1) // 5 % len(TOWER_PAL)]
        self.theme = ("Tower", pal[0], shade(pal[1], .5), pal[2], "")
        THEME_BG["Tower"] = (pal[1], "tower")
        pool = [k for k in list(ENEMIES)[:-1] if k not in EXTRA][:min(15, 3 + fl)] + EXTRA[:min(len(EXTRA), fl * 2)]
        self.queue = [random.choice(pool) for _ in range(min(30, 6 + fl * 2))]
        if fl % 5 == 0:
            self.queue.append("boss")
        self.portals, self.shots, self.drops, self.effects, self.fx2 = [], [], [], [], []
        self.state, self.choices, self.intro_t = "play", [], 110
        self.banner = [f"FLOOR {fl}" + ("  -  GUARDIAN" if fl % 5 == 0 else ""), 110]

    def update(self, keys, mouse, firing):
        if self.state != "play":
            return
        self.intro_t -= 1
        if self.intro_t < 50 and self.queue and self.tick % 30 == 0 and len(self.enemies) + len(self.portals) < min(9, 4 + self.floor // 3):
            x = random.choice([v for v in range(50, self.width - 60, 60) if abs(v - self.p.x) > 110])
            self.portals.append([x, 45, self.queue.pop(0)])
        for q in self.portals[:]:
            q[1] -= 1
            if q[1] <= 0:
                self.portals.remove(q)
                self.add(q[2], q[0])
                self.burst(q[0] + 8, GROUND - 30, self.theme[3], 16)
        x0 = self.p.x
        self.dying = 10  # پایان طبقه را خود برج تعیین می‌کند، نه منطق مرحله
        Game.update(self, keys, mouse, firing)
        self.dying = 0
        self.p.x = max(0, min(self.width - self.p.w, self.p.x + (self.p.x - x0) * self.tower_spd))
        self.title = f"Endless Tower  F{self.floor}   Enemies {len(self.enemies) + len(self.queue) + len(self.portals)}"
        if self.state == "play" and not self.queue and not self.portals and not self.enemies:
            self.clear_floor()

    def clear_floor(self):
        fl = self.floor
        self.state = "clear"
        self.reward = dict(coins=60 + fl * 12, astral=8 + fl * 2, cores=1 if fl % 3 == 0 else 0, seals=1 if fl % 10 == 0 else 0)
        give(self.reward)
        S["tower_best"] = max(S["tower_best"], fl)
        self.choices = random.sample(range(len(BLESSINGS)), 3)
        save()

    def bless(self, i):
        name = BLESSINGS[i][0]
        if name == "Power":
            self.tower_dmg *= 1.12
        elif name == "Vitality":
            self.maxhp *= 1.2
            self.hp += self.maxhp / 6
        elif name == "Recovery":
            self.hp = min(self.maxhp, self.hp + self.maxhp * .6)
        elif name == "Swiftness":
            self.tower_spd += .08
        elif name == "Alchemy":
            S["potions"] = min(5, S["potions"] + 1)
        else:
            self.cool, self.stam = [0, 0, 0], 100
        self.floor += 1
        self.hp = min(self.maxhp, self.hp + self.maxhp * .15)
        self.begin_floor()


def tower_background(s, th, t, cam):
    name, top, soil, accent, _ = th
    mid = THEME_BG["Tower"][0]
    s.blit(sky(top, mid), (0, 0))
    for i in range(int(W / 130) + 4):  # پنجره‌های قوسی بزرگ
        x = i * 150 - cam * .2 % 150 - 40
        D.rect(s, shade(mid, 1.35), (x - 30, 40, 60, 150), radius=30)
        D.rect(s, shade(top, .8), (x - 25, 45, 50, 145), radius=25)
        D.circle(s, (240, 238, 255), (x + 7, 78), 12), D.circle(s, shade(top, .8), (x + 13, 74), 11)
        for j in range(6):
            D.rect(s, (255, 255, 255), (x - 20 + (j * 37 + i * 11) % 40, 60 + (j * 29) % 90, 1, 1))
        D.line(s, shade(mid, 1.35), (x, 45), (x, 190), 2), D.line(s, shade(mid, 1.35), (x - 25, 110), (x + 25, 110), 2)
    for i in range(int(W / 150) + 4):
        x = i * 190 - cam * .45 % 190 - 20
        D.rect(s, shade(soil, .9), (x - 14, 0, 28, GROUND))
        D.rect(s, shade(soil, 1.4), (x - 9, 0, 4, GROUND))
        for y in (8, 196, 216):
            D.rect(s, shade(soil, 1.7), (x - 20, y, 40, 8), radius=2)
        D.line(s, shade(soil, 2), (x + 45, 0), (x + 45, 52 + math.sin(t / 30 + i) * 3), 1)
        glow(s, accent, x + 45, 60, 22, 100)
        D.polygon(s, accent, [(x + 45, 50), (x + 51, 60), (x + 45, 72), (x + 39, 60)])
        glow(s, (255, 150, 60), x, 150, 26, 90)
        for k, c in enumerate(((255, 110, 40), (255, 180, 60), (255, 240, 170))):
            D.ellipse(s, c, (x - 6 + k * 2 + math.sin(t / 5 + k + i), 141 + k * 4, 12 - k * 4, 18 - k * 5))
    for i in range(30):
        D.circle(s, shade(accent, 1.3), ((i * 131 - cam * .7) % W, (i * 71 - t * (.3 + i % 3 * .2)) % GROUND), .6 + i % 3 * .3)


_scene5 = draw_scene


def draw_scene(s, th, t, cam):
    if th[0] == "Tower":
        return tower_background(s, th, t, cam)
    _scene5(s, th, t, cam)


def draw_portals(app, g):
    sc, col = app.screen, g.theme[3]
    for x, left, kind in g.portals:
        k = 1 - left / 45
        cx = x - g.cam + 8
        glow(sc, col, cx, GROUND - 22, 34 * k + 6, 130)
        for i in range(3):
            w, h = (26 - i * 7) * k + 2, (44 - i * 10) * k + 2
            D.ellipse(sc, shade(col, 1 + i * .3), (cx - w / 2 + math.sin(left / 3 + i) * 2, GROUND - 22 - h / 2, w, h), 1.6)


_draw6 = App.draw_game


def _draw_tower_game(self):
    _draw6(self)
    if isinstance(self.game, TowerRun):
        draw_portals(self, self.game)


App.draw_game = _draw_tower_game
_go6, _start6 = App.go, App.start


def _go_new(self, scene):
    if scene == "tower":
        floor = max(1, S["tower_best"] // 5 * 5 + 1)
        self.game = TowerRun(floor)
        self.scene, self.paused, self.buffer, self.trans = "play", False, 0, 14
        return
    if scene == "map":
        self.map_sel, self.map_cam = None, None
    _go6(self, scene)


App.go = _go_new


def tower_overlay(app, g):
    """پایان طبقه: انتخاب برکت؛ یا پایان صعود"""
    with centered(app):
        sc, t = app.screen, app.t
        if g.state == "clear":
            app.panel(20, 34, 440, 204, alpha=238)
            app.text(f"FLOOR {g.floor} CLEARED", 240, 54, 40, GOLD)
            app.text(reward_text(g.reward), 240, 76, 16, (255, 255, 255))
            app.text("Choose a blessing", 240, 93, 16, (190, 210, 255))
            for j, i in enumerate(g.choices):
                name, desc, col = BLESSINGS[i]
                x = 100 + j * 140
                y = 142 + math.sin(t / 18 + j * 2) * 2
                glow(sc, col, x, y - 8, 55, 70)
                D.rect(sc, (28, 18, 52), (x - 62, y - 40, 124, 92), radius=10)
                D.rect(sc, col, (x - 62, y - 40, 124, 92), 1.5, radius=10)
                D.polygon(sc, col, [(x, y - 33), (x + 12, y - 18), (x, y - 3), (x - 12, y - 18)])
                D.circle(sc, (255, 255, 255), (x - 2, y - 21), 2.5)
                app.text(desc, x, y + 11, 14, (225, 225, 240))
                if app.button(name, x, y + 36, 100, color=col, h=22):
                    g.bless(i)
                    return
            if app.button("Leave tower", 240, 222, 110, h=18):
                app.go(app.back_to())
        else:
            app.panel(110, 70, 260, 130, alpha=240)
            app.text("YOU FELL", 240, 92, 40, (255, 90, 90))
            app.text(f"Reached floor {g.floor}   Best cleared: {S['tower_best']}", 240, 124, 16)
            if app.button("Try again", 185, 170, 100, h=24):
                app.go("tower")
            if app.button("Leave", 305, 170, 90, h=24):
                app.go(app.back_to())


def tower_pause(app, g):
    with centered(app):
        app.panel(130, 60, 220, 150, alpha=245)
        app.text("PAUSED", 240, 84, 40)
        app.text(f"Endless Tower - floor {g.floor}", 240, 108)
        if app.button("Resume", 240, 136, 150):
            app.paused = False
        if app.button("Restart climb", 240, 161, 150):
            app.go("tower")
        if app.button("Leave tower", 240, 186, 150):
            app.paused = False
            save()
            app.go(app.back_to())


# ───────────── لومینا با جزئیات بیشتر ─────────────
def _town_ground_new():
    s = pygame.Surface((TW * SS, TH * SS))
    rng = random.Random(8)
    for y in range(0, TH, 8):
        for x in range(0, TW, 8):
            v = math.sin(x / 71 + math.sin(y / 53) * 2) + math.sin(y / 37 - x / 119)
            D.rect(s, shade((92, 166, 84), 1 + v * .07 + rng.uniform(-.04, .04)), (x, y, 8, 8))
    for _ in range(9000):
        x, y = rng.randrange(TW), rng.randrange(TH)
        c = rng.choice(((66, 132, 66), (140, 206, 104), (80, 150, 74), (168, 222, 120)))
        D.line(s, c, (x, y), (x + rng.choice((-1.5, 0, 1.5)), y - rng.randint(2, 5)), .5)
    paths = [(0, 390, TW, 46), (560, 0, 50, TH), (140, 240, 860, 30), (140, 540, 260, 26), (380, 700, 340, 28), (1020, 420, 34, 220), (1020, 620, 130, 30)]
    for r in paths:
        D.rect(s, (110, 96, 92), (r[0] - 4, r[1] - 4, r[2] + 8, r[3] + 8), radius=8)
    for r in paths:
        D.rect(s, (150, 136, 122), r)
        for row, y in enumerate(range(r[1], r[1] + r[3] - 3, 7)):
            for x in range(r[0] + (row % 2) * 5, r[0] + r[2] - 4, 11):
                c = shade(rng.choice(((214, 198, 174), (198, 180, 164), (226, 212, 186), (188, 176, 170))), rng.uniform(.93, 1.06))
                D.rect(s, c, (x, y, 9.5, 5.5), radius=2)
                D.line(s, shade(c, 1.3), (x + 1.5, y + .5), (x + 7, y + .5), .5)
    px, py = 585, 412
    D.circle(s, (100, 86, 90), (px, py), 118), D.circle(s, (188, 172, 160), (px, py), 113)
    for ring in range(6):
        rr, n = 108 - ring * 17, 40 - ring * 5
        for i in range(n):
            a0, a1 = i / n * math.tau + ring * .2, (i + .86) / n * math.tau + ring * .2
            c = shade(((232, 216, 190), (176, 154, 184), (214, 190, 150))[(ring + i // 2) % 3], rng.uniform(.93, 1.07))
            D.polygon(s, c, [(px + math.cos(a) * d, py + math.sin(a) * d) for a, d in ((a0, rr), (a1, rr), (a1, rr - 14), (a0, rr - 14))])
    for i in range(8):
        a = i * math.tau / 8
        D.polygon(s, (255, 204, 90), [(px + math.cos(a) * 70, py + math.sin(a) * 70), (px + math.cos(a - .14) * 46, py + math.sin(a - .14) * 46), (px + math.cos(a + .14) * 46, py + math.sin(a + .14) * 46)])
    D.rect(s, (214, 196, 150), (922, 0, 84, TH))
    D.rect(s, (38, 108, 176), (932, 0, 64, TH))
    D.rect(s, (62, 146, 212), (938, 0, 52, TH))
    D.rect(s, (90, 176, 232), (950, 0, 28, TH))
    for _ in range(420):
        x, y = rng.choice((rng.randrange(922, 933), rng.randrange(995, 1006))), rng.randrange(TH)
        D.circle(s, rng.choice(((150, 150, 160), (184, 176, 166), (120, 116, 130))), (x, y), rng.uniform(1.2, 3.4))
    for _ in range(520):  # گل‌ها و بوته‌ها
        x, y = rng.randrange(TW), rng.randrange(TH)
        if 915 < x < 1012 or (470 < x < 700 and 300 < y < 530) or any(r[0] - 8 < x < r[0] + r[2] + 8 and r[1] - 8 < y < r[1] + r[3] + 8 for r in paths):
            continue
        c = rng.choice(((255, 120, 160), (255, 224, 80), (245, 248, 255), (176, 130, 255), (255, 110, 80), (90, 220, 255)))
        for _ in range(rng.randint(1, 4)):
            fx, fy = x + rng.randint(-9, 9), y + rng.randint(-6, 6)
            D.circle(s, (52, 120, 60), (fx, fy + 2), 3)
            for k in range(5):
                D.circle(s, c, (fx + math.cos(k * 1.256) * 2, fy + math.sin(k * 1.256) * 2), 1.5)
            D.circle(s, (255, 190, 40), (fx, fy), 1)
    return s


_town_ground = _town_ground_new


def _house_new(app, h, cx, cy, t):
    x, y, w, wh, wall, roof, sign = h
    sc = app.screen
    x, y = x - cx, y - cy
    D.ellipse(sc, (62, 108, 64), (x - w / 2 - 14, y - 10, w + 30, 22))
    D.rect(sc, shade(wall, .55), (x - w / 2 - 2, y - wh - 2, w + 4, wh + 2), radius=3)
    D.rect(sc, wall, (x - w / 2, y - wh, w, wh), radius=2)
    D.rect(sc, shade(wall, 1.3), (x - w / 2, y - wh, w * .14, wh))
    D.rect(sc, shade(wall, .84), (x + w * .34, y - wh, w * .16, wh))
    for i in range(int(wh // 8)):
        D.line(sc, shade(wall, .86), (x - w / 2, y - i * 8 - 9), (x + w / 2, y - i * 8 - 9), .5)
    for dx in (-w / 2, -16, 13, w / 2 - 4):
        D.rect(sc, (122, 80, 56), (x + dx, y - wh, 4, wh))
    for i in range(int(w // 11)):
        D.rect(sc, shade((140, 130, 140), .8 + (i * 7 % 3) * .15), (x - w / 2 + i * 11, y - 8, 10, 8), radius=2)
    top = y - wh - 46
    D.rect(sc, (130, 80, 76), (x + w * .22, top + 2, 14, 28)), D.rect(sc, (90, 58, 60), (x + w * .22 - 2, top, 18, 5))
    for i in range(5):
        k = (t * .4 + i * 10) % 50
        D.circle(sc, mix((250, 250, 255), (150, 160, 200), k / 50), (x + w * .22 + 7 + math.sin((t + i * 20) / 25) * 6 + k * .2, top - k), 2.5 + k / 11, 1)
    D.polygon(sc, shade(roof, .55), [(x - w / 2 - 16, y - wh + 7), (x - w * .29, top - 3), (x + w * .29, top - 3), (x + w / 2 + 16, y - wh + 7)])
    rows = 6
    for i in range(rows):
        k0, k1 = i / rows, (i + 1) / rows
        half = w * .28 + (w * .22 + 13) * k1
        ry = top + (y - wh + 4 - top) * k0
        rh = (y - wh + 4 - top) / rows
        n = max(3, int(half * 2 // 11))
        for j in range(n):
            tx = x - half + j * half * 2 / n
            D.rect(sc, shade(roof, 1.25 - i * .09 + ((i + j) % 2) * .1), (tx, ry, half * 2 / n - .8, rh + 1.5), radius=3)
    D.rect(sc, shade(roof, 1.5), (x - w * .29, top - 4, w * .58, 4), radius=2)
    D.rect(sc, (70, 44, 32), (x - 13, y - 34, 26, 34), radius=11), D.rect(sc, (148, 92, 56), (x - 10, y - 31, 20, 31), radius=9)
    D.line(sc, (100, 62, 40), (x, y - 29), (x, y - 1), 1), D.circle(sc, GOLD, (x + 6, y - 15), 2)
    D.rect(sc, (170, 158, 160), (x - 15, y - 2, 30, 5), radius=2)
    for side in (-1, 1):
        lx = x + side * 20
        glow(sc, (255, 200, 90), lx, y - 26, 12, 90)
        D.rect(sc, (255, 226, 130), (lx - 2.5, y - 30, 5, 7), radius=2)
    for dx in (-w / 2 + 11, w / 2 - 31):
        for row in range(max(1, int((wh - 30) // 32) + (wh > 56))):
            wy = y - wh + 11 + row * 34
            if wy > y - 24:
                break
            D.rect(sc, (96, 62, 50), (x + dx - 2, wy - 3, 24, 24), radius=5)
            D.rect(sc, mix((255, 204, 100), (255, 246, 190), .5 + .5 * math.sin(t / 30 + x + row)), (x + dx, wy, 20, 18), radius=3)
            D.line(sc, (96, 62, 50), (x + dx + 10, wy), (x + dx + 10, wy + 18), 1), D.line(sc, (96, 62, 50), (x + dx, wy + 9), (x + dx + 20, wy + 9), 1)
            D.line(sc, (255, 255, 240), (x + dx + 2, wy + 7), (x + dx + 7, wy + 2), 1)
            for sx in (-6, 21):
                D.rect(sc, shade(roof, .9), (x + dx + sx, wy - 1, 5, 20), radius=1)
            D.rect(sc, (150, 90, 60), (x + dx - 1, wy + 19, 22, 5))
            for i in range(5):
                D.circle(sc, (60, 140, 70), (x + dx + 2 + i * 4, wy + 19), 2.4)
                D.circle(sc, ((240, 90, 130), (255, 220, 80), (190, 130, 255))[i % 3], (x + dx + 2 + i * 4, wy + 17.5), 1.5)
    D.rect(sc, (60, 40, 30), (x - 36, y - wh - 8, 72, 16), radius=4), D.rect(sc, GOLD, (x - 36, y - wh - 8, 72, 16), 1, radius=4)
    app.text(sign, x, y - wh, 14, (255, 236, 190))
    if sign == "TOWER":
        glow(sc, (190, 130, 255), x, top - 14, 46, 120)
        for i in range(12):
            a = t / 30 + i * .523
            D.circle(sc, (220, 170, 255), (x + math.cos(a) * 44, top - 8 + math.sin(a) * 11), 2.2)
        D.polygon(sc, (200, 145, 255), [(x, top - 40 + math.sin(t / 20) * 4), (x + 11, top - 18), (x, top + 2), (x - 11, top - 18)])
        D.polygon(sc, (245, 225, 255), [(x, top - 34 + math.sin(t / 20) * 4), (x + 3, top - 18), (x, top - 6), (x - 3, top - 18)])


_house = _house_new


# ───────────── نقشه‌ی جهان: سرزمین پیوسته از دید بالا ─────────────
WW, WH, CELL = 1760, 1050, 5
LUMINA = (880, 525)
_world = dict(surf=None, mini=None, seeds=[])
_GROUPS = dict(forest="meadow farm jungle bamboo savanna autumn sakura rainbow", snow="iceland snowpeak aurora",
               desert="desert isfahan persepolis", fire="volcano hell dragonlair", city="city arcade factory station clockwork warp",
               cosmos="space moon abyss", gems="cave crystal", bog="swamp toxic mushroom graveyard", sea="ocean reef pirate storm",
               royal="castle temple throne heaven lantern candy")
GROUP_OF = {k: g for g, keys in _GROUPS.items() for k in keys.split()}


def world_seeds():
    cells = [(c, r) for r in range(7) for c in range(11) if not ((r == 3 and 3 <= c <= 7) or (c == 5 and r in (2, 4)))]
    cells.sort(key=lambda p: (max(abs(p[0] - 5) / 2, abs(p[1] - 3)) // 1, math.atan2(p[1] - 3, p[0] - 5)))
    rng = random.Random(70)
    return {p: (i, p[0] * 160 + 80 + rng.randint(-22, 22), p[1] * 150 + 75 + rng.randint(-20, 20)) for i, p in enumerate(cells[:len(THEMES)])}


def _noise(x, y):
    return ((x * 374761393 + y * 668265263) ^ (x * y * 1274126177)) % 1000 / 1000


def ground_color(i):
    name, _, soil, grass, _ = THEMES[i]
    group = GROUP_OF.get(THEME_BG[name][1], "forest")
    if group in ("cosmos", "gems"):
        return mix(soil, grass, .25)
    if group in ("fire", "city"):
        return mix(soil, grass, .12)
    return mix(grass, soil, .18)


def deco_sprite(group, grass, soil, v):
    """نقاشی کوچک هر سرزمین (درخت، کوه، ساختمان، ...)"""
    s = pygame.Surface((34 * SS, 40 * SS), pygame.SRCALPHA)
    x, y = 17, 36
    D.ellipse(s, (20, 24, 40, 80), (x - 11, y - 3, 24, 7))
    if group == "forest":
        leaf = shade(grass, (.62, .78, 1.15)[v])
        D.rect(s, (104, 70, 48), (x - 2, y - 11, 4, 11))
        for dx, dy, r, k in ((-6, -14, 7, .85), (6, -15, 7, .95), (0, -22, 9, 1.05), (-2, -26, 4, 1.35)):
            D.circle(s, shade(leaf, k), (x + dx, y + dy), r)
        if v == 2:
            for k in range(5):
                D.circle(s, (255, 180, 200), (x - 7 + k * 3.5, y - 18 - k % 2 * 6), 1.3)
    elif group == "snow":
        if v == 2:
            D.polygon(s, (110, 136, 176), [(x - 16, y), (x, y - 30), (x + 16, y)]), D.polygon(s, (86, 108, 150), [(x, y - 30), (x + 16, y), (x + 3, y)])
            D.polygon(s, (250, 252, 255), [(x - 7, y - 17), (x, y - 30), (x + 7, y - 17), (x + 2, y - 20), (x - 2, y - 16)])
        else:
            for k in range(3):
                D.polygon(s, (44, 100, 96), [(x - 10 + k * 2, y - 5 - k * 7), (x, y - 18 - k * 7), (x + 10 - k * 2, y - 5 - k * 7)])
                D.polygon(s, (244, 250, 255), [(x - 4 + k, y - 12 - k * 7), (x, y - 18 - k * 7), (x + 4 - k, y - 12 - k * 7)])
    elif group == "desert":
        if v == 0:
            D.ellipse(s, shade(grass, 1.1), (x - 16, y - 12, 32, 16)), D.ellipse(s, shade(grass, .88), (x - 4, y - 8, 20, 12))
        elif v == 1:
            D.rect(s, (60, 140, 80), (x - 3, y - 22, 6, 22), radius=3), D.rect(s, (60, 140, 80), (x - 10, y - 17, 8, 4), radius=2)
            D.rect(s, (60, 140, 80), (x - 10, y - 24, 4, 11), radius=2), D.rect(s, (80, 170, 90), (x + 2, y - 13, 8, 4), radius=2)
        else:
            D.rect(s, (222, 190, 140), (x - 11, y - 13, 22, 13)), D.ellipse(s, (46, 170, 190), (x - 9, y - 23, 18, 20))
            D.line(s, GOLD, (x, y - 23), (x, y - 29), 1), D.rect(s, (110, 70, 50), (x - 3, y - 8, 6, 8), radius=3)
    elif group == "fire":
        D.polygon(s, (70, 40, 44), [(x - 16, y), (x - 4, y - 25), (x + 4, y - 25), (x + 16, y)])
        D.polygon(s, (44, 26, 34), [(x + 1, y - 25), (x + 16, y), (x + 4, y)])
        D.ellipse(s, (255, 190, 50), (x - 5, y - 28, 10, 6))
        D.lines(s, (255, 110, 30), False, [(x - 1, y - 24), (x - 4, y - 16), (x - 1, y - 10), (x - 6 - v, y - 2)], 2)
    elif group == "city":
        for dx, h, c in ((-13, 18 + v * 4, (84, 90, 124)), (-3, 30 - v * 3, (108, 104, 140)), (7, 14 + v * 5, (70, 80, 110))):
            D.rect(s, c, (x + dx, y - h, 9, h))
            D.rect(s, shade(c, 1.4), (x + dx, y - h, 2, h))
            for wy in range(y - h + 3, y - 3, 5):
                D.rect(s, (255, 230, 130) if (wy + dx) % 3 else (100, 230, 255), (x + dx + 3, wy, 2, 2)), D.rect(s, (255, 210, 120), (x + dx + 6, wy, 2, 2))
    elif group == "cosmos":
        if v == 2:
            D.circle(s, (190, 130, 255), (x, y - 20), 8), D.circle(s, (230, 200, 255), (x - 2, y - 22), 3)
            D.ellipse(s, (255, 214, 130), (x - 14, y - 23, 28, 7), 1)
        else:
            D.ellipse(s, shade(soil, 1.5), (x - 12, y - 11, 24, 13)), D.ellipse(s, shade(soil, .55), (x - 9, y - 9, 18, 9))
            D.circle(s, (240, 240, 255), (x + 9 - v * 14, y - 18), 1.5)
    elif group == "gems":
        c = ((110, 220, 255), (220, 130, 255), (110, 255, 190))[v]
        for dx, h in ((-8, 16), (7, 19), (0, 29)):
            D.polygon(s, shade(c, .65), [(x + dx - 4, y), (x + dx - 3, y - h * .7), (x + dx, y - h), (x + dx + 4, y - h * .6), (x + dx + 4, y)])
            D.polygon(s, c, [(x + dx, y), (x + dx, y - h), (x + dx + 4, y - h * .6), (x + dx + 4, y)])
    elif group == "bog":
        if v == 0:
            D.rect(s, (232, 220, 200), (x - 3, y - 14, 6, 14), radius=2), D.ellipse(s, (214, 70, 110), (x - 12, y - 25, 24, 15))
            for dx in (-6, 1, 6):
                D.circle(s, (255, 240, 240), (x + dx, y - 19 - dx % 3), 1.8)
        elif v == 1:
            D.rect(s, (150, 150, 166), (x - 7, y - 16, 14, 16), radius=6), D.line(s, (80, 80, 100), (x, y - 13), (x, y - 6), 1.5)
            D.line(s, (80, 80, 100), (x - 3, y - 10), (x + 3, y - 10), 1.5)
        else:
            D.ellipse(s, (130, 190, 60), (x - 13, y - 9, 26, 11)), D.ellipse(s, (190, 240, 90), (x - 8, y - 7, 14, 6))
            D.circle(s, (220, 255, 140), (x + 3, y - 12), 2)
    elif group == "sea":
        D.ellipse(s, (54, 140, 206), (x - 15, y - 10, 30, 13)), D.ellipse(s, (130, 205, 245), (x - 9, y - 8, 14, 4))
        if v == 1:
            D.polygon(s, (124, 80, 52), [(x - 11, y - 8), (x + 12, y - 8), (x + 6, y - 2), (x - 6, y - 2)])
            D.line(s, (90, 60, 40), (x, y - 8), (x, y - 29), 1), D.polygon(s, (246, 240, 224), [(x + 1, y - 28), (x + 11, y - 14), (x + 1, y - 13)])
        elif v == 2:
            D.line(s, (130, 90, 56), (x, y - 5), (x + 4, y - 24), 3)
            for a in (-2.8, -2.1, -1.2, -.4, .3):
                D.line(s, (60, 170, 90), (x + 4, y - 24), (x + 4 + math.cos(a) * 11, y - 24 + math.sin(a) * 8 + 4), 2.5)
    else:  # royal
        c = ((236, 226, 214), (244, 190, 214), (212, 222, 246))[v]
        D.rect(s, c, (x - 9, y - 16, 18, 16))
        for dx in (-13, 7):
            D.rect(s, shade(c, .9), (x + dx, y - 23, 6, 23)), D.polygon(s, (190, 70, 110), [(x + dx - 1, y - 23), (x + dx + 3, y - 31), (x + dx + 7, y - 23)])
        D.polygon(s, (110, 80, 190), [(x - 9, y - 16), (x, y - 28), (x + 9, y - 16)]), D.rect(s, (90, 56, 44), (x - 3, y - 8, 6, 8), radius=3)
        D.circle(s, GOLD, (x, y - 29), 1.6)
    return s


def lumina_on_map(s):
    cx, cy = LUMINA
    rng = random.Random(5)

    def E(c, rx, ry, w=0):
        D.ellipse(s, c, (cx - rx, cy - ry, rx * 2, ry * 2), w)
    E((70, 120, 80), 178, 146)
    E((60, 150, 214), 166, 135), E((160, 220, 250), 162, 131, 2)
    E((150, 138, 150), 146, 117), E((236, 224, 204), 139, 110), E((206, 190, 172), 131, 103)
    for r in range(10, 132, 8):  # سنگ‌فرش
        for i in range(int(r * .55)):
            a = i / int(r * .55) * math.tau + r
            D.rect(s, shade((224, 208, 186), rng.uniform(.86, 1.08)), (cx + math.cos(a) * r - 2.5, cy + math.sin(a) * r * .79 - 1.5, 5, 3.5), radius=1)
    for a in (0, math.pi / 2, math.pi, -math.pi / 2):  # پل‌ها و خیابان‌ها
        D.line(s, (168, 140, 110), (cx, cy), (cx + math.cos(a) * 180, cy + math.sin(a) * 148), 15)
        D.line(s, (240, 226, 196), (cx, cy), (cx + math.cos(a) * 180, cy + math.sin(a) * 148), 9)
    homes = []
    while len(homes) < 92:
        a, r = rng.random() * math.tau, rng.uniform(.34, .86)
        x, y = cx + math.cos(a) * r * 132, cy + math.sin(a) * r * 102
        if abs(x - cx) < 13 or abs(y - cy) < 11 or any((x - u) ** 2 + (y - v) ** 2 < 170 for u, v in homes):
            if rng.random() < .97:
                continue
        homes.append((x, y))
    for x, y in sorted(homes, key=lambda p: p[1]):
        roof = rng.choice(((214, 70, 80), (70, 110, 200), (130, 80, 190), (60, 150, 110), (224, 140, 50)))
        w, h = rng.randint(11, 15), rng.randint(7, 11)
        D.ellipse(s, (150, 134, 130), (x - w / 2 - 1, y - 2, w + 5, 5))
        D.rect(s, (246, 236, 216), (x - w / 2, y - h, w, h)), D.rect(s, (204, 190, 180), (x + w / 4, y - h, w / 4, h))
        D.polygon(s, roof, [(x - w / 2 - 2, y - h), (x, y - h - 8), (x + w / 2 + 2, y - h)])
        D.polygon(s, shade(roof, .7), [(x, y - h - 8), (x + w / 2 + 2, y - h), (x, y - h)])
        D.rect(s, (255, 208, 90), (x - 3.5, y - h + 2, 2.5, 3)), D.rect(s, (110, 70, 50), (x + 1, y - 5, 3, 5))
    for i in range(16):  # برج و باروی شهر
        a = i / 16 * math.tau + .2
        x, y = cx + math.cos(a) * 143, cy + math.sin(a) * 114
        D.rect(s, (222, 212, 204), (x - 6, y - 22, 12, 24)), D.rect(s, (168, 156, 168), (x + 1, y - 22, 5, 24))
        D.polygon(s, (100, 80, 180), [(x - 9, y - 21), (x, y - 38), (x + 9, y - 21)]), D.rect(s, (255, 214, 100), (x - 3, y - 15, 3, 5))
        D.line(s, (90, 70, 60), (x, y - 38), (x, y - 45), 1), D.polygon(s, (255, 90, 90), [(x, y - 45), (x + 8, y - 42), (x, y - 40)])
    D.ellipse(s, (176, 160, 180), (cx - 36, cy - 14, 72, 40))
    for dx, h, w, roof in ((-28, 40, 14, (70, 110, 200)), (28, 40, 14, (60, 150, 110)), (-14, 52, 16, (214, 70, 110)), (14, 52, 16, (224, 140, 50)), (0, 76, 20, (130, 80, 200))):
        x, y = cx + dx, cy + 12
        D.rect(s, (250, 242, 226), (x - w / 2, y - h, w, h)), D.rect(s, (208, 194, 196), (x + w / 6, y - h, w / 3, h))
        D.polygon(s, roof, [(x - w / 2 - 4, y - h), (x, y - h - w * 1.6), (x + w / 2 + 4, y - h)])
        for wy in range(int(y - h + 6), int(y - 8), 11):
            D.rect(s, (255, 210, 90), (x - 2, wy, 4, 6), radius=2)
    D.rect(s, (110, 70, 50), (cx - 8, cy - 2, 16, 15), radius=7)


def world_builder():
    """ساخت نقشه در تکه‌های کوچک تا انیمیشن لودینگ روان بماند"""
    surf = pygame.Surface((WW * SS, WH * SS)).convert()
    seeds = world_seeds()
    gw, gh = WW // CELL, WH // CELL
    owner = []
    for j in range(gh):
        y = j * CELL
        row = []
        for i in range(gw):
            x = i * CELL
            wx = x + 24 * math.sin(y / 39) + 13 * math.sin(y / 15 + x / 57) + 6 * math.sin((x + y) / 9)
            wy = y + 22 * math.sin(x / 45) + 12 * math.sin(x / 19 + y / 49) + 6 * math.sin((x - y) / 11)
            coast = ((x - WW / 2) / (WW / 2 - 12)) ** 6 + ((y - WH / 2) / (WH / 2 - 10)) ** 6
            if coast + .08 * math.sin(x / 31 + y / 23) + .05 * math.sin(x / 11 - y / 17) > .96:
                row.append(-2)
                continue
            if ((wx - LUMINA[0]) / 188) ** 2 + ((wy - LUMINA[1]) / 156) ** 2 < 1:
                row.append(-1)
                continue
            c, r = int(wx // 160), int(wy // 150)
            best, bi = 1e18, -1
            for dc in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    sd = seeds.get((c + dc, r + dr))
                    if sd:
                        d = (wx - sd[1]) ** 2 + (wy - sd[2]) ** 2
                        if d < best:
                            best, bi = d, sd[0]
            row.append(bi if best < 90000 else -2)
        owner.append(row)
        if j % 6 == 5:
            yield
    bases = [ground_color(i) for i in range(len(THEMES))]
    P = CELL * SS
    for j in range(gh):
        for i in range(gw):
            o, n = owner[j][i], _noise(i, j)
            x, y = i * P, j * P
            near = (owner[j][min(gw - 1, i + 1)], owner[min(gh - 1, j + 1)][i], owner[j][max(0, i - 1)], owner[max(0, j - 1)][i])
            if o == -2:
                if any(v != -2 for v in near):
                    col = (176, 224, 240)
                else:
                    col = shade((34, 96, 156), 1 + .1 * math.sin(i / 7 + math.sin(j / 5) * 2) + .05 * n)
            else:
                base = (112, 176, 92) if o == -1 else bases[o]
                v = math.sin(i / 5.3 + math.sin(j / 4.1) * 1.7) + math.sin(j / 3.7 - i / 8.9)
                col = shade(base, 1 + v * .075 + (n - .5) * .12)
                if -2 in near:
                    col = (232, 212, 152)
                elif near[0] != o or near[1] != o:
                    col = shade(col, .66)
                elif near[2] != o or near[3] != o:
                    col = shade(col, 1.18)
            surf.fill(col, (x, y, P, P))
            surf.fill(shade(col, 1.14), (x + int(n * 7), y + int(_noise(j, i) * 7), 3, 3))
            if n > .5:
                surf.fill(shade(col, .86), (x + int(_noise(i + 7, j) * 7), y + int(_noise(i, j + 9) * 7), 3, 3))
        if j % 8 == 7:
            yield
    ordered = sorted(seeds.values())
    for (_, x0, y0), (_, x1, y1) in zip(ordered, ordered[1:]):  # جاده‌ی ماجراجویی
        steps = int(math.hypot(x1 - x0, y1 - y0) // 9) + 1
        for k in range(steps):
            u = k / steps
            x = x0 + (x1 - x0) * u + math.sin(u * math.pi * 2) * 13
            y = y0 + (y1 - y0) * u + math.sin(u * math.pi) * 9
            if ((x - LUMINA[0]) / 190) ** 2 + ((y - LUMINA[1]) / 158) ** 2 > 1:
                D.circle(surf, (94, 66, 44), (x, y), 4), D.circle(surf, (238, 214, 156), (x, y), 2.6)
    yield
    rng = random.Random(9)
    items, sprites = [], {}
    for i, sx, sy in ordered:
        name, _, soil, grass, _ = THEMES[i]
        group = GROUP_OF.get(THEME_BG[name][1], "forest")
        sprites[i] = [deco_sprite(group, grass, soil, v) for v in range(3)]
        placed = []
        for _ in range(230):
            x, y = sx + rng.randint(-98, 98), sy + rng.randint(-90, 90)
            gx, gy = x // CELL, y // CELL
            if not (2 <= gx < gw - 2 and 4 <= gy < gh - 2) or owner[gy][gx] != i or owner[gy - 3][gx] != i:
                continue
            if abs(x - sx) < 30 and -34 < y - sy < 24 or any(abs(x - u) < 17 and abs(y - v) < 13 for u, v in placed):
                continue
            placed.append((x, y))
            items.append((y, x, i, rng.choices((0, 1, 2), (4, 3, 3))[0], 1))
            if len(placed) >= 34:
                break
        items.append((sy + 8, sx, i, 2, 2))  # نشانه‌ی اصلی سرزمین
    for n, (y, x, i, v, k) in enumerate(sorted(items)):
        img = sprites[i][v]
        if k == 2:
            img = pygame.transform.scale(img, (img.get_width() * 9 // 5, img.get_height() * 9 // 5))
        surf.blit(img, (x * SS - img.get_width() // 2, y * SS - img.get_height() * 9 // 10))
        if n % 120 == 119:
            yield
    lumina_on_map(surf)
    yield
    _world.update(surf=surf, mini=None, seeds=[(x, y) for _, x, y in ordered])


def ensure_world():
    if _world["surf"] is None:
        for _ in world_builder():
            pass


def map_clamp(app):
    x, y = app.map_cam
    app.map_cam = [max(0, min(WW - W, x)), max(0, min(WH - H, y))]


def map_frame(app):
    ensure_world()
    sc, t = app.screen, app.t
    seeds, unlocked = _world["seeds"], S["unlocked"]
    cur = min(len(THEMES) - 1, (unlocked - 1) // 5)
    if getattr(app, "map_cam", None) is None:
        app.map_cam = [LUMINA[0] - W / 2, LUMINA[1] - H / 2]
        app.map_sel, app.map_full = None, False
    map_clamp(app)
    cx, cy = int(app.map_cam[0]), int(app.map_cam[1])
    full = app.map_full
    if full:  # کل جهان در یک نگاه
        k = min(W / WW, H / WH)
        if _world["mini"] is None or _world["mini"].get_width() != int(WW * k) * SS:
            _world["mini"] = pygame.transform.smoothscale(_world["surf"], (int(WW * k) * SS, int(WH * k) * SS))
        ox, oy = (W - WW * k) / 2, (H - WH * k) / 2
        sc.fill((22, 62, 108))
        sc.blit(_world["mini"], (int(ox * SS), int(oy * SS)))
        to = lambda x, y: (ox + x * k, oy + y * k)
    else:
        sc.blit(_world["surf"], (0, 0), pygame.Rect(cx * SS, cy * SS, W * SS, H * SS))
        to = lambda x, y: (x - cx, y - cy)
        for i in range(30):  # برق آب
            x, y = (i * 211) % WW - cx, (i * 97) % 14 + (0 if i % 2 else WH - 16) - cy
            if 0 < x < W and 0 < y < H and (t // 12 + i) % 3 == 0:
                D.line(sc, (210, 245, 255), (x - 4, y), (x + 4, y), .8)
        lx, ly = to(*LUMINA)
        glow(sc, (120, 230, 255), lx, ly - 96, 30 + math.sin(t / 15) * 5, 150)
        D.polygon(sc, (150, 244, 255), [(lx, ly - 112 + math.sin(t / 22) * 3), (lx + 7, ly - 98), (lx, ly - 84 + math.sin(t / 22) * 3), (lx - 7, ly - 98)])
        for i in range(12):
            a = t / 90 + i * .523
            D.circle(sc, (255, 240, 170), (lx + math.cos(a) * 60, ly - 50 + math.sin(a) * 24), 1.3)
        app.text("LUMINA", lx, ly + 62, 22, (255, 240, 190), True)
    for i, (x, y) in enumerate(seeds):
        px, py = to(x, y)
        if not (-60 < px < W + 60 and -30 < py < H + 50):
            continue
        on = i * 5 + 1 <= unlocked
        if full:
            D.circle(sc, (255, 220, 90) if on else (70, 74, 96), (px, py), 3.5)
            D.circle(sc, (255, 255, 255), (px, py), 3.5, .6)
            continue
        label = THEMES[i][0]
        wd = app.fonts[14].size(label)[0] / SS + 24
        D.rect(sc, (24, 16, 44), (px - wd / 2, py + 12, wd, 13), radius=6)
        D.rect(sc, GOLD if on else (130, 130, 150), (px - wd / 2, py + 12, wd, 13), .8, radius=6)
        D.circle(sc, (90, 230, 120) if on else (150, 150, 165), (px - wd / 2 + 8, py + 18.5), 3.2)
        app.text(label, px + 5, py + 18.5, 14, (255, 255, 255) if on else (185, 185, 200))
    px, py = to(*seeds[cur])
    bob = math.sin(t / 10) * 3
    glow(sc, (255, 80, 80), px, py - 36 + bob, 14, 150)
    D.polygon(sc, (240, 55, 70), [(px, py - 22 + bob), (px - 8, py - 38 + bob), (px + 8, py - 38 + bob)])
    D.circle(sc, (240, 55, 70), (px, py - 40 + bob), 8), D.circle(sc, (255, 255, 255), (px, py - 40 + bob), 3)
    if not full:
        for i in range(5):  # ابرهای گذرا
            x = (i * 431 + t * (.25 + i % 3 * .08)) % (WW + 200) - 100 - cx
            y = (i * 263) % WH - cy
            if -80 < x < W + 80 and -40 < y < H + 40:
                s = pygame.Surface((120 * SS, 56 * SS), pygame.SRCALPHA)
                for dx, dy, r in ((30, 32, 18), (55, 24, 24), (82, 33, 17), (60, 38, 18)):
                    pygame.draw.circle(s, (255, 255, 255, 46), (dx * SS, dy * SS), r * SS)
                sc.blit(s, (int((x - 60) * SS), int((y - 28) * SS)))
    sel = app.map_sel
    if app.click and sel is None:
        mx, my = mouse_pos()
        over_ui = my > H - 30 or my < 28
        if not over_ui:
            hit = min(range(len(seeds)), key=lambda i: math.dist((mx, my), to(*seeds[i])))
            lx, ly = to(*LUMINA)
            k = .5 if full else 1
            if ((mx - lx) / (120 * k)) ** 2 + ((my - ly) / (95 * k)) ** 2 < 1:
                app.click = False
                return app.go("town")
            if math.dist((mx, my), to(*seeds[hit])) < (16 if full else 52):
                app.map_sel, app.click = hit, False
                if full:
                    app.map_full = False
                    app.map_cam = [seeds[hit][0] - W / 2, seeds[hit][1] - H / 2]
    D.rect(sc, (20, 14, 40), (W / 2 - 92, 4, 184, 22), radius=9), D.rect(sc, GOLD, (W / 2 - 92, 4, 184, 22), 1, radius=9)
    app.text(f"WORLD MAP   Stage {unlocked}/{LEVELS}", W / 2, 15, 16, (255, 226, 140))
    if app.map_sel is not None:
        i = app.map_sel
        x0 = W / 2 - 210
        D.rect(sc, (18, 12, 36), (x0, H - 100, 420, 94), radius=12), D.rect(sc, THEMES[i][3], (x0, H - 100, 420, 94), 1.5, radius=12)
        app.text(f"{THEMES[i][0]}  -  stages {i * 5 + 1}-{i * 5 + 5}", W / 2, H - 85, 22, (255, 240, 200))
        for j in range(5):
            n = i * 5 + j + 1
            on = n <= unlocked
            if app.button(f"{n}" + (" BOSS" if j == 4 else ""), x0 + 46 + j * 82, H - 57, 74, on, GOLD if j == 4 else None, h=28):
                app.map_sel = None
                return app.start(n)
        if app.button("Close", W / 2, H - 23, 80, h=18):
            app.map_sel = None
        app.click = False
        return
    if app.button("Menu", 40, H - 16, 64, h=22):
        return app.go("menu")
    if app.button("Tower", 112, H - 16, 64, h=22):
        return app.go("tower")
    if app.button("Close-up" if full else "Whole world", W - 196, H - 16, 92, h=22):
        app.map_full = not full
    if app.button("My stage", W - 116, H - 16, 60, h=22):
        app.map_cam, app.map_full = [seeds[cur][0] - W / 2, seeds[cur][1] - H / 2], False
    if app.button("Lumina", W - 44, H - 16, 72, color=GOLD, h=22):
        return app.go("town")
    app.click = False


_map_frame = map_frame


def map_frame(app):
    """نقشه کل ارتفاع تبلت را هم پر می‌کند"""
    global H
    old, oy = H, VIEW["oy"]
    H, VIEW["oy"], VIEW["filled"] = VIEW["fh"], 0, True
    app.screen = VIEW["canvas"]
    try:
        _map_frame(app)
    finally:
        H, VIEW["oy"] = old, oy


# ═════════════════ آپدیت ۶: اسکین‌های تصویری، اولتیمیت انفجاری و رفع لگ باس ═════════════════
# محل هر کاراکتر در skins.png
SPRITE_BOXES = json.loads('{"Cowboy":[0,0,120,168],"Tenny Astral Prince":[122,0,88,168],"Phoenix":[212,0,120,168],"Cyberpunk":[334,0,112,168],"Detective":[448,0,104,168],"Soldier":[554,0,125,168],"Archer":[681,0,168,168],"Miner":[851,0,145,168],"Robot":[998,0,124,168],"Pirate":[1124,0,122,168],"Pahlevan":[1248,0,117,168],"Braille Duelist":[1367,0,108,168],"Monk":[1477,0,105,168],"Forest":[1584,0,129,168],"Diver":[1715,0,101,168],"Braille Off Duty":[1818,0,83,168],"Necromancer":[1903,0,112,168],"Ninja":[0,170,117,168],"Tenny":[119,170,75,168],"Spartan":[196,170,125,168],"Tenny Frost Fang":[323,170,96,168],"Braille Wanderer":[421,170,96,168],"Tenny Summer":[519,170,65,168],"Santa":[586,170,136,168],"Braille Night Dress":[724,170,94,168],"Void":[820,170,114,168],"Hacker":[936,170,130,168],"Hero":[1068,170,136,168],"Braille Moon Bride":[1206,170,127,168],"Ronin":[1335,170,110,168],"Demon":[1447,170,118,168],"Gladiator":[1567,170,138,168],"Braille Crimson Gown":[1707,170,119,168],"Wizard":[1828,170,129,168],"Vampire":[0,340,118,168],"Tenny Midnight Cloak":[120,340,80,168],"Tenny Academy":[202,340,81,168],"Samurai":[285,340,120,168],"Tenny Solar Sovereign":[407,340,84,168],"Tenny Battle":[493,340,69,168],"Braille Sakura Kimono":[564,340,127,168],"Knight":[693,340,106,168],"Tenny Samurai":[801,340,79,168],"Braille Executive":[882,340,100,168],"Pharaoh":[984,340,94,168],"King":[1080,340,115,168],"Braille Streetwear":[1197,340,77,168],"Druid":[1276,340,119,168],"Assassin":[1397,340,101,168],"Paladin":[1500,340,118,168],"Frost Queen":[1620,340,109,168],"Firefighter":[1731,340,100,168],"Braille":[1833,340,93,168],"Geisha":[1928,340,108,168],"Viking":[0,510,126,168],"Kunoichi":[128,510,123,168],"Steampunk":[253,510,116,168],"Astronaut":[371,510,105,168],"Angel":[478,510,109,168],"Tenny Cozy Hoodie":[589,510,70,168],"Raven":[661,510,80,168],"Snow Dancer":[743,510,109,168],"Iron Fist":[854,510,105,168],"Yuki":[961,510,127,168],"Scarlet Rogue":[1090,510,108,168],"Azure Maiden":[1200,510,119,168],"Nyx the Catboy":[1321,510,75,168],"Ember Witch":[1398,510,94,168],"Sea Captain":[1494,510,122,168],"Moss Ranger":[1618,510,129,168],"Neon Idol":[1749,510,112,168],"Desert Rose":[1863,510,93,168],"Storm Caller":[0,680,96,168],"Ivory Knight":[98,680,88,168],"Night Courier":[188,680,130,168],"Peach Blossom":[320,680,108,168],"Gearsmith":[430,680,116,168],"Lunar Priestess":[548,680,127,168],"Ash Wanderer":[677,680,127,168],"Coral Diver":[806,680,101,168],"Violet Phantom":[909,680,123,168],"Sun Guardian":[1034,680,120,168],"Winter Scout":[1156,680,83,168],"Jade Disciple":[1241,680,119,168],"Blood Countess":[1362,680,100,168],"Sky Pilot":[1464,680,77,168],"Honey Baker":[1543,680,70,168],"Onyx Reaper":[1615,680,112,168],"Lotus Dancer":[1729,680,108,168],"Rust Mechanic":[1839,680,145,168],"Star Sailor":[0,850,127,168],"Thorn Queen":[129,850,119,168],"Cobalt Agent":[250,850,81,168],"Maple Traveler":[333,850,120,168],"Ghost Bride":[455,850,109,168],"Tiger Brawler":[566,850,138,168],"Rain Poet":[706,850,80,168],"Crystal Sage":[788,850,96,168],"Comet Racer":[886,850,65,168],"Shadow Heiress":[953,850,127,168],"Dune Nomad":[1082,850,101,168],"Mint Alchemist":[1185,850,77,168],"Royal Falconer":[1264,850,115,168],"Cyber Oni":[1381,850,120,168],"Dream Weaver":[1503,850,70,168],"Flame Dancer":[1575,850,120,168],"Abyss Scholar":[1697,850,129,168],"Golden Valkyrie":[1828,850,118,168],"Frost Hunter":[0,1020,109,168],"Petal Samurai":[111,1020,79,168],"Void Emperor":[192,1020,114,168],"Aurora Singer":[308,1020,127,168],"Dragon Princess":[437,1020,119,168],"Celestial Judge":[558,1020,84,168]}')

# چهار لباس تازه‌ی Tenny که در تصویر بودند
for _n, _st in (("Tenny Academy", 4), ("Tenny Samurai", 3), ("Tenny Summer", 3), ("Tenny Battle", 3)):
    SKIN_DATA[_n] = dict(SKIN_DATA["Tenny"], stars=_st)
    SKINS[_n] = (_st, SKIN_DATA[_n]["shirt"], SKIN_DATA[_n]["accent"])

_atlas, _sprite_cache, _old_skin_image = [None], {}, skin_image


def sprite_base(name):
    if _atlas[0] is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skins.png")
        try:
            _atlas[0] = pygame.image.load(path).convert_alpha()
        except (pygame.error, FileNotFoundError) as e:  # بدون فایل، اسکین‌های قدیمی
            print("skins.png:", e)
            _atlas[0] = False
    if not _atlas[0] or name not in SPRITE_BOXES:
        return None
    return _atlas[0].subsurface(pygame.Rect(SPRITE_BOXES[name]))


def pose(art, frame):
    """دویدن، نفس کشیدن و پرش با خم‌شدن پیوسته؛ تصویر هیچ‌وقت تکه‌تکه نمی‌شود"""
    w, h = art.get_size()
    phase = frame / 12 * math.tau
    lean, sway, tall = 0, 0.0, 1.0
    if frame < 12:  # خم به جلو، تاب پاها و فنر بدن
        lean, sway, tall = 7, math.sin(phase) * 5, 1 + abs(math.sin(phase)) * .035 - .015
    elif frame == 13:
        tall = .985
    elif frame == 14:
        lean = 10
    if tall != 1.0:
        art = pygame.transform.smoothscale(art, (w, round(h * tall)))
        h = art.get_height()
    out = pygame.Surface((w + 24, h + 8), pygame.SRCALPHA)
    hip = h * .6
    lift = 0
    for y in range(h):  # هر ردیف کمی جابه‌جا می‌شود و با ردیف کناری پیوسته می‌ماند
        dx = lean * (1 - y / h) + (sway * (y - hip) / (h - hip) if y > hip else 0)
        out.blit(art, (12 + round(dx), 8 + y - lift), (0, y, w, 1))
    return out


def head_anchor(art):
    """وسط و بالای سر، برای نشستن کلاه و عینک"""
    w, h = art.get_size()
    mask = pygame.mask.from_surface(art)
    for y in range(h // 2):
        xs = [x for x in range(w // 3, w * 2 // 3) if mask.get_at((x, y))]
        if len(xs) > w // 10:
            return sum(xs) / len(xs), y
    return w / 2, 0


def skin_image(name, frame, face=1, scale=1.0):
    art = sprite_base(name)
    if art is None:
        return _old_skin_image(name, frame, face, scale)
    worn = S["acc"] if name == S["skin"] else {}
    key = (name, frame, face, scale, tuple(worn.values()))
    img = _sprite_cache.get(key)
    if img is None:
        if len(_sprite_cache) > 500:
            _sprite_cache.clear()
        k = 70.5 * scale / 168
        body = pose(art, frame)
        body = pygame.transform.smoothscale(body, (max(1, round(body.get_width() * k)), max(1, round(body.get_height() * k))))
        img = pygame.Surface((max(int(82 * scale) + 2, body.get_width()), int(82 * scale) + 2), pygame.SRCALPHA)
        left, top = (img.get_width() - body.get_width()) // 2, round(76 * scale + (8 - 8) * k) - body.get_height()
        hx, hy = head_anchor(art)
        ax, ay = left + (hx + 16) * k, top + (hy + 8) * k + 2 * scale

        def accessory(slot):
            if worn.get(slot) in ACCESSORIES:
                a = pygame.Surface((80, 80), pygame.SRCALPHA)
                draw_accessory(a, worn[slot], 40, 8, frame)
                if scale != 1:
                    a = pygame.transform.scale(a, (int(80 * scale), int(80 * scale)))
                img.blit(a, (ax - 40 * scale, ay - 8 * scale))
        accessory("back")
        img.blit(body, (left, top))
        accessory("face")
        accessory("head")
        if face < 0:
            img = pygame.transform.flip(img, True, False)
        _sprite_cache[key] = img
    return img


_old_npc_image = npc_image


def npc_image(look, frame, face=1, scale=.8):
    if sprite_base(look) is None:
        return _old_npc_image(look, frame, face, scale)
    return skin_image(look, frame, face, scale)


# ───── گلوله‌ی آخر سلاح‌های غیرسرد: بمباران زمین به جای شمشیر آسمانی ─────
for _g, _trio in list(WEAPON_SKILLS.items()):
    if GUNS[_g][7] != "melee" and _trio[2][1] == "bigsword":
        WEAPON_SKILLS[_g] = _trio[:2] + ((("Doomsday Barrage" if _g == "Rocket" else f"{_g} Barrage"), "bigsword", _trio[2][2]),)
_cast_u6, _draw_u6 = Game.cast_ultimate, Game.draw_ultimate
BLASTS = ((8, 45), (20, 95), (32, -40), (44, 140), (56, 20), (68, -90), (80, 115), (92, 65), (112, 30), (116, -65), (120, 125))


def _cast_barrage(self):
    _cast_u6(self)
    if GUNS[S["gun"]][7] != "melee":
        for f in self.effects:
            if f.get("style") == "bigsword" and f["t"] == 0:
                f["style"] = "barrage"


def _draw_barrage(self, s, cam, f, c, light):
    if f["style"] != "barrage":
        return _draw_u6(self, s, cam, f, c, light)
    t, x0 = f["t"], f["x"] - cam
    for i, (start, off) in enumerate(BLASTS):
        x, age, big = x0 + f["d"] * off, t - start, 1.6 if start >= 112 else 1
        if -14 < age < 0:  # نشانه‌ی محل انفجار و راکت در حال فرود
            D.ellipse(s, (255, 70, 60), (x - 16, GROUND - 4, 32, 8), 1.2)
            y = GROUND + age * 17
            D.line(s, (255, 170, 60), (x - f["d"] * 14, y - 34), (x, y), 4)
            D.line(s, (210, 215, 225), (x - f["d"] * 4, y - 10), (x, y), 6)
        elif 0 <= age < 26:
            k = age / 26
            grow = (1 - (1 - min(1, k * 2.2)) ** 3) * big
            glow(s, (255, 140, 40), x, GROUND - 16, 52 * big * (1 - k) + 6, 170)
            for col, r, dx, dy in (((110, 60, 56), 24, -15, -10), ((110, 60, 56), 22, 16, -12), ((240, 80, 30), 25, 0, -20),
                                   ((255, 170, 40), 18, -6, -14), ((255, 232, 120), 11, 4, -12), ((255, 255, 235), 6, 0, -10)):
                D.circle(s, col, (x + dx * grow, GROUND + dy * grow - age * .7), max(1, r * grow * (1 - k * .75)))
            D.ellipse(s, (255, 225, 150), (x - 46 * grow, GROUND - 7 * grow, 92 * grow, 14 * grow), max(.6, 3 * (1 - k)))
            for j in range(9):  # سنگ‌ریزه و جرقه
                a = math.pi + j / 8 * math.pi
                d = age * (3 + j % 3)
                D.circle(s, (255, 200, 90) if j % 2 else (120, 90, 70), (x + math.cos(a) * d, GROUND + math.sin(a) * d + age * age * .12), max(.6, 2.6 * (1 - k)))
        elif 26 <= age < 60:
            D.ellipse(s, (50, 36, 34), (x - 17 * big, GROUND - 3, 34 * big, 6))
            D.circle(s, (130, 120, 126), (x + math.sin(age / 6) * 3, GROUND - (age - 20)), 7 * (1 - (age - 26) / 34) + 1, 1.5)
    if any(t == start for start, _ in BLASTS):
        self.shake = max(self.shake, 9)


Game.cast_ultimate, Game.draw_ultimate = _cast_barrage, _draw_barrage


# ═════════════════ آپدیت ۷: شخصیت‌های زنده (دست، پا، مو، پلک) و مردم لومینا ═════════════════
RIG = json.loads('{"Hero":{"n":37,"h":74,"e":[104,76,30],"t":[30,80],"g":false,"c":[61,44,68],"s":[248,187,161],"b":[417,809,120,148]},"Archer":{"n":38,"h":70,"e":[91,60,26],"t":[30,64],"g":false,"c":[77,67,62],"s":[247,191,168],"b":[1618,809,136,136]},"Soldier":{"n":35,"h":70,"e":[75,54,25],"t":[22,68],"g":false,"c":[73,64,60],"s":[242,177,152],"b":[1513,809,103,138]},"Detective":{"n":32,"h":74,"e":[80,56,24],"t":[18,80],"g":false,"c":[98,70,64],"s":[236,181,158],"b":[979,809,89,144]},"Monk":{"n":30,"h":70,"e":[66,60,18],"t":[20,76],"g":true,"c":[117,78,77],"s":[245,181,150],"b":[1756,809,85,136]},"Forest":{"n":32,"h":64,"e":[86,64,24],"t":[30,68],"g":false,"c":[89,78,70],"s":[242,181,157],"b":[771,809,113,147]},"Miner":{"n":32,"h":72,"e":[86,56,24],"t":[25,70],"g":false,"c":[90,70,73],"s":[238,180,153],"b":[1070,809,124,144]},"Cowboy":{"n":34,"h":70,"e":[80,56,24],"t":[18,76],"g":false,"c":[77,60,65],"s":[230,171,156],"b":[539,809,106,148]},"Gladiator":{"n":34,"h":72,"e":[100,0,-1],"t":[28,75],"g":true,"c":[103,71,66],"s":[243,213,136],"b":[647,809,122,148]},"Hacker":{"n":34,"h":72,"e":[98,68,-1],"t":[30,78],"g":true,"c":[43,41,62],"s":[228,190,151],"b":[1196,809,111,144]},"Diver":{"n":34,"h":70,"e":[64,0,-1],"t":[22,80],"g":false,"c":[84,69,69],"s":[215,179,119],"b":[1843,809,79,132]},"Firefighter":{"n":34,"h":70,"e":[72,67,27],"t":[22,80],"g":false,"c":[116,68,62],"s":[229,177,163],"b":[1428,809,83,140]},"Santa":{"n":42,"h":78,"e":[101,72,22],"t":[40,85],"g":false,"c":[109,57,49],"s":[228,185,170],"b":[1309,809,117,144]},"Ninja":{"n":32,"h":66,"e":[106,68,19],"t":[28,75],"g":false,"c":[53,44,64],"s":[236,175,155],"b":[1523,629,111,159]},"Pirate":{"n":32,"h":68,"e":[115,60,21],"t":[26,75],"g":false,"c":[129,37,45],"s":[230,178,162],"b":[497,629,120,165]},"Knight":{"n":36,"h":68,"e":[89,0,-1],"t":[30,80],"g":false,"c":[83,58,80],"s":[221,192,188],"b":[727,629,102,161]},"Viking":{"n":36,"h":68,"e":[90,64,27],"t":[28,76],"g":false,"c":[89,73,86],"s":[222,180,161],"b":[1636,629,119,159]},"Ronin":{"n":32,"h":68,"e":[94,66,25],"t":[26,76],"g":false,"c":[79,60,74],"s":[223,164,122],"b":[0,809,103,157]},"Kunoichi":{"n":34,"h":66,"e":[86,64,24],"t":[34,70],"g":false,"c":[87,51,115],"s":[248,195,183],"b":[831,629,117,160]},"Geisha":{"n":32,"h":65,"e":[86,66,23],"t":[34,72],"g":true,"c":[162,70,96],"s":[246,197,186],"b":[619,629,106,165]},"Druid":{"n":32,"h":62,"e":[109,63,22],"t":[32,70],"g":true,"c":[99,84,64],"s":[234,180,148],"b":[950,629,113,160]},"Steampunk":{"n":32,"h":68,"e":[94,58,27],"t":[22,78],"g":false,"c":[84,54,55],"s":[227,185,140],"b":[1757,629,110,159]},"Robot":{"n":34,"h":66,"e":[99,0,-1],"t":[30,78],"g":false,"c":[88,98,135],"s":[232,184,150],"b":[1065,629,118,160]},"Samurai":{"n":36,"h":68,"e":[88,0,-1],"t":[26,78],"g":false,"c":[98,38,53],"s":[213,174,154],"b":[1869,629,114,159]},"Wizard":{"n":34,"h":66,"e":[100,63,25],"t":[24,76],"g":true,"c":[72,65,101],"s":[229,167,151],"b":[1185,629,123,160]},"Astronaut":{"n":34,"h":66,"e":[75,0,-1],"t":[26,76],"g":false,"c":[133,129,161],"s":[232,184,150],"b":[886,809,91,146]},"Pharaoh":{"n":34,"h":66,"e":[85,66,23],"t":[28,76],"g":true,"c":[119,78,78],"s":[241,189,151],"b":[1310,629,90,160]},"Spartan":{"n":36,"h":72,"e":[86,0,-1],"t":[30,68],"g":false,"c":[106,73,65],"s":[226,195,127],"b":[1402,629,119,160]},"Vampire":{"n":32,"h":68,"e":[106,60,17],"t":[30,72],"g":true,"c":[97,31,44],"s":[232,218,223],"b":[211,809,109,155]},"Cyberpunk":{"n":32,"h":62,"e":[88,69,22],"t":[34,74],"g":false,"c":[84,54,107],"s":[250,202,189],"b":[105,809,104,156]},"Assassin":{"n":34,"h":68,"e":[83,66,22],"t":[24,76],"g":true,"c":[112,65,71],"s":[228,178,163],"b":[322,809,93,155]},"King":{"n":34,"h":70,"e":[4,66,19],"t":[26,76],"g":true,"c":[126,56,57],"s":[225,187,175],"b":[1406,362,124,181]},"Phoenix":{"n":34,"h":58,"e":[118,58,23],"t":[32,70],"g":true,"c":[178,65,46],"s":[243,197,171],"b":[248,629,124,173]},"Void":{"n":34,"h":62,"e":[2,62,-1],"t":[28,74],"g":true,"c":[101,40,176],"s":[232,184,150],"b":[127,629,119,175]},"Necromancer":{"n":34,"h":64,"e":[95,59,27],"t":[24,72],"g":true,"c":[55,57,78],"s":[235,197,187],"b":[1532,362,121,181]},"Paladin":{"n":34,"h":66,"e":[117,66,22],"t":[32,72],"g":false,"c":[106,98,119],"s":[235,185,157],"b":[374,629,121,172]},"Pahlevan":{"n":32,"h":66,"e":[91,61,22],"t":[26,74],"g":false,"c":[126,54,53],"s":[232,188,163],"b":[1892,362,124,178]},"Frost Queen":{"n":34,"h":58,"e":[115,61,27],"t":[36,68],"g":true,"c":[93,110,170],"s":[243,218,215],"b":[1655,362,117,181]},"Demon":{"n":32,"h":64,"e":[118,56,20],"t":[28,74],"g":false,"c":[155,69,66],"s":[211,129,121],"b":[0,629,125,178]},"Angel":{"n":30,"h":60,"e":[92,58,20],"t":[34,72],"g":true,"c":[120,93,108],"s":[249,205,149],"b":[1774,362,116,179]},"Braille":{"n":16,"h":46,"e":[116,60,11],"t":[36,68],"g":true,"c":[84,23,36],"s":[232,183,188],"b":[707,362,141,256]},"Braille Crimson Gown":{"n":15,"h":44,"e":[127,60,9],"t":[40,66],"g":true,"c":[84,20,35],"s":[236,189,190],"b":[1002,362,170,241]},"Braille Duelist":{"n":16,"h":46,"e":[145,65,9],"t":[42,78],"g":false,"c":[65,30,42],"s":[233,189,192],"b":[1707,0,170,265]},"Braille Executive":{"n":17,"h":44,"e":[137,73,9],"t":[52,84],"g":true,"c":[99,53,68],"s":[233,189,193],"b":[850,362,150,253]},"Braille Moon Bride":{"n":15,"h":42,"e":[165,57,10],"t":[40,64],"g":true,"c":[93,38,51],"s":[235,171,173],"b":[0,362,200,265]},"Braille Night Dress":{"n":16,"h":46,"e":[129,64,10],"t":[44,74],"g":false,"c":[72,29,39],"s":[237,197,201],"b":[202,362,148,265]},"Braille Off Duty":{"n":17,"h":50,"e":[88,55,11],"t":[26,68],"g":false,"c":[53,30,43],"s":[239,188,193],"b":[1174,362,119,241]},"Braille Sakura Kimono":{"n":16,"h":44,"e":[151,60,9],"t":[36,66],"g":true,"c":[73,26,37],"s":[234,183,184],"b":[352,362,200,265]},"Braille Streetwear":{"n":19,"h":45,"e":[89,60,13],"t":[34,70],"g":false,"c":[63,36,47],"s":[232,186,185],"b":[1295,362,109,237]},"Braille Wanderer":{"n":16,"h":44,"e":[144,60,10],"t":[38,70],"g":false,"c":[60,27,39],"s":[239,199,201],"b":[554,362,151,265]},"Tenny":{"n":14,"h":40,"e":[144,66,11],"t":[40,74],"g":false,"c":[151,137,135],"s":[249,227,216],"b":[0,0,161,360]},"Tenny Academy":{"n":15,"h":40,"e":[129,62,11],"t":[36,66],"g":false,"c":[152,144,161],"s":[235,209,198],"b":[163,0,174,360]},"Tenny Astral Prince":{"n":15,"h":42,"e":[187,59,11],"t":[32,66],"g":false,"c":[139,124,116],"s":[241,219,198],"b":[339,0,188,360]},"Tenny Battle":{"n":16,"h":42,"e":[124,68,11],"t":[38,76],"g":false,"c":[93,73,86],"s":[244,218,205],"b":[529,0,147,360]},"Tenny Cozy Hoodie":{"n":17,"h":58,"e":[119,0,-1],"t":[14,80],"g":false,"c":[214,216,238],"s":[240,213,207],"b":[678,0,149,360]},"Tenny Frost Fang":{"n":16,"h":44,"e":[163,54,10],"t":[36,64],"g":true,"c":[133,132,167],"s":[246,221,207],"b":[829,0,206,360]},"Tenny Midnight Cloak":{"n":14,"h":40,"e":[3,57,10],"t":[36,70],"g":true,"c":[47,39,76],"s":[245,224,216],"b":[1037,0,172,360]},"Tenny Samurai":{"n":15,"h":35,"e":[146,66,10],"t":[40,76],"g":true,"c":[107,95,109],"s":[243,222,213],"b":[1211,0,169,360]},"Tenny Solar Sovereign":{"n":17,"h":38,"e":[168,56,13],"t":[32,68],"g":true,"c":[174,146,130],"s":[232,204,172],"b":[1382,0,181,360]},"Tenny Summer":{"n":15,"h":42,"e":[120,56,10],"t":[30,72],"g":false,"c":[136,121,131],"s":[246,225,213],"b":[1565,0,140,360]}}')
RIG_H = 71  # قد کاراکتر در مقیاس ۱ (پیکسل بوم)
_rig_atlas, _base_cache, _body_cache, _rig_img = [None], {}, {}, {}

for _n in ("Tenny Academy", "Tenny Samurai", "Tenny Summer", "Tenny Battle"):
    BONUS[_n] = BONUS["Tenny"]  # نبودِ همین‌ها صفحه‌ی ۱۲ را خراب می‌کرد
HERO_NAMES += ["Tenny Academy", "Tenny Samurai", "Tenny Summer", "Tenny Battle"]
# اسکین‌هایی که فقط تغییر رنگ بودند تا رسیدن تصویر خودشان کنار گذاشته می‌شوند
HIDDEN_SKINS = {n: SKINS.pop(n)[0] for n in list(SKINS) if n not in RIG}


_rig_ready = os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "skins2.png"))


def rig_base(name, height):
    key = (name, height)
    if key not in _base_cache:
        if _rig_atlas[0] is None:
            _rig_atlas[0] = pygame.image.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "skins2.png")).convert_alpha()
        art = _rig_atlas[0].subsurface(pygame.Rect(RIG[name]["b"]))
        size = (max(1, round(art.get_width() * height / art.get_height())), height)
        scale = pygame.transform.scale if height > art.get_height() else pygame.transform.smoothscale
        _base_cache[key] = scale(art, size)
    return _base_cache[key]


def rig_body(name, height, frame, wind, blink):
    """بدن بدون دست: پاها قدم برمی‌دارند، مو و لباس با باد تکان می‌خورند، چشم پلک می‌زند"""
    key = (name, height, frame, wind, blink)
    got = _body_cache.get(key)
    if got:
        return got
    if len(_body_cache) > 700:
        _body_cache.clear()
    r, art = RIG[name], rig_base(name, height)
    w, h = art.get_size()
    pad = int(h * .22)
    out = pygame.Surface((w + pad * 2, h + pad), pygame.SRCALPHA)
    neck, hip = int(h * r["n"] / 100), int(h * r["h"] / 100)
    tl, tr = int(w * r["t"][0] / 100), int(w * r["t"][1] / 100)
    cx = (tl + tr) // 2
    run, jump = frame < 12, frame == 14
    ph = frame / 12 * math.tau
    bob = round(-abs(math.sin(ph)) * h * .035) if run else (round(h * .008) if frame == 13 else 0)
    lean = h * .045 if run or jump else 0
    ox, oy = pad, pad
    wt = wind / 8 * math.tau

    def sway(y):
        k = y / h
        drag = h * (.05 if run else .08 if jump else 0) * k
        return math.sin(wt + k * 7) * h * .016 * (.3 + k) - drag

    # پایین‌تنه
    foot = int(h * .9)
    if r["g"]:  # دامن و ردا: پارچه موج می‌خورد و پاها زیر آن قدم برمی‌دارند
        for y in range(hip - 2, foot, 2):
            out.blit(art, (ox + round(sway(y) * (y - hip) / (h - hip)), oy + y), (0, y, w, 2))
        dx = round(sway(foot) * .7)
        for side, rect in ((1, (0, foot - 1, cx, h - foot + 1)), (-1, (cx, foot - 1, w - cx, h - foot + 1))):
            step = math.sin(ph) * side if run else 0
            out.blit(art, (ox + rect[0] + dx + round(step * h * .04), oy + rect[1] - round(max(0, step) * h * .045) - (int(h * .05) if jump else 0)), rect)
    else:  # دو پا از لگن می‌چرخند
        over0 = max(4, int(h * .09))
        out.blit(art, (ox + tl, oy + hip - over0 + bob), (tl, hip - over0, max(1, tr - tl), int(h * .1) + over0))  # لگن زیر پاها تا شکاف نماند
        for x0, x1 in ((0, min(w, tl + int(w * .06))), (max(0, tr - int(w * .06)), w)):  # شنل‌های کنار پا
            if x1 > x0:
                for y in range(hip - 2, h, 2):
                    out.blit(art, (ox + x0 + round(sway(y)), oy + y + bob // 2), (x0, y, x1 - x0, 2))
        for side, x0, x1 in ((-1, max(0, tl - 2), cx + 1), (1, cx - 1, min(w, tr + 2))):
            if x1 <= x0:
                continue
            leg = art.subsurface(pygame.Rect(x0, hip - over0, x1 - x0, h - hip + over0))
            ang = math.sin(ph) * 24 * side if run else (16 * side if jump else 0)
            lift = max(0, math.cos(ph) * side) * h * .055 if run else (h * .05 if jump else 0)
            rot = pygame.transform.rotate(leg, ang)
            a = math.radians(ang)
            half = leg.get_height() / 2
            center = (ox + (x0 + x1) / 2 + math.sin(a) * half, oy + hip - over0 + math.cos(a) * half - lift)
            out.blit(rot, rot.get_rect(center=(round(center[0]), round(center[1]))))
    # بالاتنه: مو، شنل و بال‌ها در دو طرف موج می‌خورند
    over = max(2, int(w * .05))
    for x0, x1 in ((0, min(w, tl + over)), (max(0, tr - over), w)):
        if x1 > x0:
            for y in range(0, hip + int(h * .04), 2):
                k = y / h
                dx = math.sin(wt + k * 11) * h * (.018 if y > neck * .5 else .006) - (h * .03 * min(1, k * 2) if run or jump else 0)
                out.blit(art, (ox + x0 + round(dx + lean * (1 - y / h)), oy + y + bob), (x0, y, x1 - x0, 2))
    for y in range(0, hip + int(h * .04), 2):
        out.blit(art, (ox + tl + round(lean * (1 - y / h)), oy + y + bob), (tl, y, max(1, tr - tl), 2))
    ex1, ex2, ey = r["e"]
    if blink and ey >= 0:
        ew, eh = max(2, int(h * .032)), max(2, int(h * .02))
        for ex in (ex1, ex2):
            x, y = ox + w * ex / 100 + lean * (1 - ey / 100), oy + h * ey / 100 + bob
            pygame.draw.rect(out, r["s"], (round(x - ew / 2), round(y - eh / 2), ew, eh))
            pygame.draw.line(out, (50, 28, 30), (round(x - ew / 2), round(y + eh / 2 - 1)), (round(x + ew / 2), round(y + eh / 2 - 1)), 1)
    shoulder_y = oy + neck + h * .07 + bob
    info = dict(img=out, pad=pad, w=w, h=h, mid=ox + cx + lean * .6,
                back=(ox + tl + (tr - tl) * .2 + lean * .7, shoulder_y), front=(ox + tl + (tr - tl) * .78 + lean * .7, shoulder_y),
                top=oy + bob)
    _body_cache[key] = info
    return info


# ───── دست‌ها و طرز گرفتن هر سلاح ─────
_hold_kind = {}


def hold_kind(gun):
    if gun not in _hold_kind:
        g = GUNS[gun]
        width = gun_image(gun).get_bounding_rect().w
        base = gun_image("Pistol").get_bounding_rect().w
        _hold_kind[gun] = "melee" if g[7] == "melee" else "heavy" if g[7] == "boom" else "pistol" if width <= base * 1.25 and g[3] < 4 else "long"
    return _hold_kind[gun]


def draw_arm(sc, shoulder, hand, h, sleeve, skin, bend=1, hand_only=False):
    """دست دوبخشی (بازو و ساعد) با خط دور"""
    sx, sy = shoulder
    hx, hy = hand
    seg = h * .145
    dx, dy = hx - sx, hy - sy
    d = max(1e-3, math.hypot(dx, dy))
    if d > seg * 2:
        hx, hy, d = sx + dx / d * seg * 2, sy + dy / d * seg * 2, seg * 2
        dx, dy = hx - sx, hy - sy
    off = math.sqrt(max(0, seg * seg - d * d / 4))
    nx, ny = -dy / d, dx / d
    if ny < 0:
        nx, ny = -nx, -ny
    elbow = (sx + dx / 2 + nx * off * bend, sy + dy / 2 + ny * off * bend)
    t = max(2, round(h * .058))
    edge, dark = (24, 16, 30), tuple(int(c * .7) for c in sleeve)
    if not hand_only:
        for extra, c1, c2 in ((2, edge, edge), (0, dark, tuple(sleeve))):
            for a, b, c, wd in ((shoulder, elbow, c1, t + 1), (elbow, (hx, hy), c2, t)):
                pygame.draw.line(sc, c, a, b, wd + extra)
                pygame.draw.circle(sc, c, a, (wd + extra) / 2)
                pygame.draw.circle(sc, c, b, (wd + extra) / 2)
        pygame.draw.line(sc, tuple(min(255, int(c * 1.3) + 12) for c in sleeve), (elbow[0], elbow[1] - t * .25), (hx, hy - t * .25), max(1, t // 3))
    pygame.draw.circle(sc, edge, (hx, hy), t * .62 + 1)
    pygame.draw.circle(sc, tuple(skin), (hx, hy), t * .62)


def hold_points(info, gun, a, swing=0.0, kick=0.0):
    """محل دست اصلی و دست کمکی نسبت به بدن؛ a زاویه‌ی نشانه‌گیری"""
    h, kind = info["h"], hold_kind(gun)
    cx, sy = info["mid"], info["front"][1]
    c, s = math.cos(a), math.sin(a)
    face = 1 if c >= 0 else -1
    if kind == "melee":
        m = a + swing * face
        main = (info["front"][0] + math.cos(m) * h * .2, sy + h * .15 + math.sin(m) * h * .17)
        return main, None
    if kind == "pistol":
        main = (cx + c * h * .27, sy + h * .06 + s * h * .25)
        other = (main[0] - c * h * .025, main[1] + h * .025)
    elif kind == "heavy":
        main = (cx + c * h * .08, sy + h * .06 + s * h * .1)
        other = (main[0] + c * h * .2, main[1] + s * h * .2 + h * .045)
    else:  # تفنگ بلند: یک دست روی ماشه، یک دست زیر لوله
        main = (cx + c * h * .08, sy + h * .09 + s * h * .1)
        other = (main[0] + c * h * .2, main[1] + s * h * .2 + h * .015)
    main = (main[0] - c * kick, main[1] - s * kick)
    return main, (other[0] - c * kick, other[1] - s * kick)


def blit_gun(sc, gun, hand, a, size):
    src = gun_image(gun, size)
    gx, gy = (GRIP[0] + 1) * size, (GRIP[1] + 1) * size
    art = pygame.Surface((int((src.get_width() - gx) * 2), int(gy * 2)), pygame.SRCALPHA)
    art.blit(src, (art.get_width() / 2 - gx, 0))
    if math.cos(a) < 0:
        art = pygame.transform.flip(art, False, True)
    rot = pygame.transform.rotate(art, -math.degrees(a))
    sc.blit(rot, rot.get_rect(center=(round(hand[0]), round(hand[1]))))


def skin_image(name, frame, face=1, scale=1.0):
    """کاراکتر کامل با دست و سلاح؛ پاها روی 76*scale"""
    if name not in RIG or not _rig_ready:
        return _old_skin_image(name, frame, face, scale)
    ticks = pygame.time.get_ticks()
    seed = len(name) * 37
    wind, blink = (ticks // 130 + seed) % 8, (ticks + seed * 29) % 3100 < 140
    gun = S["gun"]
    worn = S["acc"] if name == S["skin"] else {}
    key = (name, frame, face, scale, gun, wind, blink, tuple(worn.values()))
    img = _rig_img.get(key)
    if img is None:
        if len(_rig_img) > 260:
            _rig_img.clear()
        height = max(8, round(RIG_H * scale))
        info = rig_body(name, height, frame, wind, blink)
        r, h = RIG[name], info["h"]
        W_, H_ = max(int(h * 2.1), info["img"].get_width()), int(82 * scale) + 2
        img = pygame.Surface((W_, H_), pygame.SRCALPHA)
        left = round(W_ / 2 - info["mid"])
        top = round(76 * scale) - info["img"].get_height()

        def P(p):
            return (p[0] + left, p[1] + top)
        moved = dict(info, mid=info["mid"] + left, front=P(info["front"]), back=P(info["back"]))
        a = .12 if hold_kind(gun) != "melee" else 0.0
        main, other = hold_points(moved, gun, a, -.25)

        def acc(slot):
            if worn.get(slot) in ACCESSORIES:
                s_ = pygame.Surface((80, 80), pygame.SRCALPHA)
                draw_accessory(s_, worn[slot], 40, 8, frame)
                s_ = pygame.transform.scale(s_, (int(80 * scale), int(80 * scale)))
                img.blit(s_, (moved["mid"] - 40 * scale, top + info["top"] - 6 * scale))
        acc("back")
        if other:
            draw_arm(img, moved["back"], other, h, r["c"], r["s"])
        else:
            swing = math.sin(frame / 12 * math.tau) * h * .12 if frame < 12 else 0
            draw_arm(img, moved["back"], (moved["back"][0] - h * .05 + swing, moved["back"][1] + h * .24), h, r["c"], r["s"])
        img.blit(info["img"], (left, top))
        acc("face")
        acc("head")
        blit_gun(img, gun, main, a, max(.3, h / 108))
        draw_arm(img, moved["front"], main, h, r["c"], r["s"])
        if face < 0:
            img = pygame.transform.flip(img, True, False)
        _rig_img[key] = img
    return img


def rig_in_game(app, sc, g, frame, x, y, mouse):
    """کاراکتر داخل مرحله: دست پشتی و بدن؛ دست جلویی بعد از سلاح کشیده می‌شود"""
    name, gun = S["skin"], S["gun"]
    if name not in RIG or not _rig_ready:
        return None
    a = math.atan2(mouse[1] - y - 9, mouse[0] - x - 5)
    face = 1 if math.cos(a) >= 0 else -1
    ticks = pygame.time.get_ticks()
    info = rig_body(name, round(RIG_H * 1.15), frame, (ticks // 120) % 8, (ticks + 500) % 3100 < 140)
    r, h = RIG[name], info["h"]
    img = info["img"] if face > 0 else pygame.transform.flip(info["img"], True, False)
    mid = info["mid"] if face > 0 else img.get_width() - info["mid"]
    left, top = (x + 5) * SS - mid, (y + 18) * SS - img.get_height()

    def P(p):
        px = p[0] if face > 0 else img.get_width() - p[0]
        return (px + left, p[1] + top)
    moved = dict(info, mid=mid + left, front=P(info["front"]), back=P(info["back"]))
    swing = (5 - g.swing) * .34 if g.swing > 0 else -1.1 + math.sin(app.t / 15) * .12
    kick = 0 if g.reloading else max(0, g.flash) * SS * .8
    aim = a + (g.reloading * .42 if g.reloading and hold_kind(gun) != "melee" else 0)
    main, other = hold_points(moved, gun, aim, swing, kick)
    bend = 1
    if other:
        draw_arm(sc, moved["back"], other, h, r["c"], r["s"], bend)
    else:
        step = math.sin(frame / 12 * math.tau) * h * .14 if frame < 12 else 0
        draw_arm(sc, moved["back"], (moved["back"][0] - face * h * .06 + step * face, moved["back"][1] + h * .24), h, r["c"], r["s"])
    sc.blit(img, (round(left), round(top)))
    return dict(grip=(main[0] / SS, main[1] / SS), front=lambda: draw_arm(sc, moved["front"], main, h, r["c"], r["s"], bend))


# ───── مردم لومینا: کاراکترهای تازه‌ی مخصوص ان‌پی‌سی ─────
SKINT = ((255, 219, 186), (238, 190, 150), (206, 150, 108), (158, 104, 72), (112, 74, 54))
HAIRC = ((44, 30, 34), (110, 66, 40), (168, 104, 48), (232, 188, 92), (196, 72, 48), (150, 150, 162), (232, 232, 240))
CLOTH = ((196, 66, 72), (64, 112, 186), (76, 146, 92), (214, 148, 56), (132, 84, 160), (44, 138, 146), (168, 112, 80),
         (222, 112, 146), (92, 96, 120), (232, 220, 196), (120, 160, 60), (60, 66, 98))
VILLAGER_NAMES = ("Dana", "Omid", "Lila", "Bruno", "Nika", "Farid", "Greta", "Hugo", "Sara", "Milo", "Anahita", "Otto", "Yara", "Kian",
                  "Petra", "Navid", "Ines", "Barman", "Tala", "Felix", "Roya", "Jonas", "Mina", "Arash", "Clara", "Sam", "Vida",
                  "Luca", "Parisa", "Noah", "Elsa", "Reza", "Ida", "Kaveh", "Wren", "Bahar")
_vill_cache = {}
# نقش‌ها: (جنسیت، مدل مو، لباس، کلاه، وسیله، ریش، سن)
_ROLE_LOOKS = {"Mira the Guide": ("f", "long", "dress", "none", "map", 0, "adult"), "Captain Rook": ("m", "short", "coat", "cap", "none", 2, "adult"),
               "Elder Wen": ("m", "bald", "robe", "none", "cane", 3, "old"), "Pip": ("m", "curly", "tunic", "none", "bread", 0, "child"),
               "Sister Nyra": ("f", "bun", "robe", "scarf", "book", 0, "adult"), "Madame Vivi": ("f", "curly", "dress", "sunhat", "bag", 0, "adult"),
               "Borin the Smith": ("m", "bald", "apron", "none", "hammer", 3, "adult"), "Luna the Keeper": ("f", "pony", "overall", "none", "bag", 0, "adult"),
               "Tailor Sen": ("m", "short", "vest", "cap", "glasses", 1, "adult"), "Healer Ama": ("f", "braid", "apron", "scarf", "basket", 0, "adult"),
               "Old Fisher": ("m", "short", "overall", "straw", "fish", 3, "old"), "Little Sol": ("f", "twin", "dress", "none", "balloon", 0, "child"),
               "Chef Momo": ("m", "short", "apron", "chef", "bread", 1, "adult"), "Rosa the Florist": ("f", "braid", "apron", "flower", "basket", 0, "adult")}


def villager_spec(name):
    rng = random.Random("v-" + name)
    look = _ROLE_LOOKS.get(name)
    if look:
        sex, hair, outfit, hat, item, beard, age = look
    else:
        sex = rng.choice("mf")
        age = rng.choices(("adult", "child", "old"), (6, 2, 2))[0]
        hair = rng.choice(("short", "curly", "bald", "spiky", "short") if sex == "m" else ("long", "bun", "pony", "braid", "twin", "curly"))
        outfit = rng.choice(("tunic", "vest", "coat", "overall", "apron", "robe") if sex == "m" else ("dress", "dress", "tunic", "apron", "coat", "overall"))
        hat = rng.choice(("none", "none", "none", "straw", "cap", "scarf", "sunhat", "beanie"))
        item = rng.choice(("none", "none", "basket", "bag", "bread", "book", "glasses", "broom", "fish", "balloon" if age == "child" else "none", "cane" if age == "old" else "none"))
        beard = rng.choice((0, 0, 1, 2)) if sex == "m" and age != "child" else 0
    return dict(sex=sex, hair=hair, outfit=outfit, hat=hat, item=item, beard=beard, age=age,
                skin=rng.choice(SKINT), hairc=rng.choice(HAIRC[5:]) if age == "old" else rng.choice(HAIRC[:5]),
                c1=rng.choice(CLOTH), c2=rng.choice(CLOTH), pants=rng.choice(((66, 54, 70), (90, 70, 52), (52, 70, 110), (80, 86, 72))))


def villager_art(name, frame, blink):
    """یک آدم عادی پیکسلی؛ frame 0..7 راه رفتن، 8 ایستاده"""
    key = (name, frame, blink)
    if key in _vill_cache:
        return _vill_cache[key]
    v = villager_spec(name)
    s = pygame.Surface((56, 76), pygame.SRCALPHA)
    R = lambda c, x, y, w, h, rad=0: pygame.draw.rect(s, c, (x, y, w, h), border_radius=rad)
    E = lambda c, x, y, w, h: pygame.draw.ellipse(s, c, (x, y, w, h))
    skin, hc, c1, c2 = v["skin"], v["hairc"], v["c1"], v["c2"]
    walk = frame < 8
    ph = frame / 8 * math.tau
    sw = math.sin(ph) if walk else 0
    b = -round(abs(sw) * 2) if walk else 0
    child = v["age"] == "child"
    cx, top = 28, (20 if child else 8) + b
    hip = 56 if child else 50
    hair = v["hair"]
    if hair == "long":
        E(shade(hc, .7), cx - 14, top + 3, 24, 34)
    if hair in ("pony", "braid"):
        for i in range(5 if hair == "braid" else 3):
            E(shade(hc, .8), cx - 17 - (i if hair == "pony" else 0) + round(sw * i * .5), top + 9 + i * 5, 9, 8)
    for side in (-1, 1):  # پاها
        step = sw * side
        lx = cx - 5 + side * 4 + round(step * 5)
        lift = round(max(0, math.cos(ph) * side) * 3) if walk else 0
        R(v["pants"], lx, hip + b, 8, 72 - hip - b - lift - 3, 2)
        R((70, 44, 34), lx, 68 - lift, 11, 6, 3)
        R((120, 84, 60), lx + 2, 68 - lift, 6, 2)
    body_top = top + 24
    bh = hip - body_top + b + 4
    back_arm = (cx - 10 - round(sw * 5), body_top + 14)
    pygame.draw.line(s, shade(c1, .7), (cx - 8, body_top + 4), back_arm, 6)
    pygame.draw.circle(s, shade(skin, .85), back_arm, 3)
    outfit = v["outfit"]
    if outfit in ("dress", "robe", "coat"):
        low = 68 if outfit != "coat" else 61
        pygame.draw.polygon(s, c1, [(cx - 9, body_top), (cx + 9, body_top), (cx + 14 + round(sw * 2), low), (cx - 14 + round(sw * 2), low)])
        pygame.draw.polygon(s, shade(c1, .72), [(cx + 3, body_top), (cx + 9, body_top), (cx + 14 + round(sw * 2), low), (cx + 6 + round(sw), low)])
        R(c2, cx - 13 + round(sw * 2), low - 4, 26, 3)
    else:
        R(c1, cx - 10, body_top, 20, bh, 4)
        R(shade(c1, .72), cx + 4, body_top + 1, 6, bh - 2, 3)
        R(shade(c1, 1.25), cx - 8, body_top + 3, 3, bh - 8)
    if outfit == "vest":
        R((236, 232, 220), cx - 3, body_top, 8, bh - 4), R(c2, cx - 10, body_top, 7, bh, 3), R(c2, cx + 5, body_top, 5, bh, 2)
    elif outfit == "apron":
        R((238, 232, 214), cx - 6, body_top + 7, 14, bh + 5, 3), R((200, 190, 170), cx - 3, body_top + 14, 8, 6, 2)
    elif outfit == "overall":
        R(c2, cx - 8, body_top + 9, 16, bh - 7, 2), R(c2, cx - 7, body_top, 3, 10), R(c2, cx + 4, body_top, 3, 10)
        pygame.draw.circle(s, GOLD, (cx - 5, body_top + 11), 2), pygame.draw.circle(s, GOLD, (cx + 5, body_top + 11), 2)
    elif outfit == "coat":
        R(shade(c1, .5), cx, body_top + 2, 2, 26)
        for i in range(3):
            pygame.draw.circle(s, GOLD, (cx + 4, body_top + 6 + i * 7), 1)
    R((86, 56, 40), cx - 10, hip + b - 2, 20, 3), R(GOLD, cx + 1, hip + b - 2, 4, 3)
    # سر
    E(skin, cx - 11, top + 2, 24, 25)
    E(shade(skin, .86), cx - 12, top + 14, 6, 8)
    if hair != "bald":
        E(hc, cx - 13, top - 2, 27, 16)
        R(hc, cx - 13, top + 6, 8, 13, 3)
        for i in range(4):
            pygame.draw.polygon(s, hc, [(cx - 8 + i * 5, top + 8), (cx - 2 + i * 5, top + 7), (cx - 7 + i * 5, top + 12 + i % 2 * 2)])
        pygame.draw.arc(s, shade(hc, 1.6), (cx - 9, top, 19, 12), .6, 2.4, 2)
    if hair == "curly":
        for i in range(7):
            E(shade(hc, .9 + (i % 2) * .25), cx - 16 + i * 4, top - 3 + abs(i - 3) * 2, 9, 9)
    elif hair == "bun":
        E(hc, cx - 14, top - 7, 13, 12)
    elif hair == "twin":
        for dx in (-19, 11):
            E(hc, cx + dx + round(sw), top + 8, 10, 15), R(c2, cx + dx + 2, top + 8, 6, 3)
    elif hair == "spiky":
        for i in range(5):
            pygame.draw.polygon(s, hc, [(cx - 12 + i * 5, top + 4), (cx - 8 + i * 5, top - 7 + i % 2 * 3), (cx - 4 + i * 5, top + 4)])
    for ex in (cx + 1, cx + 8):  # چشم‌ها
        if blink:
            R((70, 40, 36), ex, top + 16, 4, 1)
        else:
            R((250, 250, 255), ex, top + 13, 4, 5), R((40, 30, 50), ex + 2, top + 14, 2, 4), R((255, 255, 255), ex + 2, top + 14, 1, 1)
        R(shade(hc, .7), ex, top + 11, 4, 1)
    R((240, 140, 130), cx - 1, top + 19, 3, 2), R((150, 70, 66), cx + 5, top + 21, 4, 1)
    if v["beard"]:
        if v["beard"] >= 2:
            E(hc, cx - 3, top + 20, 16, 9 + (v["beard"] - 2) * 9)
        R(hc, cx + 1, top + 19, 11, 3, 1)
    if v["age"] == "old":
        R(shade(skin, .78), cx + 1, top + 19, 2, 1), R(shade(skin, .78), cx + 11, top + 19, 2, 1)
    hat = v["hat"]
    if hat in ("straw", "sunhat"):
        col = (226, 190, 100) if hat == "straw" else c2
        E(shade(col, .8), cx - 19, top + 1, 39, 10), E(col, cx - 19, top, 39, 8), E(col, cx - 11, top - 8, 23, 15), R(shade(c1, .9), cx - 11, top, 23, 3)
    elif hat == "cap":
        E(c2, cx - 12, top - 4, 25, 14), R(shade(c2, .75), cx - 12, top + 4, 25, 4), R(shade(c2, .75), cx + 8, top + 5, 11, 3, 1)
    elif hat == "scarf":
        E(c2, cx - 14, top - 3, 28, 15), pygame.draw.polygon(s, c2, [(cx - 14, top + 6), (cx - 6, top + 6), (cx - 17, top + 24)])
    elif hat == "beanie":
        E(c2, cx - 12, top - 5, 26, 17), R(shade(c2, 1.3), cx - 12, top + 5, 26, 4, 2), E((245, 245, 245), cx - 3, top - 9, 8, 8)
    elif hat == "chef":
        for dx in (-10, -3, 4):
            E((250, 250, 250), cx + dx - 2, top - 11, 12, 13)
        R((240, 240, 240), cx - 10, top - 2, 22, 8, 2)
    elif hat == "flower":
        for i in range(6):
            E(((255, 110, 150), (255, 220, 80), (170, 130, 255))[i % 3], cx - 13 + i * 4, top - 1 + abs(i - 2), 6, 6)
    # دست جلویی و وسیله
    item = v["item"]
    hand = (cx + 9 + round(sw * 5), body_top + 15)
    if item in ("basket", "bread", "book", "map", "fish"):
        hand = (cx + 13, body_top + 12)
    pygame.draw.line(s, shade(c1, 1.1), (cx + 6, body_top + 4), hand, 6)
    hx, hy = hand
    if item == "basket":
        pygame.draw.arc(s, (130, 90, 50), (hx - 7, hy - 4, 14, 14), 0, math.pi, 2), R((180, 128, 70), hx - 8, hy + 3, 16, 10, 3)
        for i in range(3):
            E(((220, 70, 70), (250, 200, 60), (100, 180, 80))[i], hx - 7 + i * 5, hy, 6, 6)
    elif item == "bread":
        E((188, 122, 56), hx - 6, hy - 3, 17, 9), E((240, 188, 108), hx - 4, hy - 3, 13, 5)
    elif item == "book":
        R((150, 52, 62), hx - 4, hy - 7, 11, 14, 1), R((246, 238, 214), hx - 2, hy - 5, 7, 10)
    elif item == "map":
        R((240, 220, 170), hx - 4, hy - 7, 15, 12, 1), pygame.draw.lines(s, (180, 80, 60), False, [(hx - 2, hy), (hx + 3, hy - 4), (hx + 9, hy - 1)], 1)
    elif item == "fish":
        E((130, 180, 210), hx - 5, hy, 15, 8), pygame.draw.polygon(s, (100, 150, 185), [(hx - 4, hy + 4), (hx - 9, hy), (hx - 9, hy + 8)])
    elif item == "bag":
        R(shade(c2, .8), hx - 6, hy + 2, 13, 13, 4), pygame.draw.arc(s, shade(c2, 1.2), (hx - 4, hy - 4, 9, 12), 0, math.pi, 2)
    elif item == "broom":
        pygame.draw.line(s, (130, 90, 54), (hx - 2, hy - 18), (hx + 5, 68), 3), pygame.draw.polygon(s, (214, 176, 84), [(hx + 3, 60), (hx + 7, 60), (hx + 13, 74), (hx - 2, 74)])
    elif item == "cane":
        pygame.draw.line(s, (110, 76, 48), (hx, hy), (hx + 5, 72), 3), pygame.draw.arc(s, (110, 76, 48), (hx - 6, hy - 5, 9, 10), 0, math.pi, 3)
    elif item == "hammer":
        pygame.draw.line(s, (130, 90, 54), (hx, hy + 5), (hx + 6, hy - 9), 3), R((150, 158, 176), hx - 1, hy - 15, 16, 8, 2)
    elif item == "balloon":
        pygame.draw.line(s, (90, 90, 110), (hx, hy), (hx + 4 + round(sw * 2), 14), 1), E((240, 84, 104), hx - 4 + round(sw * 2), 0, 17, 20), E((255, 190, 200), hx + round(sw * 2), 4, 5, 6)
    elif item == "glasses":
        for ex in (cx, cx + 7):
            pygame.draw.rect(s, (50, 40, 60), (ex, top + 12, 6, 7), 1)
    pygame.draw.circle(s, skin, hand, 3)
    img = outline(s)
    _vill_cache[key] = img
    return img


def npc_image(look, frame, face=1, scale=.8):
    """look نام شخص است؛ قاب‌های 0..11 راه رفتن و 12 و 13 ایستاده"""
    ticks = pygame.time.get_ticks()
    fr = frame * 2 // 3 % 8 if frame < 12 else 8
    img = villager_art(look, fr, (ticks + len(look) * 411) % 2900 < 140)
    return pygame.transform.flip(img, True, False) if face < 0 else img


# ان‌پی‌سی‌ها دیگر از اسکین‌ها استفاده نمی‌کنند؛ نام هر شخص ظاهرش را می‌سازد
NPCS[:] = [(n[0], n[0]) + tuple(n[2:]) for n in NPCS]
FOLK_LINES = ("Lovely weather in Lumina today.", "The market opens early. Don't be late!", "My cousin swears the tower never ends.",
              "Fresh bread and warm lamps. Home.", "I saw you clear the road. Thank you!", "Watch the river, it's deeper than it looks.",
              "The fountain grants wishes. Mostly small ones.", "Stay safe out there, hero.")
_rng = random.Random(12)
FOLK = set(VILLAGER_NAMES)
for _i, _name in enumerate(VILLAGER_NAMES):
    while True:  # پخش در خیابان‌ها و میدان
        _x, _y = _rng.randrange(90, 1150), _rng.randrange(150, 800)
        if not 895 < _x < 1035 and all(math.hypot(_x - n[2], _y - n[3]) > 48 for n in NPCS):
            break
    NPCS.append((_name, _name, _x, _y, "talk", FOLK_LINES[_i % len(FOLK_LINES)]))


def npc_dress(app, n, x, y, t, face):
    """پلاک اسم؛ برای رهگذرها فقط وقتی نزدیک باشی"""
    name, role = n[0], n[4]
    sc = app.screen
    if name in FOLK:
        px, py = app.tpos
        if math.hypot(n[2] - px, n[3] - py) > 75:
            return
    col = ROLE_COL[role]
    width = app.fonts[14].size(name)[0] / SS + 10
    D.rect(sc, (20, 14, 40), (x - width / 2, y - 49, width, 11), radius=5)
    D.rect(sc, col, (x - width / 2, y - 49, width, 11), .7, radius=5)
    app.text(name, x, y - 43.5, 14, (255, 255, 255))


# ═════════════════ آپدیت ۸: تصویر اصلی اسکین‌ها (بدون برش) و مردم زیباتر ═════════════════
ART = json.loads('{"Hero":{"e":[63,76,30],"s":[248,187,161],"m":[90.6,71.2],"hb":[69.5,4.1,0.34,30.0,37],"b":[417,809,120,148]},"Archer":{"e":[50,60,26],"s":[247,191,168],"m":[54.6,61.1],"hb":[55.0,0.0,0.338,26.0,38],"b":[1618,809,136,136]},"Soldier":{"e":[38,54,25],"s":[242,175,152],"m":[62.4,58.4],"hb":[46.0,0.7,0.326,25.0,35],"b":[1513,809,103,138]},"Detective":{"e":[42,56,24],"s":[236,181,158],"m":[89.6,70.8],"hb":[49.0,1.4,0.236,24.0,32],"b":[979,809,89,144]},"Monk":{"e":[46,60,18],"s":[246,183,151],"m":[88.5,66.0],"hb":[53.0,0.0,0.272,18.0,30],"b":[1756,809,85,136]},"Forest":{"e":[52,64,24],"s":[242,183,157],"m":[76.0,59.4],"hb":[58.0,2.0,0.34,24.0,32],"b":[771,809,113,147]},"Miner":{"e":[44,56,24],"s":[232,177,151],"m":[70.7,65.2],"hb":[50.0,1.4,0.333,24.0,32],"b":[1070,809,124,144]},"Cowboy":{"e":[42,56,24],"s":[234,176,160],"m":[77.7,69.6],"hb":[49.0,0.0,0.34,24.0,34],"b":[539,809,106,148]},"Gladiator":{"e":[0,0,-1],"s":[226,200,126],"m":[83.5,68.4],"hb":[51.5,0.0,0.318,23.1,34],"b":[647,809,122,148]},"Hacker":{"e":[60,68,-1],"s":[228,190,151],"m":[91.7,71.2],"hb":[54.0,0.0,0.15,23.1,34],"b":[1196,809,111,144]},"Diver":{"e":[0,0,-1],"s":[207,166,114],"m":[87.2,66.4],"hb":[51.0,0.0,0.303,23.1,34],"b":[1843,809,79,132]},"Firefighter":{"e":[55,67,27],"s":[232,178,164],"m":[87.8,66.4],"hb":[61.0,2.9,0.34,27.0,34],"b":[1428,809,83,140]},"Santa":{"e":[62,72,22],"s":[226,188,174],"m":[89.7,55.2],"hb":[67.0,0.0,0.34,22.0,42],"b":[1309,809,117,144]},"Ninja":{"e":[53,68,19],"s":[236,175,155],"m":[85.1,64.8],"hb":[60.5,0.0,0.289,19.0,32],"b":[1523,629,111,159]},"Pirate":{"e":[48,60,21],"s":[230,178,162],"m":[81.8,64.8],"hb":[54.0,0.0,0.34,21.0,32],"b":[497,629,120,165]},"Knight":{"e":[0,0,-1],"s":[217,189,184],"m":[90.5,67.2],"hb":[55.0,0.0,0.261,24.5,36],"b":[727,629,102,161]},"Viking":{"e":[52,64,27],"s":[222,179,161],"m":[88.2,64.4],"hb":[58.0,5.7,0.327,27.0,36],"b":[1636,629,119,159]},"Ronin":{"e":[56,66,25],"s":[218,159,120],"m":[86.6,65.6],"hb":[61.0,2.5,0.34,25.0,32],"b":[0,809,103,157]},"Kunoichi":{"e":[52,64,24],"s":[248,195,183],"m":[79.7,71.6],"hb":[58.0,2.5,0.34,24.0,34],"b":[831,629,117,160]},"Geisha":{"e":[55,66,23],"s":[246,197,187],"m":[88.8,72.8],"hb":[60.5,0.6,0.333,23.0,32],"b":[619,629,106,165]},"Druid":{"e":[50,63,22],"s":[234,179,149],"m":[76.1,67.6],"hb":[56.5,7.5,0.34,22.0,32],"b":[950,629,113,160]},"Steampunk":{"e":[46,58,27],"s":[223,181,138],"m":[75.6,67.2],"hb":[52.0,4.4,0.289,27.0,32],"b":[1757,629,110,159]},"Robot":{"e":[0,0,-1],"s":[232,184,150],"m":[88.6,68.4],"hb":[54.0,3.8,0.263,23.1,34],"b":[1065,629,118,160]},"Samurai":{"e":[0,0,-1],"s":[211,171,155],"m":[86.6,68.4],"hb":[52.0,2.5,0.283,24.5,36],"b":[1869,629,114,159]},"Wizard":{"e":[53,63,25],"s":[230,167,153],"m":[85.9,55.2],"hb":[58.0,1.2,0.34,25.0,34],"b":[1185,629,123,160]},"Astronaut":{"e":[0,0,-1],"s":[232,184,150],"m":[87.7,65.6],"hb":[51.0,0.0,0.34,23.1,34],"b":[886,809,91,146]},"Pharaoh":{"e":[54,66,23],"s":[238,185,148],"m":[90.0,67.2],"hb":[60.0,0.0,0.306,23.0,34],"b":[1310,629,90,160]},"Spartan":{"e":[0,0,-1],"s":[216,182,120],"m":[81.1,71.2],"hb":[49.0,0.0,0.231,24.5,36],"b":[1402,629,119,160]},"Vampire":{"e":[50,60,17],"s":[232,219,223],"m":[82.9,64.7],"hb":[55.0,0.0,0.284,17.0,32],"b":[211,809,109,155]},"Cyberpunk":{"e":[58,69,22],"s":[250,202,189],"m":[88.0,67.6],"hb":[63.5,0.6,0.34,22.0,32],"b":[105,809,104,156]},"Assassin":{"e":[55,66,22],"s":[228,178,162],"m":[90.0,67.5],"hb":[60.5,0.0,0.29,22.0,34],"b":[322,809,93,155]},"King":{"e":[55,66,19],"s":[228,192,178],"m":[74.9,58.4],"hb":[60.5,0.0,0.249,19.0,34],"b":[1406,362,124,181]},"Phoenix":{"e":[49,58,23],"s":[243,197,171],"m":[75.4,62.4],"hb":[53.5,7.5,0.225,23.0,34],"b":[248,629,124,173]},"Void":{"e":[53,62,-1],"s":[232,184,150],"m":[71.8,54.4],"hb":[51.0,2.3,0.34,23.1,34],"b":[127,629,119,175]},"Necromancer":{"e":[49,59,27],"s":[235,197,187],"m":[79.0,72.4],"hb":[54.0,15.5,0.271,27.0,34],"b":[1532,362,121,181]},"Paladin":{"e":[53,66,22],"s":[233,181,157],"m":[81.7,67.6],"hb":[59.5,1.2,0.302,22.0,34],"b":[374,629,121,172]},"Pahlevan":{"e":[49,61,22],"s":[231,184,161],"m":[75.9,64.4],"hb":[55.0,0.6,0.253,22.0,32],"b":[1892,362,124,178]},"Frost Queen":{"e":[53,61,27],"s":[243,218,215],"m":[80.7,64.4],"hb":[57.0,2.8,0.204,27.0,34],"b":[1655,362,117,181]},"Demon":{"e":[48,56,20],"s":[211,129,121],"m":[75.4,64.4],"hb":[52.0,8.4,0.219,20.0,32],"b":[0,629,125,178]},"Angel":{"e":[47,58,20],"s":[248,201,148],"m":[83.3,63.6],"hb":[52.5,0.0,0.15,20.0,30],"b":[1774,362,116,179]},"Braille":{"e":[50,60,11],"s":[232,183,188],"m":[73.7,41.6],"hb":[55.0,0.0,0.17,11.0,16],"b":[707,362,141,256]},"Braille Crimson Gown":{"e":[52,60,9],"s":[236,189,190],"m":[71.6,46.0],"hb":[56.0,0.0,0.17,9.0,15],"b":[1002,362,170,241]},"Braille Duelist":{"e":[57,65,9],"s":[233,189,192],"m":[83.8,46.4],"hb":[61.0,0.0,0.17,9.0,16],"b":[1707,0,170,265]},"Braille Executive":{"e":[64,73,9],"s":[233,189,193],"m":[89.2,50.4],"hb":[68.5,0.0,0.17,9.0,17],"b":[850,362,150,253]},"Braille Moon Bride":{"e":[49,57,10],"s":[235,171,173],"m":[74.5,47.6],"hb":[53.0,0.0,0.158,10.0,15],"b":[0,362,200,265]},"Braille Night Dress":{"e":[54,64,10],"s":[237,197,201],"m":[86.3,46.4],"hb":[59.0,0.0,0.17,10.0,16],"b":[202,362,148,265]},"Braille Off Duty":{"e":[44,55,11],"s":[239,188,193],"m":[76.4,46.4],"hb":[49.5,0.0,0.17,11.0,17],"b":[1174,362,119,241]},"Braille Sakura Kimono":{"e":[51,60,9],"s":[234,183,184],"m":[76.6,49.2],"hb":[55.5,0.0,0.158,9.0,16],"b":[352,362,200,265]},"Braille Streetwear":{"e":[50,60,13],"s":[232,186,185],"m":[76.3,52.4],"hb":[55.0,2.1,0.17,13.0,19],"b":[1295,362,109,237]},"Braille Wanderer":{"e":[51,60,10],"s":[239,199,201],"m":[85.9,51.2],"hb":[55.5,0.0,0.17,10.0,16],"b":[554,362,151,265]},"Tenny":{"e":[56,66,11],"s":[249,227,216],"m":[90.0,66.0],"hb":[61.0,1.1,0.156,11.0,14],"b":[0,0,161,360]},"Tenny Academy":{"e":[53,62,11],"s":[235,209,198],"m":[8.3,53.6],"hb":[57.5,0.6,0.15,11.0,15],"b":[163,0,174,360]},"Tenny Astral Prince":{"e":[48,59,11],"s":[241,219,198],"m":[83.8,54.0],"hb":[53.5,0.6,0.167,11.0,15],"b":[339,0,188,360]},"Tenny Battle":{"e":[57,68,11],"s":[243,218,205],"m":[90.2,47.6],"hb":[62.5,0.0,0.15,11.0,16],"b":[529,0,147,360]},"Tenny Cozy Hoodie":{"e":[0,0,-1],"s":[240,213,207],"m":[74.8,43.6],"hb":[47.0,0.0,0.169,11.6,17],"b":[678,0,149,360]},"Tenny Frost Fang":{"e":[44,54,10],"s":[246,220,206],"m":[83.2,48.4],"hb":[49.0,0.0,0.15,10.0,16],"b":[829,0,206,360]},"Tenny Midnight Cloak":{"e":[46,57,10],"s":[244,224,215],"m":[24.4,39.2],"hb":[51.5,0.3,0.158,10.0,14],"b":[1037,0,172,360]},"Tenny Samurai":{"e":[55,66,10],"s":[243,222,211],"m":[91.5,55.2],"hb":[60.5,0.0,0.15,10.0,15],"b":[1211,0,169,360]},"Tenny Solar Sovereign":{"e":[46,56,13],"s":[229,200,167],"m":[83.2,50.0],"hb":[51.0,1.1,0.158,13.0,17],"b":[1382,0,181,360]},"Tenny Summer":{"e":[45,56,10],"s":[246,225,213],"m":[84.5,30.0],"hb":[50.5,0.0,0.156,10.0,15],"b":[1565,0,140,360]}}')
_art_atlas, _art_cache, _art_img = [None], {}, {}
_art_ready = os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "skins3.png"))


def art_base(name, height):
    key = (name, height)
    if key not in _art_cache:
        if _art_atlas[0] is None:
            _art_atlas[0] = pygame.image.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "skins3.png")).convert_alpha()
        src = _art_atlas[0].subsurface(pygame.Rect(ART[name]["b"]))
        size = (max(1, round(src.get_width() * height / src.get_height())), height)
        _art_cache[key] = (pygame.transform.scale if height > src.get_height() else pygame.transform.smoothscale)(src, size)
    return _art_cache[key]


def art_pose(name, height, frame, blink):
    """کل تصویر یک‌تکه حرکت می‌کند: هیچ برشی، دست مصنوعی یا موج‌خوردنی در کار نیست.
    خروجی: تصویر و محل دست اسکین در آن"""
    key = ("pose", name, height, frame, blink)
    if key in _art_cache:
        return _art_cache[key]
    base = art_base(name, height)
    w, h = base.get_size()
    info = ART[name]
    img = base
    ex1, ex2, ey = info["e"]
    if blink and ey >= 0:
        img = base.copy()
        ew, eh = max(2, int(h * .03)), max(2, int(h * .018))
        for ex in (ex1, ex2):
            x, y = w * ex / 100, h * ey / 100
            pygame.draw.rect(img, info["s"], (round(x - ew / 2), round(y - eh / 2), ew, eh))
            pygame.draw.line(img, (60, 34, 36), (round(x - ew / 2), round(y + eh / 2 - 1)), (round(x + ew / 2), round(y + eh / 2 - 1)))
    hx, hy = w * info["m"][0] / 100, h * info["m"][1] / 100
    lean, bob = 0.0, 0
    if frame < 12:  # دویدن: فقط یک خم و جهش ملایمِ کل بدن
        lean, bob = 3.5, -round(abs(math.sin(frame / 12 * math.tau)) * h * .035)
    elif frame == 14:
        lean = 6
    canvas = pygame.Surface((w + int(h * .16), h + int(h * .1)), pygame.SRCALPHA)
    ox, oy = (canvas.get_width() - w) // 2, canvas.get_height() - h
    canvas.blit(img, (ox, oy))
    if lean:  # چرخش حول کف پا
        rot = pygame.transform.rotate(canvas, -lean)
        pivot = pygame.math.Vector2(0, canvas.get_height() / 2)
        rect = rot.get_rect(center=(canvas.get_width() / 2, canvas.get_height()) - pivot.rotate(lean))
        out = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        out.blit(rot, rect)
        hand = pygame.math.Vector2(ox + hx - canvas.get_width() / 2, oy + hy - canvas.get_height()).rotate(lean)
        hand = (hand.x + canvas.get_width() / 2, hand.y + canvas.get_height() + bob)
    else:
        out, hand = canvas, (ox + hx, oy + hy + bob)
    if bob:
        moved = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        moved.blit(out, (0, bob))
        out = moved
    _art_cache[key] = (out, hand)
    return out, hand


def _rest_angle(gun):
    return -.55 if hold_kind(gun) == "melee" else .08


_skin_image7 = skin_image


def skin_image(name, frame, face=1, scale=1.0):
    if name not in SKIN_DATA:  # مردم شهر
        img = villager_art(name, 8, False)
        h = int(82 * scale) + 2
        img = pygame.transform.smoothscale(img, (int(img.get_width() * h / img.get_height()), h))
        return pygame.transform.flip(img, True, False) if face < 0 else img
    if name not in ART or not _art_ready:
        return _old_skin_image(name, frame, face, scale)
    ticks = pygame.time.get_ticks()
    blink = (ticks + len(name) * 1073) % 3100 < 130
    gun = S["gun"]
    worn = S["acc"] if name == S["skin"] else {}
    key = (name, frame, face, scale, gun, blink, tuple(worn.values()), ticks // 130 % 8 if worn else 0)
    img = _art_img.get(key)
    if img is None:
        if len(_art_img) > 300:
            _art_img.clear()
        height = max(8, round(61 * scale))
        body, hand = dressed_pose(name, height, frame, blink)
        W_ = max(int(height * 1.9), body.get_width())
        img = pygame.Surface((W_, int(82 * scale) + 2), pygame.SRCALPHA)
        left, top = (W_ - body.get_width()) // 2, round(76 * scale) - body.get_height()

        img.blit(body, (left, top))
        blit_gun(img, gun, (left + hand[0], top + hand[1]), _rest_angle(gun), max(.3, height / 135))
        if face < 0:
            img = pygame.transform.flip(img, True, False)
        _art_img[key] = img
    return img


def rig_in_game(app, sc, g, frame, x, y, mouse):
    """اسکین اصلی داخل مرحله؛ سلاح از دست خود کاراکتر می‌چرخد"""
    name = S["skin"]
    if name not in ART or not _art_ready:
        img = _old_skin_image(name, frame, g.face, 1.05)
        sc.blit(img, (int((x + 5) * SS - img.get_width() / 2), int((y + 18) * SS - 76 * 1.05)))
        return None
    a = math.atan2(mouse[1] - y - 9, mouse[0] - x - 5)
    face = 1 if math.cos(a) >= 0 else -1
    body, hand = dressed_pose(name, round(64 * 1.15), frame, (pygame.time.get_ticks() + 500) % 3100 < 130)
    img = body if face > 0 else pygame.transform.flip(body, True, False)
    hx = hand[0] if face > 0 else body.get_width() - hand[0]
    left, top = (x + 5) * SS - img.get_width() / 2, (y + 18) * SS - img.get_height()
    sc.blit(img, (round(left), round(top)))
    return dict(grip=((left + hx) / SS, (top + hand[1]) / SS), front=lambda: None)


_hero8 = App.hero


def _hero_any(self, x, y, name, scale=1.0, walk=None, face=1):
    if name in SKIN_DATA:
        return _hero8(self, x, y, name, scale, walk, face)
    img = skin_image(name, 12, face, scale)
    self.screen.blit(img, img.get_rect(midbottom=(int(x * SS), int(y * SS) + 4)))


App.hero = _hero_any


# ───── مردم لومینا، نسخه‌ی زیباتر: نقاشی چهار برابر و کوچک‌سازی نرم ─────
EYE_COL = ((86, 140, 220), (122, 86, 60), (80, 160, 110), (150, 100, 190), (190, 130, 60))
_vill_cache.clear()


def villager_art(name, frame, blink):
    """frame 0..7 راه رفتن، 8 ایستاده"""
    key = (name, frame, blink)
    if key in _vill_cache:
        return _vill_cache[key]
    v = villager_spec(name)
    K = 4
    s = pygame.Surface((64 * K, 88 * K), pygame.SRCALPHA)

    def E(c, x, y, w, h):
        pygame.draw.ellipse(s, c, (x * K, y * K, w * K, h * K))

    def R(c, x, y, w, h, r=0):
        pygame.draw.rect(s, c, (x * K, y * K, w * K, h * K), border_radius=int(r * K))

    def P(c, *pts):
        pygame.draw.polygon(s, c, [(x * K, y * K) for x, y in pts])

    def L(c, a, b, w):
        pygame.draw.line(s, c, (a[0] * K, a[1] * K), (b[0] * K, b[1] * K), int(w * K))
        for p in (a, b):
            pygame.draw.circle(s, c, (p[0] * K, p[1] * K), w * K / 2)

    def lit(c, k):
        return shade(c, k)
    rng = random.Random("e-" + name)
    eye = rng.choice(EYE_COL)
    skin, hc, c1, c2 = v["skin"], v["hairc"], v["c1"], v["c2"]
    c1, c2 = mix(c1, (255, 244, 236), .12), mix(c2, (255, 244, 236), .12)  # رنگ‌های ملایم‌تر
    walk = frame < 8
    ph = frame / 8 * math.tau
    sw = math.sin(ph) if walk else 0
    b = -abs(sw) * 1.5 if walk else 0
    child, female = v["age"] == "child", v["sex"] == "f"
    cx, top = 32, (21 if child else 15) + b
    body = top + 34
    hip = body + (12 if child else 17)
    ground = 85
    hair = v["hair"]
    # موهای پشت
    if hair in ("long", "braid", "pony"):
        if hair == "long":
            P(lit(hc, .72), (cx - 17, top + 14), (cx + 17, top + 14), (cx + 19, top + 48), (cx + 9, top + 53), (cx - 9, top + 53), (cx - 19, top + 48))
            E(lit(hc, .72), cx - 19, top + 36, 14, 18), E(lit(hc, .72), cx + 5, top + 36, 14, 18)
        else:
            for i in range(6 if hair == "braid" else 5):
                size = 12 - i * (1.2 if hair == "braid" else .9)
                E(lit(hc, .8 + (i % 2) * .15), cx - 19 - (i * 1.4 if hair == "pony" else 0) + sw * i * .4 - size / 2 + 3, top + 16 + i * 6, size, size)
            E(c2, cx - 21, top + 13, 8, 8)
    # پاها و کفش
    for side in (-1, 1):
        step = sw * side
        lift = max(0, math.cos(ph) * side) * 3.5 if walk else 0
        foot = (cx + side * 5 + step * 5, ground - 4 - lift)
        L(lit(v["pants"], .9 if side < 0 else 1.1), (cx + side * 4.5, hip - 1), foot, 7)
        E((74, 46, 40), foot[0] - 5, foot[1] - 2.5, 12, 7.5)
        E((140, 96, 70), foot[0] - 2, foot[1] - 1.5, 6, 2.5)
    # دست پشتی
    hand_b = (cx - 14 - sw * 5, body + 13)
    L(lit(c1, .72), (cx - 8, body + 4), hand_b, 6.5)
    E(lit(skin, .88), hand_b[0] - 3, hand_b[1] - 2, 6.5, 6.5)
    outfit = v["outfit"]
    flare = sw * 1.5
    if outfit in ("dress", "robe", "coat") or (female and outfit == "tunic"):
        low = {"coat": hip + 7, "tunic": hip + 5}.get(outfit, ground - 7)
        pts = [(cx - 8, body), (cx + 8, body), (cx + 11, body + 11), (cx + 15 + flare, low), (cx + 7 + flare, low + 2),
               (cx + flare, low), (cx - 7 + flare, low + 2), (cx - 15 + flare, low), (cx - 11, body + 11)]
        P(c1, *pts)
        P(lit(c1, .76), (cx + 4, body + 2), (cx + 8, body), (cx + 11, body + 11), (cx + 15 + flare, low), (cx + 7 + flare, low + 2))
        P(lit(c1, 1.16), (cx - 7, body + 3), (cx - 3, body + 3), (cx - 7 + flare, low - 2), (cx - 12 + flare, low - 2))
        L(c2, (cx - 13 + flare, low - 2.5), (cx + 13 + flare, low - 2.5), 2)
        E(c1, cx - 10, body - 2, 20, 13)
    else:
        R(c1, cx - 11, body - 1, 22, hip - body + 4, 8)
        R(lit(c1, .76), cx + 4, body + 2, 7, hip - body - 1, 5)
        R(lit(c1, 1.18), cx - 8, body + 3, 3.5, hip - body - 7, 2)
    if outfit == "vest":
        P((244, 240, 230), (cx - 5, body), (cx + 6, body), (cx + 3, hip - 2), (cx - 2, hip - 2))
        R(c2, cx - 11, body + 1, 7.5, hip - body, 4), R(c2, cx + 4.5, body + 1, 6.5, hip - body, 4)
    elif outfit == "apron":
        R((248, 242, 226), cx - 7, body + 8, 15, hip - body + 5, 5), R((214, 204, 184), cx - 4, hip - 3, 9, 6, 2.5)
        L((248, 242, 226), (cx - 6, body + 9), (cx - 3, body), 1.6), L((248, 242, 226), (cx + 7, body + 9), (cx + 4, body), 1.6)
    elif outfit == "overall":
        R(c2, cx - 9, body + 8, 18, hip - body - 4, 4), R(c2, cx - 8, body, 3, 11, 1), R(c2, cx + 5, body, 3, 11, 1)
        E(GOLD, cx - 7, body + 9, 4, 4), E(GOLD, cx + 3, body + 9, 4, 4)
    elif outfit == "coat":
        P((246, 242, 232), (cx - 3, body), (cx + 6, body), (cx + 1.5, body + 9))
        for i in range(3):
            E(GOLD, cx + 1, body + 11 + i * 6, 3, 3)
    if outfit in ("dress", "robe", "apron", "tunic", "coat"):
        R((112, 74, 50), cx - 10.5, hip - 6, 21, 3.2, 1.5), R(GOLD, cx, hip - 6.5, 4.5, 4.2, 1)
    E((250, 246, 236), cx - 7, body - 3, 7, 7), E((250, 246, 236), cx + 1, body - 3, 7, 7)  # یقه
    # سر
    E(lit(skin, .86), cx - 17, top + 19, 7, 9)
    E(skin, cx - 15, top + 3, 31, 32)
    E(lit(skin, .9), cx - 15.5, top + 21, 5, 6)
    # چشم‌ها، ابرو، گونه و دهان
    for ex, ew in ((cx - 6, 8.5), (cx + 6.5, 8)):
        if blink:
            pygame.draw.arc(s, (70, 40, 40), (ex * K, (top + 18) * K, ew * K, 7 * K), math.pi * 1.1, math.pi * 1.9, int(1.5 * K))
        else:
            E((255, 255, 255), ex, top + 16, ew, 11.5)
            E(lit(eye, .55), ex + 1.6, top + 17, ew - 2.4, 10.5)
            E(eye, ex + 2.2, top + 21, ew - 3.6, 6)
            E((34, 24, 40), ex + 3, top + 19.5, ew - 5, 5.5)
            E((255, 255, 255), ex + 2.2, top + 18, 3, 3.4), E((255, 255, 255), ex + ew - 3, top + 23.5, 1.8, 1.8)
            L((52, 32, 40), (ex, top + 17.5), (ex + ew * .5, top + 15.5), 1.7), L((52, 32, 40), (ex + ew * .5, top + 15.5), (ex + ew, top + 17), 1.7)
            if female:
                L((52, 32, 40), (ex + ew, top + 17), (ex + ew + 2, top + 15), 1.2)
        L(lit(hc, .7), (ex + 1, top + 13), (ex + ew - 1, top + 12.4), 1.3)
    E((245, 148, 140), cx - 11, top + 26, 6, 3.6), E((245, 148, 140), cx + 12, top + 26, 4.5, 3.6)
    pygame.draw.arc(s, (150, 66, 66), ((cx + 1) * K, (top + 25) * K, 7 * K, 6 * K), math.pi * 1.15, math.pi * 1.85, int(1.4 * K))
    if v["beard"]:
        if v["beard"] >= 2:
            E(hc, cx - 10, top + 28, 27, 9 + (v["beard"] - 2) * 9)
            E(lit(hc, 1.18), cx - 5, top + 30, 9, 4)
        E(hc, cx - 3, top + 26, 9, 4.5), E(hc, cx + 4, top + 26, 9, 4.5)
    if v["age"] == "old":
        for ex in (cx - 9, cx + 15):
            L(lit(skin, .76), (ex, top + 24), (ex + 2, top + 25), .8)
    # موهای جلو
    if hair != "bald":
        E(hc, cx - 18, top - 3, 37, 21)
        R(hc, cx - 18, top + 7, 7.5, 17 if female else 12, 4)
        for i, (dx, drop) in enumerate(((-13, 16), (-6, 13), (1, 14.5), (8, 12), (13, 15))):
            P(hc, (cx + dx - 5, top + 5), (cx + dx + 6, top + 5), (cx + dx + (2 if i < 3 else -1), top + drop))
        pygame.draw.arc(s, lit(hc, 1.55), ((cx - 12) * K, (top) * K, 26 * K, 15 * K), .45, 2.5, int(2.4 * K))
        if female and hair in ("long", "braid", "bun"):
            E(hc, cx - 19, top + 14, 7, 20)
    else:
        E(lit(skin, 1.15), cx - 4, top + 6, 10, 5)
        E(hc, cx - 17, top + 16, 6, 10)
    if hair == "curly":
        for i in range(9):
            a = math.pi + i / 8 * math.pi
            E(lit(hc, .92 + (i % 2) * .2), cx + math.cos(a) * 16 - 5, top + 9 + math.sin(a) * 11 - 5, 12, 12)
    elif hair == "bun":
        E(hc, cx - 17, top - 10, 17, 16), E(lit(hc, 1.35), cx - 12, top - 7, 7, 4), E(c2, cx - 13, top + 2, 9, 4.5)
    elif hair == "twin":
        for dx in (-24, 14):
            E(hc, cx + dx + sw, top + 9, 12, 21), E(lit(hc, 1.3), cx + dx + 3 + sw, top + 14, 4, 8), E(c2, cx + dx + 3, top + 8, 8, 6)
    elif hair == "spiky":
        for i in range(6):
            P(hc, (cx - 17 + i * 6, top + 6), (cx - 11 + i * 6 + 2, top - 9 + (i % 2) * 4), (cx - 7 + i * 6, top + 6))
    hat = v["hat"]
    if hat in ("straw", "sunhat"):
        col = (238, 202, 112) if hat == "straw" else c2
        E(lit(col, .78), cx - 25, top + 2, 51, 13), E(col, cx - 25, top, 51, 11.5)
        E(col, cx - 14, top - 11, 29, 20), E(lit(col, 1.2), cx - 9, top - 8, 11, 6)
        R(lit(c1, .85), cx - 14, top - 1, 29, 4, 2)
    elif hat == "cap":
        E(c2, cx - 17, top - 6, 35, 19), R(lit(c2, .75), cx - 17, top + 5, 35, 5, 2.5), E(lit(c2, .7), cx + 8, top + 5, 18, 6), E(lit(c2, 1.3), cx - 9, top - 3, 10, 5)
    elif hat == "scarf":
        E(c2, cx - 19, top - 5, 39, 20), P(c2, (cx - 18, top + 6), (cx - 8, top + 8), (cx - 23, top + 30))
        for i in range(4):
            E((255, 250, 240), cx - 11 + i * 7, top - 1 + abs(i - 1.5) * 1.5, 2.5, 2.5)
    elif hat == "beanie":
        E(c2, cx - 17, top - 8, 35, 23), R(lit(c2, 1.25), cx - 17, top + 6, 35, 6, 3), E((252, 252, 252), cx - 5, top - 14, 11, 11)
    elif hat == "chef":
        for dx in (-13, -5, 3):
            E((252, 252, 252), cx + dx - 3, top - 15, 17, 18)
        R((238, 238, 244), cx - 14, top - 3, 30, 10, 3)
    elif hat == "flower":
        for i in range(6):
            col = ((255, 126, 164), (255, 220, 96), (180, 146, 255))[i % 3]
            x, y = cx - 14 + i * 5.6, top + 2 + abs(i - 2.5) * 1.3
            for k in range(5):
                E(col, x + math.cos(k * 1.256) * 2.6 - 2.4, y + math.sin(k * 1.256) * 2.6 - 2.4, 4.8, 4.8)
            E((255, 240, 170), x - 1.6, y - 1.6, 3.2, 3.2)
    # دست جلویی و وسیله
    item = v["item"]
    holding = item in ("basket", "bread", "book", "map", "fish")
    hx, hy = (cx + 15, body + 11) if holding else (cx + 13 + sw * 5, body + 14)
    L(lit(c1, 1.08), (cx + 7, body + 4), (hx, hy), 6.5)
    if item == "basket":
        pygame.draw.arc(s, (140, 96, 54), ((hx - 8) * K, (hy - 6) * K, 16 * K, 18 * K), 0, math.pi, int(2 * K))
        for i, col in enumerate(((232, 82, 82), (255, 206, 70), (112, 190, 90))):
            E(col, hx - 8 + i * 5.5, hy, 7, 7)
        R((188, 134, 74), hx - 9, hy + 4, 18, 10, 4), L((150, 102, 56), (hx - 8, hy + 8), (hx + 8, hy + 8), 1)
    elif item == "bread":
        E((196, 128, 58), hx - 7, hy - 4, 19, 11), E((246, 196, 114), hx - 5, hy - 4, 15, 6.5)
    elif item == "book":
        R((168, 60, 72), hx - 5, hy - 8, 12, 15, 1.5), R((250, 242, 220), hx - 3, hy - 6, 8, 11), R(GOLD, hx - 1, hy - 3, 4, 4, 1)
    elif item == "map":
        R((246, 228, 180), hx - 5, hy - 8, 16, 13, 1.5), L((196, 90, 70), (hx - 2, hy), (hx + 3, hy - 4), 1), L((196, 90, 70), (hx + 3, hy - 4), (hx + 8, hy - 1), 1)
    elif item == "fish":
        E((140, 192, 222), hx - 6, hy - 1, 17, 9), P((108, 160, 196), (hx - 5, hy + 3.5), (hx - 11, hy - 1), (hx - 11, hy + 8)), E((30, 30, 46), hx + 6, hy + 1, 2, 2)
    elif item == "bag":
        pygame.draw.arc(s, lit(c2, 1.2), ((hx - 4.5) * K, (hy - 4) * K, 10 * K, 13 * K), 0, math.pi, int(1.8 * K))
        R(lit(c2, .82), hx - 7, hy + 3, 15, 14, 5), E(GOLD, hx - 1.5, hy + 6, 4, 4)
    elif item == "broom":
        L((140, 98, 58), (hx - 2, hy - 20), (hx + 6, ground - 11), 3), P((226, 188, 92), (hx + 3, ground - 14), (hx + 9, ground - 14), (hx + 15, ground), (hx - 2, ground))
    elif item == "cane":
        L((124, 86, 54), (hx, hy), (hx + 5, ground - 2), 3), pygame.draw.arc(s, (124, 86, 54), ((hx - 8) * K, (hy - 6) * K, 11 * K, 12 * K), 0, math.pi, int(3 * K))
    elif item == "hammer":
        L((140, 98, 58), (hx, hy + 6), (hx + 6, hy - 10), 3), R((168, 178, 198), hx - 2, hy - 17, 17, 9, 3), R((216, 224, 240), hx, hy - 16, 12, 2.5, 1)
    elif item == "balloon":
        L((100, 100, 122), (hx, hy), (hx + 6 + sw * 2, 20), .7), E((246, 96, 118), hx - 3 + sw * 2, 1, 19, 22), E((255, 206, 214), hx + 1 + sw * 2, 5, 6, 8)
    elif item == "glasses":
        for ex in (cx - 7, cx + 5.5):
            pygame.draw.ellipse(s, (74, 58, 84), (ex * K, (top + 14.5) * K, 10.5 * K, 14 * K), int(1.3 * K))
        L((74, 58, 84), (cx + 3.5, top + 20), (cx + 5.5, top + 20), 1.2)
    E(skin, hx - 3.5, hy - 2.5, 7, 7)
    small = pygame.transform.smoothscale(s, (64 * 3 // 2, 88 * 3 // 2))
    # خط دورِ نرم و رنگی
    mask = pygame.mask.from_surface(small, 90)
    rim = mask.to_surface(setcolor=(58, 34, 56, 235), unsetcolor=(0, 0, 0, 0))
    out = pygame.Surface((small.get_width() + 4, small.get_height() + 4), pygame.SRCALPHA)
    for dx, dy in ((0, 2), (4, 2), (2, 0), (2, 4), (1, 1), (3, 3), (1, 3), (3, 1)):
        out.blit(rim, (dx, dy))
    out.blit(small, (2, 2))
    img = pygame.transform.smoothscale(out, (out.get_width() * 2 // 3, out.get_height() * 2 // 3))
    _vill_cache[key] = img
    return img


# ═════════════════ آپدیت ۹: تله‌ها و محیط هم‌تم، برج، اسکیل‌های یکتا و واردروب ═════════════════
def family(theme):
    return GROUP_OF.get(THEME_BG.get(theme, (0, "meadow"))[1], "forest")


# ───── تله‌ها: چهار نوع (زمینی، فورانی، غلتان، سقوطی) با ظاهر مخصوص هر خانواده‌ی تم ─────
_ginit9, _gupd9, _traps9 = Game.__init__, Game.update, App.traps_art


def _init_hz(self, n):
    _ginit9(self, n)
    spots = [("ground", r.x + 12) for r in self.spikes] + [("burst", x) for x in self.jets + self.axes] + [("roll", s[0]) for s in self.saws]
    rng = random.Random(n * 31)
    for x in range(700, self.width - 220, 640):
        spots.append(("fall", x + rng.randint(-60, 60)))
    if n > 1:
        for x in range(520, self.width - 260, 900):
            spots.append(("burst", x + rng.randint(-50, 50)))
    self.spikes, self.saws, self.axes, self.jets = [], [], [], []
    self.hz = []
    for kind, x in sorted(spots, key=lambda p: p[1]):
        if 300 < x < self.width - 180 and all(abs(x - h[1]) > 55 for h in self.hz) and not any(r.x - 30 < x < r.right + 30 for r in self.pits) \
                and (self.door is None or abs(x - self.door) > 60):
            self.hz.append([kind, x])


def hazard_state(g, kind, x):
    """(x, y, مرحله، پیشرفت) ؛ مرحله: idle / warn / hit"""
    t = g.tick
    if kind == "ground":
        return x, GROUND, "hit", 0
    if kind == "roll":
        return x + math.sin(t / 55 + x) * 70, GROUND - 9, "hit", t / 8
    if kind == "burst":
        p = (t + x) % 200
        return x, GROUND, "warn" if 95 <= p < 135 else "hit" if 135 <= p < 182 else "idle", min(1, (p - 135) / 10, (182 - p) / 10)
    p = (t + x * 3) % 210
    if p < 55:
        return x, -20, "warn", p / 55
    if p < 88:
        return x, -10 + (GROUND - 4) * ((p - 55) / 33) ** 1.6, "hit", 0
    return x, GROUND, "idle", (p - 88) / 30


def _update_hz(self, keys, mouse, firing):
    _gupd9(self, keys, mouse, firing)
    if self.state != "play" or self.room is not None:
        return
    body = self.p.rect()
    for kind, hx in getattr(self, "hz", ()):
        x, y, phase, _ = hazard_state(self, kind, hx)
        if phase != "hit":
            continue
        if kind == "ground":
            r = pygame.Rect(int(x) - 12, GROUND - 7, 24, 7)
        elif kind == "burst":
            r = pygame.Rect(int(x) - 9, GROUND - 54, 18, 54)
        else:
            r = pygame.Rect(int(x) - 8, int(y) - 8, 16, 16)
        if body.colliderect(r):
            self.hurt(10)


Game.__init__, Game.update = _init_hz, _update_hz


def hz_ground(sc, f, x, t):
    y = GROUND
    if f == "forest":  # بوته‌ی خار
        for i in range(5):
            bx = x - 12 + i * 6
            D.circle(sc, (50, 110, 56), (bx, y - 3), 5), D.line(sc, (90, 58, 40), (bx, y - 4), (bx + (i % 2) * 6 - 3, y - 11), 1.2)
            D.circle(sc, (230, 60, 90), (bx, y - 5), 1.4)
    elif f == "snow":  # خرده‌یخ
        for i, h in enumerate((9, 15, 11, 13)):
            bx = x - 12 + i * 7
            D.polygon(sc, (150, 214, 250), [(bx - 4, y), (bx, y - h), (bx + 4, y)]), D.polygon(sc, (236, 250, 255), [(bx - 1, y), (bx, y - h), (bx + 1, y - h * .4)])
    elif f == "desert":  # شن روان
        D.ellipse(sc, (176, 130, 70), (x - 18, y - 5, 36, 10))
        for i in range(3):
            r = (t / 3 + i * 6) % 17
            D.ellipse(sc, (226, 190, 120), (x - r, y - r * .28, r * 2, r * .56), .7)
        D.circle(sc, (240, 232, 210), (x + 6, y - 2), 3)
    elif f == "fire":  # حوضچه‌ی گدازه
        D.ellipse(sc, (90, 30, 30), (x - 19, y - 6, 38, 12)), D.ellipse(sc, (255, 110, 30), (x - 16, y - 5, 32, 8))
        for i in range(4):
            p = (t + i * 17) % 40
            D.circle(sc, (255, 210, 80), (x - 11 + i * 7, y - 2 - p * .25), max(.5, 3 - p / 14))
    elif f == "city":  # سیم برق‌دار
        D.rect(sc, (60, 66, 84), (x - 15, y - 9, 5, 9)), D.rect(sc, (60, 66, 84), (x + 10, y - 9, 5, 9))
        pts = [(x - 12 + i * 3, y - 7 + random.uniform(-3, 3)) for i in range(9)]
        D.lines(sc, (120, 230, 255), False, pts, 1.3), D.circle(sc, (255, 240, 120), pts[t % 9], 2)
    elif f == "cosmos":  # شکاف خلأ
        glow(sc, (170, 90, 255), x, y - 3, 20, 120)
        D.ellipse(sc, (20, 8, 40), (x - 15, y - 5, 30, 9))
        for i in range(5):
            a = t / 12 + i * 1.256
            D.circle(sc, (220, 170, 255), (x + math.cos(a) * 13, y - 4 + math.sin(a) * 5), 1.4)
    elif f == "gems":  # خوشه‌ی بلور
        for dx, h, c in ((-9, 10, (255, 110, 200)), (8, 12, (110, 200, 255)), (0, 16, (180, 130, 255))):
            D.polygon(sc, shade(c, .7), [(x + dx - 4, y), (x + dx - 2, y - h), (x + dx + 1, y)]), D.polygon(sc, c, [(x + dx, y), (x + dx - 2, y - h), (x + dx + 5, y - h * .5), (x + dx + 5, y)])
    elif f == "bog":  # حوضچه‌ی سم
        D.ellipse(sc, (60, 90, 30), (x - 18, y - 5, 36, 10)), D.ellipse(sc, (150, 220, 60), (x - 14, y - 4, 28, 7))
        for i in range(3):
            p = (t * .7 + i * 14) % 30
            D.circle(sc, (200, 255, 110), (x - 8 + i * 8, y - 3 - p * .4), 2.5 - p / 16, .8)
    elif f == "sea":  # شقایق دریایی
        for i in range(7):
            bx = x - 12 + i * 4
            D.line(sc, (255, 120, 150) if i % 2 else (255, 160, 90), (bx, y), (bx + math.sin(t / 10 + i) * 4, y - 9 - i % 3 * 3), 2)
    else:  # نیزه‌های تله‌ای قصر
        D.rect(sc, (110, 90, 130), (x - 15, y - 3, 30, 4))
        h = 9 + abs(math.sin(t / 24 + x)) * 6
        for i in range(4):
            bx = x - 10 + i * 7
            D.line(sc, (130, 100, 60), (bx, y - 2), (bx, y - h), 1.3), D.polygon(sc, GOLD, [(bx - 2.5, y - h), (bx, y - h - 6), (bx + 2.5, y - h)])


BURST_COL = dict(forest=(120, 200, 80), snow=(180, 230, 255), desert=(230, 190, 110), fire=(255, 110, 30), city=(255, 60, 90), cosmos=(190, 110, 255),
                 gems=(120, 230, 220), bog=(170, 210, 60), sea=(80, 170, 240), royal=(255, 200, 80))


def hz_burst(sc, f, x, t, phase, k):
    y, c = GROUND, BURST_COL[f]
    # پایه
    if f == "forest":  # گیاه گوشت‌خوار
        h = 8 if phase != "hit" else 8 + 40 * k
        D.line(sc, (60, 130, 60), (x, y), (x + math.sin(t / 9) * 3, y - h), 3)
        for s_ in (-1, 1):
            D.ellipse(sc, (60, 140, 70), (x + s_ * 9 - 6, y - 5, 12, 6))
        mouth = 6 if phase == "warn" else 11 if phase == "hit" else 4
        hx, hy = x + math.sin(t / 9) * 3, y - h
        D.circle(sc, (210, 60, 90), (hx, hy), 9)
        D.polygon(sc, (40, 10, 30), [(hx - 9, hy), (hx + 9, hy - mouth), (hx + 9, hy + mouth)])
        for i in range(3):
            D.circle(sc, (255, 255, 255), (hx + i * 3, hy - mouth * (.3 + i * .25)), 1)
        return
    D.rect(sc, shade(c, .35), (x - 11, y - 5, 22, 5), radius=2), D.ellipse(sc, shade(c, .6), (x - 7, y - 7, 14, 5))
    if phase == "warn":
        for i in range(4):
            D.circle(sc, c, (x - 6 + i * 4, y - 6 - (t * 2 + i * 7) % 12), 1.2)
        D.ellipse(sc, (255, 60, 60), (x - 13, y - 4, 26, 7), 1)
    elif phase == "hit" and k > 0:
        h = 56 * k
        if f in ("fire", "bog", "desert"):
            for i in range(9):
                r = 9 - i * .6
                D.circle(sc, mix(c, (255, 245, 180) if f == "fire" else (255, 255, 255), i / 14), (x + math.sin(t / 2 + i) * (3 if f != "desert" else 7), y - 6 - i * h / 9), r)
        elif f == "snow":
            for i in range(3):
                D.polygon(sc, mix(c, (255, 255, 255), i / 3), [(x - 11 + i * 3, y), (x + math.sin(t / 3 + i) * 2, y - h - i * 2), (x + 11 - i * 3, y)])
        elif f == "city":
            D.line(sc, c, (x, y), (x, y - h), 6), D.line(sc, (255, 220, 230), (x, y), (x, y - h), 2)
            D.rect(sc, (70, 74, 90), (x - 8, y - h - 6, 16, 6), radius=2)
        elif f == "cosmos":
            glow(sc, c, x, y - h / 2, h * .6, 120)
            for i in range(14):
                a = t / 4 + i * .9
                D.circle(sc, mix(c, (255, 255, 255), i / 18), (x + math.cos(a) * 8, y - i * h / 14), 2.4)
        elif f == "gems":
            for dx, hh in ((-7, .7), (7, .8), (0, 1)):
                D.polygon(sc, shade(c, 1.2 if dx == 0 else .8), [(x + dx - 4, y), (x + dx, y - h * hh), (x + dx + 4, y)])
        elif f == "sea":
            D.rect(sc, c, (x - 7, y - h, 14, h), radius=6), D.rect(sc, (220, 245, 255), (x - 3, y - h, 3, h))
            for i in range(6):
                a = i / 5 * math.pi + math.pi
                D.circle(sc, (220, 245, 255), (x + math.cos(a) * 11, y - h + math.sin(a) * 6), 3)
        else:  # مشعل مجسمه‌ای
            D.rect(sc, (150, 130, 160), (x - 7, y - 20, 14, 20), radius=4)
            for i in range(8):
                D.circle(sc, mix((255, 90, 30), (255, 240, 150), i / 8), (x + math.sin(t / 2 + i) * 3, y - 20 - i * h / 14), 8 - i * .7)


def hz_body(sc, f, x, y, spin, fall):
    """چیزی که می‌غلتد یا سقوط می‌کند"""
    def at(a, r):
        return (x + math.cos(a) * r, y + math.sin(a) * r)
    if f == "forest":
        D.circle(sc, (120, 80, 48), (x, y), 9), D.circle(sc, (200, 160, 110), (x, y), 6), D.circle(sc, (140, 96, 60), (x, y), 3, 1)
        D.line(sc, (90, 58, 36), (x, y), at(spin, 8), 1.2), D.ellipse(sc, (90, 170, 80), (x + 3, y - 12, 8, 4))
    elif f == "snow":
        D.circle(sc, (236, 246, 255), (x, y), 10), D.circle(sc, (180, 205, 235), at(spin, 4), 3), D.circle(sc, (200, 220, 245), at(spin + 3, 6), 2)
    elif f == "desert":
        D.circle(sc, (170, 130, 80), (x, y), 9, 1)
        for i in range(6):
            D.line(sc, (190, 150, 90) if i % 2 else (140, 104, 64), at(spin + i, 9), at(spin + i * 2.3 + 2, 9), 1)
    elif f == "fire":
        D.polygon(sc, (90, 50, 50), [at(spin + i * .9, 10 if i % 2 else 7) for i in range(7)])
        D.line(sc, (255, 140, 40), at(spin, 7), at(spin + 2.6, 6), 1.5), D.line(sc, (255, 200, 80), (x, y), at(spin + 4.4, 7), 1)
        if fall:
            for i in range(4):
                D.circle(sc, (255, 150 - i * 25, 30), (x, y - 11 - i * 6), 6 - i)
    elif f == "city":
        if fall:
            D.rect(sc, (90, 100, 128), (x - 10, y - 5, 20, 10), radius=4), D.circle(sc, (255, 70, 70), (x, y), 2.5)
            D.line(sc, (190, 200, 220), (x - 14, y - 8), (x - 2, y - 8), 1.2), D.line(sc, (190, 200, 220), (x + 2, y - 8), (x + 14, y - 8), 1.2)
        else:
            D.circle(sc, (170, 60, 56), (x, y), 9), D.circle(sc, (110, 40, 40), (x, y), 9, 1.5), D.line(sc, (240, 200, 90), at(spin, 8), at(spin + math.pi, 8), 2)
    elif f == "cosmos":
        glow(sc, (150, 120, 255), x, y, 16, 110)
        D.circle(sc, (100, 84, 140), (x, y), 8), D.circle(sc, (60, 50, 96), at(spin, 3), 2.5), D.ellipse(sc, (220, 200, 255), (x - 13, y - 3, 26, 6), .8)
    elif f == "gems":
        D.polygon(sc, (120, 220, 255), [at(spin + i * math.pi / 3, 11 if i % 3 == 0 else 6) for i in range(6)] if not fall else [(x - 6, y - 9), (x + 6, y - 9), (x, y + 10)])
        D.line(sc, (255, 255, 255), (x - 2, y - 6), (x + 1, y + 3), 1)
    elif f == "bog":
        D.circle(sc, (232, 228, 210), (x, y), 8), D.rect(sc, (232, 228, 210), (x - 4, y + 4, 9, 5), radius=2)
        for dx in (-3, 3):
            D.circle(sc, (60, 110, 40), (x + dx, y), 2.2)
    elif f == "sea":
        D.circle(sc, (96, 60, 130), (x, y), 7)
        for i in range(11):
            D.line(sc, (170, 120, 210), at(spin + i * .571, 6), at(spin + i * .571, 12), 1.2)
    else:
        D.circle(sc, (130, 130, 150), (x, y), 8)
        for i in range(8):
            D.polygon(sc, (220, 224, 236), [at(spin + i * .785 - .25, 8), at(spin + i * .785, 14), at(spin + i * .785 + .25, 8)])
        D.circle(sc, GOLD, (x, y), 3)


def _traps_themed(self, g, cam, t):
    sc, f = self.screen, family(g.theme[0])
    door, pads = g.door, g.pads
    g.door, g.pads = None, []
    _traps9(self, g, cam, t)
    g.door, g.pads = door, pads
    col = BURST_COL[f]
    for px in pads:  # سکوی پرش هم‌تم
        x, h = px - cam, 6 + abs(math.sin(t / 10)) * 2
        D.rect(sc, shade(col, .55), (x - 4, GROUND - h, 8, h)), D.ellipse(sc, col, (x - 13, GROUND - h - 6, 26, 10))
        for dx in (-7, 0, 6):
            D.circle(sc, (255, 255, 255), (x + dx, GROUND - h - 3 + abs(dx) * .1), 1.6)
    for r, _, _ in g.movers:  # سکوی متحرک
        for i in range(0, r.w, 9):
            D.polygon(sc, shade(col, .8 + (i % 2) * .3), [(r.x - cam + i, r.y + r.h), (r.x - cam + i + 4, r.y + r.h + 6), (r.x - cam + i + 8, r.y + r.h)])
        D.rect(sc, col, (r.x - cam, r.y - 2, r.w, 3), radius=1)
    for kind, hx in getattr(g, "hz", ()):
        x, y, phase, k = hazard_state(g, kind, hx)
        x -= cam
        if not -90 < x < W + 90:
            continue
        if kind == "ground":
            hz_ground(sc, f, x, t)
        elif kind == "burst":
            hz_burst(sc, f, x, t, phase, k)
        elif kind == "roll":
            D.ellipse(sc, (30, 24, 40), (x - 9, GROUND - 2, 18, 4))
            hz_body(sc, f, x, y, k, False)
        else:
            if phase == "warn" or phase == "hit":
                D.ellipse(sc, (255, 70, 70), (x - 11, GROUND - 3, 22, 6), 1)
            if phase == "hit":
                hz_body(sc, f, x, y, t / 6, True)
            elif phase == "idle" and k < 1:
                for i in range(7):
                    a = math.pi + i / 6 * math.pi
                    D.circle(sc, col, (x + math.cos(a) * 20 * k, GROUND - 3 + math.sin(a) * 14 * k), 2.5 * (1 - k))
    if door is not None and -60 < door - cam < W + 60:  # ورودی اتاق گنج، هم‌تم
        x = door - cam
        glow(sc, col, x, GROUND - 22, 34, 110)
        frame_col = shade(col, .45)
        D.rect(sc, frame_col, (x - 19, GROUND - 44, 38, 44), radius=16 if f in ("forest", "snow", "bog", "sea", "gems") else 4)
        D.rect(sc, (20, 12, 30), (x - 12, GROUND - 35, 24, 35), radius=10 if f in ("forest", "snow", "bog", "sea", "gems") else 2)
        for i in range(6):
            D.circle(sc, col, (x - 16 + i * 6.4, GROUND - 44 - (2 if i in (2, 3) else 0)), 3)
        D.circle(sc, (255, 225, 120), (x + math.sin(t / 15) * 4, GROUND - 18 + math.cos(t / 11) * 5), 2)


App.traps_art = _traps_themed

# ───── اتاق گنج هم‌تم ─────
ROOM_PAL = dict(
    forest=((10, 30, 22), (40, 90, 56), (34, 66, 40), (110, 255, 160), (255, 190, 80)), snow=((12, 26, 56), (80, 140, 190), (60, 100, 140), (170, 235, 255), (120, 200, 255)),
    desert=((48, 28, 14), (160, 112, 56), (126, 88, 50), (255, 214, 110), (255, 150, 60)), fire=((30, 6, 8), (120, 34, 20), (80, 34, 30), (255, 130, 50), (255, 100, 30)),
    city=((10, 12, 30), (44, 54, 100), (48, 56, 84), (90, 240, 255), (255, 80, 200)), cosmos=((6, 4, 20), (44, 24, 80), (40, 30, 66), (200, 140, 255), (120, 160, 255)),
    gems=((12, 8, 34), (58, 30, 78), (68, 46, 92), (220, 120, 255), (90, 170, 255)), bog=((14, 24, 10), (70, 90, 36), (56, 66, 40), (190, 255, 90), (150, 220, 60)),
    sea=((4, 24, 46), (20, 90, 120), (24, 70, 96), (100, 230, 240), (80, 190, 255)), royal=((34, 10, 30), (120, 50, 80), (100, 60, 90), (255, 214, 100), (255, 140, 70)))
RP = ["gems"]


def vault_background():
    f = RP[0]
    top, low, stone, accent, _ = ROOM_PAL[f]
    key = (W, H, f)
    if key not in _vault_bg:
        s = pygame.Surface((W * SS, H * SS))
        rng = random.Random(len(f) * 7)
        for y in range(0, H, 3):
            D.rect(s, mix(top, low, y / H), (0, y, W, 3))
        for row in range(0, int(GROUND), 18):
            for x in range(-30 + (row // 18 % 2) * 20, W, 41):
                if rng.random() < .24:
                    D.rect(s, shade(stone, rng.uniform(.8, 1.15)), (x, row, 39, 16), radius=4)
        cx = W / 2
        for i in range(int(W / 38) + 1):
            x = i * 38 + rng.randint(-8, 8)
            h = rng.randint(14, 60)
            if f == "forest":  # ریشه و پیچک
                D.line(s, (50, 100, 50), (x, 0), (x + rng.randint(-14, 14), h), 2)
                for j in range(3):
                    D.ellipse(s, (80, 160, 80), (x + rng.randint(-8, 6), rng.randint(4, h), 9, 5))
            elif f == "snow":
                D.polygon(s, (190, 230, 255), [(x - 6, 0), (x + 6, 0), (x, h)])
            elif f == "desert" and i % 3 == 0:  # ستون و خط‌نگاره
                D.rect(s, shade(stone, 1.25), (x - 9, 24, 18, GROUND - 24))
                for y in range(40, int(GROUND) - 10, 22):
                    D.circle(s, (90, 56, 30), (x, y), 4, 1), D.line(s, (90, 56, 30), (x - 5, y + 9), (x + 5, y + 9), 1)
            elif f == "fire":
                D.lines(s, (255, 120, 40), False, [(x, GROUND), (x + rng.randint(-9, 9), GROUND - h * .6), (x + rng.randint(-14, 14), GROUND - h * 1.2)], 1.5)
                D.polygon(s, (36, 14, 14), [(x - 9, 0), (x + 9, 0), (x, h * .6)])
            elif f == "city" and i % 2:  # تابلو نئون و لوله
                D.rect(s, (30, 34, 56), (x - 4, 0, 8, GROUND)), D.rect(s, rng.choice((accent, (255, 80, 200), (255, 220, 80))), (x - 15, h + 20, 30, 12), 1.5, radius=2)
            elif f == "cosmos":
                for j in range(5):
                    D.circle(s, (255, 255, 255), (x + rng.randint(-18, 18), rng.randint(5, 190)), rng.choice((.5, 1)))
                if i % 5 == 2:
                    D.circle(s, (120, 90, 180), (x, h + 30), 15), D.ellipse(s, (230, 190, 255), (x - 25, h + 26, 50, 9), 1)
            elif f == "bog":
                D.ellipse(s, (130, 60, 120), (x - 11, GROUND - h - 6, 22, 11)), D.rect(s, (200, 190, 160), (x - 3, GROUND - h, 6, h))
            elif f == "sea":
                D.lines(s, (40, 140, 100), False, [(x + math.sin(j) * 7, GROUND - j * h / 5) for j in range(8)], 2.5)
                D.circle(s, (150, 220, 240), (x + 12, h + 10), rng.randint(2, 5), 1)
            elif f == "royal" and i % 3 == 0:  # پرده و درفش
                D.polygon(s, (150, 36, 60), [(x - 14, 16), (x + 14, 16), (x + 14, 96), (x, 82), (x - 14, 96)]), D.circle(s, GOLD, (x, 46), 8, 2)
            elif f == "gems":
                D.polygon(s, shade(accent, .5), [(x - 7, 0), (x + 7, 0), (x + 3, h)])
        for y in range(int(GROUND), H, 9):
            for x in range(-20 + (y % 2) * 14, W, 31):
                D.rect(s, shade(stone, rng.uniform(.85, 1.15) - (y - GROUND) / 130), (x, y, 30, 8), radius=1)
        D.rect(s, accent, (0, GROUND, W, 2))
        for _ in range(170):
            side = rng.choice((cx + 165, cx - 40, cx + 130))
            x = side + rng.gauss(0, 17)
            y = GROUND - rng.random() * max(1, 17 - abs(x - side) * .6)
            D.ellipse(s, rng.choice(((255, 204, 60), (255, 226, 110), (236, 176, 40))), (x - 4, y - 2, 8, 4))
        _vault_bg.clear()
        _vault_bg[key] = s
    return _vault_bg[key]


_room9 = draw_room


def _draw_room_themed(app, g):
    RP[0] = family(g.theme[0])
    _room9(app, g)


draw_room = _draw_room_themed

# ───── پس‌زمینه‌ی مخصوص برای تم‌هایی که فقط رنگشان فرق داشت ─────
def far_layer(s, kind, cam, t, col):
    for i in range(int(W / 120) + 4):
        x = i * 130 - cam * .22 % 130 - 60
        r = random.Random(int((cam * .22 + i * 130) // 130) * 17 + len(kind))
        h = r.randint(50, 100)
        if kind == "needles":
            for dx, k in ((-30, .7), (0, 1.25), (34, .9)):
                D.polygon(s, col, [(x + dx - 13, GROUND), (x + dx, GROUND - h * k), (x + dx + 13, GROUND)])
        elif kind == "mesas":
            D.polygon(s, col, [(x - 56, GROUND), (x - 34, GROUND - h), (x + 30, GROUND - h), (x + 52, GROUND)])
            D.rect(s, shade(col, 1.2), (x - 36, GROUND - h, 68, 6))
        elif kind == "domes":
            D.rect(s, col, (x - 30, GROUND - h * .7, 60, h * .7)), D.ellipse(s, col, (x - 30, GROUND - h * .7 - 26, 60, 52)), D.line(s, col, (x, GROUND - h * .7 - 24), (x, GROUND - h * .7 - 42), 2)
        elif kind == "isles":
            y = 50 + h * .7 + math.sin(t / 50 + i) * 4
            D.polygon(s, col, [(x - 36, y), (x + 36, y), (x + 8, y + 34), (x - 6, y + 22)]), D.ellipse(s, shade(col, 1.3), (x - 38, y - 7, 76, 14))
        elif kind == "arches":
            D.rect(s, col, (x - 60, GROUND - h - 20, 16, h + 20)), D.rect(s, col, (x + 44, GROUND - h - 20, 16, h + 20))
            D.arc(s, col, (x - 60, GROUND - h - 65, 120, 90), 0, math.pi, 12)
        elif kind == "broken":
            for dx in (-38, -8, 30):
                hh = r.randint(30, 110)
                D.rect(s, col, (x + dx, GROUND - hh, 15, hh)), D.polygon(s, col, [(x + dx, GROUND - hh), (x + dx + 15, GROUND - hh - 9), (x + dx + 15, GROUND - hh)])
        elif kind == "swells":
            for k in range(3):
                D.ellipse(s, shade(col, 1 + k * .15), (x - 80 + math.sin(t / 30 + k) * 10, GROUND - 56 + k * 17, 160, 60))
        elif kind == "shards":
            for k in range(3):
                bx = x - 34 + k * 34
                D.polygon(s, shade(col, 1 + k * .15), [(bx - 10, GROUND), (bx - 16, GROUND - h * .6), (bx + 4, GROUND - h - k * 9), (bx + 12, GROUND)])
        elif kind == "stalks":
            D.rect(s, col, (x - 7, 0, 14, GROUND)), D.line(s, col, (x, 70), (x + 40, 34), 6), D.circle(s, shade(col, 1.2), (x + 44, 30), 20)
        elif kind == "orbs":
            y = 36 + h * .9
            D.circle(s, col, (x, y), h * .3), D.circle(s, shade(col, 1.3), (x - h * .08, y - h * .08), h * .14)
        elif kind == "gables":
            for dx in (-34, 22):
                D.rect(s, col, (x + dx - 20, GROUND - h * .6, 40, h * .6)), D.polygon(s, shade(col, .8), [(x + dx - 27, GROUND - h * .6), (x + dx, GROUND - h - 8), (x + dx + 27, GROUND - h * .6)])
        elif kind == "steps":
            for k in range(5):
                D.rect(s, shade(col, 1 + k * .06), (x - 55 + k * 11, GROUND - (k + 1) * h / 5, 110 - k * 22, h / 5 + 1))
        elif kind == "ribs":
            for k in range(4):
                D.arc(s, col, (x - 50 + k * 24, GROUND - h + k * 8, 44, (h - k * 8) * 2), .1, math.pi - .1, 6)
        else:  # fins
            for k in range(2):
                D.polygon(s, col, [(x - 40 + k * 50, GROUND), (x - 24 + k * 50, GROUND - h - 20), (x - 6 + k * 50, GROUND - h * .6), (x + k * 50, GROUND)])


def near_layer(s, kind, cam, t, col):
    for i in range(int(W / 90) + 4):
        x = i * 104 - cam * .5 % 104 - 30
        j = int((cam * .5 + i * 104) // 104)
        y = GROUND
        if kind == "pagoda":
            if j % 2 == 0:
                for k in range(3):
                    D.rect(s, shade(col, .8), (x - 14 + k * 3, y - 24 - k * 24, 28 - k * 6, 24)), D.polygon(s, col, [(x - 27 + k * 4, y - 22 - k * 24), (x, y - 36 - k * 24), (x + 27 - k * 4, y - 22 - k * 24)])
        elif kind == "lamps":
            D.line(s, (60, 50, 60), (x - 50, 36), (x + 54, 46), 1)
            ly = 52 + math.sin(t / 30 + j) * 3
            glow(s, col, x, ly + 8, 18, 90), D.ellipse(s, col, (x - 7, ly, 14, 18)), D.rect(s, GOLD, (x - 5, ly - 2, 10, 3))
        elif kind == "shelves":
            D.rect(s, (70, 46, 40), (x - 26, y - 110, 52, 110))
            for k in range(4):
                for b in range(7):
                    D.rect(s, shade(col, .6 + (b * 3 + k + j) % 5 * .18), (x - 23 + b * 7, y - 104 + k * 27 + (b + j) % 3 * 2, 5, 20 - (b + j) % 3 * 2))
        elif kind == "cogs":
            cy, r = y - 60 - (j % 3) * 30, 20 + j % 2 * 8
            for k in range(10):
                a = t / (60 if j % 2 else -60) + k * .628
                D.line(s, col, (x, cy), (x + math.cos(a) * (r + 7), cy + math.sin(a) * (r + 7)), 5)
            D.circle(s, col, (x, cy), r), D.circle(s, shade(col, .5), (x, cy), r * .4)
        elif kind == "vats":
            D.rect(s, shade(col, .45), (x - 16, y - 70, 32, 70), radius=10), D.rect(s, col, (x - 12, y - 52, 24, 48), radius=7)
            for k in range(3):
                D.circle(s, shade(col, 1.6), (x - 6 + k * 6, y - 8 - (t * .6 + k * 17 + j * 9) % 40), 2)
            D.line(s, shade(col, .45), (x, y - 70), (x, y - 110), 4), D.line(s, shade(col, .45), (x, y - 110), (x + 52, y - 110), 4)
        elif kind == "manor":
            if j % 2 == 0:
                D.rect(s, col, (x - 30, y - 80, 60, 80)), D.polygon(s, col, [(x - 36, y - 80), (x - 12, y - 118), (x + 12, y - 80)]), D.polygon(s, col, [(x + 6, y - 80), (x + 22, y - 104), (x + 38, y - 80)])
                for wx, wy in ((-18, -64), (8, -64), (-18, -36), (8, -36)):
                    D.rect(s, (255, 214, 90) if (j + wx + wy + t // 90) % 3 else (40, 30, 50), (x + wx, y + wy, 10, 14))
            else:
                D.line(s, col, (x, y), (x, y - 70), 4), D.line(s, col, (x, y - 50), (x - 24, y - 76), 2), D.line(s, col, (x, y - 62), (x + 20, y - 88), 2)
        elif kind == "piers":
            D.rect(s, col, (x - 4, y - 46, 8, 46)), D.line(s, col, (x - 52, y - 40), (x + 52, y - 40), 4)
            D.circle(s, (255, 240, 180), (x, y - 52), 3 + (t // 20 + j) % 2), D.line(s, shade(col, 1.6), (x - 20, y - 4 + math.sin(t / 15 + j) * 2), (x + 20, y - 4), 1.5)
        elif kind == "obelisks":
            D.polygon(s, col, [(x - 9, y), (x - 6, y - 96), (x, y - 110), (x + 6, y - 96), (x + 9, y)])
            glow(s, (190, 120, 255), x, y - 70, 12, 120), D.circle(s, (220, 180, 255), (x, y - 70), 2.5)
        elif kind == "bones":
            D.line(s, col, (x - 24, y - 6), (x + 18, y - 34), 6), D.circle(s, col, (x + 20, y - 36), 6), D.circle(s, col, (x - 26, y - 5), 6)
            if j % 3 == 0:
                D.circle(s, col, (x + 30, y - 14), 13), D.circle(s, shade(col, .35), (x + 25, y - 16), 4), D.circle(s, shade(col, .35), (x + 35, y - 16), 4)
        elif kind == "totems":
            for k in range(3):
                D.rect(s, shade(col, 1 - k * .14), (x - 12, y - 24 - k * 24, 24, 23), radius=4)
                D.circle(s, (255, 240, 200), (x - 5, y - 15 - k * 24), 2), D.circle(s, (255, 240, 200), (x + 5, y - 15 - k * 24), 2)
        elif kind == "idols":
            D.rect(s, col, (x - 18, y - 22, 36, 22)), D.ellipse(s, col, (x - 13, y - 62, 26, 44)), D.circle(s, col, (x, y - 68), 11), D.circle(s, GOLD, (x, y - 68), 17, 1.5)
        elif kind == "flags":
            D.line(s, (90, 80, 90), (x, y), (x, y - 90), 3)
            w_ = [(x, y - 90), (x + 20, y - 86 + math.sin(t / 8 + j) * 4), (x + 40, y - 80 + math.sin(t / 8 + j + 1) * 5), (x + 20, y - 70 + math.sin(t / 8 + j) * 4), (x, y - 68)]
            D.polygon(s, col, w_)
        elif kind == "lilies":
            for k in (-22, 18):
                D.ellipse(s, (60, 140, 90), (x + k - 17, y - 8, 34, 10))
                for a in range(5):
                    D.ellipse(s, col, (x + k + math.cos(a * 1.256) * 7 - 4, y - 17 + math.sin(a * 1.256) * 3, 8, 13))
                D.circle(s, GOLD, (x + k, y - 11), 3)
        elif kind == "bolts":
            if (t // 9 + j * 5) % 23 == 0:
                pts = [(x + random.randint(-16, 16), k * 26) for k in range(7)]
                D.lines(s, col, False, pts, 3), D.lines(s, (255, 255, 255), False, pts, 1)
            D.ellipse(s, (80, 80, 110), (x - 46, 8 + j % 3 * 10, 92, 26))
        elif kind == "boulders":
            D.ellipse(s, col, (x - 30, y - 30, 56, 40)), D.ellipse(s, shade(col, 1.25), (x - 20, y - 26, 24, 14))
            D.line(s, (255, 130, 40), (x - 12, y - 24), (x + 4, y - 4), 1.5)
        elif kind == "portals":
            if j % 2 == 0:
                cy = 100 + math.sin(t / 40 + j) * 10
                for k in range(4):
                    D.ellipse(s, mix(col, (255, 255, 255), k / 6), (x - 26 + k * 6, cy - 44 + k * 10, 52 - k * 12, 88 - k * 20), 2)
        elif kind == "blossoms":
            D.line(s, (90, 56, 50), (x, y), (x + 6, y - 66), 6), D.line(s, (90, 56, 50), (x + 4, y - 44), (x - 24, y - 70), 3)
            for k in range(11):
                D.circle(s, shade(col, .85 + k % 3 * .15), (x + 6 + math.cos(k * 1.7) * 28, y - 76 + math.sin(k * 2.3) * 18), 9)
        elif kind == "monoliths":
            D.rect(s, col, (x - 20, y - 70 - j % 3 * 14, 16, 70 + j % 3 * 14), radius=6), D.rect(s, col, (x + 8, y - 46, 14, 46), radius=6)
            D.line(s, shade(col, 2), (x - 12, y - 60), (x - 12, y - 40), 1.5)
        else:  # chains
            h = 70 + (j * 31) % 60
            for k in range(int(h / 9)):
                D.ellipse(s, col, (x - 4 + math.sin(t / 40 + j) * k * .4, k * 9, 8 if k % 2 else 5, 11), 1.5)
            D.rect(s, shade(col, 1.2), (x - 11 + math.sin(t / 40 + j) * h / 22, h, 22, 18), radius=3)


# (لایه‌ی دور، رنگ)، (لایه‌ی نزدیک، رنگ) — هیچ ترکیبی تکرار نمی‌شود
SCENES = {
    "Sakura Night": ("orbs", (240, 230, 255), "pagoda", (130, 60, 110)), "Sky Islands": ("isles", (110, 170, 120), "flags", (240, 120, 90)),
    "Celestial Gate": ("arches", (236, 214, 150), "idols", (214, 190, 220)), "Frozen Throne": ("needles", (130, 180, 230), "chains", (190, 220, 250)),
    "Storm Sea": ("swells", (40, 70, 110), "bolts", (190, 210, 255)), "Mirror Lake": ("fins", (130, 170, 210), "lilies", (245, 170, 210)),
    "Aurora Peaks": ("shards", (90, 130, 180), "monoliths", (60, 80, 120)), "Bone Desert": ("ribs", (210, 190, 160), "bones", (240, 232, 210)),
    "Thunder Plateau": ("mesas", (130, 90, 90), "bolts", (255, 240, 140)), "Golden Temple": ("domes", (210, 160, 60), "idols", (240, 190, 70)),
    "War Ruins": ("broken", (110, 90, 80), "flags", (180, 50, 50)), "Ember Forge": ("steps", (90, 40, 40), "cogs", (170, 80, 50)),
    "Lava Palace": ("domes", (110, 34, 40), "chains", (200, 90, 50)), "Crystal Cavern": ("shards", (100, 70, 180), "boulders", (70, 56, 100)),
    "Coral Abyss": ("swells", (20, 50, 90), "totems", (200, 90, 120)), "Moon Garden": ("orbs", (210, 214, 236), "blossoms", (170, 200, 255)),
    "Stardust Road": ("isles", (80, 70, 140), "portals", (255, 200, 120)), "Void Rift": ("ribs", (70, 30, 110), "portals", (190, 90, 255)),
    "The World's End": ("broken", (60, 30, 50), "obelisks", (40, 20, 40)), "Mushroom Deep": ("stalks", (90, 60, 110), "lamps", (130, 240, 200)),
    "Jade Forest": ("needles", (50, 130, 100), "idols", (90, 180, 130)), "Clockwork City": ("gables", (130, 100, 70), "cogs", (200, 160, 80)),
    "Toxic Lab": ("steps", (50, 70, 60), "vats", (150, 240, 70)), "Haunted Manor": ("gables", (50, 40, 70), "manor", (30, 22, 40)),
    "Neon Ocean": ("fins", (60, 30, 110), "piers", (0, 210, 220)), "Shadow Capital": ("domes", (40, 26, 66), "obelisks", (24, 16, 44)),
    "Ancient Library": ("arches", (90, 66, 56), "shelves", (210, 120, 80)), "Sugar Volcano": ("needles", (230, 130, 170), "totems", (150, 90, 70)),
}
_scene9 = draw_scene


def draw_scene(s, th, t, cam):
    sc_ = SCENES.get(th[0])
    if not sc_:
        return _scene9(s, th, t, cam)
    far, fc, near, nc = sc_
    s.blit(sky(th[1], THEME_BG[th[0]][0]), (0, 0))
    for i in range(36):
        D.circle(s, mix(fc, (255, 255, 255), .65), ((i * 127 - cam * .08) % W, (i * 71) % 130 + math.sin(t / 30 + i) * 2), .5 + (i % 7 == 0))
    far_layer(s, far, cam, t, fc)
    near_layer(s, near, cam, t, nc)


# ───────────── واردروب: هر آیتم به اندازه و جای سرِ همان اسکین ─────────────
_acc_plain = draw_accessory


def draw_aura(s, kind, col, x, y, w, h, phase):
    """هاله‌ها؛ (x, y) پایین وسط، w و h اندازه‌ی بدن"""
    light = mix(col, (255, 255, 255), .55)
    a = phase / 8
    if kind == "Flame Aura":
        for i in range(12):
            u = (a + i * .137) % 1
            px = x + math.sin(i * 2.4) * w * (.55 - u * .2)
            py = y - u * h * .95
            r = w * .075 * (1 - u) + 1.2
            pygame.draw.polygon(s, col if i % 3 else light, [(px - r, py), (px, py - r * 3), (px + r, py), (px, py + r)])
        return
    for i in range(10):
        u = (a + i / 10) % 1
        ang = i * .628 + a * math.tau / 2
        px, py = x + math.cos(ang) * w * .62, y - h * .5 + math.sin(ang) * h * .45
        r = max(2, int(h * .032))
        if kind == "Hearts Aura":
            py = y - u * h
            px = x + math.sin(i * 1.9 + u * 3) * w * .6
            for dx in (-r * .55, r * .55):
                pygame.draw.circle(s, col, (px + dx, py), r * .65)
            pygame.draw.polygon(s, col, [(px - r * 1.15, py + r * .15), (px + r * 1.15, py + r * .15), (px, py + r * 1.4)])
        elif kind == "Spark Aura":
            if (i + phase) % 3:
                pts = [(px, py - r * 2), (px - r, py), (px + r * .5, py - r * .2), (px - r * .3, py + r * 2)]
                pygame.draw.lines(s, col, False, pts, max(2, r // 2 + 1))
                pygame.draw.circle(s, light, (px, py), r * .4)
        elif kind == "Leaf Aura":
            py = y - (1 - u) * h
            px = x + math.sin(i * 2.2 + u * 6) * w * .65
            turn = u * 9 + i
            ca, sa = math.cos(turn) * r * 1.5, math.sin(turn) * r * 1.5
            pygame.draw.polygon(s, col, [(px + ca, py + sa), (px - sa * .5, py + ca * .5), (px - ca, py - sa), (px + sa * .5, py - ca * .5)])
            pygame.draw.line(s, light, (px - ca, py - sa), (px + ca, py + sa), 1)
        else:  # Bubble
            py = y - u * h * 1.05
            px = x + math.sin(i * 2.7) * w * .6 + math.sin(u * 7) * 3
            pygame.draw.circle(s, col, (px, py), r * (.7 + i % 3 * .35), 2)
            pygame.draw.circle(s, (255, 255, 255), (px - r * .35, py - r * .35), max(1, r * .3))


def draw_accessory(s, item, hx, top, t=0):
    a = ACCESSORIES[item]
    if "Aura" in a["kind"]:  # نماد فروشگاه
        draw_aura(s, a["kind"], a["color"], hx, top + 34, 26, 34, 2)
        return
    _acc_plain(s, item, hx, top, t)


def dress(canvas, name, worn, left, top, w, h, frame, phase, back):
    """آیتم‌های پوشیده را روی بدن (با چپ‌بالای داده‌شده و اندازه‌ی w×h) می‌کشد"""
    cx_, top_, hw, eye, neck = ART[name]["hb"]
    headx, headw = left + w * cx_ / 100, hw * h
    crown = top + h * top_ / 100
    for slot, item in worn.items():
        if item not in ACCESSORIES:
            continue
        a = ACCESSORIES[item]
        kind = a["kind"]
        if "Aura" in kind:
            if back == (kind == "Flame Aura"):  # آتش پشت بدن می‌سوزد
                draw_aura(canvas, kind, a["color"], left + w / 2, top + h, max(h * .42, w * .7), h, phase)
            continue
        behind = a["slot"] == "back"
        if behind != back:
            continue
        layer = pygame.Surface((96, 104), pygame.SRCALPHA)
        _acc_plain(layer, item, 48, 32, frame)
        if behind:
            k, src, dst = h / 62, (48, 32 + 26), (headx, top + h * (neck + 9) / 100)
        elif kind == "Scarf":
            k, src, dst = headw / 19, (48, 32 + 21), (headx, top + h * neck / 100)
        elif a["slot"] == "face":
            k, src, dst = headw / 21, (48, 32 + 13), (headx, top + h * eye / 100)
        else:
            sink = {"Halo": -1, "Witch Hat": 3, "Top Hat": 3, "Santa Cap": 4, "Viking Helm": 5, "Flower Wreath": 4, "Crown": 2}.get(kind, 3)
            k, src, dst = headw / 20, (48, 32 + sink), (headx, crown + (headw * .08 if kind != "Halo" else -headw * .12))
        layer = pygame.transform.scale(layer, (max(1, round(96 * k)), max(1, round(104 * k))))
        canvas.blit(layer, (round(dst[0] - src[0] * k), round(dst[1] - src[1] * k)))


def dressed_pose(name, height, frame, blink):
    """تصویر اسکین همراه لباس‌ها؛ (بوم، محل دست). پاها در پایین و وسط بوم‌اند"""
    body, hand = art_pose(name, height, frame, blink)
    worn = dict(S["acc"]) if name == S["skin"] else {}
    if not worn:
        return body, hand
    phase = pygame.time.get_ticks() // 130 % 8
    key = ("dress", name, height, frame, blink, phase, tuple(sorted(worn.items())))
    if key not in _art_cache:
        if len(_art_cache) > 700:
            for k in [k for k in _art_cache if k[0] == "dress"]:
                del _art_cache[k]
        px, py = int(height * .5), int(height * .42)
        c = pygame.Surface((body.get_width() + px * 2, body.get_height() + py), pygame.SRCALPHA)
        base = art_base(name, height)
        bw, bh = base.get_size()
        bl, bt = px + (body.get_width() - bw) // 2, py + body.get_height() - bh
        dress(c, name, worn, bl, bt, bw, bh, frame, phase, True)
        c.blit(body, (px, py))
        dress(c, name, worn, bl, bt, bw, bh, frame, phase, False)
        _art_cache[key] = (c, (hand[0] + px, hand[1] + py))
    return _art_cache[key]


# ───────────── برج بی‌پایان: منوی برج و میدان مبارزه‌ی اسلایم‌ها ─────────────
SLIMES.update({"Bat": (16, 1.9, 6, (150, 110, 200), 8), "Skull": (46, .6, 9, (228, 226, 210), 10), "Ghost": (34, .9, 9, (170, 220, 255), 10),
               "Golem": (170, .38, 18, (160, 140, 130), 15), "Shroom": (40, .7, 8, (230, 90, 110), 10), "Spider": (26, 1.1, 10, (90, 80, 120), 9),
               "Wisp": (22, .9, 7, (120, 255, 210), 7), "Bone King": (170, .6, 16, (235, 225, 190), 17), "Golem Lord": (240, .4, 20, (255, 150, 80), 20)})
BOSS_FLOOR = ("King", "Bone King", "Golem Lord")
UNLOCK_AT = (("Green", 1), ("Blue", 1), ("Red", 2), ("Bat", 3), ("Purple", 4), ("Shroom", 6), ("Skull", 8), ("Spider", 10), ("Ghost", 12), ("Golem", 14), ("Wisp", 16))


class Tower:
    def __init__(self, floor):
        self.floor = floor
        self.x, self.y, self.z, self.vz = VIEW["fw"] / 2, 190.0, 0, 0
        self.maxhp = self.hp = 100 + S["hp"] * 20
        self.cd = self.inv = self.dash = self.t = self.combo = self.combo_t = self.c1 = self.c2 = self.shake = 0
        self.face, self.aim = 1, (1, 0)
        self.foes, self.shots, self.nums, self.fx = [], [], [], []
        pool = [k for k, f in UNLOCK_AT if floor >= f]
        rng = random.Random(floor * 977)
        newest = pool[-3:]  # هر طبقه ترکیب خودش را دارد
        mix_ = rng.sample(pool, min(len(pool), 4)) + newest[-1:]
        self.queue = [rng.choice(mix_) for _ in range(min(40, 7 + floor * 2))]
        if floor % 7 == 0:
            self.queue.insert(rng.randrange(len(self.queue)), "Gold")
        if floor % 5 == 0:
            self.queue.insert(0, BOSS_FLOOR[(floor // 5 - 1) % 3])
        self.state, self.reward = "play", {}

    def spawn(self, kind, x=None, y=None):
        hp = SLIMES[kind][0] * (1 + .14 * self.floor + .004 * self.floor ** 2)
        if x is None:
            x, y = random.choice((34, VIEW["fw"] - 34)), random.uniform(135, 238)
        self.foes.append(dict(k=kind, x=x, y=y, hp=hp, max=hp, hop=random.random() * 6, flash=0, cd=random.randint(70, 190), born=24))

    def power(self):
        g = GUNS[S["gun"]]
        return g[1] * (1 + .05 * S["dmg"] + bonus("dmg")) * wmult(S["gun"]) * (1 + min(self.combo, 50) * .01)

    def strike(self, f, dmg):
        if f not in self.foes:
            return
        crit = random.random() < .1 + pet_bonus("crit") + acc_bonus("crit")
        dmg *= 1.8 if crit else 1
        f["hp"] -= dmg
        f["flash"] = 6
        self.combo, self.combo_t = self.combo + 1, 150
        peak("combo", self.combo)
        bump("damage", int(dmg))
        self.nums.append([f["x"] + random.randint(-6, 6), f["y"] - SLIMES[f["k"]][4] - 16, str(int(dmg)), 35, crit])
        col = SLIMES[f["k"]][3]
        self.fx += [["p", f["x"], f["y"] - 8, random.uniform(-2, 2), random.uniform(-3, 0), 18, col] for _ in range(3)]
        if f["hp"] <= 0:
            self.foes.remove(f)
            bump("tower_kills")
            bump("kills")
            self.fx += [["p", f["x"], f["y"] - 6, random.uniform(-3, 3), random.uniform(-4, 0), 30, col] for _ in range(16)]
            if f["k"] in BOSS_FLOOR:
                bump("kings")
                S["cores"][1] += 1
                self.shake = 20
            elif f["k"] == "Gold":
                S["coins"] += 100

    def nova(self, n, dmg, color):
        self.shots += [dict(x=self.x, y=self.y - 10, vx=math.cos(i * math.tau / n) * 5, vy=math.sin(i * math.tau / n) * 3.5, dmg=dmg, life=60, foe=False, c=color, pierce=True, hit=[], sh=None) for i in range(n)]

    def skill(self, k):
        if self.state != "play" or weapon_level(S["gun"])[0] < SKILL_REQ[k]:
            return
        _, _, elem = WEAPON_SKILLS[S["gun"]][k]
        col, sig = ELEMENTS[elem], SIGNATURE[(S["gun"], k)]
        if k == 0 and not self.c1:
            self.c1 = 300
            self.nova(14, self.power() * 1.6 + 12, col)
        elif k == 1 and not self.c2:
            self.c2 = 480
            for f in self.foes[:]:
                if math.hypot(f["x"] - self.x, f["y"] - self.y) < 120:
                    self.strike(f, self.power() * 2 + f["max"] * .2)
        elif k == 2 and self.combo >= 20:
            for f in self.foes[:]:
                self.strike(f, self.power() * 3 + f["max"] * .3)
            self.combo, self.inv, self.shake = 0, 90, 16
        else:
            return
        self.fx.append(["sig", sig, self.x, self.y - 12, 0, 80 if k == 2 else 48, col, self.face, 1.8 if k == 2 else 1])
        bump("skills")

    def hurt(self, d):
        if self.inv <= 0:
            self.hp -= d * (1 + self.floor / 60) * (1 - bonus("armor"))
            self.inv, self.combo, self.shake = 45, 0, 8

    def update(self, keys, mouse, firing):
        if self.state != "play":
            return
        self.t += 1
        for k in ("cd", "inv", "c1", "c2", "shake"):
            setattr(self, k, max(0, getattr(self, k) - 1))
        self.combo_t -= 1
        if self.combo_t <= 0:
            self.combo = 0
        dx, dy = PAD["joy"]
        sp = 2.2 * (1 + bonus("spd"))
        if self.dash > 0:
            self.dash -= 1
            sp *= 3.2
            self.fx.append(["ghost", self.x, self.y - self.z, 10])
        self.x = max(22, min(W - 22, self.x + dx * sp))
        self.y = max(130, min(246, self.y + dy * sp * .75))
        if keys[pygame.K_SPACE] and self.z == 0:
            self.vz = 5.4
        self.z = max(0, self.z + self.vz)
        self.vz = self.vz - .32 if self.z > 0 else 0
        ax, ay = mouse[0] - self.x, mouse[1] - (self.y - self.z - 12)
        d = math.hypot(ax, ay) or 1
        self.aim, self.face = (ax / d, ay / d), 1 if ax >= 0 else -1
        g = GUNS[S["gun"]]
        if firing and self.cd <= 0:
            self.cd = g[2]
            base = math.atan2(self.aim[1], self.aim[0])
            if g[7] == "melee":
                for f in self.foes[:]:
                    fx, fy = f["x"] - self.x, f["y"] - self.y
                    if math.hypot(fx, fy) < g[5] + 20 + SLIMES[f["k"]][4] and fx * self.aim[0] + fy * self.aim[1] > -8:
                        self.strike(f, self.power())
                self.fx.append(["slash", self.x, self.y - self.z - 12, base, 12, g[5] + 20, g[6]])
            else:
                for i in range(g[3]):
                    a = base + (i - (g[3] - 1) / 2) * g[4]
                    self.shots.append(dict(x=self.x + math.cos(a) * 16, y=self.y - self.z - 12 + math.sin(a) * 16, vx=math.cos(a) * g[5], vy=math.sin(a) * g[5],
                                           dmg=self.power(), life=80, foe=False, c=g[6], pierce=g[7] == "pierce", boom=g[7] == "boom", hit=[]))
                self.fx.append(["muzzle", self.x + self.aim[0] * 26, self.y - self.z - 12 + self.aim[1] * 26, 5, g[6]])
        if self.queue and self.t % 75 == 1 and len(self.foes) < 16:
            for _ in range(min(4 + self.floor // 15, len(self.queue))):
                self.spawn(self.queue.pop(0))
        for f in self.foes[:]:
            self.move_foe(f)
        for b in self.shots[:]:
            b["x"] += b["vx"]
            b["y"] += b["vy"]
            b["life"] -= 1
            gone = b["life"] <= 0
            if b["foe"]:
                if math.hypot(b["x"] - self.x, b["y"] - self.y + 10) < 9 and self.z < 18:
                    self.hurt(b["dmg"])
                    gone = True
            else:
                for f in self.foes[:]:
                    size = SLIMES[f["k"]][4]
                    if f not in b["hit"] and abs(b["x"] - f["x"]) < size + 5 and -size * 2 - 10 < b["y"] - f["y"] < 9:
                        b["hit"].append(f)
                        self.strike(f, b["dmg"])
                        if b.get("boom"):
                            for o in self.foes[:]:
                                if o is not f and math.hypot(o["x"] - f["x"], o["y"] - f["y"]) < 45:
                                    self.strike(o, b["dmg"] * .6)
                            self.fx.append(["boom", f["x"], f["y"] - 8, 16])
                        if not b["pierce"]:
                            gone = True
                            break
            if gone:
                self.shots.remove(b)
        if self.hp <= 0:
            self.state = "dead"
            bump("deaths")
            save()
        elif not self.foes and not self.queue:
            self.clear()

    def move_foe(self, f):
        k = f["k"]
        _, spd, dmg, col, size = SLIMES[k]
        f["hop"] += .12
        f["flash"] -= 1
        f["cd"] -= 1
        if f["born"] > 0:
            f["born"] -= 1
            return
        vx, vy = self.x - f["x"], self.y - f["y"]
        d = math.hypot(vx, vy) or 1
        ux, uy = vx / d, vy / d
        step = abs(math.sin(f["hop"])) * 1.5
        if k == "Bat":
            step = 1.0
            ux, uy = ux + math.sin(f["hop"]) * .9, uy + math.cos(f["hop"] * 1.3) * .9
        elif k == "Spider":
            step = 3.2 if f["cd"] % 90 < 18 else .3
        elif k == "Ghost":
            step = 1.0
        elif k == "Wisp":
            ux, uy = (ux * .3 - uy, uy * .3 + ux) if d < 120 else (ux, uy)
            step = 1.0
        elif k in ("Golem", "Golem Lord"):
            step = 1.0
        if not (k in ("Purple", "Skull") and d < 130):
            f["x"] = max(14, min(W - 14, f["x"] + ux * spd * step))
            f["y"] = max(130, min(246, f["y"] + uy * spd * step * .8))
        solid = not (k == "Ghost" and math.sin(f["hop"] * .4) < -.3)
        if solid and d < size + 8 and self.z < size:
            self.hurt(dmg)

        def fire(a, v, dm=8):
            self.shots.append(dict(x=f["x"], y=f["y"] - 10, vx=math.cos(a) * v, vy=math.sin(a) * v * .8, dmg=dm, life=130, foe=True, c=col))
        if f["cd"] <= 0:
            f["cd"] = 170
            a = math.atan2(vy, vx)
            if k in ("Purple", "Wisp"):
                fire(a, 2.4)
            elif k == "Skull":
                for off in (-.25, 0, .25):
                    fire(a + off, 2.1)
            elif k == "Shroom":
                for i in range(6):
                    fire(i * math.pi / 3, 1.1, 6)
            elif k in ("King", "Golem Lord"):
                for i in range(14):
                    fire(i * .449, 2.2, 12)
                if k == "King":
                    for _ in range(3):
                        if len(self.foes) < 16:
                            self.spawn("Green", f["x"] + random.randint(-40, 40), max(130, min(246, f["y"] + random.randint(-20, 20))))
            elif k == "Bone King":
                for i in range(-3, 4):
                    fire(a + i * .18, 2.7, 11)
                if len(self.foes) < 14:
                    self.spawn("Skull", f["x"] + 30, f["y"])

    def clear(self):
        self.state = "clear"
        fl = self.floor
        first = fl > S["tower_best"]
        k = 1 if first else .25
        self.reward = dict(coins=int((60 + fl * 14) * k), astral=int((10 + fl * 2) * k), cores=1 if first and fl % 3 == 0 else 0, seals=1 if first and fl % 10 == 0 else 0)
        give(self.reward)
        S["tower_best"] = max(S["tower_best"], fl)
        save()


def draw_foe(app, w, f, t):
    sc, k = app.screen, f["k"]
    _, _, _, col, size = SLIMES[k]
    x, y, hop = f["x"], f["y"], f["hop"]
    D.ellipse(sc, (26, 14, 40), (x - size, y - 3, size * 2, 7))
    if f["born"] > 0:  # دروازه‌ی ظاهر شدن
        r = (24 - f["born"]) / 24
        D.ellipse(sc, col, (x - size * 1.6 * r, y - 5 * r, size * 3.2 * r, 10 * r), 1.5)
        for i in range(5):
            D.line(sc, col, (x - size + i * size / 2, y), (x - size + i * size / 2, y - 24 * r), 1)
        return
    c = (255, 255, 255) if f["flash"] > 0 else col
    dark = shade(c, .6)
    face = 1 if w.x >= x else -1
    jump = abs(math.sin(hop))

    def eyes(ex, ey, r=2.2, iris=(30, 20, 40)):
        for dx in (-size * .32, size * .32):
            D.circle(sc, (255, 255, 255), (ex + dx, ey), r), D.circle(sc, iris, (ex + dx + face * r * .35, ey), r * .6)
    if k in ("Green", "Blue", "Red", "Purple", "Gold", "King"):
        sx, sy = size * (1.18 - jump * .22), size * (.8 + jump * .4)
        by = y - sy * 2 - jump * 7
        D.ellipse(sc, dark, (x - sx - 1, by - 1, sx * 2 + 2, sy * 2 + 2)), D.ellipse(sc, c, (x - sx, by, sx * 2, sy * 2))
        D.ellipse(sc, shade(c, 1.35), (x - sx * .65, by + sy * .25, sx * .55, sy * .5)), D.circle(sc, (255, 255, 255), (x - sx * .45, by + sy * .45), sx * .12)
        D.ellipse(sc, dark, (x - sx * .7, by + sy * 1.55, sx * 1.4, sy * .35))
        eyes(x, by + sy * .95, size * .22)
        D.arc(sc, (30, 20, 40), (x - size * .25, by + sy, size * .5, size * .4), math.pi, math.tau, 1.2)
        if k == "Purple":
            D.line(sc, dark, (x, by), (x + face * 4, by - 8), 1.5), D.circle(sc, (255, 130, 255), (x + face * 4, by - 9), 2.5)
        if k == "Red":
            for s_ in (-1, 1):
                D.polygon(sc, dark, [(x + s_ * sx * .4, by + 3), (x + s_ * sx * .75, by - 7), (x + s_ * sx * .85, by + 6)])
        if k in ("King", "Gold"):
            D.polygon(sc, GOLD, [(x - 9, by + 3), (x - 10, by - 9), (x - 4, by - 3), (x, by - 12), (x + 4, by - 3), (x + 10, by - 9), (x + 9, by + 3)])
    elif k == "Bat":
        fy, flap = y - 22 + math.sin(hop) * 4, math.sin(t / 3 + hop) * 8
        for s_ in (-1, 1):
            D.polygon(sc, dark, [(x, fy), (x + s_ * 18, fy - 6 - flap), (x + s_ * 14, fy + 3 - flap * .3), (x + s_ * 9, fy + 2), (x + s_ * 5, fy + 6)])
            D.polygon(sc, c, [(x + s_ * 2, fy - 6), (x + s_ * 7, fy - 14), (x + s_ * 7, fy - 3)])
        D.circle(sc, c, (x, fy), 7), eyes(x, fy - 1, 2, (220, 30, 50))
    elif k in ("Skull", "Bone King"):
        big = size / 10
        fy = y - 16 * big + math.sin(hop) * 2
        D.rect(sc, dark, (x - 6 * big, fy + 5 * big, 12 * big, 9 * big), radius=2)
        for i in range(3):
            D.line(sc, c, (x - 7 * big, fy + (7 + i * 3) * big), (x + 7 * big, fy + (7 + i * 3) * big), 1.4)
        D.circle(sc, c, (x, fy - 3 * big), 10 * big), D.rect(sc, c, (x - 5 * big, fy + 2 * big, 10 * big, 7 * big), radius=2)
        for s_ in (-1, 1):
            D.circle(sc, (40, 24, 40), (x + s_ * 4 * big, fy - 3 * big), 3 * big), D.circle(sc, (255, 70, 60), (x + s_ * 4 * big + face, fy - 3 * big), 1.2 * big)
        if k == "Bone King":
            D.polygon(sc, GOLD, [(x - 14, fy - 24), (x - 15, fy - 38), (x - 6, fy - 30), (x, fy - 42), (x + 6, fy - 30), (x + 15, fy - 38), (x + 14, fy - 24)])
    elif k == "Ghost":
        faded = math.sin(hop * .4) < -.3
        fy = y - 24 + math.sin(hop * .7) * 4
        body = shade(c, .55) if faded else c
        pts = [(x - 11, fy), (x - 11, fy + 14)] + [(x - 11 + i * 3.7, fy + 14 + math.sin(t / 5 + i * 1.8) * 4 + (i % 2) * 4) for i in range(1, 6)] + [(x + 11, fy + 14), (x + 11, fy)]
        D.polygon(sc, body, pts, 1 if faded else 0), D.ellipse(sc, body, (x - 11, fy - 11, 22, 22), 1 if faded else 0)
        for s_ in (-1, 1):
            D.ellipse(sc, (30, 30, 70), (x + s_ * 4 - 2 + face, fy - 3, 4, 7))
        D.ellipse(sc, (30, 30, 70), (x - 2 + face, fy + 6, 5, 4))
    elif k in ("Golem", "Golem Lord"):
        big = size / 15
        bob = abs(math.sin(hop * .6)) * 3 * big
        for s_ in (-1, 1):
            D.rect(sc, dark, (x + s_ * 8 * big - 5 * big, y - 10 * big, 10 * big, 10 * big), radius=2)
            D.rect(sc, c, (x + s_ * 17 * big - 5 * big, y - 30 * big + bob * s_, 10 * big, 20 * big), radius=4)
        D.rect(sc, c, (x - 13 * big, y - 34 * big - bob, 26 * big, 26 * big), radius=5)
        D.rect(sc, shade(c, 1.2), (x - 9 * big, y - 31 * big - bob, 10 * big, 7 * big), radius=2)
        D.rect(sc, dark, (x - 8 * big, y - 44 * big - bob, 16 * big, 12 * big), radius=3)
        D.rect(sc, (255, 190, 60), (x - 5 * big + face * 2, y - 40 * big - bob, 10 * big, 3 * big))
        D.lines(sc, (255, 150, 60), False, [(x - 6 * big, y - 24 * big), (x + 2 * big, y - 18 * big), (x - 2 * big, y - 11 * big)], 1.5)
    elif k == "Shroom":
        by = y - 12 - jump * 3
        D.rect(sc, (240, 226, 200), (x - 6, by, 12, 13), radius=4), D.ellipse(sc, c, (x - 14, by - 13, 28, 18))
        for dx, dy, r in ((-7, -7, 3), (3, -9, 2.5), (8, -4, 2)):
            D.circle(sc, (255, 240, 240), (x + dx, by + dy), r)
        eyes(x, by + 6, 1.8)
    elif k == "Spider":
        by = y - 9
        for i in range(4):
            for s_ in (-1, 1):
                lift = math.sin(t / 3 + i * 1.6 + s_) * 2
                D.lines(sc, dark, False, [(x + s_ * 3, by), (x + s_ * (10 + i * 2), by - 7 + i * 3 - lift), (x + s_ * (13 + i * 2), y - 1 - lift)], 1.4)
        D.ellipse(sc, c, (x - 9, by - 9, 18, 15)), D.circle(sc, dark, (x + face * 7, by), 5)
        for dx in (-2, 2):
            D.circle(sc, (255, 60, 80), (x + face * 8 + dx, by - 1), 1.4)
        D.polygon(sc, (255, 80, 110), [(x - 2, by - 6), (x + 2, by - 6), (x, by - 2)])
    else:  # Wisp
        fy = y - 20 + math.sin(hop) * 5
        glow(sc, col, x, fy, 18, 140)
        for i in range(4):
            a = t / 8 + i * 1.57
            D.circle(sc, c, (x + math.cos(a) * 11, fy + math.sin(a) * 5), 2)
        D.polygon(sc, c, [(x - 6, fy), (x, fy - 12 - math.sin(t / 3) * 2), (x + 6, fy)]), D.circle(sc, c, (x, fy + 1), 6), eyes(x, fy + 1, 1.5)
    if f["hp"] < f["max"]:
        wd = size * 2.2
        D.rect(sc, (60, 0, 0), (x - wd / 2, y + 4, wd, 3)), D.rect(sc, (255, 80, 80), (x - wd / 2, y + 4, wd * max(0, f["hp"]) / f["max"], 3))


def tower_arena(app, w, t):
    sc = app.screen
    top, mid, accent = TOWER_PAL[(w.floor - 1) // 5 % len(TOWER_PAL)]
    sc.blit(sky(top, mid), (0, 0))
    for i in range(40):
        D.circle(sc, (255, 255, 255), (i * 97 % W, i * 37 % 100), .5 + (math.sin(t / 20 + i) > .6))
    for i, x in enumerate(range(38, int(W), 96)):  # پنجره و ستون
        D.ellipse(sc, shade(mid, 1.3), (x - 19, 34, 38, 34)), D.rect(sc, shade(mid, 1.3), (x - 19, 50, 38, 62))
        D.ellipse(sc, shade(top, .9), (x - 14, 39, 28, 26)), D.rect(sc, shade(top, .9), (x - 14, 52, 28, 56))
        D.circle(sc, (240, 236, 255), (x + 3, 54), 6 if i % 3 == 0 else 1.5)
        px = x + 48
        D.rect(sc, shade(mid, .75), (px - 10, 30, 20, 92)), D.rect(sc, shade(mid, 1.05), (px - 7, 30, 4, 92))
        for y in (28, 114):
            D.rect(sc, shade(mid, 1.45), (px - 14, y, 28, 8), radius=2)
        glow(sc, accent, px, 66, 24, 100)
        for j, c in enumerate((accent, shade(accent, 1.4), (255, 255, 255))):
            D.ellipse(sc, c, (px - 5 + j * 1.5 + math.sin(t / 5 + j + i), 58 + j * 3, 10 - j * 3, 16 - j * 4))
    D.rect(sc, shade(mid, .5), (0, 120, W, 10))
    rows = 11
    for row in range(rows):  # کف با عمق
        y0, y1 = 128 + (H - 128) * (row / rows) ** 1.2, 128 + (H - 128) * ((row + 1) / rows) ** 1.2
        tile = 30 + row * 3
        for col in range(-1, int(W / tile) + 2):
            D.rect(sc, shade(mid, .62 + ((row + col) % 2) * .1 + row * .02), (col * tile + (W / 2) % tile + row % 2 * tile / 2, y0, tile - 1, y1 - y0 - .7))
    cx = W / 2
    for r, wd in ((100, 1.5), (82, .8)):
        D.ellipse(sc, accent, (cx - r, 188 - r * .4, r * 2, r * .8), wd)
    for i in range(10):
        a = math.cos(t / 90 + i * .628), math.sin(t / 90 + i * .628)
        D.circle(sc, shade(accent, 1.3), (cx + a[0] * 91, 188 + a[1] * 36.5), 2)


def tower_frame(app):
    w, sc, t = app.tower, app.screen, app.t
    if w.state == "play" and not app.paused:
        for _ in range(getattr(app, "steps", 1)):
            w.update(Keys(), aim_point(app), "fire" in PAD["held"])
    tower_arena(app, w, t)
    for f in w.fx:
        if f[0] == "ghost":
            D.ellipse(sc, (140, 220, 255), (f[1] - 7, f[2] - 30, 14, 28), 1)
    items = [(f["y"], 0, f) for f in w.foes] + [(w.y, 1, None)]
    for _, kind, f in sorted(items, key=lambda i: i[0]):
        if not kind:
            draw_foe(app, w, f, t)
        elif w.inv % 8 < 5:
            D.ellipse(sc, (26, 14, 40), (w.x - 12, w.y - 3, 24, 7))
            moving = PAD["joy"] != (0.0, 0.0)
            frame = 14 if w.z else (w.t // 3) % 12 if moving else 12
            name = S["skin"]
            if name in ART and _art_ready:
                gun, slim = S["gun"], is_slim(name)
                height = 84 if name in ANIMS else 74
                firing = "fire" in PAD["held"]
                body, hand, lowered = hero_parts(name, height, frame, firing, gun, 10 if firing and w.cd > 0 else 0)
                if w.face < 0:
                    body, hand = pygame.transform.flip(body, True, False), (body.get_width() - hand[0], hand[1])
                left, top = w.x * SS - body.get_width() / 2, (w.y - w.z) * SS - body.get_height() + 2
                sc.blit(body, (round(left), round(top)))
                ang = math.atan2(w.aim[1], w.aim[0])
                if lowered is not None and not firing:
                    ang = lowered if w.face > 0 else math.pi - lowered
                swing = max(0, w.cd - GUNS[gun][2] / 2) * .12 if GUNS[gun][7] == "melee" else 0
                draw_held(sc, gun, (left + hand[0], top + hand[1]), ang - swing * w.face, height, slim)
                draw_fist(sc, body, round(left), round(top), hand, height, slim)
            else:
                app.hero(w.x, w.y - w.z, name, 1.1, w.t / 4 if moving else None, w.face)
    for b in w.shots:
        if b["foe"]:
            glow(sc, b["c"], b["x"], b["y"], 8, 140), D.circle(sc, b["c"], (b["x"], b["y"]), 3.5), D.circle(sc, (255, 255, 255), (b["x"], b["y"]), 1.5)
        else:
            D.line(sc, shade(b["c"], .8), (b["x"] - b["vx"] * 2.4, b["y"] - b["vy"] * 2.4), (b["x"], b["y"]), 2.6)
            glow(sc, b["c"], b["x"], b["y"], 7, 120), D.circle(sc, (255, 255, 255), (b["x"], b["y"]), 1.6)
    for f in w.fx[:]:
        kind = f[0]
        if kind == "p":
            f[1] += f[3]
            f[2] += f[4]
            f[4] += .2
            f[5] -= 1
            D.circle(sc, f[6], (f[1], f[2]), max(.6, f[5] / 9))
            if f[5] <= 0:
                w.fx.remove(f)
        elif kind == "sig":
            f[4] += 1
            draw_signature(sc, f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8])
            if f[4] >= f[5]:
                w.fx.remove(f)
        else:
            idx = {"ghost": 3, "slash": 4, "muzzle": 3, "boom": 3}[kind]
            f[idx] -= 1
            if kind == "slash":
                _, x, y, a, life, reach, col = f
                for j, (c, r) in enumerate(((col, 1.0), ((255, 255, 255), .8))):
                    D.lines(sc, c, False, [(x + math.cos(a + (life / 12 - .5) * 2.6 - i * .13) * reach * r, y + math.sin(a + (life / 12 - .5) * 2.6 - i * .13) * reach * r * .8) for i in range(11)], 4 - j * 2)
            elif kind == "muzzle":
                glow(sc, f[4], f[1], f[2], 14, 180), D.circle(sc, (255, 250, 210), (f[1], f[2]), f[3])
            elif kind == "boom":
                k = f[3] / 16
                glow(sc, (255, 140, 50), f[1], f[2], 45 * (1 - k) + 8, 170), D.circle(sc, (255, 230, 150), (f[1], f[2]), 40 * (1 - k), 2)
            if f[idx] <= 0:
                w.fx.remove(f)
    for n in w.nums[:]:
        n[1] -= .6
        n[3] -= 1
        app.text(n[2], n[0], n[1], 22 if n[4] else 16, (255, 220, 90) if n[4] else (255, 255, 255), True)
        if n[3] <= 0:
            w.nums.remove(n)
    D.rect(sc, (30, 10, 20), (6, 6, 134, 11), radius=5), D.rect(sc, (235, 70, 90), (8, 8, 130 * max(0, w.hp) / w.maxhp, 7), radius=3)
    app.text(f"FLOOR {w.floor}", W // 2, 12, 22, (255, 220, 120), True)
    app.text(f"Enemies {len(w.foes) + len(w.queue)}   Flasks {S['potions']}   Combo {w.combo}", W // 2, 28, 16, (255, 255, 255), True)
    if w.state == "play":
        if app.button("Pause", W - 32, 13, 48, h=18):
            app.paused = not app.paused
    if app.paused or w.state != "play":
        with centered(app):
            app.panel(100, 60, 280, 150, alpha=242)
            title = "PAUSED" if app.paused else "FLOOR CLEARED" if w.state == "clear" else "YOU FELL"
            app.text(title, 240, 84, 40, GOLD if w.state == "clear" else (255, 255, 255))
            if w.state == "clear":
                app.text(reward_text(w.reward), 240, 112, 16)
            if app.paused:
                if app.button("Resume", 240, 138, 120, h=22):
                    app.paused = False
            elif w.state == "clear":
                if app.button(f"Floor {w.floor + 1}", 240, 142, 120, color=GOLD, h=24):
                    app.tower = Tower(w.floor + 1)
            elif app.button("Try again", 240, 142, 120, h=24):
                app.tower = Tower(w.floor)
            if app.button("Choose floor", 180, 180, 104, h=22):
                app.go("tower")
            if app.button("Exit", 304, 180, 90, h=22):
                app.paused = False
                app.go(app.back_to())
    app.click = False


FLOOR_H = 40


def tower_menu(app):
    """برجی که تا آسمان می‌رود؛ با کشیدن انگشت بالا و پایین کنید"""
    sc, t = app.screen, app.t
    best = S["tower_best"]
    app.tm_scroll = max(0, min(app.tm_scroll, (best + 3) * FLOOR_H - 120))
    scroll = app.tm_scroll
    height = min(1, scroll / 1600)  # هرچه بالاتر، آسمان تیره‌تر
    for i in range(15):
        k = i / 14
        D.rect(sc, mix(mix((110, 180, 250), (8, 6, 30), height), mix((255, 214, 180), (60, 40, 110), height), k), (0, i * H / 15, W, H / 15 + 1))
    for i in range(46):
        if height > .15:
            D.circle(sc, (255, 255, 255), (i * 113 % W, (i * 71 + scroll * .15) % H), .5 + (math.sin(t / 18 + i) > .7))
    for i in range(7):  # ابرها
        x = (i * 167 + t * (.15 + i % 3 * .08)) % (W + 120) - 60
        y = (i * 89 + scroll * (.35 + i % 3 * .12)) % (H + 80) - 40
        for dx, dy, r in ((0, 0, 17), (18, -7, 20), (38, 1, 15), (19, 7, 21)):
            D.circle(sc, mix((255, 255, 255), (120, 110, 170), height), (x + dx, y + dy), r)
    cx = W / 2
    ground = H - 24 + scroll
    if ground < H + 40:
        D.rect(sc, (70, 130, 80), (0, ground, W, H)), D.ellipse(sc, (90, 156, 96), (cx - 200, ground - 16, 400, 40))
    tapped = None
    mx, my = mouse_pos()
    for n in range(1, best + 8):
        y = ground - n * FLOOR_H
        if not -FLOOR_H < y < H:
            continue
        half = max(52, 104 - n * .9) + (3 if n % 5 == 0 else 0)
        open_ = n <= best + 1
        pal = TOWER_PAL[(n - 1) // 5 % len(TOWER_PAL)]
        stone = mix(pal[1], (200, 190, 210), .35) if open_ else (84, 80, 100)
        D.rect(sc, shade(stone, .55), (cx - half, y, half * 2, FLOOR_H))
        D.rect(sc, stone, (cx - half + 3, y + 3, half * 2 - 6, FLOOR_H - 5))
        D.rect(sc, shade(stone, .8), (cx + half * .5, y + 3, half * .5 - 3, FLOOR_H - 5))
        D.rect(sc, shade(stone, 1.25), (cx - half - 6, y + FLOOR_H - 4, half * 2 + 12, 5), radius=2)
        for row in range(3):
            for bx in range(int(cx - half + 4 + row % 2 * 9), int(cx + half - 14), 19):
                D.line(sc, shade(stone, .85), (bx, y + 6 + row * 11), (bx, y + 13 + row * 11), .8)
        for dx in (-half + 18, half - 30):
            lit = open_ and n <= best
            D.ellipse(sc, shade(stone, .5), (cx + dx, y + 8, 12, 12)), D.rect(sc, shade(stone, .5), (cx + dx, y + 14, 12, 17))
            D.ellipse(sc, (255, 214, 110) if lit else pal[2] if open_ else (40, 36, 56), (cx + dx + 2, y + 10, 8, 8))
            D.rect(sc, (255, 214, 110) if lit else pal[2] if open_ else (40, 36, 56), (cx + dx + 2, y + 14, 8, 15))
        boss = n % 5 == 0
        lbl = f"FLOOR {n}" + ("  BOSS" if boss else "")
        col = GOLD if n == best + 1 else (140, 240, 150) if n <= best else (130, 130, 150)
        D.rect(sc, (24, 16, 40), (cx - 46, y + 10, 92, 21), radius=8), D.rect(sc, col, (cx - 46, y + 10, 92, 21), 1.5 if n == best + 1 else .8, radius=8)
        app.text(lbl if open_ else f"LOCKED {n}", cx, y + 20.5, 16, col if not open_ else (255, 255, 255))
        if n == best + 1:
            glow(sc, GOLD, cx - 58, y + 20, 10, 150)
            D.polygon(sc, GOLD, [(cx - 64 + math.sin(t / 8) * 3, y + 14), (cx - 52 + math.sin(t / 8) * 3, y + 20.5), (cx - 64 + math.sin(t / 8) * 3, y + 27)])
        if app.click and abs(mx - cx) < half and y < my < y + FLOOR_H and 30 < my < H - 30 and open_:
            tapped = n
    D.rect(sc, (20, 14, 40), (W / 2 - 100, 4, 200, 24), radius=10)
    app.text(f"ENDLESS TOWER   Best: {best}", W / 2, 16, 16, (255, 226, 140))
    if app.button("Back", 40, H - 16, 64, h=22):
        app.go(app.back_to())
        return
    if app.button("Top", W - 40, H - 46, 64, h=22):
        app.tm_scroll = best * FLOOR_H - 60
    if app.button("Bottom", W - 40, H - 16, 64, h=22):
        app.tm_scroll = 0
    if app.button(f"Climb floor {best + 1}", W - 70, 60, 120, color=GOLD, h=24):
        tapped = best + 1
    if tapped:
        app.tower = Tower(tapped)
        app.scene, app.paused, app.trans = "tower", False, 14
        release_all()
    app.click = False


_go9, _frame9 = App.go, App.frame


def _go_tower(self, scene):
    if scene == "tower":
        self.scene, self.paused, self.trans = "tower_menu", False, 14
        self.tm_scroll = max(0, S["tower_best"] * FLOOR_H - 60)
        return
    _go9(self, scene)


def _frame_tower(self):
    if self.scene not in ("tower", "tower_menu") or self.anim:
        return _frame9(self)
    self.t += 1
    (tower_frame if self.scene == "tower" else tower_menu)(self)
    if self.trans > 0:
        self.trans -= 1
        for i in range(6):
            D.rect(self.screen, (10, 6, 20), (0, i * H / 6, W * self.trans / 14, H / 6 + 1))


App.go, App.frame = _go_tower, _frame_tower


# ───────────── اسکیل و اولتیمیت: هر کدام شکل و حرکت خودش ─────────────
def shape_draw(sc, kind, x, y, r, col, a):
    """۲۴ شکل متفاوت"""
    light, dark = shade(col, 1.5), shade(col, .55)

    def P(c, *pts):
        ca, sa = math.cos(a), math.sin(a)
        D.polygon(sc, c, [(x + (px * ca - py * sa) * r, y + (px * sa + py * ca) * r) for px, py in pts])

    def C(c, px, py, rr, w=0):
        ca, sa = math.cos(a), math.sin(a)
        D.circle(sc, c, (x + (px * ca - py * sa) * r, y + (px * sa + py * ca) * r), rr * r, w)
    if kind == 0:  # تیغه
        P(col, (1.6, 0), (.2, -.35), (-1, 0), (.2, .35)), P(light, (1.6, 0), (.2, -.12), (-.6, 0))
        P(dark, (-1, -.6), (-.75, -.6), (-.75, .6), (-1, .6))
    elif kind == 1:  # گوی حلقه‌دار
        C(col, 0, 0, .8), C(light, -.25, -.25, .3), C(light, 0, 0, 1.25, .8)
    elif kind == 2:  # پر
        P(col, (1.4, 0), (.3, -.5), (-.8, -.35), (-1.4, 0), (-.8, .2), (.3, .35)), P(light, (1.4, 0), (-1.4, -.05), (-1.4, .05))
    elif kind == 3:  # بلور
        P(dark, (0, -1.4), (.7, 0), (0, 1.4), (-.7, 0)), P(col, (0, -1.4), (.15, 0), (0, 1.4), (-.7, 0)), P(light, (0, -1.4), (0, 0), (-.35, -.2))
    elif kind == 4:  # جمجمه
        C(col, 0, -.2, .9), P(col, (-.5, .3), (.5, .3), (.4, 1), (-.4, 1)), C(dark, -.35, -.15, .27), C(dark, .35, -.15, .27), P(dark, (0, .2), (-.12, .45), (.12, .45))
    elif kind == 5:  # برگ
        P(col, (1.3, 0), (.4, -.7), (-.7, -.45), (-1.3, 0), (-.7, .45), (.4, .7)), P(dark, (1.3, 0), (-1.5, -.07), (-1.5, .07))
    elif kind == 6:  # دانه‌ی برف
        for i in range(3):
            an = i * 1.047
            P(light, *[(math.cos(an + d) * m, math.sin(an + d) * m) for d, m in ((0, 1.3), (1.571, .14), (3.142, 1.3), (4.712, .14))])
        C(col, 0, 0, .35)
    elif kind == 7:  # شعله
        P(col, (0, -1.6), (.45, -.55), (.9, .1), (.6, .85), (0, 1.1), (-.6, .85), (-.9, .1), (-.35, -.4)), P((255, 236, 170), (0, -.4), (.4, .4), (0, .85), (-.4, .4))
    elif kind == 8:  # صاعقه
        P(col, (.25, -1.6), (-.75, .25), (-.05, .2), (-.35, 1.6), (.75, -.3), (.05, -.25)), P(light, (.25, -1.6), (-.3, -.1), (.05, -.25))
    elif kind == 9:  # ستاره
        P(col, *[(math.cos(i * .628 - 1.571) * (1.4 if i % 2 == 0 else .55), math.sin(i * .628 - 1.571) * (1.4 if i % 2 == 0 else .55)) for i in range(10)]), C(light, 0, 0, .3)
    elif kind == 10:  # چرخ‌دنده
        for i in range(8):
            an = i * .785
            P(col, (math.cos(an - .22) * .8, math.sin(an - .22) * .8), (math.cos(an - .13) * 1.3, math.sin(an - .13) * 1.3), (math.cos(an + .13) * 1.3, math.sin(an + .13) * 1.3), (math.cos(an + .22) * .8, math.sin(an + .22) * .8))
        C(col, 0, 0, .9), C(dark, 0, 0, .38)
    elif kind == 11:  # نُت
        C(col, -.35, .75, .5), P(col, (.02, .7), (.02, -1.3), (.22, -1.3), (.22, .7)), P(col, (.2, -1.3), (1.1, -.6), (.95, -.3), (.2, -.8))
    elif kind == 12:  # قلب
        C(col, -.45, -.3, .6), C(col, .45, -.3, .6), P(col, (-1.02, -.1), (1.02, -.1), (0, 1.15)), C(light, -.55, -.45, .2)
    elif kind == 13:  # گلبرگ پنج‌پر
        for i in range(5):
            C(col, math.cos(i * 1.256) * .75, math.sin(i * 1.256) * .75, .5)
        C((255, 236, 150), 0, 0, .42)
    elif kind == 14:  # پیکان
        P(col, (1.5, 0), (.4, -.65), (.55, -.15), (-1.1, -.15), (-1.5, -.55), (-1.3, 0), (-1.5, .55), (-1.1, .15), (.55, .15), (.4, .65))
    elif kind == 15:  # پتک
        P((140, 104, 74), (-1.4, -.12), (.4, -.12), (.4, .12), (-1.4, .12)), P(col, (.3, -.75), (1.2, -.75), (1.2, .75), (.3, .75)), P(light, (.45, -.6), (.65, -.6), (.65, .6), (.45, .6))
    elif kind == 16:  # سکه
        C(col, 0, 0, 1), C(dark, 0, 0, .72, .9), P(light, (-.14, -.5), (.14, -.5), (.14, .5), (-.14, .5))
    elif kind == 17:  # چشم
        P(light, (-1.4, 0), (-.5, -.7), (.5, -.7), (1.4, 0), (.5, .7), (-.5, .7)), C(col, 0, 0, .58), C((20, 10, 30), 0, 0, .26)
    elif kind == 18:  # هلال
        P(col, *([(math.cos(i / 8 * 3.8 - 1.9), math.sin(i / 8 * 3.8 - 1.9) * 1.25) for i in range(9)] + [(math.cos(1.9 - i / 8 * 3.8) * .35 + .1, math.sin(1.9 - i / 8 * 3.8) * .9) for i in range(9)]))
    elif kind == 19:  # دو دندان
        for s_ in (-1, 1):
            P(light, (s_ * .15, -1), (s_ * .95, -1), (s_ * .5, 1.3))
        P(col, (-1, -1.25), (1, -1.25), (1, -.85), (-1, -.85))
    elif kind == 20:  # مکعب
        P(light, (0, -1.1), (1, -.55), (0, 0), (-1, -.55)), P(col, (-1, -.55), (0, 0), (0, 1.15), (-1, .6)), P(dark, (1, -.55), (0, 0), (0, 1.15), (1, .6))
    elif kind == 21:  # حلقه‌ی دوتایی
        C(col, -.4, 0, .85, 1.2), C(light, .4, 0, .85, 1.2)
    elif kind == 22:  # قطره
        C(col, 0, .35, .78), P(col, (-.72, .1), (0, -1.45), (.72, .1)), C(light, -.28, .25, .22)
    else:  # پرنده
        flap = math.sin(x / 9) * .5
        P(col, (.9, 0), (0, -.25), (-.5, -1.2 - flap), (-.55, -.15), (-1.3, -.3), (-1.0, .1), (-1.3, .4), (-.5, .2), (-.5, 1.2 + flap), (0, .25))


def draw_signature(sc, sig, cx, cy, t, life, col, d, size=1.0):
    """۱۸ نوع حرکت؛ ترکیب حرکت و شکل برای هر اسکیل یکتاست"""
    motion, shape = sig
    k = min(1, t / max(1, life))
    fade = min(1, t / 7, max(0, life - t) / 9)
    if fade <= 0:
        return
    R, r = 48 * size, 8.8 * size * fade
    light = shade(col, 1.45)
    S_ = lambda x, y, m=1.0, a=0.0: shape_draw(sc, shape, x, y, r * m, col, a)
    if motion == 0:  # حلقه‌ی مداری
        D.ellipse(sc, light, (cx - R, cy - R * .45, R * 2, R * .9), .8)
        for i in range(8):
            a = t / 9 + i * .785
            S_(cx + math.cos(a) * R, cy + math.sin(a) * R * .45, 1 + .25 * math.sin(a), a + 1.57)
    elif motion == 1:  # ستون دومارپیچ
        for i in range(9):
            y = cy + 18 - i * 11 * size
            a = t / 6 + i * .75
            for s_ in (-1, 1):
                S_(cx + math.cos(a) * 24 * size * s_, y, .7 + .3 * math.sin(a) * s_, a)
    elif motion == 2:  # باران مورب
        for i in range(14):
            p = (t * 5 + i * 41) % 150
            S_(cx - R * 1.3 + (i * 37) % int(R * 2.6) + p * .35 * d, cy - 110 + p, 1, 1.2 if d > 0 else 1.9)
    elif motion == 3:  # فواره
        for i in range(16):
            p = ((t + i * 5) % 40) / 40
            vx = ((i % 8) - 3.5) * 15 * size
            S_(cx + vx * p, cy + 14 - 90 * size * p + 100 * size * p * p, .9, p * 6 * (1 if i % 2 else -1))
    elif motion == 4:  # کهکشان
        for i in range(21):
            a = i % 3 * 2.094 + (i // 3) * .55 + t / 14
            rr = (8 + (i // 3) * 11 * size) * min(1, t / 14)
            S_(cx + math.cos(a) * rr, cy + math.sin(a) * rr * .6, .5 + (i // 3) * .11, a)
    elif motion == 5:  # مکش به مرکز
        for i in range(14):
            p = 1 - ((t * 2.2 + i * 9) % 50) / 50
            a = i * .449 + p * 3
            S_(cx + math.cos(a) * R * 1.5 * p, cy + math.sin(a) * R * .9 * p, .4 + p, a + math.pi)
        D.circle(sc, (14, 6, 24), (cx, cy), 9 * size * fade), D.circle(sc, light, (cx, cy), 10 * size * fade, 1)
    elif motion == 6:  # پیشروی موجی رو به جلو
        for i in range(10):
            x = cx + d * (i * 21 + 12) * size
            if i * 21 < t * 9:
                h = math.sin(t / 4 - i * .7)
                S_(x, cy + h * 20 * size, 1.1, 0 if d > 0 else math.pi)
                D.line(sc, light, (x - d * 16 * size, cy + math.sin(t / 4 - (i - 1) * .7) * 20 * size), (x, cy + h * 20 * size), .7)
    elif motion == 7:  # بادبزن
        for i in range(9):
            a = (i - 4) * .2
            for j in range(3):
                dist = (t * 4.5 + j * 40) % 130 * size
                S_(cx + d * math.cos(a) * dist, cy + math.sin(a) * dist, .5 + dist / 150, a if d > 0 else math.pi - a)
    elif motion == 8:  # مار
        pts = [(cx + d * ((t * 5 - i * 11) % 220), cy + math.sin((t * 5 - i * 11) / 22) * 30 * size) for i in range(13)]
        for i, (x, y) in enumerate(pts):
            if abs(x - cx) > 4:
                S_(x, y, 1.5 - i * .08, t / 8 + i)
    elif motion == 9:  # دو برش ضربدری
        for s_ in (-1, 1):
            u = min(1, (t - (0 if s_ < 0 else 7)) / 11)
            if u > 0:
                x0, y0, x1, y1 = cx - R * s_, cy - R, cx - R * s_ + 2 * R * s_ * u, cy - R + 2 * R * u
                D.line(sc, light, (x0, y0), (x1, y1), 5 * fade), D.line(sc, (255, 255, 255), (x0, y0), (x1, y1), 1.5)
                for i in range(5):
                    S_(x0 + (x1 - x0) * i / 4, y0 + (y1 - y0) * i / 4, 1.2, math.atan2(y1 - y0, x1 - x0))
    elif motion == 10:  # فوران ردیفی از زمین
        for i in range(9):
            x = cx + (i - 4) * 24 * size
            u = (t - abs(i - 4) * 4) / 16
            if 0 < u < 1.8:
                h = math.sin(min(1, u / 1.8) * math.pi) * 52 * size
                D.line(sc, col, (x, cy + 18), (x, cy + 18 - h), 3 * size)
                S_(x, cy + 18 - h, 1.3, -1.57)
    elif motion == 11:  # طلسم چندضلعی
        n = 5
        pts = [(cx + math.cos(t / 30 + i * 4 * math.pi / n) * R, cy + math.sin(t / 30 + i * 4 * math.pi / n) * R * .7) for i in range(n)]
        for i in range(n):
            u = min(1, max(0, (t - i * 3) / 9))
            a, b = pts[i], pts[(i + 1) % n]
            D.line(sc, light, a, (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u), 1.6)
            S_(a[0], a[1], 1.25, t / 8 + i)
        D.ellipse(sc, col, (cx - R, cy - R * .7, R * 2, R * 1.4), 1)
    elif motion == 12:  # آونگ
        for i in range(5):
            a = math.sin(t / 8 - i * .4) * 1.25 + math.pi / 2
            px, py = cx + (i - 2) * 9, cy - 64 * size
            x, y = px + math.cos(a) * (50 + i * 9) * size, py + math.sin(a) * (50 + i * 9) * size
            D.line(sc, light, (px, py), (x, y), .6), S_(x, y, 1.15, a)
    elif motion == 13:  # جهنده
        for i in range(7):
            p = (t * 3 + i * 23) % 160
            S_(cx + d * p * size, cy + 18 - abs(math.sin(p / 22 + i)) * (52 - p * .22) * size, 1.1, p / 12)
    elif motion == 14:  # مسیر بی‌نهایت
        for i in range(16):
            a = t / 11 - i * .2
            S_(cx + math.sin(a) * R * 1.5, cy + math.sin(a * 2) * R * .6, 1.5 - i * .07, a * 2)
    elif motion == 15:  # شبکه‌ی گسترنده
        sp = (10 + k * 24) * size
        for i in range(-2, 3):
            for j in range(-1, 2):
                S_(cx + i * sp * 1.3, cy + j * sp, .7 + .35 * math.sin(t / 4 + i + j), (i + j) * .5 + t / 16)
    elif motion == 16:  # عقربه‌های ساعت
        D.circle(sc, light, (cx, cy), R, .8)
        for h, (ln, sp) in enumerate(((1.0, 5), (.68, 13), (.4, 29))):
            a = t / sp - 1.57
            for j in range(1, 5):
                S_(cx + math.cos(a) * R * ln * j / 4, cy + math.sin(a) * R * ln * j / 4, .55 + j * .14, a)
    else:  # هجوم از گوشه‌ها
        u = min(1, t / (life * .45))
        for i in range(10):
            a = i * .628 + .3
            dist = 150 * (1 - u) ** 2 + 8
            x, y = cx + math.cos(a) * dist, cy + math.sin(a) * dist * .7
            D.line(sc, col, (x, y), (x + math.cos(a) * 26 * (1 - u), y + math.sin(a) * 18 * (1 - u)), 2), S_(x, y, 1.2, a + math.pi)
        if u >= 1:
            v = (t - life * .45) / (life * .55)
            D.circle(sc, (255, 255, 255), (cx, cy), R * 1.2 * v, 3 * (1 - v) + .5)
            for i in range(12):
                S_(cx + math.cos(i * .524) * R * 1.3 * v, cy + math.sin(i * .524) * R * v, 1 - v * .5, i * .524)


SIGNATURE = {}
_used_sig = set()
for _i, _gun in enumerate(sorted(WEAPON_SKILLS)):
    for _k in range(3):
        _n = _i * 3 + _k
        _m, _s = _n % 18, (_n * 7 + _n // 18) % 24
        while (_m, _s) in _used_sig:
            _s = (_s + 1) % 24
            if (_m, _s) in _used_sig and all((_m, q) in _used_sig for q in range(24)):
                _m = (_m + 1) % 18
        _used_sig.add((_m, _s))
        SIGNATURE[(_gun, _k)] = (_m, _s)

# فقط یک سلاح صاحب نمای اصلی هر اولتیمیت است (مثلاً پرتو برای پلاسما)
ULT_OWNER = {}
for _gun, _trio in WEAPON_SKILLS.items():
    ULT_OWNER.setdefault(_trio[2][1], _gun)
for _style, _gun in (("megabeam", "Plasma"), ("bigsword", "Excalibur"), ("barrage", "Rocket")):
    if _gun in WEAPON_SKILLS:
        ULT_OWNER[_style] = _gun

_skill10, _cast10, _draw_fx10, _ult10 = Game.skill, Game.cast, Game.draw_effects, Game.draw_ultimate


def _skill_sig(self, k, target):
    self.sig_slot = k
    _skill10(self, k, target)


def _cast_sig(self, kind, elem, power, target):
    old_fx2 = len(self.fx2)
    old_fx, old_shots = {id(f) for f in self.effects}, {id(b) for b in self.shots}
    _cast10(self, kind, elem, power, target)
    sig = SIGNATURE[(S["gun"], getattr(self, "sig_slot", 0))]
    del self.fx2[old_fx2:]
    if not hasattr(self, "sigs"):
        self.sigs = []
    new = [f for f in self.effects if id(f) not in old_fx]
    for f in new:
        f["sig"] = sig
    for b in self.shots:
        if id(b) not in old_shots and not b["foe"]:
            b["sh"] = sig[1]
    px, py = self.p.x + 5, self.p.y + 9
    d = 1 if target[0] >= px else -1
    main = new[0] if new else None
    where = None
    if kind in ("comet", "rain", "field", "cross", "storm"):
        where = (target[0], min(target[1], GROUND - 28))
    life = max(46, min(main["life"], 600)) if main else 48
    self.sigs.append(dict(sig=sig, f=main, at=where, t=0, life=life, col=ELEMENTS[elem], d=d))
    if kind in ("shield", "rage"):
        self.sig_hide_shield = True


def _effects_sig(self, s, cam):
    all_fx, sh = self.effects, self.shield
    self.effects = [f for f in all_fx if not f.get("sig")]
    if getattr(self, "sig_hide_shield", False):
        self.shield = 0
    _draw_fx10(self, s, cam)
    self.effects, self.shield = all_fx, sh
    if sh <= 0:
        self.sig_hide_shield = False
    px, py = self.p.x + 5, self.p.y + 6
    for v in getattr(self, "sigs", [])[:]:
        v["t"] += 1
        f = v["f"]
        if v["t"] >= v["life"] or (f is not None and v["t"] > 46 and f not in all_fx):
            self.sigs.remove(v)
            continue
        if v["at"]:
            x, y = v["at"]
        elif f is not None and "x" in f:
            x, y = f["x"], min(f.get("y", GROUND - 26), GROUND - 22)
        elif f is not None and "b" in f:
            x, y = (f["a"][0] + f["b"][0]) / 2, (f["a"][1] + f["b"][1]) / 2
        else:
            x, y = px, py
        cycle = v["t"] if v["life"] <= 90 else 12 + v["t"] % 64
        draw_signature(s, v["sig"], x - cam, y, cycle, v["life"] if v["life"] <= 90 else 96, v["col"], v["d"], .9)


def _ult_sig(self, s, cam, f, c, light):
    style, gun = f["style"], S["gun"]
    if ULT_OWNER.get(style) == gun:
        return _ult10(self, s, cam, f, c, light)
    sig = SIGNATURE[(gun, 2)]
    t, x, d = f["t"], f["x"] - cam, f.get("d", 1)
    veil = pygame.Surface(s.get_size(), pygame.SRCALPHA)
    veil.fill(shade(c, .18) + (110,))
    s.blit(veil, (0, 0))
    for i in range(26):
        D.circle(s, light, ((i * 97 + t * 3) % W, H - (i * 53 + t * (3 + i % 4)) % H), 1.5)
    draw_signature(s, sig, x, GROUND - 56, t, 118, c, d, 2.1)
    other = ((sig[0] + 7) % 18, sig[1])
    for off, delay in ((-150, 24), (150, 44), (0, 66)):
        if t > delay:
            draw_signature(s, other, x + off, GROUND - 40, t - delay, 118 - delay, light, d if off >= 0 else -d, 1.1)
    if t >= 112:
        u = t - 112
        glow(s, c, x, GROUND - 56, 60 + u * 9, 150)
        D.circle(s, (255, 255, 255), (x, GROUND - 56), u * 14 + 6, 3)
        for i in range(16):
            a = i * .393
            shape_draw(s, sig[1], x + math.cos(a) * u * 11, GROUND - 56 + math.sin(a) * u * 8, 11, c, a)
    if t in (24, 48, 72, 96, 112):
        self.shake = max(self.shake, 8)


Game.skill, Game.cast, Game.draw_effects, Game.draw_ultimate = _skill_sig, _cast_sig, _effects_sig, _ult_sig
_vfx10 = draw_vfx


def draw_vfx(app, g):
    _vfx10(app, g)
    for b in g.shots:
        if b.get("sh") is not None and not b["foe"]:
            shape_draw(app.screen, b["sh"], b["x"] - g.cam, b["y"], 5.5, b["color"], math.atan2(b["vy"], b["vx"]))


# ═════════════════ آپدیت ۱۰: اسکین‌های فریم‌به‌فریم ═════════════════
# برای هر اسکینی که فریم دارد: یک تصویر anim_*.png و این مشخصات (جای دست، چشم و سر در هر فریم)
ANIMS = json.loads('{"Tenny":{"file":"anim_tenny.png","cw":300,"ch":272,"h":260,"f":{"1":{"hb":[152.0,10]},"2":{"hb":[153.0,10]},"3":{"m":[167,106],"hb":[152.0,17]},"4":{"m":[175,99],"hb":[152.5,24]},"5":{"m":[129,123],"hb":[153.0,24]},"6":{"m":[171,122],"hb":[152.0,23]},"7":{"m":[172,108],"hb":[152.0,12]},"8":{"m":[217,74],"hb":[152.0,20]},"9":{"m":[131,136],"e":[151,42,163,42],"hb":[152.0,16]},"10":{"m":[130,141],"e":[153,42,166,42],"hb":[153.0,16]},"11":{"m":[127,153],"e":[153,40,167,40],"hb":[153.0,14]},"12":{"m":[121,141],"e":[154,42,165,42],"hb":[153.0,16]},"13":{"hb":[153.0,9]},"14":{"m":[207,106],"hb":[153.0,8]},"15":{"m":[172,106],"hb":[152.0,9]},"16":{"m":[209,79],"hb":[153.0,9]},"17":{"m":[195,139],"hb":[152.0,15]},"18":{"m":[213,133],"hb":[152.0,16]},"19":{"m":[210,114],"hb":[153.0,29]},"20":{"m":[209,136],"hb":[152.0,34]}}}}')
_HERE = os.path.dirname(os.path.abspath(__file__))
ANIMS = {n: a for n, a in ANIMS.items() if os.path.exists(os.path.join(_HERE, a["file"]))}
_anim_sheet, _anim_cache = {}, {}
RUN_FRAMES, IDLE_FRAMES, SWING_FRAMES = (3, 4, 5, 6, 7), (9, 10, 11, 12), (17, 18, 19, 20)


def anim_cell(name, i, height, blink):
    """فریم i به قدِ height (پیکسل بوم، برای حالت ایستاده)؛ خروجی: تصویر و ضریب مقیاس"""
    info = ANIMS[name]
    key = (name, i, height, blink)
    if key not in _anim_cache:
        if len(_anim_cache) > 260:
            _anim_cache.clear()
        if name not in _anim_sheet:
            _anim_sheet[name] = pygame.image.load(os.path.join(_HERE, info["file"])).convert_alpha()
        cw, ch = info["cw"], info["ch"]
        cell = _anim_sheet[name].subsurface(pygame.Rect((i - 1) % 5 * cw, (i - 1) // 5 * ch, cw, ch))
        data = info["f"][str(i)]
        if blink and "e" in data:  # پلک
            cell = cell.copy()
            x1, y1, x2, y2 = data["e"]
            for x, y in ((x1, y1), (x2, y2)):
                pygame.draw.ellipse(cell, (246, 206, 188), (x - 5, y - 3, 10, 7))
                pygame.draw.line(cell, (92, 58, 66), (x - 5, y + 1), (x + 4, y + 1), 2)
        k = height / info["h"]
        _anim_cache[key] = (pygame.transform.smoothscale(cell, (round(cw * k), round(ch * k))), k)
    return _anim_cache[key]


def anim_index(frame, firing, gun, swing=0):
    """کدام فریم الان باید دیده شود"""
    kind = hold_kind(gun)
    if frame == 14:
        return 4
    if frame < 12:
        return RUN_FRAMES[frame * len(RUN_FRAMES) // 12]
    if kind == "melee":
        return SWING_FRAMES[min(3, max(0, (10 - swing) // 3))] if swing > 0 else 17
    if firing:
        return {"pistol": 8, "long": 15, "heavy": 16}[kind]
    return IDLE_FRAMES[pygame.time.get_ticks() // 170 % 4]


def anim_pose(name, height, frame, firing, gun, swing=0):
    """(تصویرِ رو به راست با لباس‌ها، محل دست، زاویه‌ی سلاحِ پایین‌گرفته یا None)
    پاها در پایین و وسط تصویرند"""
    i = anim_index(frame, firing, gun, swing)
    ticks = pygame.time.get_ticks()
    blink = frame >= 12 and i in IDLE_FRAMES and ticks % 3100 < 140
    img, k = anim_cell(name, i, height, blink)
    data = ANIMS[name]["f"][str(i)]
    hand = data.get("m", data["hb"])
    hand = (hand[0] * k, hand[1] * k)
    lowered = (.5 if hold_kind(gun) == "heavy" else 1.1) if i in IDLE_FRAMES and hold_kind(gun) != "melee" else None
    worn = dict(S["acc"]) if name == S["skin"] else {}
    if worn:
        info = ANIMS[name]
        hx, hy = data["hb"]
        key = f"{name}@{i}"
        ART[key] = dict(hb=[hx / info["cw"] * 100, hy / info["ch"] * 100, 50 / info["ch"], (hy + 24) / info["ch"] * 100, (hy + 46) / info["ch"] * 100])
        px, py = int(height * .3), int(height * .42)
        c = pygame.Surface((img.get_width() + px * 2, img.get_height() + py), pygame.SRCALPHA)
        phase = ticks // 130 % 8
        # هاله و وسیله‌های پشت به اندازه‌ی بدن (نه کل خانه‌ی فریم)
        bw = round(info["cw"] * k)
        dress(c, key, worn, px, py, bw, img.get_height(), frame, phase, True)
        c.blit(img, (px, py))
        dress(c, key, worn, px, py, bw, img.get_height(), frame, phase, False)
        img, hand = c, (hand[0] + px, hand[1] + py)
    return img, hand, lowered


_skin_image10, _rig10 = skin_image, rig_in_game


def skin_image(name, frame, face=1, scale=1.0):
    if name not in ANIMS:
        return _skin_image10(name, frame, face, scale)
    gun = S["gun"]
    height = max(8, round(68 * scale))
    body, hand, lowered = anim_pose(name, height, frame, False, gun)
    W_ = max(int(height * 1.9), body.get_width())
    img = pygame.Surface((W_, int(82 * scale) + 2), pygame.SRCALPHA)
    left, top = (W_ - body.get_width()) // 2, round(76 * scale) - body.get_height()
    img.blit(body, (left, top))
    blit_gun(img, gun, (left + hand[0], top + hand[1]), lowered if lowered is not None else _rest_angle(gun), max(.3, height / 150))
    if face < 0:
        img = pygame.transform.flip(img, True, False)
    return img


def rig_in_game(app, sc, g, frame, x, y, mouse):
    name, gun = S["skin"], S["gun"]
    if name not in ANIMS:
        return _rig10(app, sc, g, frame, x, y, mouse)
    face = 1 if mouse[0] >= x + 5 else -1
    firing = g.flash > 0 or app.buffer > 0 or "fire" in PAD["held"]
    if not firing and frame >= 12:
        face = g.face
    body, hand, lowered = anim_pose(name, 84, frame, firing, gun, g.swing)
    if face < 0:
        body, hand = pygame.transform.flip(body, True, False), (body.get_width() - hand[0], hand[1])
    left, top = (x + 5) * SS - body.get_width() / 2, (y + 18) * SS - body.get_height()
    sc.blit(body, (round(left), round(top)))
    angle = None if lowered is None or firing else (lowered if face > 0 else math.pi - lowered)
    return dict(grip=((left + hand[0]) / SS, (top + hand[1]) / SS), front=lambda: None, angle=angle)


# ═════════════════ آپدیت ۱۱: سلاح هم‌اندازه‌ی هر اسکین و نشسته در مشت ═════════════════
_held_cache = {}
# بیشترین طول و ارتفاع هر نوع سلاح نسبت به قد کاراکتر
HOLD_LIMIT = {"pistol": (.27, .20), "long": (.46, .23), "heavy": (.50, .27), "melee": (.52, .34)}


def is_slim(name):
    """اسکین‌های قدبلند (Tenny و Braille) دست کوچک‌تری نسبت به قد دارند"""
    return name.startswith(("Tenny", "Braille"))


def held_art(gun, H, slim):
    """تصویر سلاح که وسطش دقیقاً جای مشت است؛ خروجی: (تصویر، فاصله‌ی مشت تا نوک لوله)"""
    key = (gun, H, slim)
    if key not in _held_cache:
        if len(_held_cache) > 200:
            _held_cache.clear()
        kind = hold_kind(gun)
        src = gun_image(gun, 2)
        box = src.get_bounding_rect()
        gx, gy = (GRIP[0] + 1) * 2, (GRIP[1] + 1) * 2
        if kind != "melee":  # تفنگ: مشت وسط دسته است، کمی پایین‌تر و عقب‌تر از محور
            gx, gy = gx - 3, gy + 14
        max_len, max_high = HOLD_LIMIT[kind]
        k = min(max_len * H / box.w, max_high * H / box.h, (.0036 if slim else .0046) * H)
        art = src.subsurface(box)
        size = (max(1, round(box.w * k)), max(1, round(box.h * k)))
        art = pygame.transform.smoothscale(art, size)
        px, py = (gx - box.x) * k, (gy - box.y) * k
        half_w, half_h = int(max(px, size[0] - px)) + 2, int(max(py, size[1] - py)) + 2
        canvas = pygame.Surface((half_w * 2, half_h * 2), pygame.SRCALPHA)
        canvas.blit(art, (round(half_w - px), round(half_h - py)))
        _held_cache[key] = (canvas, size[0] - px)
    return _held_cache[key]


def draw_held(sc, gun, hand, a, H, slim, alpha=255):
    art, _ = held_art(gun, H, slim)
    if math.cos(a) < 0:
        art = pygame.transform.flip(art, False, True)
    rot = pygame.transform.rotate(art, -math.degrees(a))
    if alpha < 255:
        rot.set_alpha(alpha)
    sc.blit(rot, rot.get_rect(center=(round(hand[0]), round(hand[1]))))


def draw_fist(sc, body, left, top, hand, H, slim):
    """مشتِ خودِ اسکین دوباره روی دسته کشیده می‌شود تا سلاح «توی دست» دیده شود"""
    r = max(2, round(H * (.026 if slim else .044)))
    patch = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    pygame.draw.circle(patch, (255, 255, 255, 255), (r, r), r)
    piece = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    piece.blit(body, (r - round(hand[0]), r - round(hand[1])))
    piece.blit(patch, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    sc.blit(piece, (round(left + hand[0]) - r, round(top + hand[1]) - r))


def hero_parts(name, height, frame, firing, gun, swing=0):
    """بدنِ رو به راست، محل مشت، زاویه‌ی سلاحِ پایین‌گرفته و قد"""
    if name in ANIMS:
        body, hand, lowered = anim_pose(name, height, frame, firing, gun, swing)
        return body, hand, lowered
    body, hand = dressed_pose(name, height, frame, False)
    return body, hand, None


def hero_height(name, scale):
    return max(8, round((68 if name in ANIMS else 63) * scale))


_skin_image11 = skin_image


def skin_image(name, frame, face=1, scale=1.0):
    if name not in SKIN_DATA or (name not in ANIMS and (name not in ART or not _art_ready)):
        return _skin_image11(name, frame, face, scale)
    gun, ticks = S["gun"], pygame.time.get_ticks()
    worn = tuple(S["acc"].values()) if name == S["skin"] else ()
    blink = (ticks + len(name) * 1073) % 3100 < 130
    key = ("held", name, frame, face, scale, gun, worn, blink, ticks // (170 if name in ANIMS else 130) % 8)
    img = _art_img.get(key)
    if img is None:
        if len(_art_img) > 300:
            _art_img.clear()
        height, slim = hero_height(name, scale), is_slim(name)
        if name in ANIMS:
            body, hand, lowered = anim_pose(name, height, frame, False, gun)
        else:
            body, hand = dressed_pose(name, height, frame, blink)
            lowered = None
        W_ = max(int(height * 1.9), body.get_width())
        img = pygame.Surface((W_, int(82 * scale) + 2), pygame.SRCALPHA)
        left, top = (W_ - body.get_width()) // 2, round(76 * scale) - body.get_height()
        img.blit(body, (left, top))
        angle = lowered if lowered is not None else _rest_angle(gun)
        draw_held(img, gun, (left + hand[0], top + hand[1]), angle, height, slim)
        draw_fist(img, body, left, top, hand, height, slim)
        if face < 0:
            img = pygame.transform.flip(img, True, False)
        _art_img[key] = img
    return img


_rig11 = rig_in_game


def rig_in_game(app, sc, g, frame, x, y, mouse):
    name, gun = S["skin"], S["gun"]
    if name not in ANIMS and (name not in ART or not _art_ready):
        return _rig11(app, sc, g, frame, x, y, mouse)
    firing = g.flash > 0 or app.buffer > 0 or "fire" in PAD["held"]
    face = 1 if mouse[0] >= x + 5 else -1
    if not firing and frame >= 12:
        face = g.face
    height, slim = (84, is_slim(name)) if name in ANIMS else (74, is_slim(name))
    body, hand, lowered = hero_parts(name, height, frame, firing, gun, g.swing)
    if face < 0:
        body, hand = pygame.transform.flip(body, True, False), (body.get_width() - hand[0], hand[1])
    left, top = (x + 5) * SS - body.get_width() / 2, (y + 18) * SS - body.get_height()
    sc.blit(body, (round(left), round(top)))
    grip = (left + hand[0], top + hand[1])
    angle = None if lowered is None or firing else (lowered if face > 0 else math.pi - lowered)

    def front(angles):
        for i, ang in enumerate(angles):  # ردّ ضربه‌ی شمشیر کم‌رنگ‌تر است
            draw_held(sc, gun, grip, ang, height, slim, 255 if i == len(angles) - 1 else 80 + i * 50)
        draw_fist(sc, body, round(left), round(top), hand, height, slim)

    return dict(grip=(grip[0] / SS, grip[1] / SS), front=front, angle=angle, reach=held_art(gun, height, slim)[1])


S = load()
# اسکین‌های کنارگذاشته‌شده: اگر خریده شده بودند هزینه‌شان برمی‌گردد
_gone = [n for n in S["skins"] if n in HIDDEN_SKINS]
for _n in _gone:
    S["skins"].remove(_n)
    _st = HIDDEN_SKINS[_n]
    if _st in PRICE:
        S["coins"] += PRICE[_st]
    else:
        S["astral"] += 300 if _st == 5 else 150
if S["skin"] not in SKINS:
    S["skin"] = "Hero"
if _gone:
    save()
migrate()
if S["gun"] not in S["slots"]:
    S["slots"][0] = S["gun"]
def show_crash():
    """اگر بازی خطا داد، به‌جای بسته‌شدن متن خطا را روی صفحه نشان می‌دهد"""
    import traceback
    text = traceback.format_exc()
    print(text)
    try:
        with open(os.path.join(_SAVE_DIR, "crash.txt"), "w") as f:
            f.write(text)
    except OSError:
        pass
    pygame.init()
    real = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    screen = pygame.Surface((960, 540))
    font = pygame.font.Font(None, 24)
    lines = [line[i:i + 95] for line in text.split("\n") for i in range(0, max(1, len(line)), 95)][-22:]
    start = pygame.time.get_ticks()
    while True:
        for ev in pygame.event.get():
            late = pygame.time.get_ticks() - start > 3000
            if ev.type == pygame.QUIT or (late and ev.type in (pygame.KEYDOWN, pygame.FINGERDOWN)):
                return
        screen.fill((40, 10, 20))
        screen.blit(font.render("GAME CRASHED - take a screenshot of this", True, (255, 220, 100)), (10, 8))
        for i, line in enumerate(lines):
            screen.blit(font.render(line, True, (255, 255, 255)), (10, 36 + i * 22))
        pygame.transform.scale(screen, real.get_size(), real)
        pygame.display.flip()
        pygame.time.wait(50)


if __name__ == "__main__":
    try:
        App().run()
    except Exception:
        show_crash()

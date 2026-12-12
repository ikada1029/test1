"""Tick-by-tick preview of MagicSpells + EffectLib effects from a third-person camera.

Reads the spell file, replays each effect's delay / iterations / period exactly, evaluates the
EquationEffect formulas, and keeps particles alive for roughly their Minecraft 1.12 lifetime.
The player stands at the origin facing +x (EffectLib orient: +x forward, +z right).
"""
import math
import random
import sys

import yaml
from PIL import Image, ImageDraw, ImageFont

SPELLS = yaml.safe_load(open(sys.argv[1], encoding="utf-8"))
OUT = sys.argv[2]
NS = {"sin": math.sin, "cos": math.cos, "abs": abs, "floor": math.floor, "sqrt": math.sqrt}

# approximate 1.12 lifetimes (ticks) and sizes (blocks)
LIFE = {"redstone": (10, 24), "end_rod": (40, 60), "flame": (8, 18), "sweep_attack": (4, 4),
        "explosion_normal": (8, 14), "explosion_large": (8, 10), "fireworks_spark": (20, 30),
        "cloud": (12, 20), "lava": (16, 24), "crit": (6, 10), "crit_magic": (8, 14), "smoke_large": (24, 36)}
SIZE = {"redstone": 0.11, "end_rod": 0.09, "flame": 0.1, "sweep_attack": 1.0,
        "explosion_normal": 0.6, "explosion_large": 1.6, "fireworks_spark": 0.08, "cloud": 0.45,
        "lava": 0.14, "crit": 0.08, "crit_magic": 0.09, "smoke_large": 0.55}

W, H = 640, 400
GROUND, SKY = (52, 92, 40), (120, 165, 230)   # override for night scenes
FONT = None
for fp in ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",):
    try:
        FONT = ImageFont.truetype(fp, 20)
    except OSError:
        pass


def ev(expr, t):
    return eval(expr.replace("^", "**"), dict(NS, t=t))


def emissions(spell, start, origin=(0.0, 0.0, 0.0), yaw=0.0):
    """Yield (tick, x, y, z, particle, color) for every particle a spell's effects emit. `yaw` (degrees)
    turns the caster: 0 faces +x, 90 faces +z; effects with orient: true turn with the caster."""
    fa = math.radians(yaw)
    cf, sf = math.cos(fa), math.sin(fa)
    rnd = random.Random(hash(spell) & 0xFFFF)
    for e in SPELLS[spell].get("effects", {}).values():
        if "effectlib" not in e:  # sounds etc.
            continue
        c = e["effectlib"]
        hoff = float(e.get("height-offset", 0))
        delay = int(e.get("delay", 0))
        per = int(c.get("period", 1))
        its = int(c.get("iterations", 1))
        n = int(c["particles"])
        p = c["particle"]
        col = "#" + str(c.get("color", "FFFFFF"))
        for k in range(its):
            tick = start + delay + k * per
            for i in range(n):
                if c["class"] == "EquationEffect":
                    t = k * n + i
                    x, y, z = ev(c["xEquation"], t), ev(c["yEquation"], t), ev(c["zEquation"], t)
                else:  # SphereEffect: centred on the feet (plus height-offset)
                    r = float(c["radius"])
                    a = rnd.uniform(0, 2 * math.pi)
                    u = rnd.uniform(-1, 1)
                    rr = r * math.sqrt(1 - u * u)
                    x, y, z = rr * math.cos(a), r * u, rr * math.sin(a)
                if y + hoff + origin[1] < 0:  # below the ground: hidden in game
                    continue
                if yaw and c.get("orient", False):   # local forward x / right z -> world
                    x, z = x * cf - z * sf, x * sf + z * cf
                yield tick, x + origin[0], y + hoff + origin[1], z + origin[2], p, col


def camera(cam, look):
    fx, fy, fz = (look[i] - cam[i] for i in range(3))
    fl = math.sqrt(fx * fx + fy * fy + fz * fz)
    f = (fx / fl, fy / fl, fz / fl)
    # right = f x up(0,1,0) -> (-fz, 0, fx) normalised ; we want +z to appear on the right
    rx, rz = -f[2], f[0]
    rl = math.hypot(rx, rz)
    r = (rx / rl, 0.0, rz / rl)
    up = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])
    focal = W * 0.75

    def proj(x, y, z):
        d = (x - cam[0], y - cam[1], z - cam[2])
        depth = d[0] * f[0] + d[1] * f[1] + d[2] * f[2]
        if depth < 0.3:
            return None
        sx = d[0] * r[0] + d[1] * r[1] + d[2] * r[2]
        sy = d[0] * up[0] + d[1] * up[1] + d[2] * up[2]
        return W / 2 + sx / depth * focal, H / 2 - sy / depth * focal, depth, focal / depth

    return proj


def ground(dr, proj):
    for g in range(-12, 13):
        for a, b in (((g, 0, -12), (g, 0, 12)), ((-12, 0, g), (12, 0, g))):
            pa, pb = proj(*a), proj(*b)
            if pa and pb:
                dr.line([pa[:2], pb[:2]], fill=(70, 112, 56), width=1)


def player(dr, proj, pos, color=(80, 140, 255)):
    x, _, z = pos
    pts = [proj(x, 0, z), proj(x, 1.8, z)]
    if all(pts):
        w = max(3, int(0.3 * pts[0][3]))
        # outline only, so the player does not hide the effect behind it
        x0, x1 = sorted((pts[1][0] - w, pts[0][0] + w))
        y0, y1 = sorted((pts[1][1], pts[0][1]))
        dr.rectangle([x0, y0, x1, max(y1, y0 + 2)], outline=color, width=2)
        dr.line([(pts[1][0] - w, pts[1][1] + w * 1.6), (pts[0][0] + w, pts[1][1] + w * 1.6)],
                fill=color, width=2)


def render(title, timeline, ticks, cam=(-6.5, 3.8, 0.0), look=(3.0, 0.8, 0.0), player_path=None, targets=()):
    """timeline: list of (spell, start_tick, origin) or (spell, start_tick, origin, yaw_degrees).
    player_path(tick) -> feet position of the player (blue); targets: fixed positions of dummies (red)."""
    rnd = random.Random(7)
    parts = []
    for entry in timeline:
        spell, start, origin = entry[:3]
        yaw = entry[3] if len(entry) > 3 else 0.0
        for tick, x, y, z, p, col in emissions(spell, start, origin, yaw):
            lo, hi = LIFE.get(p, (10, 20))
            parts.append((tick, tick + rnd.randint(lo, hi), x, y, z, p, col))
    proj = camera(cam, look)
    frames = []
    for now in range(ticks):
        im = Image.new("RGB", (W, H), GROUND)
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, W, int(H * 0.28)], fill=SKY)
        ground(dr, proj)
        alive = []
        for born, die, x, y, z, p, col in parts:
            if born <= now < die:
                age = now - born
                if p == "end_rod":
                    y -= 0.008 * age
                elif p == "flame":
                    y += 0.01 * age
                elif p == "redstone":
                    y += 0.004 * age
                q = proj(x, y, z)
                if q:
                    alive.append((q, p, col, (now - born) / max(1, die - born)))
        ppos = player_path(now) if player_path else (0, 0, 0)
        pp = proj(*ppos)
        for tpos in targets:
            player(dr, proj, tpos, color=(230, 80, 80))
        drawn_player = False
        for q, p, col, life in sorted(alive, key=lambda a: -a[0][2]):
            if not drawn_player and pp and q[2] < pp[2]:
                player(dr, proj, ppos)
                drawn_player = True
            sx, sy, depth, scale = q
            s = max(1.0, SIZE.get(p, 0.1) * scale * (1 - 0.5 * life if p == "redstone" else 1))
            if p == "sweep_attack":
                dr.arc([sx - s / 2, sy - s / 2, sx + s / 2, sy + s / 2], 200, 340, fill="#F2F2F2",
                       width=max(2, int(s / 8)))
            elif p.startswith("explosion"):
                g = int(235 - 90 * life)
                dr.ellipse([sx - s / 2, sy - s / 2, sx + s / 2, sy + s / 2], fill=(g, g, g))
            else:
                fill = {"end_rod": "#FFFFFF", "flame": "#FFC040", "fireworks_spark": "#FFF6E0",
                        "cloud": "#E8E8E8", "lava": "#FF7A20", "crit": "#FFF0B0",
                        "crit_magic": "#7FE8FF", "smoke_large": "#2A2E3A"}.get(p, col)
                dr.rectangle([sx - s / 2, sy - s / 2, sx + s / 2, sy + s / 2], fill=fill)
        if not drawn_player:
            player(dr, proj, ppos)
        dr.rectangle([0, 0, W, 30], fill=(25, 25, 25))
        dr.text((10, 4), f"{title}   {now / 20:.2f}s", fill="white", font=FONT)
        frames.append(im)
    frames[0].save(OUT, save_all=True, append_images=frames[1:], duration=50, loop=0,
                   optimize=True)


SKILLS = {
    "slash": ("꽃잎 베기 A -> B (우클릭 두 번, 1초 간격)",
              [("grandiflora_petal_slash", 0, (0, 0, 0)), ("grandiflora_petal_slash_b", 20, (0, 0, 0))],
              46, dict(cam=(-5.0, 3.6, 1.2), look=(2.5, 1.0, 0.0))),
    "bloom": ("만개 (쉬프트 + 우클릭): 봉오리 -> 개화", [("grandiflora_bloom_fx", 0, (0, 0, 0))], 56,
              dict(cam=(-8.0, 5.0, 0.0), look=(2.0, 0.8, 0.0))),
    "flurry": ("난화 (쉬프트 + 좌클릭): 꽃잎 모양 베기로 꽃 그리기", [("grandiflora_flurry_fx", 0, (0, 0, 0))], 56,
               dict(cam=(-6.5, 6.5, 0.0), look=(1.0, 0.3, 0.0))),
    "dual_combo": ("쌍검 우클릭 5연격 (1초 간격으로 누름)",
                   [(f"dualblade_hit_{i}_fx", 20 * (i - 1), (0, 0, 0)) for i in range(1, 6)], 120,
                   dict(cam=(-6.0, 4.2, 4.5), look=(0.8, 1.2, 0.0))),
    "cross_combo": ("십자검 우클릭 5연격 (0.6초 간격으로 누름)",
                    [(f"crossblade_hit_{i}_fx", 12 * (i - 1), (0, 0, 0)) for i in range(1, 6)], 100,
                    dict(cam=(-5.0, 2.6, 2.2), look=(2.0, 1.2, 0.0))),
    "veil": ("꽃잎 장막 (쉬프트 두 번)", [("grandiflora_veil", 0, (0, 0, 0))], 50,
             dict(cam=(-4.5, 2.8, 0.0), look=(0.0, 1.0, 0.0))),
    "petalfall": ("낙화 (F)", [("grandiflora_petalfall_1", 0, (0, 0, 0)),
                              ("grandiflora_petalfall_2", 20, (0, 0, 0)),
                              ("grandiflora_petalfall_3", 36, (0, 0, 0))], 80,
                  dict(cam=(-13.0, 6.0, 0.0), look=(2.0, 2.5, 0.0))),
    "aura": ("꽃향기 (들고 있을 때, 1초마다)", [("grandiflora_aura_fx", k * 20, (0, 0, 0)) for k in range(3)],
             50, dict(cam=(-2.2, 2.0, 1.6), look=(0.5, 1.1, 0.3))),
}

if __name__ == "__main__":
    title, timeline, ticks, kw = SKILLS[sys.argv[3]]
    render(title, timeline, ticks, **kw)

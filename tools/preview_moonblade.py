"""Render GIF previews of every moonblade motion into previews/moonblade/ (from the generated spell file).

Usage: python3 tools/preview_moonblade.py [MagicSpells/spells-moonblade.yml] [previews/moonblade] [name ...]
Needs Pillow and PyYAML. The renderer is tools/animate.py: particles follow each effect's real delays,
periods and equations, with approximate 1.12 lifetimes. Blue outline = player, red outline = target dummy.
Movement (leaps, teleports) is drawn from the spells' timings; landing spots are approximations.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SPELL_FILE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "MagicSpells", "spells-moonblade.yml")
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "previews", "moonblade")
ONLY = set(sys.argv[3:])
sys.argv = ["animate.py", SPELL_FILE, "unused"]
sys.path.insert(0, HERE)
import animate  # noqa: E402

animate.GROUND, animate.SKY = (28, 40, 34), (18, 24, 48)        # night
I = "moonblade"


def starts(multi):
    """Start tick of each step of a MultiSpell (DELAYs accumulate)."""
    now, out = 0, []
    for step in animate.SPELLS[f"{I}_{multi}"]["spells"]:
        step = str(step)
        if step.startswith("DELAY"):
            now += int(step.split()[1])
        else:
            out.append((step.split("(")[0], now))
    return out


def at(multi, name):
    return next(t for s, t in starts(multi) if s == f"{I}_{name}")


def path(keys, hop=None):
    """Piecewise-linear feet path through (tick, (x, y, z)); hop=(t0, t1, h) adds a parabolic leap."""
    def f(n):
        p = keys[-1][1]
        for (t0, p0), (t1, p1) in zip(keys, keys[1:]):
            if n <= t1:
                a = 0 if t1 == t0 else max(0.0, min(1.0, (n - t0) / (t1 - t0)))
                p = tuple(p0[i] + (p1[i] - p0[i]) * a for i in range(3))
                break
        if hop and hop[0] <= n <= hop[1]:
            s = (n - hop[0]) / (hop[1] - hop[0])
            p = (p[0], p[1] + 4 * hop[2] * s * (1 - s), p[2])
        return p
    return f


from gen_moonblade import TITLES, PHASE_KO, PHASE_TAG
from moonfx import shadow_star, STAR_STEPS

if animate.FONT is None:
    for font in ("malgun.ttf", "AppleGothic.ttf", "NotoSansCJK-Regular.ttc"):
        try:
            animate.FONT = animate.ImageFont.truetype(font, 17)
            break
        except OSError:
            pass

O = (0, 0, 0)
CLOSE = dict(cam=(-6, 4, 5), look=(1.8, 1, 0))
WIDE = dict(cam=(-11, 10, 13), look=(4, 2, 0))
GROUP = [(-5, 0, 2), (2, 0, -5), (5, 0, 5), (2, 0, 7), (-4, 0, -6)]


def jobs():
    result = []

    def add(name, title, tl, ticks, camera=CLOSE, **extra):
        result.append((name, title, [(I + "_" + key, *args) for key, *args in tl],
                       ticks, camera, extra))

    add("f_cycle", "F 위상 전환", [("to_" + ph + "_fx", 16*i, O)
        for i, ph in enumerate(("half", "full", "new", "crescent"))], 70,
        dict(cam=(-3.2, 2.4, 2.4), look=(0.5, 1.3, 0.0)))
    for phase, tag in PHASE_TAG.items():
        for key, title in zip(("l", "r", "sl", "sr", "ss"), TITLES[tag]):
            name = phase + "_" + key
            label = PHASE_KO[phase] + " · " + title
            if key == "l":
                gap = dict(c=8, h=9, f=12, n=7)[tag]
                add(name, label, [(f"{tag}_l{k+1}_fx", k*gap, O) for k in range(5)], 4*gap+25)
                continue
            if name == "new_sr":
                points, _ = shadow_star()
                positions = [(-3.6, 0, 1.2)] + [(x, 0, z) for x, z in points+[points[0], (-1.35, 0)]]
                add(name, label, [("n_star", 0, O)], 40, dict(cam=(-17, 11, 6), look=(0, 1.65, 0)),
                    targets=[O], player_path=lambda t: positions[sum(t >= at for at in STAR_STEPS)])
                continue
            route = tag + "_" + key + "_route"
            opts = {}
            cam = WIDE if key == "sr" else CLOSE
            if tag == "c" and key != "sr":
                cam = dict(cam=(-5, 5.6, 9), look=(4, 1.3, 0))
            if name == "full_sl":
                opts["player_path"] = path([(0,O),(2,O),(22,(6.7,0,0))], (2,22,3))
                cam = WIDE
            if name == "crescent_ss":
                opts["player_path"] = path([(0,O),(4,O),(10,(-3,0,0))], (4,10,.55))
            if name == "new_r":
                opts["player_path"] = path([(0,O),(1,O),(5,(3,0,0))], (1,5,.3))
            if name in ("new_sl", "new_ss"):
                opts["targets"] = [(5,0,0)]
                cam = dict(cam=(-3,6,9), look=(3,1,0))
                opts["player_path"] = (path([(0,O),(1,O),(2,(6.2,0,0)),(11,(6.2,0,0)),
                    (12,(5,0,-1.4)),(21,(5,0,-1.4)),(22,(5,0,1.4))]) if key == "sl"
                    else path([(0,O),(6,(-3,0,0)),(7,(-3,0,0)),(8,(6.2,0,0))], (0,6,.6)))
            tl = []
            steps = starts(route)
            for spell, tick in steps:
                if "effects" not in animate.SPELLS[spell]:
                    continue
                pos = opts.get("player_path", lambda t: O)(tick)
                yaw = 0
                if name == "full_sl" and spell.endswith("_land"):
                    pos = (6.7,0,0)
                if name == "new_sl" and "_cut" in spell:
                    yaw = [180,90,-90][int(spell[-1])]
                if name == "new_ss" and spell.endswith("_end"):
                    yaw = 180
                tl.append((spell[len(I)+1:], tick, pos, yaw))
            if name == "half_ss":
                tl.append(("parry_fx", 10, O))
            add(name, label, tl, max(36, steps[-1][1]+23), cam, **opts)
    for name, title, spell, n, scale in [
        ("eclipse", "개기월식", "eclipse", 71, 1.14), ("dan_sr", "난월", "d_sr", 47, .88)]:
        add(name, title, [(spell, 0, O)], n, dict(cam=(-23*scale,14*scale,8*scale),
            look=(0,3.45 if spell=="eclipse" else 2.6,0)), targets=GROUP)
    add("dan_l", "단월 오연격", [(f"d_l{i+1}_fx", t, O) for i,t in enumerate((0,3,7,13,16))], 39)
    add("dan_r", "그림자 관통", [("d_r_fx",0,O),("d_cross_fx",5,(5.2,0,0))], 30,
        dict(cam=(-5,5,8),look=(4,1,0)), targets=[(6.4,0,0)], player_path=lambda t: O if t<5 else (5.2,0,0))
    add("dan_sl", "회귀와 낙월", [("d_sl_fx",0,O),("d_hammer_fx",14,O)], 40, WIDE)
    add("dan_ss", "퇴월", [("d_ss_fx",0,O)], 29, dict(cam=(-8,6,9),look=(0,1,0)),
        player_path=path([(0,O),(2,O),(11,(-4.6,0,0))],(2,11,1.1)))
    return result


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    previews = jobs()
    unknown = ONLY - {job[0] for job in previews}
    if unknown:
        raise SystemExit(f"Unknown previews: {sorted(unknown)}")
    for name, title, timeline, ticks, cam, extra in previews:
        if ONLY and name not in ONLY:
            continue
        animate.OUT = os.path.join(OUT_DIR, name + ".gif")
        animate.render(title if animate.FONT else name, timeline, ticks, **cam, **extra)
        print("wrote", animate.OUT)

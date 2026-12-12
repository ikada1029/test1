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


def combo(tag, gap):
    return [(f"{I}_{tag}_l{k}_fx", gap * (k - 1), (0, 0, 0)) for k in range(1, 6)]


CLOSE = dict(cam=(-5.0, 3.0, 3.8), look=(2.0, 1.0, 0.0))
SIDE = dict(cam=(-4.0, 4.5, 8.0), look=(3.0, 1.0, 0.0))
WIDE = dict(cam=(-7.0, 9.0, 12.0), look=(7.0, 1.5, 0.0))
T = (5.0, 0.0, 0.0)                      # target dummy for the new-moon teleports, facing the player (-x)
BEHIND, RIGHT, LEFT = ((6.2, 0.0, 0.0), 180), ((5.0, 0.0, -1.4), 90), ((5.0, 0.0, 1.4), -90)


def jobs():
    j = []
    # F: phase cycle
    j.append(("f_cycle", "F: 위상 전환 (초승 → 반월 → 만월 → 삭 → 초승)",
              [(f"{I}_to_{p}_fx", 16 * k, (0, 0, 0)) for k, p in enumerate(("half", "full", "new", "crescent"))], 70,
              dict(cam=(-3.2, 2.4, 2.4), look=(0.5, 1.3, 0.0)), {}))
    # crescent
    j += [
        ("crescent_l", "초승 좌클릭: 초승달 베기 5연격", combo("c", 8), 60, CLOSE, {}),
        ("crescent_r", "초승 우클릭: 강베기 (칼끝 초승달이 5칸까지)", [(f"{I}_c_r_fx", 0, (0, 0, 0))], 26, CLOSE, {}),
        ("crescent_sl", "초승 쉬프트+좌클릭: 월선 (나선)", [(f"{I}_c_sl_fx", 0, (0, 0, 0))], 50,
         dict(cam=(-9.0, 10.0, 7.0), look=(0.0, 1.0, 0.0)), {}),
        ("crescent_sr", "초승 쉬프트+우클릭 (궁극): 월하참", [(f"{I}_c_sr_fx", 0, (0, 0, 0))], 60, WIDE, {}),
        ("crescent_ss", "초승 쉬프트 두 번: 물러나며 검기", [(f"{I}_c_ss_fx", 0, (0, 0, 0))], 30, SIDE,
         dict(player_path=path([(0, (0, 0, 0)), (5, (-3, 0, 0))], hop=(0, 5, 0.4)))),
    ]
    # half
    ss_counter = 10
    j += [
        ("half_l", "반월 좌클릭: 반달 베기 5연격", combo("h", 8), 62, CLOSE, {}),
        ("half_r", "반월 우클릭: 강베기 (넓은 가로베기)", [(f"{I}_h_r_fx", 0, (0, 0, 0))], 24, CLOSE, {}),
        ("half_sl", "반월 쉬프트+좌클릭: 회전 베기", [(f"{I}_h_sl_fx", 0, (0, 0, 0))], 30,
         dict(cam=(-6.5, 5.5, -3.5), look=(0.5, 1.2, 0.0)), {}),
        ("half_sr", "반월 쉬프트+우클릭 (궁극): 반달 휘감기 → 거대 반달", [(f"{I}_h_sr_fx", 0, (0, 0, 0))], 44, WIDE, {}),
        ("half_ss", "반월 쉬프트 두 번: 받아치기 (0.5초에 피격 → 반격)",
         [(f"{I}_h_ss_fx", 0, (0, 0, 0)), (f"{I}_parry_fx", ss_counter, (0, 0, 0))], 30,
         dict(cam=(-3.5, 2.4, 3.2), look=(1.6, 1.2, 0.0)), dict(targets=[(2.2, 0, 0)])),
    ]
    # full
    land = at("f_sl", "f_sl_land_fx")
    j += [
        ("full_l", "만월 좌클릭: 대검 5연격 (기준)", combo("f", 12), 76, CLOSE, {}),
        ("full_r", "만월 우클릭: 강베기 (휩쓸어 후려침)", [(f"{I}_f_r_fx", 0, (0, 0, 0))], 28, CLOSE, {}),
        ("full_sl", "만월 쉬프트+좌클릭: 도약 후 내려찍기",
         [(f"{I}_f_sl_fx", 0, (0, 0, 0)), (f"{I}_f_sl_land_fx", land, (6.7, 0, 0))], land + 24, SIDE,
         dict(player_path=path([(0, (0, 0, 0)), (2, (0, 0, 0)), (land, (6.7, 0, 0))], hop=(2, land, 3.0)))),
        ("full_sr", "만월 쉬프트+우클릭 (궁극): 낙월", [(f"{I}_f_sr_fx", 0, (0, 0, 0))], 44,
         dict(cam=(-8.0, 10.0, 15.0), look=(9.0, 3.0, 0.0)), {}),
        ("full_ss", "만월 쉬프트 두 번: 보름달 후광 (저항 II)", [(f"{I}_f_ss_fx", 0, (0, 0, 0))], 60,
         dict(cam=(-3.0, 2.6, 2.6), look=(0.0, 1.5, 0.0)), {}),
    ]
    # new
    rcut = at("n_r", "n_r_cut")
    sl = starts("n_sl")
    sl_t = [t for s, t in sl if s.startswith(f"{I}_n_appear_")]
    ss_t = at("n_ss", "n_appear_c")
    star = [(0.0, 0.0, 0.0)] + [(8 * math.cos(math.radians(135 * k)), 0.0, 8 * math.sin(math.radians(135 * k)))
                                for k in range(9)]
    star_keys = [(0, star[0]), (5, star[1])] + [(5 + k + 1, star[(k % 8) + 2] if (k % 8) + 2 < 10 else star[1])
                                               for k in range(8)] + [(26, (0, 0, 0))]
    j += [
        ("new_l", "삭 좌클릭: 빠른 베기 5연격", combo("n", 7), 54, CLOSE, {}),
        ("new_r", "삭 우클릭: 강베기 (3칸 파고들어 벰)",
         [(f"{I}_n_r_fx", 0, (0, 0, 0)), (f"{I}_n_r_cut", rcut, (3.0, 0, 0))], rcut + 18, SIDE,
         dict(player_path=path([(0, (0, 0, 0)), (1, (0, 0, 0)), (rcut, (3.0, 0, 0))], hop=(1, rcut, 0.3)))),
        ("new_sl", "삭 쉬프트+좌클릭: 삼연영 (대상의 뒤 → 오른쪽 → 왼쪽)",
         [(f"{I}_n_vanish", 0, (0, 0, 0)),
          (f"{I}_n_appear_a", sl_t[0], BEHIND[0], BEHIND[1]),
          (f"{I}_n_vanish", sl_t[1], BEHIND[0]), (f"{I}_n_appear_b", sl_t[1], RIGHT[0], RIGHT[1]),
          (f"{I}_n_vanish", sl_t[2], RIGHT[0]), (f"{I}_n_appear_c", sl_t[2], LEFT[0], LEFT[1])], sl_t[2] + 20,
         dict(cam=(-1.0, 6.0, 7.0), look=(4.5, 1.0, 0.0)),
         dict(targets=[T], player_path=path([(0, (0, 0, 0)), (sl_t[0], (0, 0, 0)), (sl_t[0] + 0.01, BEHIND[0]),
                                             (sl_t[1], BEHIND[0]), (sl_t[1] + 0.01, RIGHT[0]),
                                             (sl_t[2], RIGHT[0]), (sl_t[2] + 0.01, LEFT[0])]))),
        ("new_sr", "삭 쉬프트+우클릭 (궁극): 삭야", [(f"{I}_n_sr_fx", 0, (0, 0, 0))], 44,
         dict(cam=(-10.0, 9.0, 8.0), look=(0.0, 0.5, 0.0)), dict(player_path=path(star_keys))),
        ("new_ss", "삭 쉬프트 두 번: 뒤로 회피 → 대상 등 뒤로 순간이동해 벰",
         [(f"{I}_n_ss_fx", 0, (0, 0, 0)), (f"{I}_n_vanish", ss_t, (-3.0, 0, 0)),
          (f"{I}_n_appear_c", ss_t, BEHIND[0], BEHIND[1])], ss_t + 20,
         dict(cam=(-2.0, 5.0, 8.0), look=(2.0, 1.0, 0.0)),
         dict(targets=[T], player_path=path([(0, (0, 0, 0)), (5, (-3, 0, 0)), (ss_t, (-3, 0, 0)),
                                             (ss_t + 0.01, BEHIND[0])], hop=(0, 5, 0.3)))),
    ]
    return j


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, title, timeline, ticks, cam, extra in jobs():
        if ONLY and name not in ONLY:
            continue
        animate.OUT = os.path.join(OUT_DIR, name + ".gif")
        animate.render(title, timeline, ticks, **cam, **extra)
        print("wrote", animate.OUT)

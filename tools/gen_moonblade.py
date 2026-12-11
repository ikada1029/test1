"""Generate MagicSpells/spells-moonblade.yml: the moon sword (MagicSpells 3.5 + EffectLib, 1.12.2).

F cycles the moon phase: crescent (초승) -> half (반월) -> full (만월) -> new (삭) -> crescent.
Each phase changes every input:
  left = basic attack (five-cut combo, resets after 1.5 s idle), right = strong basic attack,
  sneak + left = skill, sneak + right = ultimate, double sneak = utility.
Full moon is pure white; the less lit the phase, the more blue supports from underneath.

Phases are added one at a time; a phase not built yet answers with an action-bar note.
Built so far: crescent, half, full, new.

State lives in player variables (cooldowns included) so ops are bound too (ops hold
magicspells.nocooldown, which makes real cooldowns read as expired). Variables that a click
reads are changed one tick later, so one click never chains into several spells.
Usage: python3 tools/gen_moonblade.py MagicSpells/spells-moonblade.yml
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moonfx import PHASE_LOOK  # noqa: E402
from moonfx import (BLUE, K, WHITE, Slots, X, Y, Z, afterimage, crescent, eq, ground_impact,  # noqa: E402
                    half_disc, half_moon, hit_sparks, hq_cut, moon_disc, moon_icon, phase_impact, phase_wash,
                    pierce_ring, rolling_crescent, sound, spiral_flight, streak, thrust_line, tilt, windup,
                    windup_phase)

PHASE_LOOK_HALF = PHASE_LOOK["half"][0]
PHASE_LOOK_CRESCENT = PHASE_LOOK["crescent"][0]

# blade reach (cut radius around the body) and hit radius of the basic cuts: full moon reaches furthest,
# then half, crescent, new
REACH = {"full": 3.4, "half": 3.0, "crescent": 2.7, "new": 2.4}
HIT = {"full": 4.0, "half": 3.6, "crescent": 3.3, "new": 3.0}


def launch(sl, delay, phase="crescent", x0=0.0):
    """A crescent wave leaves the blade: wind-up glint and a burst at the blade (x0 shifts it along x)."""
    out = windup_phase(sl, delay, phase, ticks=2, at=(x0 + 0.2, 1.6, 0.5))
    out += eq(sl(), f"{x0 + 1.0}+0.3*sin(3*t)", "1.3+0.5*sin(2.39996*t)", "0.5*cos(2.39996*t)", 12, delay=delay + 2,
              particle="crit_magic")
    out += eq(sl(), f"{x0 + 1.0}", "1.3", "0", 6, delay=delay + 2, particle="fireworks_spark")
    return out

I = "moonblade"
ITEM_TYPE = "276"                                  # diamond sword
ITEM_NAME = "&f&l[ &b&l:: &f&l&o월광검 &b&l:: &f&l] &7&o(가칭)"
PHASES = ["crescent", "half", "full", "new"]
PHASE_KO = {"crescent": "초승", "half": "반월", "full": "만월", "new": "삭"}
PHASE_TAG = {"crescent": "c", "half": "h", "full": "f", "new": "n"}
PHASE_BAR = {"crescent": "&9&l☾ &b&l초승 &7- 참격", "half": "&b&l◐ &f&l반월 &7- 베기",
             "full": "&f&l○ &f&l만월 &7- 대검", "new": "&1&l● &9&l삭 &7- 기동"}
BUILT = {"crescent", "half", "full", "new"}
GAP = 0.25                                         # minimum seconds between combo hits (non-op)
TICK = 5                                           # the bookkeeping passive runs every 5 ticks
IDLE = 6                                           # combo resets after 6 * 5 ticks = 1.5 s idle
CD = {"r": 4, "sl": 32, "sr": 120, "ss": 24}       # cooldowns in 5-tick units: 1 s, 8 s, 30 s, 6 s


def spell(name, body, comment=""):
    c = "".join(f"# {line}\n" for line in comment.splitlines()) if comment else ""
    return f"{c}{name}:\n{body}\n"


def fx_spell(name, fx):
    return spell(name, f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    str-cast-self: ""
    effects:
{fx}""")


def area(name, dmg, radius, cone=None, vradius=3, rmin=0.0):
    """Damage everything around the caster within `radius` (a circle, not the default square box),
    optionally only beyond `rmin` (a ring) and inside a `cone` (half-angle from the facing)."""
    cn = f"    cone: {cone}\n" if cone else ""
    mods = f"        - distancelessthan {radius} required\n"
    if rmin > 0:
        mods += f"        - distancemorethan {rmin} required\n"
    return spell(name, f"""    spell-class: ".targeted.AreaEffectSpell"
    helper-spell: true
    horizontal-radius: {radius}
    vertical-radius: {vradius}
{cn}    entity-target-modifiers:
{mods}    max-targets: 50
    point-blank: true
    target-caster: false
    target-invisible-players: false
    fail-if-no-targets: false
    variable-mods-cast:
        - {I}_busy =1
    spells:
        - {I}_damage_{dmg}
    str-cast-self: \"\"""")


def skill(name, cd_key, steps, comment=""):
    """A cooldown-gated MultiSpell: denied while its cooldown variable is above 0, sets it on cast."""
    lines = "".join(f"        - {s}\n" for s in steps)
    return spell(name, f"""    spell-class: ".MultiSpell"
    helper-spell: true
    modifiers:
        - variablemorethan {I}_cd_{cd_key}:0 denied
    str-modifier-failed: "&7[월광검] 재사용 대기 중"
    variable-mods-cast:
        - {I}_cd_{cd_key} ={CD[cd_key]}
    spells:
{lines}    str-cast-self: \"\"""", comment)


DAMAGES = set()


def seq(events):
    """MultiSpell steps from (tick, spell) pairs: each spell is cast at its tick (DELAYs in between)."""
    out, now = [], 0
    for t, name in sorted(events, key=lambda e: e[0]):
        if t > now:
            out.append(f"DELAY {t - now}")
            now = t
        out.append(name)
    return out


def wave(prefix, dmg_, t0, D0, speed, frames, rmin, rmax, half_w, cone_max=70):
    """Damage that travels with a crescent wave (moonfx.crescent with the same delay/D0/speed/frames):
    each tick a ring from the last band out to where the wave front is now, so a target is hit once,
    when the wave reaches it. The cone of each ring keeps about the wave's half width `half_w`.
    Returns (spell texts, events)."""
    spells, events, lo = [], [], rmin
    for tau in range(frames):
        hi = rmax if tau == frames - 1 else min(rmax, D0 + speed * (tau + 0.5))
        if hi <= lo + 0.05:
            continue
        mid = max(0.6, (lo + hi) / 2)
        cone = int(min(cone_max, max(8, math.degrees(math.atan(half_w / mid)) + 5)))
        name = f"{prefix}_w{len(events) + 1}"
        spells.append(area(name, dmg_, round(hi, 2), cone=cone, rmin=round(lo, 2)))
        events.append((t0 + tau, name))
        lo = hi
        if hi >= rmax:
            break
    return spells, events


def dmg(n):
    DAMAGES.add(n)
    return n


# ======================================================================================== crescent
def crescent_phase():
    out = []
    pal = BLUE["crescent"]
    # ---- left: five crescent-shaped cuts (diag, opposite diag, level, vertical, wide level + wave)
    cuts = [(tilt(40, 1), 140, -35), (tilt(40, -1), 140, -35), (Z, 110, -110), (Y, 150, -25), (Z, -120, 120)]
    hits = {}
    for k, (v, a0, a1) in enumerate(cuts, 1):
        sl = Slots()
        fx, front = hq_cut(sl, 0, "crescent", v, a0, a1, r=REACH["crescent"] + (0.2 if k == 5 else 0.0),
                           thick=0.6 if k < 5 else 0.75, C=(0.0, 1.25, 0.0), big=(k == 5))
        fx += sound(sl(), "entity.player.attack.sweep", 0.7, round(1.4 + 0.08 * k, 2), delay=2)
        fx += sound(sl(), "entity.player.attack.strong" if k < 5 else "entity.player.attack.crit", 0.5, 1.4, delay=front)
        if k == 4:
            fx += phase_impact(sl, front + 1, "crescent", c=(REACH["crescent"] - 0.5, 0, 0), R=2.4)
            fx += sound(sl(), "block.glass.break", 0.4, 1.8, delay=front + 1)
        if k == 5:
            fx += phase_impact(sl, front, "crescent", c=(1.6, 0, 0), R=3.6, big=True)
            fx += sound(sl(), "entity.player.attack.sweep", 0.6, 1.9, delay=front)
            fx += sound(sl(), "block.note.chime", 0.7, 1.6, delay=front)
        out.append(fx_spell(f"{I}_c_l{k}_fx", fx))
        out.append(area(f"{I}_c_l{k}_area", dmg(40 if k < 5 else 70), HIT["crescent"], cone=70))
        hits[k] = [(front, f"{I}_c_l{k}_area")]
    out.append(combo("c", "초승 좌클릭: 초승달 베기 5연격", hits))

    # ---- right: 윤월 - the blade is swung down and an upright crescent rolls away along the ground like a
    #      wheel, spinning, 9.5 blocks (left click sweeps arcs around you; this one travels straight ahead)
    sl = Slots()
    fx = windup_phase(sl, 0, "crescent")
    fx += half_moon(sl, 2, (0.2, 1.2, 0.0), X, Y, r=1.4, a0=110, a1=-60, ticks=2, thick=0.5, chord=False,
                    pal=PHASE_LOOK_CRESCENT, tip_pow=1.3)
    fx += eq(sl(), "1.2+0.4*sin(2.39996*t)", "0.2+0.5*abs(cos(1.7*t))", "0.4*cos(2.39996*t)", 14, delay=3,
             particle="fireworks_spark")
    fx += rolling_crescent(sl, 3, x0=1.2, speed=1.05, frames=8, R=1.0, span=200, sub=1)
    fx += hit_sparks(sl, 11, (9.6, 1.0, 0.0), "crescent", n=20, big=True)
    fx += sound(sl(), "entity.player.attack.sweep", 0.9, 1.5, delay=2)
    for k in range(4):
        fx += sound(sl(), "block.note.hat", 0.5, round(1.4 + 0.1 * k, 2), delay=4 + 2 * k)
    fx += sound(sl(), "block.note.chime", 0.6, 1.8, delay=11)
    out.append(fx_spell(f"{I}_c_r_fx", fx))
    sp, ev = wave(f"{I}_c_r", dmg(90), 3, 1.2, 1.05, 8, 0.0, 9.5, 1.0, cone_max=40)
    out += sp
    out.append(skill(f"{I}_c_r", "r", seq([(0, f"{I}_c_r_fx")] + ev),
                     "초승 우클릭: 윤월 - 바퀴처럼 선 초승달이 땅을 굴러 9.5칸 나아감 (지나가는 순간 맞음)"))

    # ---- sneak + left: 월선 - six spinning crescents spiral out to radius 8 (three hits as it spreads)
    sl = Slots()
    n_arms, sweep, r1 = 6, 4.2, 8.0
    fx = eq(sl(), "0.3+0.35*t/9", "1.35+0.5*t/9", "0.45", 3, 3, delay=0, particle="end_rod")
    for k in range(n_arms):
        fx += spiral_flight(sl, 3 + 2 * k, 2 * math.pi / n_arms * k, sweep=sweep, r1=r1)
        fx += sound(sl(), "entity.player.attack.sweep", 0.5, round(1.2 + 0.07 * k, 2), delay=3 + 2 * k)
    tg = 3 + 2 * (n_arms - 1) + 18
    for k in range(n_arms):
        th0 = 2 * math.pi / n_arms * k
        sp = "(t/44)"
        fx += eq(sl(), f"(0.8+{r1 - 0.8}*{sp})*cos({round(th0, 4)}+{sweep}*{sp})", f"(1.2+1.4*{sp}^2)",
                 f"(0.8+{r1 - 0.8}*{sp})*sin({round(th0, 4)}+{sweep}*{sp})", 45, delay=tg + k // 3,
                 particle="end_rod", orient=False)
    fx += eq(sl(), f"{r1}*cos(6.2832*t/72)", "2.6", f"{r1}*sin(6.2832*t/72)", 72, delay=tg + 2, color=pal[2], orient=False)
    fx += eq(sl(), f"{r1 * 1.03}*cos(6.2832*t/36)", "2.65", f"{r1 * 1.03}*sin(6.2832*t/36)", 36, delay=tg + 2,
             particle="end_rod", orient=False)
    fx += eq(sl(), f"{r1}*0.6*sin(2.39996*t)", "1.6+1.0*sin(1.7*t)", f"{r1}*0.6*cos(2.39996*t)", 40, delay=tg + 4,
             particle="fireworks_spark", orient=False)
    fx += eq(sl(), f"{r1}*0.8*sin(2.39996*t+1)", "1.5+0.8*cos(1.3*t)", f"{r1}*0.8*cos(2.39996*t+1)", 30,
             delay=tg + 4, particle="crit_magic", orient=False)
    fx += sound(sl(), "block.note.chime", 0.8, 1.2, delay=tg)
    fx += sound(sl(), "block.note.chime", 0.8, 1.6, delay=tg + 2)
    fx += sound(sl(), "entity.firework.twinkle", 0.8, 1.3, delay=tg + 4)
    out.append(fx_spell(f"{I}_c_sl_fx", fx))
    # damage follows the arms outward: arm k reaches radius d at tick 3 + 2k + 18 (d - r0) / (r1 - r0);
    # arms 0, 2 and 4 each cut every ring as they pass it (three hits per target, as before)
    edges = [0.0, 1.5] + [2.5 + i for i in range(6)]
    edges[-1] = r1
    ev = []
    for i in range(len(edges) - 1):
        name = f"{I}_c_sl_b{i + 1}"
        out.append(area(name, dmg(50), edges[i + 1], rmin=edges[i]))
        for arm in (0, 2, 4):
            ev.append((3 + 2 * arm + round(18 * (edges[i + 1] - 0.8) / (r1 - 0.8)), name))
    out.append(skill(f"{I}_c_sl", "sl", seq([(0, f"{I}_c_sl_fx")] + ev),
                     "초승 쉬프트+좌클릭: 월선 - 초승달로 그리는 나선 (날개가 지나가는 거리마다 맞음)"))

    # ---- sneak + right (ultimate): 월하참 - a sky crescent rains crescent blades on the area ahead
    sl = Slots()
    cx, r_area, sky = 5.5, 3.5, 8.0
    tau = "floor(t/10)"
    kk = f"((1-{tau}/12)^1.4)"
    fx = eq(sl(), f"0.4+3.0*{kk}*cos(2.4*t+0.6*{tau})", f"1.2+2.0*{kk}*sin(1.7*t)", f"0.5+3.0*{kk}*sin(2.4*t+0.6*{tau})",
            10, 12, delay=0, color=pal[1])
    fx += eq(sl(), f"0.4+2.4*{kk}*cos(2.4*t+3)", f"1.2+1.6*{kk}*cos(1.3*t)", f"0.5+2.4*{kk}*sin(2.4*t+3)",
             6, 12, delay=0, particle="crit_magic")
    for k in range(4):
        fx += sound(sl(), "block.note.harp", 0.6, round(0.7 + 0.2 * k, 2), delay=3 * k)
    n = 60
    ph = f"(1.2*(t/{n - 1}*2-1))"
    for off, kw in ((-1.0, dict(color=pal[0])), (-0.5, dict(color=pal[1])), (0.0, dict(particle="end_rod"))):
        r = f"(4.0+{off}*0.9*cos(1.309*(t/{n - 1}*2-1)))"
        fx += eq(sl(), f"{cx}", f"{sky}-{r}*cos({ph})", f"{r}*sin({ph})", n, 1, delay=12, **kw)
    fx += sound(sl(), "block.end_portal.spawn", 0.4, 1.8, delay=12)
    for k in range(10):
        rr = r_area * math.sqrt((k + 0.5) / 10)
        a = 2.39996 * k
        hit = (cx + rr * math.cos(a), 0.3, rr * math.sin(a))
        src = (cx + 0.4 * rr * math.cos(a), sky - 0.5, 0.4 * rr * math.sin(a))
        d = tuple(hit[i] - src[i] for i in range(3))
        L = math.sqrt(sum(c * c for c in d))
        t0 = 16 + 2 * k
        fx += crescent(sl, t0, O=src, d=d, D0=0.0, speed=round(L / 4, 3), frames=4, Rw=1.1, thick=0.4,
                       roll=round(math.degrees(a)) % 180, per=7, edge=True, crit=False, sub=2)
        fx += eq(sl(), f"{round(hit[0], 2)}+0.8*cos(0.3927*t)", "0.2", f"{round(hit[2], 2)}+0.8*sin(0.3927*t)", 16,
                 delay=t0 + 4, particle="crit_magic")
        if k % 4 == 0:
            fx += sound(sl(), "entity.player.attack.sweep", 0.5, round(1.5 + 0.05 * k, 2), delay=t0 + 4)
    fx += crescent(sl, 38, O=(cx, sky, 0.0), d=(0.0, -1.0, 0.0), D0=0.0, speed=2.2, frames=4, Rw=3.2,
                   thick=0.9, roll=0, per=14)
    fx += eq(sl(), f"{cx}", "0.5", "0", 2, delay=42, particle="explosion_large")
    fx += eq(sl(), f"{cx}+(1+0.5*floor(t/40))*cos(0.157*t)", "0.15", "(1+0.5*floor(t/40))*sin(0.157*t)", 40, 6,
             delay=42, color=pal[1])
    fx += eq(sl(), f"{cx}+3*sin(2.39996*t)", "0.5+2.0*abs(cos(1.7*t))", "3*cos(2.39996*t)", 40, delay=42,
             particle="fireworks_spark")
    fx += sound(sl(), "entity.lightning.impact", 0.7, 1.6, delay=42)
    fx += sound(sl(), "entity.generic.explode", 0.7, 1.3, delay=42)
    out.append(fx_spell(f"{I}_c_sr_fx", fx))
    # damage: the rain zone ahead (2 - 9 blocks) is a ring 2 - 9 within a 40-degree cone; the rain hits
    # land while the blades land (ticks 20 - 38), the fall with the big crescent (tick 42)
    out.append(area(f"{I}_c_sr_rain", dmg(60), 9, cone=40, vradius=4, rmin=2.0))
    out.append(area(f"{I}_c_sr_fall", dmg(150), 9, cone=40, vradius=4, rmin=2.0))
    out.append(skill(f"{I}_c_sr", "sr", [f"{I}_c_sr_fx", "DELAY 20", f"{I}_c_sr_rain", "DELAY 8", f"{I}_c_sr_rain",
                                          "DELAY 8", f"{I}_c_sr_rain", "DELAY 6", f"{I}_c_sr_fall"],
                     "초승 쉬프트+우클릭 (궁극): 월하참 - 하늘의 초승달에서 초승달 칼날이 쏟아짐"))

    # ---- double sneak: step back, then a crescent wave from where you land (about 3 back)
    sl = Slots()
    fx = eq(sl(), "-0.3*t/6", "0.2+0.3*sin(t)", "0.4*sin(2*t)", 6, 4, delay=0, color=pal[0])
    fx += launch(sl, 3, x0=-3.0)
    fx += eq(sl(), "-0.1*t", "0.4", "0", 2, 4, delay=0, particle="crit_magic")
    fx += crescent(sl, 5, O=(-3.0, 1.3, 0.0), D0=1.0, speed=1.6, frames=6, Rw=1.6, thick=0.5, roll=-15, per=10)
    fx += sound(sl(), "entity.enderdragon.flap", 0.5, 1.6)
    fx += sound(sl(), "entity.player.attack.sweep", 0.8, 1.5, delay=5)
    out.append(fx_spell(f"{I}_c_ss_fx", fx))
    out.append(spell(f"{I}_c_ss_leap", """    spell-class: ".instant.LeapSpell"
    helper-spell: true
    rotation: 180                       # backward
    forward-velocity: 9
    upward-velocity: 3
    cancel-damage: true
    str-cast-self: \"\""""))
    sp, ev = wave(f"{I}_c_ss", dmg(60), 5, 1.0, 1.6, 6, 0.0, 9.0, 1.45, cone_max=45)
    out += sp
    out.append(skill(f"{I}_c_ss", "ss", seq([(0, f"{I}_c_ss_fx"), (0, f"{I}_c_ss_leap")] + ev),
                     "초승 쉬프트 두 번: 뒤로 물러나며 초승달 검기"))
    return out


def leap(name, fwd, up, rot=0, land=None):
    lines = f"    land-spell: {land}\n" if land else ""
    return spell(name, f"""    spell-class: ".instant.LeapSpell"
    helper-spell: true
    rotation: {rot}
    forward-velocity: {fwd}
    upward-velocity: {up}
    cancel-damage: true
{lines}    str-cast-self: \"\"""")


def potion(name, typ, strength, ticks):
    return spell(name, f"""    spell-class: ".targeted.PotionEffectSpell"
    helper-spell: true
    type: "{typ}"
    strength: {strength}
    duration: {ticks}
    targeted: false
    str-cast-self: \"\"""")


# ============================================================================================ half
def half_phase():
    out = []
    pal = BLUE["half"]
    # ---- left: five half-moon cuts around the body (centre 0.2 ahead, so the reach is 0.2 + 2.8)
    hr = REACH["half"] - 0.2
    hc = (0.2, 1.2, 0.0)
    hits = {}
    for k, (v, a0, a1) in enumerate([(tilt(40, 1), 95, -95), (tilt(40, -1), 95, -95), (Z, 95, -95), (Y, 95, -95)], 1):
        sl = Slots()
        fx, front = hq_cut(sl, 0, "half", v, a0, a1, r=hr, thick=0.6, C=hc, chord=True)
        fx += sound(sl(), "entity.player.attack.sweep", 0.7, round(1.2 + 0.08 * k, 2), delay=2)
        fx += sound(sl(), "entity.player.attack.strong", 0.5, 1.2, delay=front)
        if k == 4:
            fx += phase_impact(sl, front + 1, "half", c=(REACH["half"] - 0.6, 0, 0), R=2.6)
            fx += sound(sl(), "entity.generic.explode", 0.35, 1.2, delay=front + 1)
        out.append(fx_spell(f"{I}_h_l{k}_fx", fx))
        out.append(area(f"{I}_h_l{k}_area", dmg(45), HIT["half"], cone=70))
        hits[k] = [(front, f"{I}_h_l{k}_area")]
    sl = Slots()
    fx, front = hq_cut(sl, 0, "half", Z, -95, 95, r=hr, thick=0.6, C=(hc[0], 1.55, 0.0), chord=True)
    more, front2 = hq_cut(sl, 4, "half", Z, 95, -95, r=hr, thick=0.6, C=(hc[0], 0.85, 0.0), chord=True, windup=False,
                          big=True)
    fx += more
    fx += phase_impact(sl, front2 + 1, "half", c=(1.8, 0, 0), R=3.8, big=True)
    fx += sound(sl(), "entity.generic.explode", 0.6, 1.0, delay=front2 + 1)
    fx += sound(sl(), "entity.player.attack.sweep", 0.8, 1.5, delay=2)
    fx += sound(sl(), "entity.player.attack.sweep", 0.8, 1.7, delay=4)
    fx += sound(sl(), "entity.player.attack.crit", 0.8, 1.3, delay=front2)
    out.append(fx_spell(f"{I}_h_l5_fx", fx))
    out.append(area(f"{I}_h_l5_pre", dmg(35), HIT["half"] + 0.4, cone=80))
    out.append(area(f"{I}_h_l5_area", dmg(50), HIT["half"] + 0.4, cone=80))
    hits[5] = [(front, f"{I}_h_l5_pre"), (front2, f"{I}_h_l5_area")]
    out.append(combo("h", "반월 좌클릭: 반달 베기 5연격", hits))

    # ---- right: 반월섬 - pull back, then one straight thrust whose point opens into a half moon lying flat
    #      (a spearhead of light), a ring bursting across the thrust; narrow and long instead of a sweep
    sl = Slots()
    L = 3.8
    fx = windup_phase(sl, 0, "half", ticks=3, at=(-0.4, 1.3, 0.4))
    fx += eq(sl(), "-0.2-0.3*t/6", "1.35", "0.3", 6, 3, delay=0, color="DDF0FF")
    fx += thrust_line(sl, 3, 0.3, L - 0.6, pal=PHASE_LOOK_HALF)
    for k in range(6):                                 # speed lines around the thrust
        a = 2 * math.pi * k / 6
        yy, zz = round(1.35 + 0.45 * math.sin(a), 3), round(0.45 * math.cos(a), 3)
        fx += eq(sl(), "0.6+2.4*t/11", f"{yy}", f"{zz}", 12, delay=4, color=PHASE_LOOK_HALF[1 if k % 2 else 2])
    fx += half_moon(sl, 5, (L - 1.1, 1.35, 0.0), X, Z, r=1.0, a0=-90, a1=90, ticks=1, thick=0.35, chord=True,
                    pal=PHASE_LOOK_HALF, chord_delay=5)
    fx += half_disc(sl, 5, (L - 1.1, 1.35, 0.0), X, Z, 1.0, -90, 90, N=90)
    fx += pierce_ring(sl, 5, L - 0.2, r1=1.4)
    fx += pierce_ring(sl, 6, L - 0.2, r0=0.6, r1=1.8, frames=2, particle="fireworks_spark")
    fx += eq(sl(), f"{L - 0.3}", "1.35", "0", 1, delay=5, particle="sweep_attack")
    fx += hit_sparks(sl, 5, (L - 0.3, 1.35, 0.0), "half", n=18, big=True)
    fx += sound(sl(), "item.armor.equip_chain", 0.7, 1.6)
    fx += sound(sl(), "entity.player.attack.knockback", 1.0, 1.4, delay=3)
    fx += sound(sl(), "entity.player.attack.crit", 0.8, 1.6, delay=5)
    out.append(fx_spell(f"{I}_h_r_fx", fx))
    out.append(area(f"{I}_h_r_area", dmg(110), L, cone=22))
    out.append(skill(f"{I}_h_r", "r", seq([(0, f"{I}_h_r_fx"), (5, f"{I}_h_r_area")]),
                     "반월 우클릭: 반월섬 - 당겼다가 일직선으로 찌르기, 끝에서 반달 창끝이 펼쳐짐"))

    # ---- sneak + left: a level full spin - the front half (where the blade passes the enemy, the lit side)
    #      white, the back half light blue (the shadow side); the dividing line runs left-right through the
    #      body, so the lit half moon sits squarely in front of the player
    sl = Slots()
    fx = windup_phase(sl, 0, "half")
    spin, front = hq_cut(sl, 2, "half", Z, 90, -90, r=2.9, ticks=4, thick=0.7, windup=False)
    fx += spin
    fx += half_moon(sl, 6, (0.0, 1.2, 0.0), X, Z, r=2.9, a0=-90, a1=-270, ticks=4, thick=0.7, chord=False, white=False,
                    pal=(BLUE["crescent"][0], BLUE["crescent"][1], BLUE["half"][0]))
    fx += eq(sl(), "0", "1.2", "-2.9+5.8*t/39", 40, delay=10, particle="end_rod")
    fx += eq(sl(), "2.9*cos(0.5236*t)", "1.2", "2.9*sin(0.5236*t)", 12, delay=10, particle="sweep_attack", orient=False)
    fx += sound(sl(), "entity.player.attack.sweep", 1.0, 1.0)
    fx += sound(sl(), "entity.player.attack.sweep", 1.0, 1.2, delay=4)
    fx += sound(sl(), "block.note.chime", 0.6, 1.3, delay=8)
    out.append(fx_spell(f"{I}_h_sl_fx", fx))
    # the lit front half passes the front at `front`; the back half passes behind at tick 7
    out.append(area(f"{I}_h_sl_front", dmg(70), 3.6, cone=90))
    out.append(area(f"{I}_h_sl_area", dmg(70), 3.6))
    out.append(skill(f"{I}_h_sl", "sl", seq([(0, f"{I}_h_sl_fx"), (front, f"{I}_h_sl_front"), (7, f"{I}_h_sl_area")]),
                     "반월 쉬프트+좌클릭: 반쯤 빛나는 회전 베기"))

    # ---- sneak + right (ultimate): four half moons cut the front, then a giant half-moon down-cut
    #      from overhead whose diameter splits the ground forward
    sl = Slots()
    fx = ""
    fronts = []
    for k, (uu, vv) in enumerate([(X, tilt(40, 1)), (X, tilt(40, -1)), (X, Z), (X, Y)]):
        part, front = hq_cut(sl, 3 * k, "half", vv, 100, -100, r=2.7, ticks=3, thick=0.6, C=(0.0, 1.3, 0.0), u=uu,
                             chord=True, windup=(k == 0))
        fx += part
        fronts.append(front)
        fx += sound(sl(), "entity.player.attack.sweep", 0.8, round(1.0 + 0.1 * k, 2), delay=3 * k)
    fx += eq(sl(), "0.3+0.4*t/12", "1.35+1.0*t/12", "0.45", 3, 4, delay=12, particle="end_rod")
    fx += half_moon(sl, 17, (4.0, 0.15, 0.0), Y, (-1.0, 0.0, 0.0), r=4.5, a0=40, a1=-90, ticks=4, thick=1.2,
                    chord=False, pal=pal)
    fx += half_moon(sl, 19, (4.0, 0.15, 0.0), Y, (-1.0, 0.0, 0.0), r=4.2, a0=40, a1=-90, ticks=4, thick=0.6,
                    chord=False, white=False, pal=("8FC4F0", "B8DCF8", "E2F2FF"))
    fx += eq(sl(), "-0.5+9*t/59", "0.15", "0", 60, delay=21, particle="end_rod")
    fx += eq(sl(), "-0.5+9*t/59", "0.2", "0.25*sin(9*t)", 60, delay=21, color=pal[0])
    fx += eq(sl(), "1+1.5*floor(t/6)", "0.3+0.4*sin(2.1*t)", "0.8*sin(3.7*t)", 6, 6, delay=22, particle="cloud")
    fx += eq(sl(), "1+1.5*floor(t/1)", "0.4", "0", 1, 6, delay=22, particle="explosion_normal")
    fx += eq(sl(), "4+3*sin(2.39996*t)", "0.5+2.5*abs(cos(1.7*t))", "3*cos(2.39996*t)", 40, delay=23,
             particle="fireworks_spark")
    fx += sound(sl(), "entity.player.attack.sweep", 1.0, 0.6, delay=17)
    fx += sound(sl(), "entity.generic.explode", 0.8, 1.1, delay=21)
    fx += sound(sl(), "entity.lightning.impact", 0.6, 1.5, delay=21)
    out.append(fx_spell(f"{I}_h_sr_fx", fx))
    out.append(area(f"{I}_h_sr_wrap", dmg(50), HIT["half"], cone=90))
    out.append(area(f"{I}_h_sr_split", dmg(160), 10, cone=20, vradius=4))
    out.append(skill(f"{I}_h_sr", "sr", seq([(0, f"{I}_h_sr_fx")] + [(t, f"{I}_h_sr_wrap") for t in fronts]
                                             + [(21, f"{I}_h_sr_split")]),
                     "반월 쉬프트+우클릭 (궁극): 반달 휘감기 -> 거대 반달 내려베기"))

    # ---- double sneak: parry - a standing half-moon guard for 0.8 s; a melee or projectile hit in that
    #      window is cancelled and answered with a counter cut at the attacker (passive below)
    sl = Slots()
    fx = ""
    for k in range(4):
        fx += half_moon(sl, 4 * k, (0.9, 1.0, 0.0), Y, Z, r=1.1, a0=-90, a1=90, ticks=1, thick=0.25, chord=True,
                        chord_delay=4 * k, pal=pal)
    fx += sound(sl(), "item.armor.equip_iron", 0.8, 1.2)
    out.append(fx_spell(f"{I}_h_ss_fx", fx))
    out.append(spell(f"{I}_parry_on", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_parry =1
    str-cast-self: \"\""""))
    out.append(spell(f"{I}_parry_off", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_parry =0
    str-cast-self: \"\""""))
    out.append(skill(f"{I}_h_ss", "ss", [f"{I}_h_ss_fx", f"{I}_parry_on", "DELAY 16", f"{I}_parry_off"],
                     "반월 쉬프트 두 번: 받아치기 자세 (0.8초)"))
    sl = Slots()
    fx = eq(sl(), "1.0+0.15*sin(3*t)", "1.5+0.6*sin(2.39996*t)", "0.6*cos(2.39996*t)", 24, delay=0,
            particle="fireworks_spark")
    fx += eq(sl(), "1.0", "1.5+(0.3+0.3*floor(t/16))*sin(0.3927*t)", "(0.3+0.3*floor(t/16))*cos(0.3927*t)", 16, 3,
             delay=0, particle="end_rod")
    part, _ = hq_cut(sl, 0, "half", Z, 100, -100, r=1.6, ticks=2, thick=0.45, C=(1.1, 1.1, 0.0), chord=True,
                     windup=False)
    fx += part
    fx += sound(sl(), "block.anvil.land", 0.6, 1.8)
    fx += sound(sl(), "entity.player.attack.crit", 1.0, 1.1, delay=1)
    out.append(fx_spell(f"{I}_parry_fx", fx))
    out.append(spell(f"{I}_parry_counter", f"""    spell-class: ".targeted.PainSpell"
    helper-spell: true
    damage: 120
    target-players: true
    variable-mods-cast:
        - {I}_busy =1
    str-cast-self: \"\""""))
    out.append(spell(f"{I}_parry", f"""    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - takedamage entity_attack,projectile
    cancel-default-action: true
    modifiers:
        - holdingprecise {I} required
        - variableequals {I}_parry:1 required
    spells:
        - {I}_parry_fx
        - {I}_parry_counter
        - {I}_parry_off
    str-modifier-failed: \"\"""", "받아치기 성공: 자세 중 근접/투사체 피해를 무효화하고 공격자에게 반격 (원인을 지정해야 공격자를 알 수 있음)"))
    return out


# ============================================================================================ full
def full_phase():
    out = []
    blows = [(Y, 150, -40, 3.2, True), (Z, 110, -110, 3.4, False), (tilt(40, 1), 150, -40, 3.3, False),
             (Z, -110, 110, 3.4, False), (Y, 160, -45, 3.6, True)]
    hits = {}
    for k, (v, a0, a1, r, slam) in enumerate(blows, 1):
        sl = Slots()
        fx = windup(sl, 0, ticks=3)
        fx += half_moon(sl, 3, (0.0, 1.35, 0.0), X, v, r=r, a0=a0, a1=a1, ticks=5, thick=1.0 if k < 5 else 1.3,
                        chord=False, pal=WHITE, tip_pow=0.9)
        fx += half_moon(sl, 5, (0.0, 1.35, 0.0), X, v, r=r - 0.3, a0=a0, a1=a1, ticks=5, thick=0.5, chord=False,
                        white=False, pal=("C8DCF5", "DCEAFA", "EEF6FF"), tip_pow=1.2)
        fx += sound(sl(), "entity.player.attack.sweep", 1.0, round(0.6 + 0.05 * k, 2), delay=3)
        if slam:
            fx += ground_impact(sl, 8, c=(r - 0.4, 0, 0), R=3.0 if k < 5 else 5.0, big=(k == 5))
            fx += sound(sl(), "entity.generic.explode", 0.5 if k < 5 else 0.9, 0.7, delay=8)
            if k == 5:
                fx += moon_disc(sl, 9, (3.2, 0.12, 0.0), X, Z, 2.6, N=120)
        else:
            fx += sound(sl(), "entity.player.attack.strong", 0.7, 0.8, delay=6)
        out.append(fx_spell(f"{I}_f_l{k}_fx", fx))
        out.append(area(f"{I}_f_l{k}_area", dmg(60 if k < 5 else 110), 4 if k < 5 else 5.5, cone=90 if k < 5 else None))
        # hit when the blade passes the front (eased sweep starting at tick 3), or when a slam lands (tick 8)
        hits[k] = [(8 if slam else 3 + round(5 * (1 - (1 - a0 / (a0 - a1)) ** 0.5)), f"{I}_f_l{k}_area")]
    out.append(combo("f", "만월 좌클릭: 대검 5연격", hits).replace(f"cooldown: {GAP}", "cooldown: 0.5"))

    # ---- right: 만월추 - charge, a full moon forms on the blade's point and is driven straight forward like a
    #      ram, ploughing the ground, and bursts 4.6 ahead; enemies are pushed away (not a sweep)
    sl = Slots()
    fx = windup(sl, 0, ticks=10)
    for k in range(3):
        fx += sound(sl(), "block.note.bass", 0.6, round(0.6 + 0.15 * k, 2), delay=3 * k)
    fx += moon_disc(sl, 8, (1.2, 1.4, 0.0), Y, Z, 1.3, N=90, ticks=3)       # the moon forms in front
    for k in range(4):                                                     # ... and is driven forward
        x = round(1.6 + 0.85 * (k + 1), 2)
        fx += moon_disc(sl, 11 + k, (x, 1.4, 0.0), Y, Z, 1.3, N=50, ticks=1, glow=True)
        fx += eq(sl(), f"{x - 0.4}+0.8*t/9", "0.15+0.2*abs(sin(2*t))", "0.5*sin(3.7*t)", 10, delay=11 + k,
                 particle="cloud" if k % 2 else "crit")
    fx += thrust_line(sl, 11, 0.3, 4.6, y=1.4, ticks=4)
    fx += ground_impact(sl, 15, c=(4.6, 0, 0.0), R=3.2, big=True)
    fx += pierce_ring(sl, 15, 4.8, y=1.4, r0=1.0, r1=2.6, frames=3, particle="end_rod")
    fx += sound(sl(), "entity.player.attack.knockback", 1.0, 0.6, delay=11)
    fx += sound(sl(), "entity.generic.explode", 0.9, 0.8, delay=15)
    out.append(fx_spell(f"{I}_f_r_fx", fx))
    out.append(area(f"{I}_f_r_area", dmg(110), 4.6, cone=35))
    out.append(spell(f"{I}_f_r_push", """    spell-class: ".instant.ForcepushSpell"
    helper-spell: true
    range: 5
    pushback-force: 25
    additional-vertical-force: 8
    str-cast-self: \"\""""))
    out.append(skill(f"{I}_f_r", "r", [f"{I}_f_r_fx", "DELAY 15", f"{I}_f_r_area", f"{I}_f_r_push"],
                     "만월 우클릭: 만월추 - 기를 모아 보름달을 앞으로 밀어붙여 터뜨림 + 밀쳐내기"))

    # ---- sneak + left: leap, then the landing (land-spell) stamps a full-moon crater
    sl = Slots()
    fx = windup(sl, 0, ticks=3)
    fx += eq(sl(), "0.2+0.3*sin(2*t)", "0.2+0.1*t", "0.3*cos(2*t)", 4, 4, delay=1, particle="end_rod", orient=False)
    fx += sound(sl(), "entity.enderdragon.flap", 0.6, 1.2, delay=1)
    out.append(fx_spell(f"{I}_f_sl_fx", fx))
    sl = Slots()
    fx = half_moon(sl, 0, (0.4, 1.6, 0.0), (0.0, -1.0, 0.0), X, r=2.0, a0=-80, a1=70, ticks=2, thick=1.0, chord=False,
                   pal=WHITE)
    fx += moon_disc(sl, 2, (0.8, 0.12, 0.0), X, Z, 3.4, N=160)
    fx += ground_impact(sl, 2, c=(0.8, 0, 0.0), R=5.5, big=True)
    fx += sound(sl(), "entity.generic.explode", 1.0, 0.7, delay=2)
    fx += sound(sl(), "block.anvil.land", 0.6, 0.5, delay=2)
    out.append(fx_spell(f"{I}_f_sl_land_fx", fx))
    out.append(area(f"{I}_f_sl_land_area", dmg(120), 5.5))
    # LeapSpell only notices landing through fall damage, which a low leap never takes, so land-spell would
    # never fire: the slam is timed instead. forward 7 / upward 8 flies about 6.7 blocks in 21 ticks
    # (1.12 physics: gravity 0.08, drag 0.98 vertical, 0.91 horizontal).
    out.append(leap(f"{I}_f_sl_leap", 7, 8))
    out.append(skill(f"{I}_f_sl", "sl", [f"{I}_f_sl_fx", "DELAY 2", f"{I}_f_sl_leap", "DELAY 20", f"{I}_f_sl_land_fx",
                                          "DELAY 2", f"{I}_f_sl_land_area"],
                     "만월 쉬프트+좌클릭: 도약 후 내려찍기 (약 1초 뒤 착지점에 보름달 충격파)"))

    # ---- sneak + right (ultimate): 낙월 - a full moon rises over the field ahead and falls with the cut
    sl = Slots()
    M = (8.0, 9.0, 0.0)
    fx = windup(sl, 0, ticks=12)
    for k in range(4):
        fx += sound(sl(), "block.note.harp", 0.6, round(0.5 + 0.15 * k, 2), delay=4 * k)
    for k in range(3):
        fx += moon_disc(sl, 6 + 4 * k, M, Y, Z, 2.4 + 0.6 * k, N=120 + 30 * k)
    fx += sound(sl(), "block.end_portal.spawn", 0.5, 1.4, delay=6)
    fx += half_moon(sl, 18, (3.5, 0.2, 0.0), Y, (-1.0, 0.0, 0.0), r=5.5, a0=45, a1=-90, ticks=4, thick=1.5,
                    chord=False, pal=WHITE)
    mr = 48
    fx += eq(sl(), "8.0", f"(9.0-8.8*(floor(t/{mr})/9)^1.6)+3.6*sin(6.2832*t/{mr})", f"3.6*cos(6.2832*t/{mr})", 2 * mr, 5,
             delay=20, particle="end_rod")
    fx += eq(sl(), "8.0", "(9.0-8.8*(floor(t/12)/9)^1.6)+3.8*sin(0.5236*t)+0.6", "3.8*cos(0.5236*t)", 24, 5,
             delay=20, particle="fireworks_spark")
    fx += moon_disc(sl, 25, (8.0, 0.12, 0.0), X, Z, 5.0, N=220, ticks=3)
    fx += ground_impact(sl, 25, c=(8.0, 0, 0.0), R=9.0, frames=7, big=True)
    fx += eq(sl(), "8+5*sin(2.39996*t)", "0.5+4*abs(cos(1.7*t))", "5*cos(2.39996*t)", 60, delay=26,
             particle="fireworks_spark")
    fx += sound(sl(), "entity.player.attack.sweep", 1.0, 0.5, delay=18)
    fx += sound(sl(), "entity.generic.explode", 1.0, 0.6, delay=25)
    fx += sound(sl(), "entity.lightning.thunder", 0.6, 1.2, delay=25)
    out.append(fx_spell(f"{I}_f_sr_fx", fx))
    out.append(area(f"{I}_f_sr_area", dmg(220), 13, cone=35, vradius=5))
    out.append(skill(f"{I}_f_sr", "sr", [f"{I}_f_sr_fx", "DELAY 25", f"{I}_f_sr_area"],
                     "만월 쉬프트+우클릭 (궁극): 낙월 - 떠오른 보름달이 베기와 함께 떨어짐"))

    # ---- double sneak: defence buff (resistance II, 8 s) - a full-moon halo behind the head
    sl = Slots()
    fx = moon_disc(sl, 0, (-0.6, 2.3, 0.0), Y, Z, 0.9, N=70)
    fx += eq(sl(), "1.6*cos(2.4*t)", "0.2+0.25*floor(t/8)", "1.6*sin(2.4*t)", 8, 8, delay=0, particle="end_rod",
             orient=False)
    fx += sound(sl(), "item.armor.equip_diamond", 1.0, 0.8)
    fx += sound(sl(), "block.note.chime", 0.7, 0.9, delay=3)
    for k in range(7):
        m = 40
        rr = f"(0.95+0.12*sin(3.1416*floor(t/{m})/5))"
        fx += eq(sl(), "-0.6", f"2.3+{rr}*sin(6.2832*t/{m})", f"{rr}*cos(6.2832*t/{m})", m, 6, period=2,
                 delay=20 + 20 * k, particle="fireworks_spark")
        fx += eq(sl(), "1.2*sin(2.39996*t)", "2.6-0.3*floor(t/6)", "1.2*cos(2.39996*t)", 6, 6, period=3,
                 delay=20 + 20 * k, particle="fireworks_spark", orient=False)
    out.append(fx_spell(f"{I}_f_ss_fx", fx))
    out.append(potion(f"{I}_f_ss_resist", 11, 1, 160))
    out.append(skill(f"{I}_f_ss", "ss", [f"{I}_f_ss_fx", f"{I}_f_ss_resist"], "만월 쉬프트 두 번: 보름달 후광 (저항 II, 8초)"))
    return out


# ============================================================================================= new
def shadowstep(name, offset, rng=14, yaw=0):
    """Teleport next to the entity in the crosshair: offset is relative to the target's facing
    (x: + in front / - behind, z: + to its right / - to its left). The caster takes the target's
    facing turned by `yaw` (behind: 0 looks at its back; on its right side the target is on your
    left, so -90 turns to face it; on its left side +90)."""
    return spell(name, f"""    spell-class: ".targeted.ShadowstepSpell"
    helper-spell: true
    range: {rng}
    relative-offset: "{offset[0]},0,{offset[1]}"
    yaw: {yaw}
    str-no-target: ""
    str-no-landing-spot: ""
    str-cast-self: \"\"""")


def strike(name, dmg_, rng=4, fx=""):
    eff = f"    effects:\n{fx}" if fx else ""
    return spell(name, f"""    spell-class: ".targeted.PainSpell"
    helper-spell: true
    range: {rng}
    damage: {dmg_}
    target-players: true
    variable-mods-cast:
        - {I}_busy =1
    str-no-target: ""
    str-cast-self: ""
{eff}""".rstrip("\n"))


def at_target(text):
    """Re-anchor effect entries on the spell's target, world-aligned."""
    return text.replace("position: caster", "position: target").replace(
        "orient: true\n                orientPitch: false", "orient: false")


def new_phase():
    out = []
    pal = BLUE["new"]
    # ---- left: five quick cuts in place (no movement: the mobility lives in the skills)
    cuts = [(tilt(40, 1), 130, -40), (tilt(40, -1), 130, -40), (Z, 100, -100), (tilt(20, 1), -110, 100), (Y, 140, -30)]
    hits = {}
    for k, (v, a0, a1) in enumerate(cuts, 1):
        sl = Slots()
        fx, front = hq_cut(sl, 0, "new", v, a0, a1, r=REACH["new"] + (0.2 if k == 5 else 0.0), thick=0.5 if k < 5 else 0.7,
                           C=(0.0, 1.2, 0.0), big=(k == 5))
        fx += sound(sl(), "entity.player.attack.sweep", 0.6, round(1.6 + 0.06 * k, 2), delay=1)
        fx += sound(sl(), "entity.player.attack.strong" if k < 5 else "entity.player.attack.crit", 0.5, 1.6, delay=front)
        if k in (3, 5):
            fx += phase_impact(sl, front + (1 if k == 5 else 0), "new", c=(REACH["new"] - 0.6, 0, 0),
                               R=2.2 if k == 3 else 3.2, big=(k == 5))
            fx += sound(sl(), "entity.wither.shoot", 0.25 if k == 3 else 0.4, 1.8, delay=front)
        out.append(fx_spell(f"{I}_n_l{k}_fx", fx))
        out.append(area(f"{I}_n_l{k}_area", dmg(35 if k < 5 else 60), HIT["new"], cone=80))
        hits[k] = [(front, f"{I}_n_l{k}_area")]
    out.append(combo("n", "삭 좌클릭: 빠른 베기 5연격", hits))

    # shared pieces: the afterimage left where you vanished, and the cut where you reappear
    sl = Slots()
    fx = afterimage(sl, 0, (0.0, 0, 0))
    fx += eq(sl(), "0.3*sin(2.39996*t)", "0.2+0.12*t", "0.3*cos(2.39996*t)", 14, delay=0, particle="crit_magic", orient=False)
    fx += sound(sl(), "entity.endermen.teleport", 0.6, 1.6)
    out.append(fx_spell(f"{I}_n_vanish", fx))
    ft = {}                                           # tick each reappearing cut passes the front
    sl = Slots()
    fx, ft["a"] = hq_cut(sl, 0, "new", tilt(35, 1), 130, -40, r=REACH["new"], thick=0.55, C=(0.0, 1.2, 0.0), windup=False,
                   big=False)
    fx += afterimage(sl, 0, (0.0, 0, 0))
    fx += sound(sl(), "entity.player.attack.sweep", 0.9, 1.7)
    out.append(fx_spell(f"{I}_n_appear_a", fx))
    sl = Slots()
    fx, ft["b"] = hq_cut(sl, 0, "new", tilt(35, -1), 130, -40, r=REACH["new"], thick=0.55, C=(0.0, 1.2, 0.0), windup=False,
                   big=False)
    fx += afterimage(sl, 0, (0.0, 0, 0))
    fx += sound(sl(), "entity.player.attack.sweep", 0.9, 1.9)
    out.append(fx_spell(f"{I}_n_appear_b", fx))
    sl = Slots()
    fx, ft["c"] = hq_cut(sl, 0, "new", Z, 110, -110, r=REACH["new"], thick=0.7, C=(0.0, 1.2, 0.0), windup=False,
                   big=True)
    fx += eq(sl(), "1.2", "1.2", "0", 14, delay=1, particle="fireworks_spark")
    fx += sound(sl(), "entity.player.attack.crit", 1.0, 1.2)
    out.append(fx_spell(f"{I}_n_appear_c", fx))
    out.append(shadowstep(f"{I}_n_step_back", (-1.2, 0.0)))
    out.append(shadowstep(f"{I}_n_step_right", (0.0, 1.4), yaw=-90))
    out.append(shadowstep(f"{I}_n_step_left", (0.0, -1.4), yaw=90))

    # ---- right: 섬영 - vanish, reappear behind the aimed target (14 blocks): one straight flash runs back
    #      through it the way you came, and a beat later it splits open (a line, not the left click's arcs)
    sl = Slots()
    fx = afterimage(sl, 0, (0.0, 0, 0))
    fx += eq(sl(), "-0.2+7*t/69", "1.15", "0.04*sin(7*t)", 70, delay=0, color="F0F4FF")
    fx += eq(sl(), "-0.2+7*t/69", "1.08", "0", 70, delay=0, color=BLUE["new"][0])
    fx += eq(sl(), "-0.2+7*t/23", "1.22", "0", 24, delay=0, particle="fireworks_spark")
    fx += eq(sl(), "0.5+6*t/11", "1.0+0.2*sin(3*t)", "0.25*cos(2*t)", 12, delay=1, particle="smoke_large")
    fx += eq(sl(), "1.2+0.15*sin(5*t)", "0.6+1.2*t/19", "0", 20, delay=2, color="FFFFFF")
    fx += hit_sparks(sl, 2, (1.2, 1.2, 0.0), "new", n=20, big=True)
    fx += phase_impact(sl, 2, "new", c=(1.2, 0, 0.0), R=2.2)
    fx += sound(sl(), "entity.player.attack.sweep", 1.0, 2.0)
    fx += sound(sl(), "entity.player.attack.crit", 1.0, 1.0, delay=2)
    fx += sound(sl(), "entity.wither.shoot", 0.3, 1.9, delay=2)
    out.append(fx_spell(f"{I}_n_r_flash", fx))
    out.append(strike(f"{I}_n_r_hit", dmg(110)))
    def appear(tag, hit):
        """Reappear with cut `tag`; the hit lands when the cut passes the front."""
        return [f"{I}_n_appear_{tag}"] + seq([(ft[tag], hit)])

    out.append(skill(f"{I}_n_r", "r", [f"{I}_n_vanish", f"{I}_n_step_back(mode=full)", f"{I}_n_r_flash", "DELAY 2",
                                        f"{I}_n_r_hit(mode=full)"],
                     "삭 우클릭: 섬영 - 조준한 대상의 등 뒤로 순간이동하며 일직선으로 꿰뚫고, 한 박자 뒤 갈라짐"))

    # ---- sneak + left: 삼연영 - behind, right side, left side of the target, a cut each time
    out.append(strike(f"{I}_n_sl_hit", dmg(60)))
    out.append(strike(f"{I}_n_sl_last", dmg(90)))
    out.append(skill(f"{I}_n_sl", "sl",
                     [f"{I}_n_vanish", f"{I}_n_step_back(mode=full)"] + appear("a", f"{I}_n_sl_hit(mode=full)")
                     + ["DELAY 4", f"{I}_n_vanish", f"{I}_n_step_right(mode=full)"]
                     + appear("b", f"{I}_n_sl_hit(mode=full)")
                     + ["DELAY 4", f"{I}_n_vanish", f"{I}_n_step_left(mode=full)"]
                     + appear("c", f"{I}_n_sl_last(mode=full)"),
        "삭 쉬프트+좌클릭: 삼연영 - 대상의 뒤, 오른쪽, 왼쪽으로 순간이동하며 세 번 벰 (옆에 설 때는 대상 쪽으로 돌아섬)"))
    # ---- sneak + right (ultimate): 삭야 - darkness falls, the blade crosses the ring sixteen times in
    #      two overlapping stars (one tick each), hits land all the while, then every path flashes white
    sl = Slots()
    R = 6.0
    fx = eq(sl(), f"{R}*sqrt((t+0.5)/40)*cos(2.39996*t)", "0.3+0.6*sin(1.3*t)", f"{R}*sqrt((t+0.5)/40)*sin(2.39996*t)",
            40, 2, period=3, delay=0, particle="smoke_large", orient=False)
    fx += eq(sl(), f"{R}*cos(6.2832*t/72)", "0.12", f"{R}*sin(6.2832*t/72)", 72, delay=0, color=pal[0], orient=False)
    fx += sound(sl(), "entity.wither.ambient", 0.3, 1.6)
    paths = []
    for rot in (0, 22.5):                              # two 8-point stars, the second turned 22.5 degrees
        pts = [(R * math.cos(math.radians(rot + 135 * k)), 0.0, R * math.sin(math.radians(rot + 135 * k)))
               for k in range(9)]
        paths += [(pts[k], pts[k + 1]) for k in range(8)]
    for k, (a, b) in enumerate(paths):
        t0 = 5 + k
        fx += streak(sl, a, b, t0, ticks=1, n=22, white=False)
        if k % 3 == 0:
            fx += sound(sl(), "entity.player.attack.sweep", 0.6, round(1.4 + 0.03 * k, 2), delay=t0)
    tf = 5 + len(paths) + 4
    for a, b in paths:
        fx += eq(sl(), f"{round(a[0], 2)}+{round(b[0] - a[0], 2)}*t/19", "1.0", f"{round(a[2], 2)}+{round(b[2] - a[2], 2)}*t/19",
                 20, delay=tf, particle="end_rod", orient=False)
    fx += eq(sl(), f"{R * 0.8}*sin(2.39996*t)", "0.6+1.5*abs(cos(1.7*t))", f"{R * 0.8}*cos(2.39996*t)", 50, delay=tf + 1,
             particle="fireworks_spark", orient=False)
    fx += eq(sl(), f"{R * 0.7}*sqrt((t+0.5)/12)*cos(2.39996*t)", "0.6", f"{R * 0.7}*sqrt((t+0.5)/12)*sin(2.39996*t)", 12,
             delay=tf + 2, particle="explosion_normal", orient=False)
    fx += phase_impact(sl, tf, "new", c=(0.0, 0, 0.0), R=R, big=True)
    for a, b in paths[::2]:                            # every other path flashes with a white razor core
        fx += eq(sl(), f"{round(a[0], 2)}+{round(b[0] - a[0], 2)}*t/29", "1.05", f"{round(a[2], 2)}+{round(b[2] - a[2], 2)}*t/29",
                 30, delay=tf, color="F0F4FF", orient=False)
    fx += sound(sl(), "entity.player.attack.crit", 1.0, 0.8, delay=tf)
    fx += sound(sl(), "entity.generic.explode", 0.8, 1.3, delay=tf + 2)
    out.append(fx_spell(f"{I}_n_sr_fx", fx))
    out.append(potion(f"{I}_n_sr_vanish", 14, 0, 30))
    out.append(area(f"{I}_n_sr_cut", dmg(30), R))
    out.append(area(f"{I}_n_sr_flash", dmg(150), R))
    steps = [f"{I}_n_sr_fx", f"{I}_n_sr_vanish", "DELAY 5"]
    for k in range(8):                                 # a hit every two ticks while the stars are drawn
        steps += [f"{I}_n_sr_cut", "DELAY 2"]
    steps += ["DELAY 4", f"{I}_n_sr_flash"]
    out.append(skill(f"{I}_n_sr", "sr", steps, "삭 쉬프트+우클릭 (궁극): 삭야 - 어둠 속에서 16번 가로지른 뒤 한꺼번에 번쩍임"))

    # ---- double sneak: dodge back, then (0.3 s later) teleport behind the aimed target and cut it
    sl = Slots()
    fx = afterimage(sl, 0, (0.0, 0, 0))
    fx += streak(sl, (0.0, 0, 0), (-3.0, 0, 0), 0, ticks=2, n=14, white=False)
    fx += sound(sl(), "entity.enderdragon.flap", 0.6, 1.9)
    out.append(fx_spell(f"{I}_n_ss_fx", fx))
    out.append(leap(f"{I}_n_ss_dodge", 9, 3, rot=180))
    out.append(potion(f"{I}_n_ss_guard", 11, 2, 10))
    out.append(strike(f"{I}_n_ss_hit", dmg(100)))
    out.append(skill(f"{I}_n_ss", "ss", [f"{I}_n_ss_fx", f"{I}_n_ss_dodge", f"{I}_n_ss_guard", "DELAY 6",
                                          f"{I}_n_vanish", f"{I}_n_step_back(mode=full)"]
                     + appear("c", f"{I}_n_ss_hit(mode=full)"),
                     "삭 쉬프트 두 번: 뒤로 회피 -> 0.3초 뒤 조준한 대상의 등 뒤로 순간이동해 벰"))
    return out


# ============================================================================================ shared
def combo(tag, title, hits):
    """Five-hit basic combo for one phase: dispatcher (descending checks) + per-hit spells. The
    step variable and idle timer are changed one tick after the click; the damage of hit k lands at
    the ticks in hits[k] (when the blade reaches the front), not on the click."""
    out = [spell(f"{I}_{tag}_l", f"""    spell-class: ".MultiSpell"
    helper-spell: true
    modifiers:
        - variableequals {I}_combo:4 castinstead {I}_{tag}_l5
        - variableequals {I}_combo:3 castinstead {I}_{tag}_l4
        - variableequals {I}_combo:2 castinstead {I}_{tag}_l3
        - variableequals {I}_combo:1 castinstead {I}_{tag}_l2
    spells:
        - {I}_{tag}_l1(mode=full)
    str-cast-self: \"\"""", title)]
    for k in range(1, 6):
        nxt = 0 if k == 5 else k
        steps = seq([(0, f"{I}_{tag}_l{k}_fx"), (1, f"{I}_{tag}_l{k}_step")] + hits[k])
        lines = "".join(f"        - {x}\n" for x in steps)
        out.append(spell(f"{I}_{tag}_l{k}", f"""    spell-class: ".MultiSpell"
    helper-spell: true
    cooldown: {GAP}
    spells:
{lines}    str-cast-self: ""
    str-on-cooldown: \"\""""))
        out.append(spell(f"{I}_{tag}_l{k}_step", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_combo ={nxt}
        - {I}_idle ={IDLE}
    str-cast-self: \"\""""))
    return "".join(out)


def dispatch(name, kind, default_full=True, extra_first="", comment=""):
    """Route an input to the current phase's spell (phase 0 crescent is the default)."""
    lines = extra_first
    for p, ph in enumerate(PHASES):
        if p == 0:
            continue
        target = f"{I}_{PHASE_TAG[ph]}_{kind}" if ph in BUILT else f"{I}_wip"
        lines += f"        - variableequals {I}_phase:{p} castinstead {target}\n"
    first = f"{I}_{PHASE_TAG['crescent']}_{kind}"
    return lines, first


def build():
    out = [f"""# MagicSpells 3.5 (Spigot 1.12.2) + EffectLib
# 월광검 (가칭) - F 로 달의 위상을 바꾸면 모든 입력이 바뀌는 검
#   초승(참격) -> 반월(베기) -> 만월(대검) -> 삭(기동) -> 초승
#   좌클릭 = 기본 공격 5연격 (1.5초 안 누르면 1타로), 우클릭 = 강화 기본 공격,
#   쉬프트+좌클릭 = 스킬, 쉬프트+우클릭 = 궁극기, 쉬프트 두 번 = 보조
#   색: 만월은 순백, 달이 이지러질수록 푸른색이 아래에서 받침
#
# 현재 반영된 위상: {", ".join(PHASE_KO[p] for p in PHASES if p in BUILT)} (나머지 위상은 액션바에 '준비 중' 표시)
#
# 상태(위상, 콤보, 대기, 쿨타임)는 모두 플레이어 변수 -> OP 에게도 쿨타임 적용.
# 클릭이 읽는 변수는 1틱 뒤에 바꿔서 한 번 클릭에 한 스펠만 나감.
# 가르칠 필요 없음 (입력 스펠은 always-granted). /c reload 만 하면 됨.
# 검 받기(OP 또는 가르친 사람만): /c cast {I}_give
#
# 이 파일은 tools/gen_moonblade.py 로 생성됨 (이펙트 부품은 tools/moonfx.py)

predefined-items:
    {I}:
        type: "{ITEM_TYPE}"
        name: "{ITEM_NAME}"
        lore:
          - "&f달의 위상에 따라 검의 모습이 바뀐다."
          - ""
          - "     &7&oF &7:: &f위상 전환 &7(초승 → 반월 → 만월 → 삭)"
          - "     &7&o좌클릭 &7:: &f기본 공격   &7&o우클릭 &7:: &f강화 공격"
          - "     &7&o쉬프트+좌클릭 &7:: &f스킬   &7&o쉬프트+우클릭 &7:: &f궁극기"
          - "     &7&o쉬프트 두 번 &7:: &f보조"
        unbreakable: true

# 플레이어별 변수 (서버 재시작 시 초기화). 쿨타임과 대기는 0.25초 단위.
variables:
    {I}_phase:                          # 0 초승, 1 반월, 2 만월, 3 삭
        type: player
        default: 0
        min: 0
        max: 3
        permanent: false
    {I}_combo:                          # 다음 기본 공격 - 1 (0 = 1타)
        type: player
        default: 0
        min: 0
        max: 4
        permanent: false
    {I}_idle:                           # 콤보 대기 (0 이 되면 1타로)
        type: player
        default: 0
        min: 0
        max: {IDLE}
        permanent: false
    {I}_armed:                          # 쉬프트 두 번 대기 중이면 1
        type: player
        default: 0
        min: 0
        max: 1
        permanent: false
    {I}_parry:                          # 반월 받아치기 자세 중이면 1
        type: player
        default: 0
        min: 0
        max: 1
        permanent: false
    {I}_busy:                           # 스킬이 피해를 주는 중이면 1 (givedamage 반복 방지)
        type: player
        default: 0
        min: 0
        max: 1
        permanent: false
"""]
    for key, units in CD.items():
        out.append(f"""    {I}_cd_{key}:
        type: player
        default: 0
        min: 0
        max: {units}
        permanent: false
""")
    out.append(f"""
{I}_give:
    spell-class: ".instant.ConjureSpell"
    add-to-inventory: true
    items:
        - {I} 1
    str-cast-self: "&b월광검&f을 받았습니다."

{I}_wip:
    spell-class: ".instant.DummySpell"
    helper-spell: true
    str-cast-self: ""
    effects:
        1:
            position: caster
            effect: actionbartext
            message: "&7이 위상의 기술은 아직 준비 중입니다"

# ===============================================================
# 입력 처리 (위상별로 분배)
# ===============================================================

""")
    # left click (and melee hits) / right click
    lines, first = dispatch("l", "l", extra_first=f"        - sneaking castinstead {I}_sl\n        - sneaking denied\n")
    out.append(spell(f"{I}_lm", f"""    spell-class: ".MultiSpell"
    always-granted: true
    cast-item: {I}
    modifiers:
{lines}    spells:
        - {first}(mode=full)
    str-modifier-failed: ""
    str-cast-self: \"\"""", "좌클릭: 쉬프트면 스킬, 아니면 위상별 기본 공격"))
    out.append(spell(f"{I}_melee", f"""    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - givedamage
    modifiers:
        - holdingprecise {I} required
        - variableequals {I}_busy:1 denied
    spells:
        - {I}_lm(mode=full)
    str-modifier-failed: \"\"""", "몹을 직접 때리면 좌클릭 이벤트가 오지 않으므로 givedamage 로 같은 좌클릭을 냄.\n스킬 피해도 givedamage 를 일으키므로, 스킬이 피해를 주는 동안(busy)은 무시."))
    lines, first = dispatch("r", "r", extra_first=f"        - sneaking castinstead {I}_sr\n        - sneaking denied\n")
    out.append(spell(f"{I}_rm", f"""    spell-class: ".MultiSpell"
    always-granted: true
    right-click-cast-item: {I}
    modifiers:
{lines}    spells:
        - {first}(mode=full)
    str-modifier-failed: ""
    str-cast-self: \"\"""", "우클릭: 쉬프트면 궁극기, 아니면 위상별 강화 공격"))
    out.append(spell(f"{I}_rm_entity", f"""    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - rightclickentity
    cancel-default-action: true
    modifiers:
        - holdingprecise {I} required
    spells:
        - {I}_rm(mode=full)
    str-modifier-failed: \"\"""", "엔티티에 대고 우클릭해도 같은 우클릭이 나가게 함"))
    for kind, title in (("sl", "쉬프트+좌클릭 (스킬)"), ("sr", "쉬프트+우클릭 (궁극기)"), ("ss", "쉬프트 두 번 (보조)")):
        lines, first = dispatch(kind, kind)
        extra = f"    variable-mods-cast:\n        - {I}_armed =0\n" if kind == "ss" else ""
        out.append(spell(f"{I}_{kind}", f"""    spell-class: ".MultiSpell"
    helper-spell: true
{extra}    modifiers:
{lines}    spells:
        - {first}(mode=full)
    str-cast-self: \"\"""", f"{title}: 위상별 분배"))
    # double sneak
    out.append(spell(f"{I}_double_sneak", f"""    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - sneak
    modifiers:
        - holdingprecise {I} required
        - variableequals {I}_armed:1 castinstead {I}_ss
    spells:
        - {I}_ss_arm
    str-modifier-failed: \"\"""", "쉬프트 두 번: 첫 쉬프트가 armed 를 0.5초 켜 두고, 그동안 다시 누르면 보조 기술"))
    out.append(spell(f"{I}_ss_arm", f"""    spell-class: ".MultiSpell"
    helper-spell: true
    spells:
        - {I}_ss_on
        - DELAY 10
        - {I}_ss_off
    str-cast-self: \"\""""))
    for nm, val in (("on", 1), ("off", 0)):
        out.append(spell(f"{I}_ss_{nm}", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_armed ={val}
    str-cast-self: \"\""""))

    # F: phase change
    out.append(spell(f"{I}_f", f"""    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - swaphanditem
    cancel-default-action: true
    modifiers:
        - holdingprecise {I} required
    spells:
        - {I}_phase_next(mode=full)
    str-modifier-failed: \"\"""", "F: 위상 전환 (검을 들고 있을 때만, 손 바꾸기는 취소)"))
    out.append(spell(f"{I}_phase_next", f"""    spell-class: ".MultiSpell"
    helper-spell: true
    modifiers:
        - variableequals {I}_phase:3 castinstead {I}_to_crescent
        - variableequals {I}_phase:2 castinstead {I}_to_new
        - variableequals {I}_phase:1 castinstead {I}_to_full
    spells:
        - {I}_to_half(mode=full)
    str-cast-self: \"\""""))
    for p, ph in enumerate(PHASES):
        prev = PHASES[p - 1]
        sl = Slots()
        pal = BLUE.get(ph, BLUE["half"])
        fx = moon_icon(sl, 0, K[prev], K[ph], pal=pal)
        fx += phase_wash(sl, 2, pal, ph == "full")
        fx += sound(sl(), "block.note.chime", 0.6, {"crescent": 1.3, "half": 1.1, "full": 0.9, "new": 1.6}[ph])
        fx += f"""        {sl()}:
            position: caster
            effect: actionbartext
            message: "{PHASE_BAR[ph]}"
"""
        out.append(spell(f"{I}_to_{ph}", f"""    spell-class: ".MultiSpell"
    helper-spell: true
    spells:
        - {I}_to_{ph}_fx
        - DELAY 1
        - {I}_to_{ph}_set
    str-cast-self: \"\""""))
        out.append(fx_spell(f"{I}_to_{ph}_fx", fx))
        out.append(spell(f"{I}_to_{ph}_set", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_phase ={p}
        - {I}_combo =0
        - {I}_idle =0
    str-cast-self: \"\""""))

    # bookkeeping every 5 ticks: idle countdown -> combo reset, cooldown countdowns, busy clear
    subs = [f"{I}_idle_dec", f"{I}_combo_reset", f"{I}_busy_clear"] + [f"{I}_cd_{k}_dec" for k in CD]
    out.append(spell(f"{I}_tick", f"""    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - ticks {TICK}
    spells:
{"".join(f"        - {s}{chr(10)}" for s in subs)}    str-cast-self: \"\"""", f"{TICK}틱마다: 콤보 대기 감소 -> 0 이면 콤보 초기화, 쿨타임 감소, busy 해제"))
    out.append(spell(f"{I}_idle_dec", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    modifiers:
        - variablemorethan {I}_idle:0 required
    str-modifier-failed: ""
    variable-mods-cast:
        - {I}_idle -1
    str-cast-self: \"\""""))
    out.append(spell(f"{I}_combo_reset", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    modifiers:
        - variablemorethan {I}_idle:0 denied
        - variablemorethan {I}_combo:0 required
    str-modifier-failed: ""
    variable-mods-cast:
        - {I}_combo =0
    str-cast-self: \"\""""))
    out.append(spell(f"{I}_busy_clear", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    modifiers:
        - variablemorethan {I}_busy:0 required
    str-modifier-failed: ""
    variable-mods-cast:
        - {I}_busy =0
    str-cast-self: \"\""""))
    for k in CD:
        out.append(spell(f"{I}_cd_{k}_dec", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    modifiers:
        - variablemorethan {I}_cd_{k}:0 required
    str-modifier-failed: ""
    variable-mods-cast:
        - {I}_cd_{k} -1
    str-cast-self: \"\""""))

    out.append("""
# ===============================================================
# 초승 - 참격
# ===============================================================

""")
    out += crescent_phase()
    for title, fn in (("반월 - 베기", half_phase), ("만월 - 대검", full_phase), ("삭 - 기동", new_phase)):
        out.append(f"""
# ===============================================================
# {title}
# ===============================================================

""")
        out += fn()

    out.append("""
# ===============================================================
# 피해
# ===============================================================

""")
    for d in sorted(DAMAGES):
        out.append(spell(f"{I}_damage_{d}", f"""    spell-class: ".targeted.PainSpell"
    helper-spell: true
    damage: {d}
    target-players: true"""))
    return "".join(out)


if __name__ == "__main__":
    text = build()
    open(sys.argv[1], "w", encoding="utf-8").write(text)

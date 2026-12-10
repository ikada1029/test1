"""Regenerate the skill sections of spells-grandiflora.yml in the reference-video style:
large ground sigils, two-tone (orange dust + white end_rod) mixed in one shape,
crescent spiral sweeps, several flower stamps, flame sparks, explosion + sweep_attack vortex.
"""
import math
import sys

ORANGE = "FF8C3A"
APRICOT = "FFA45C"


def eq(n, x, y, z, particles, iterations=1, period=1, particle="redstone", color=None,
       orient=False, delay=0):
    c = f"                color: {color}\n" if color else ""
    o = "                orient: true\n                orientPitch: false\n" if orient else "                orient: false\n"
    return (f"""        {n}:
            position: caster
            effect: effectlib
            delay: {delay}
            effectlib:
                class: EquationEffect
                xEquation: "{x}"
                yEquation: "{y}"
                zEquation: "{z}"
                particles: {particles}
                iterations: {iterations}
                period: {period}
                particle: {particle}
{c}                speed: 0
                cycle: false
{o}""")


def sphere(n, radius, particles, particle, color=None, iterations=1, period=1, delay=0):
    c = f"                color: {color}\n" if color else ""
    return (f"""        {n}:
            position: caster
            effect: effectlib
            delay: {delay}
            effectlib:
                class: SphereEffect
                radius: {radius}
                particles: {particles}
                iterations: {iterations}
                period: {period}
                particle: {particle}
{c}                speed: 0
""")


def rose(R, cx=0.0, cz=0.0, scale=1, y="0.15", ph=0.0):
    """Five-petal rose r = R*cos(5θ). scale=1 -> 150 particles; scale=3 -> 50 particles."""
    a = round(0.0209 * scale, 4)
    b = round(0.1047 * scale, 4)
    p = f"+{ph}" if ph else ""
    x = f"{cx}+{R}*cos({b}*t)*cos({a}*t{p})" if cx else f"{R}*cos({b}*t)*cos({a}*t{p})"
    z = f"{cz}+{R}*cos({b}*t)*sin({a}*t{p})" if cz else f"{R}*cos({b}*t)*sin({a}*t{p})"
    return x, y, z, 150 // scale


def ring(R, scale=1, y=None):
    a = round(0.0419 * scale, 4)  # 150 particles -> one full turn
    if y is None:
        y = f"0.5+0.35*sin({round(a * 5, 4)}*t)"  # five gentle crests around the ring
    return f"{R}*cos({a}*t)", y, f"{R}*sin({a}*t)", 150 // scale


GOLD = "FFD040"


def _petal_r(R, theta):
    """Rounded petal with a small notch at the tip: s = |sin(2.5θ)|, tips at θ = 36° + 72°k."""
    s = f"abs(sin(2.5*({theta})))"
    return f"{R}*(0.62+0.38*{s}-0.12*{s}^30)"


def _polar(r, theta, cx, cz):
    x = f"{r}*cos({theta})"
    z = f"{r}*sin({theta})"
    if cx:
        x = f"{cx}+{x}"
    if cz:
        z = f"{cz}+{z}"
    return x, z


def _dahlia_whorl(R, n, m, base, length, tilt, lift, offset, rot, cx, cz):
    """One ring (whorl) of n pointed dahlia petals, m outline points each.
    base/length are fractions of R, tilt is the petal elevation in radians,
    lift is the base height (fraction of R) that makes the flower dome-shaped."""
    I = f"floor(t/{m})"
    u = f"(6.2832*(t-{m}*{I})/{m})"
    A = f"((1-cos({u}))/2)"                                   # 0 at the base, 1 at the tip
    L = round(length * R, 4)
    w = f"({round(0.22 * L, 4)}*sin({u})*(1-{A}^2))"          # narrow, pointed at the tip
    d = f"({round(base * R, 4)}+{A}*{round(L * math.cos(tilt), 4)})"
    ph = f"({offset}+{round(6.2832 / n, 5)}*{I}{rot})"
    x = f"{d}*cos({ph})-{w}*sin({ph})"
    z = f"{d}*sin({ph})+{w}*cos({ph})"
    if cx:
        x = f"{cx}+{x}"
    if cz:
        z = f"{cz}+{z}"
    # height: domed base + rise along the petal + raised edges (boat-shaped petal)
    y = f"{round(0.15 + lift * R, 3)}+{A}*{round(L * math.sin(tilt), 4)}+0.5*abs({w})"
    return x, y, z, n * m


def two_tone_rose(start, R, cx=0.0, cz=0.0, delay=0, ph=0.0, detail=1.0, palette=None, pace=2,
                  sky=None):
    """A 3D dahlia (motif: a light-orange to white dahlia) that opens from the centre out:
    golden centre -> 6 upright orange petals -> 8 apricot petals -> 10 open white petals,
    each ring turned to sit between the petals of the ring inside it.
    R is the overall flower radius. Uses effect slots start .. start+3.
    palette: three style dicts for the inner / middle / outer whorl. pace: ticks between whorls.
    sky: if set, the flower hangs upside down from that height (petals pointing at the ground)."""
    def flip(y):
        return f"{sky}-(({y})-0.15)" if sky is not None else y
    rot = f"+{ph}" if ph else ""
    full = detail >= 1
    m_in, m_mid, m_out = (16, 18, 22) if full else (12, 12, 14)
    whorls = (
        # n, m, base, length, tilt, lift, offset, style
        (6, m_in, 0.06, 0.40, 1.25, 0.32, 0.0),
        (8, m_mid, 0.18, 0.52, 0.80, 0.18, 0.3927),
        (10, m_out, 0.30, 0.70, 0.30, 0.05, 0.0),
    )
    palette = palette or (dict(color=ORANGE), dict(color=APRICOT), dict(particle="end_rod"))
    out = ""
    # golden centre: a small domed Vogel spiral
    x = f"{round(0.08 * R, 4)}*sqrt(t)*cos(2.39996*t)"
    z = f"{round(0.08 * R, 4)}*sqrt(t)*sin(2.39996*t)"
    if cx:
        x = f"{cx}+{x}"
    if cz:
        z = f"{cz}+{z}"
    out += eq(start, x, flip(f"{round(0.2 + 0.36 * R, 3)}-{round(0.015 * R, 4)}*t"), z, 12,
              color=GOLD, delay=delay)
    for k, ((n, m, base, length, tilt, lift, off), kw) in enumerate(zip(whorls, palette)):
        x, y, z, total = _dahlia_whorl(R, n, m, base, length, tilt, lift, off, rot, cx, cz)
        out += eq(start + 1 + k, x, flip(y), z, total // 4, 4, delay=delay + 1 + pace * k, **kw)
    return out


def petal_burst(slot, n, r0, speed, frames, period, y0, up, color=None, particle="redstone",
                delay=0, cx=0.0, cz=0.0, phase=0.0, arc=None, orient=False, m=6):
    """n 3D petals that burst outward and drift: fast at first, easing out (1-(1-f)^2),
    spinning, flipping and fluttering down. Petal i leaves at angle phi_i, evenly spread
    (plus a little jitter) around the circle or over arc=(a, b). Total travel ~ speed*frames*0.6.
    One frame every `period` ticks for `frames` frames; m outline points per petal (0.5 x 0.2)."""
    per_frame = n * m
    tau = f"floor(t/{per_frame})"
    i = f"floor((t-{per_frame}*{tau})/{m})"
    j = f"(t-{per_frame}*{tau}-{m}*{i})"
    u = f"(6.2832*{j}/{m})"
    A = f"((1-cos({u}))/2)"
    if arc:
        a0, a1 = arc
        phi = f"({a0}+{round((a1 - a0) / max(1, n - 1), 5)}*{i}+0.1*sin(7*{i}))"
    else:
        phi = f"({phase}+{round(6.2832 / n, 5)}*{i}+0.25*sin(7*{i}))"
    f_ = f"({tau}/{frames})"
    dist = f"({round(speed * frames * 0.6, 3)}*(0.75+0.35*sin(3*{i}+1)))"
    d = f"({r0}+{dist}*(1-(1-{f_})^2))"                 # ease-out spread
    psi = f"({phi}+0.9*{tau}+{i})"                       # petal spins as it flies
    along = f"(0.5*{A}-0.25)"
    across = f"(0.2*sin({u})*(1-{A}^2))"
    x = f"{d}*cos({phi})+{along}*cos({psi})-{across}*sin({psi})"
    z = f"{d}*sin({phi})+{along}*sin({psi})+{across}*cos({psi})"
    if cx:
        x = f"{cx}+{x}"
    if cz:
        z = f"{cz}+{z}"
    # rise first, then drift down; flutter and flip
    y = (f"{y0}+{up}*{frames}*(1-(1-{f_})^2)*0.6-0.9*{f_}^2"
         f"+0.12*sin(1.6*{tau}+{i})+0.3*{along}*sin(1.1*{tau}+{i})")
    kw = dict(color=color) if color else dict(particle=particle)
    return eq(slot, x, y, z, per_frame, frames, period=period, orient=orient, delay=delay, **kw)


def area(name, radius, vradius, dmg, cooldown=None, cone=None, effects="", helper=True,
         comment=""):
    cd = f"    cooldown: {cooldown}\n    str-on-cooldown: \"\"\n" if cooldown is not None else ""
    cn = f"    cone: {cone}                            # 정면 기준 좌우 {cone}도\n" if cone else ""
    return (f"""{comment}{name}:
    spell-class: ".targeted.AreaEffectSpell"
    helper-spell: true
{cd}    horizontal-radius: {radius}
    vertical-radius: {vradius}
{cn}    max-targets: 50
    point-blank: true
    target-caster: false
    target-invisible-players: false
    fail-if-no-targets: false
    spells:
        - grandiflora_damage_{dmg}
    str-cast-self: ""
""" + (f"    effects:\n{effects}" if effects else ""))


def bar(title):
    return f"""# ===============================================================
# {title}
# ===============================================================

"""


# ---------------------------------------------------------------- 꽃잎 베기 (A/B 번갈아)
def sound(slot, name, volume, pitch, delay=0):
    return (f"""        {slot}:
            position: caster
            effect: sound
            delay: {delay}
            sound: {name}
            volume: {volume}
            pitch: {pitch}
""")


def petal_slash(name, other, d, combo_value, label):
    """A sword swing that cuts a tilted plane around the player (EffectLib orient: x forward,
    y up, z side, +z = right).
    The blade sweeps 200 degrees from behind one shoulder to the other in 4 ticks, in a plane
    tilted 35 degrees: d = +1 starts upper-right and ends lower-left (A), d = -1 mirrors it (B).
    Point on the swing: x = r*cos(th), y = 1.3 + r*sin(th)*sin(35deg), z = d*r*sin(th)*cos(35deg),
    th from +1.75 to -1.75 rad. Five strands from hilt (r 1.3, orange) to tip (r 2.9, white),
    pinched together at both ends so the trail is a crescent. Then a bright diagonal cut line
    flashes in front (no petals on the slash)."""
    sb, cb = 0.5736, 0.8192  # sin/cos 35 degrees
    s_ = "(t/60)"
    th = f"(1.75-3.5*{s_})"
    pinch = f"sin(3.1416*{s_})"
    fx = ""
    strands = ((1.3, dict(color=ORANGE)), (1.7, dict(color=ORANGE)), (2.1, dict(color=APRICOT)),
               (2.5, dict(color=APRICOT)), (2.9, dict(particle="end_rod")))
    for n_, (rk, kw) in enumerate(strands, 1):
        r = f"(2.1+{round(rk - 2.1, 2)}*{pinch})"
        fx += eq(n_, f"{r}*cos({th})", f"1.3+{r}*sin({th})*{sb}", f"{d * cb}*{r}*sin({th})",
                 15, 4, orient=True, **kw)
    # sweep crescents riding the middle of the blade, one per tick with the swing
    th4 = "(1.75-3.5*(0.125+0.25*t))"
    fx += eq(6, f"2.1*cos({th4})", f"1.3+2.1*sin({th4})*{sb}", f"{d * cb}*2.1*sin({th4})", 1, 4,
             particle="sweep_attack", orient=True)
    # the cut: a thin bright diagonal line across the front, 4.4 blocks long, right after the swing
    w = "(-2.2+4.4*t/40)"
    fx += eq(7, "2.3", f"1.3+{w}*{sb}", f"{d * cb}*{w}", 40, 1, particle="end_rod", orient=True,
             delay=4)
    w = "(-2.0+4.0*t/50)"
    fx += eq(8, "2.25", f"1.3+{w}*{sb}+0.05", f"{d * cb}*{w}", 50, 1, color=APRICOT, orient=True,
             delay=4)
    fx += sound(11, "entity.player.attack.sweep", 1.0, 1.2)
    fx += sound(12, "block.note.chime", 0.6, 1.8, delay=4)
    return f"""# 꽃잎 베기 {label}
{name}:
    spell-class: ".targeted.AreaEffectSpell"
    helper-spell: true
    cooldown: 1
    str-on-cooldown: ""
    horizontal-radius: 6
    vertical-radius: 3
    cone: 60                            # 정면 기준 좌우 60도
    max-targets: 50
    point-blank: true
    target-caster: false
    target-invisible-players: false
    fail-if-no-targets: false
    # 다른 방향 베기 직후 1초 동안은 막아서 A/B를 합쳐 1초에 한 번
    modifiers:
        - oncooldown {other} denied
    str-modifier-failed: ""
    variable-mods-cast:
        - grandiflora_combo ={combo_value}
    spells:
        - grandiflora_damage_200
    str-cast-self: ""
    effects:
{fx}"""


slash = (petal_slash("grandiflora_petal_slash", "grandiflora_petal_slash_b", 1, 1,
                     "A: 오른쪽 위 -> 왼쪽 아래 (다음 우클릭은 B)")
         + "\n"
         + petal_slash("grandiflora_petal_slash_b", "grandiflora_petal_slash", -1, 0,
                       "B: 왼쪽 위 -> 오른쪽 아래 (다음 우클릭은 A)"))

# ---------------------------------------------------------------- 공통: 한 번의 휘두르기 궤적
def swing(slot, d, yaw_deg, tilt_deg, delay, r_in=1.3, r_out=2.9, span=1.75, n=45, ticks=3,
          h=1.2, strands=3):
    """One blade swing as a tapered crescent (orient: x forward, y up, z side, +z = right).
    In the swing's own frame the blade sweeps th from +span to -span in a plane tilted tilt_deg;
    d = +1 starts upper-right, d = -1 upper-left. The whole swing is then turned yaw_deg around
    the player (0 = front, 90 = right, 180 = back, 270 = left). Hilt orange -> tip white."""
    cy, sy = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    sb, cb = math.sin(math.radians(tilt_deg)), math.cos(math.radians(tilt_deg))
    mid = (r_in + r_out) / 2
    s_ = f"(t/{n})"
    th = f"({span}-{round(2 * span, 4)}*{s_})"
    pinch = f"sin(3.1416*{s_})"
    styles = [dict(color=ORANGE), dict(color=APRICOT), dict(particle="end_rod")]
    radii = [r_in, mid, r_out] if strands == 3 else [r_in, (r_in + mid) / 2, mid, (mid + r_out) / 2, r_out]
    if strands != 3:
        styles = [dict(color=ORANGE), dict(color=ORANGE), dict(color=APRICOT), dict(color=APRICOT),
                  dict(particle="end_rod")]
    out = ""
    for k, (rk, kw) in enumerate(zip(radii, styles)):
        r = f"({round(mid, 3)}+{round(rk - mid, 3)}*{pinch})"
        x0 = f"({r}*cos({th}))"
        z0 = f"({round(d * cb, 4)}*{r}*sin({th}))"
        x = f"{round(cy, 4)}*{x0}-{round(sy, 4)}*{z0}"
        z = f"{round(sy, 4)}*{x0}+{round(cy, 4)}*{z0}"
        y = f"{h}+{r}*sin({th})*{round(sb, 4)}"
        out += eq(slot + k, x, y, z, n // ticks, ticks, orient=True, delay=delay, **kw)
    return out


# ---------------------------------------------------------------- 만개
# 꽃잎이 소용돌이치며 모여 봉오리가 되고(0.4초) -> "펑" 터지며 큰 다알리아가 핌 ->
# 바닥 충격파 + 회전하는 휘두르기 궤적 + 금빛 꽃가루 기둥, 주변 적을 피해와 함께 띄움.
WARM = (dict(color=ORANGE), dict(color=ORANGE), dict(color=APRICOT))
bfx = ""
for k, kw in enumerate((dict(color=ORANGE), dict(color=APRICOT), dict(color=ORANGE))):  # 1-3 bud
    ph = round(k * 2.0944, 4)
    bfx += eq(1 + k, f"(0.3+2.4*(1-t/48))*cos({ph}+0.2*t)", "0.2+1.8*t/48",
              f"(0.3+2.4*(1-t/48))*sin({ph}+0.2*t)", 6, 8, **kw)
# the bud pops at height 2
bfx += eq(4, "sqrt(1-(1-2*(t+0.5)/24)^2)*cos(2.39996*t)", "2+(1-2*(t+0.5)/24)",
          "sqrt(1-(1-2*(t+0.5)/24)^2)*sin(2.39996*t)", 24, particle="end_rod", delay=8)
bfx += eq(5, "0", "2", "0", 2, particle="explosion_normal", delay=8)
bfx += two_tone_rose(6, 4.2, palette=WARM, pace=3, delay=8)       # 6-9 the big flower
bfx += eq(10, "(1+0.8*floor(t/50))*cos(0.1257*t)", "0.2", "(1+0.8*floor(t/50))*sin(0.1257*t)",
          50, 6, color=ORANGE, delay=8)                           # ground shockwave to radius 5
bfx += eq(11, "3*cos(0.7854*t+0.26*floor(t/8))", "0.8", "3*sin(0.7854*t+0.26*floor(t/8))",
          8, 3, period=2, particle="sweep_attack", delay=9)       # rotating sweep ring
bfx += eq(12, "(0.25+0.5*abs(sin(3*(t-10*floor(t/10)))))*cos(2.39996*t+0.3*floor(t/10))",
          "1.2+0.28*floor(t/10)+0.15*sin(t)",
          "(0.25+0.5*abs(sin(3*(t-10*floor(t/10)))))*sin(2.39996*t+0.3*floor(t/10))",
          10, 12, period=2, color=GOLD, delay=12)                 # golden pollen column
bfx += petal_burst(13, 14, 1.5, 1.0, 7, 2, "0.4", 0.02, color=APRICOT, delay=10)
bfx += petal_burst(14, 8, 1.5, 0.9, 7, 2, "0.5", 0.02, color=ORANGE, delay=11, phase=0.39)
bfx += sound(15, "block.chorus_flower.grow", 1.0, 1.2)
bfx += sound(16, "entity.firework.blast", 0.8, 1.2, delay=8)
bfx += sound(17, "block.note.chime", 0.7, 1.4, delay=8)
bloom = f"""# 만개: 봉오리 -> 개화 (0.4초 뒤 반경 5, 250 피해 + 띄우기)
grandiflora_bloom:
    spell-class: ".MultiSpell"
    helper-spell: true
    cooldown: 6
    spells:
        - grandiflora_bloom_fx
        - DELAY 8
        - grandiflora_bloom_hit
    str-cast-self: ""
    str-on-cooldown: ""

grandiflora_bloom_fx:
    spell-class: ".instant.DummySpell"
    helper-spell: true
    str-cast-self: ""
    effects:
{bfx}
grandiflora_bloom_hit:
    spell-class: ".targeted.AreaEffectSpell"
    helper-spell: true
    horizontal-radius: 5
    vertical-radius: 3
    max-targets: 50
    point-blank: true
    target-caster: false
    target-invisible-players: false
    fail-if-no-targets: false
    spells:
        - grandiflora_damage_250
        - grandiflora_bloom_toss
    str-cast-self: ""

grandiflora_bloom_toss:
    spell-class: ".targeted.ForcetossSpell"
    helper-spell: true
    horizontal-force: 6                 # /10 -> 바깥으로 0.6
    vertical-force: 9                   # /10 -> 위로 0.9 (약 3칸 뜸)
    power-affects-force: false
    str-cast-self: ""
"""

# ---------------------------------------------------------------- 난화
# 베기 궤적이 꽃잎이 된다: 칼날이 꽃잎 모양을 따라 나갔다 돌아오는 베기를
# 바깥 5장(별 순서, 0.15초 간격) -> 안쪽 5장(36도 엇갈림, 0.1초 간격) 벤 뒤
# 가운데 금빛 꽃심 + 작은 회전베기 + 꽃잎 터짐으로 마무리. 하얀 윤곽이 잠시 꽃으로 남음.
def petal_swing(slot, yaw_deg, L, W, h0, rise, delay, n=42, ticks=3, base=0.6):
    """One slash whose trail is a pointed 3D petal around the player (orient: x forward, y up,
    z side). The blade runs out along one edge of the petal and back along the other
    (u = 0 .. 2pi; A = (1-cos u)/2 is 0 at the base and 1 at the tip). The petal points toward
    yaw_deg and lifts toward the tip (cupped). Three nested outlines: base-side orange ->
    apricot -> white tip outline."""
    cy, sy = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    u = f"(6.2832*t/{n})"
    A = f"((1-cos({u}))/2)"
    out = ""
    for k, (sc, kw) in enumerate(((0.82, dict(color=ORANGE)), (1.0, dict(color=APRICOT)),
                                  (1.12, dict(particle="end_rod")))):
        along = f"({base}+{round(L * sc, 3)}*{A})"
        across = f"({round(W * sc, 3)}*sin({u})*(1-{A}^2))"
        x = f"{round(cy, 4)}*{along}-{round(sy, 4)}*{across}"
        z = f"{round(sy, 4)}*{along}+{round(cy, 4)}*{across}"
        y = f"{h0}+{round(rise * sc, 3)}*{A}^1.5"
        out += eq(slot + k, x, y, z, n // ticks, ticks, orient=True, delay=delay, **kw)
    return out


ffx = ""
slot = 1
outer = (0, 144, 288, 72, 216)
for k, yaw in enumerate(outer):                                   # outer petals, long and open
    ffx += petal_swing(slot, yaw, 3.2, 1.0, 0.6, 1.0, delay=3 * k)
    ffx += sound(slot + 3, "entity.player.attack.sweep", 0.8, round(1.0 + 0.06 * k, 2), delay=3 * k)
    slot += 4
for k, yaw in enumerate(outer):                                   # inner petals, short and upright
    ffx += petal_swing(slot, yaw + 36, 1.9, 0.7, 0.8, 1.3, delay=16 + 2 * k, n=30, ticks=2,
                       base=0.4)
    ffx += sound(slot + 3, "entity.player.attack.sweep", 0.7, round(1.35 + 0.06 * k, 2),
                 delay=16 + 2 * k)
    slot += 4
# finale at tick 27: golden heart, a tight spin slash, a sweep ring and petals bursting out
ffx += eq(slot, "0.08*sqrt(t)*cos(2.39996*t)", "1.0+0.01*t", "0.08*sqrt(t)*sin(2.39996*t)", 24,
          color=GOLD, delay=27)
ffx += swing(slot + 1, 1, 0, 0, delay=27, r_in=0.8, r_out=1.6, span=3.1416, n=90, ticks=3, h=1.0)
ffx += eq(slot + 4, "2.6*cos(0.7854*t)", "0.9", "2.6*sin(0.7854*t)", 8, 1,
          particle="sweep_attack", delay=28)
ffx += petal_burst(slot + 5, 16, 1.5, 1.0, 7, 2, "0.9", 0.12, color=APRICOT, delay=28)
ffx += sound(slot + 6, "entity.player.attack.sweep", 1.0, 0.8, delay=27)
ffx += sound(slot + 7, "block.note.chime", 0.8, 1.5, delay=28)
flurry = f"""# 난화: 꽃잎 모양 베기 10회로 꽃을 그림 (80 x 3 + 마지막 150, 반경 4~4.5)
grandiflora_flurry:
    spell-class: ".MultiSpell"
    helper-spell: true
    cooldown: 8
    spells:
        - grandiflora_flurry_fx
        - grandiflora_flurry_hit
        - DELAY 8
        - grandiflora_flurry_hit
        - DELAY 8
        - grandiflora_flurry_hit
        - DELAY 11
        - grandiflora_flurry_final
    str-cast-self: ""
    str-on-cooldown: ""

grandiflora_flurry_fx:
    spell-class: ".instant.DummySpell"
    helper-spell: true
    str-cast-self: ""
    effects:
{{ffx}}
""".replace("{ffx}", ffx) + "\n" + area("grandiflora_flurry_hit", 4, 3, 80) + "\n" + area("grandiflora_flurry_final", 4.5, 3, 150) + """
grandiflora_damage_80:
    spell-class: ".targeted.PainSpell"
    helper-spell: true
    damage: 80
    target-players: true

grandiflora_damage_150:
    spell-class: ".targeted.PainSpell"
    helper-spell: true
    damage: 150
    target-players: true
"""

# ---------------------------------------------------------------- 낙화
# 하늘에서 아래로: (1) 하늘에 거꾸로 핀 꽃 일곱 송이 + 땅의 범위 고리 (예고, 피해 없음)
# (2) 1초 뒤 꽃잎 비가 쏟아짐 (피해) (3) 땅에 닿으며 하얀 충격파가 퍼짐 (피해). 하양·연살구 위주.
PALE = (dict(color=APRICOT), dict(particle="end_rod"), dict(particle="end_rod"))
fall = """# 낙화 (궁극기): 하늘의 꽃 -> 꽃잎 비 -> 충격파
grandiflora_petalfall:
    spell-class: ".MultiSpell"
    helper-spell: true
    cooldown: 40
    spells:
        - grandiflora_petalfall_1
        - DELAY 20
        - grandiflora_petalfall_2
        - DELAY 16
        - grandiflora_petalfall_3
    str-cast-self: "&f&l낙화"
    str-on-cooldown: ""

"""

# (1) canopy: inverted flowers in the sky + range rings on the ground, no damage
f1 = two_tone_rose(1, 3.5, palette=PALE, sky=7.5)
slot = 5
for k in range(6):                                        # outer circle of six, full detail
    ang = k * math.pi / 3
    f1 += two_tone_rose(slot, 2.0, round(6 * math.cos(ang), 3), round(6 * math.sin(ang), 3),
                        delay=4 + k, ph=0.3, palette=PALE, sky=6.4)
    slot += 4
for k in range(6):                                        # inner circle of six, between them
    ang = k * math.pi / 3 + math.pi / 6
    f1 += two_tone_rose(slot, 1.4, round(3.6 * math.cos(ang), 3), round(3.6 * math.sin(ang), 3),
                        delay=8 + k, ph=0.6, detail=0.6, palette=PALE, sky=6.9)
    slot += 4
# halo linking the sky flowers
x, y, z, n = ring(6, y="6.6")
f1 += eq(slot, x, y, z, n, particle="end_rod", delay=6)
x, y, z, n = ring(6, y="6.5")
f1 += eq(slot + 1, x, y, z, n, color=APRICOT, delay=6)
# range rings on the ground (radius 8 and 4)
x, y, z, n = ring(8, y="0.15")
f1 += eq(slot + 2, x, y, z, n, color=APRICOT, delay=2)
x, y, z, n = ring(8, 3, y="0.15")
f1 += eq(slot + 3, x, y, z, n, particle="end_rod", delay=2)
x, y, z, n = ring(4, y="0.15")
f1 += eq(slot + 4, x, y, z, n, color=APRICOT, delay=4)
f1 += sound(slot + 5, "block.note.bell", 0.8, 1.5)
f1 += sound(slot + 6, "block.note.bell", 0.8, 1.2, delay=8)
fall += f"""grandiflora_petalfall_1:
    spell-class: ".instant.DummySpell"
    helper-spell: true
    str-cast-self: ""
    effects:
{f1}
"""


def petal_rain(slot, n, radius, top, frames, color=None, particle="redstone", m=4, delay=0,
               phase=0.0):
    """n petals spread evenly over a disc (Vogel spiral), each starting at its own height near
    `top` and falling about 0.75 blocks per frame with a sideways flutter; one frame every 2 ticks.
    m = 1 draws a single sparkle instead of a petal outline."""
    per_frame = n * m
    tau = f"floor(t/{per_frame})"
    i = f"floor((t-{per_frame}*{tau})/{m})"
    rr = f"({radius}*sqrt(({i}+0.5)/{n}))"
    ang = f"(2.39996*{i}+{phase})"
    if m > 1:
        j = f"(t-{per_frame}*{tau}-{m}*{i})"
        u = f"(6.2832*{j}/{m})"
        A = f"((1-cos({u}))/2)"
        psi = f"({ang}+0.8*{tau})"
        along = f"(0.5*{A}-0.25)"
        across = f"(0.2*sin({u})*(1-{A}^2))"
        ox = f"+{along}*cos({psi})-{across}*sin({psi})"
        oz = f"+{along}*sin({psi})+{across}*cos({psi})"
        oy = f"+0.3*{along}*sin(1.2*{tau}+{i})"
    else:
        ox = oz = oy = ""
    x = f"{rr}*cos({ang})+0.25*sin(0.9*{tau}+{i}){ox}"
    z = f"{rr}*sin({ang})+0.25*cos(0.7*{tau}+2*{i}){oz}"
    y = f"{top}+0.8*sin(5*{i})-0.75*{tau}{oy}"
    kw = dict(color=color) if color else dict(particle=particle)
    return eq(slot, x, y, z, per_frame, frames, period=2, delay=delay, **kw)


# (2) petal rain over the whole area, two overlapping waves
f2 = ""
f2 += petal_rain(1, 48, 7.8, 7.0, 9, color=APRICOT)
f2 += petal_rain(2, 60, 8.0, 7.3, 9, particle="end_rod", m=1, phase=1.2)
f2 += petal_rain(3, 24, 6.5, 6.6, 9, color=ORANGE, delay=3, phase=0.6)
f2 += petal_rain(5, 36, 7.8, 7.2, 8, color=APRICOT, delay=6, phase=2.1)
f2 += petal_rain(6, 40, 8.0, 7.4, 8, particle="end_rod", m=1, delay=6, phase=0.4)
f2 += sound(4, "entity.firework.twinkle", 0.8, 1.3)
f2 += sound(7, "entity.firework.twinkle", 0.6, 1.6, delay=8)
fall += area("grandiflora_petalfall_2", 8, 6, 300, effects=f2) + "\n"

# (3) impact: white shockwave across the ground + burst + a fallen dahlia at the centre
f3 = ""
f3 += eq(1, "(1+1.2*floor(t/80))*cos(0.0785*t)", "0.25", "(1+1.2*floor(t/80))*sin(0.0785*t)",
         80, 6, color=APRICOT)                                     # expanding ring to radius 7
f3 += eq(2, "(1.3+1.2*floor(t/32))*cos(0.1963*t)", "0.35", "(1.3+1.2*floor(t/32))*sin(0.1963*t)",
         32, 6, particle="end_rod")
f3 += eq(9, "(0.6+1.3*floor(t/60))*cos(0.1047*t+0.05)", "0.2", "(0.6+1.3*floor(t/60))*sin(0.1047*t+0.05)",
         60, 6, color=ORANGE, delay=2)                             # second, trailing wave
f3 += eq(3, "3.5*cos(0.5236*t)", "0.4", "3.5*sin(0.5236*t)", 12, 1, particle="sweep_attack",
         delay=2)
f3 += eq(10, "6*cos(0.5236*t+0.26)", "0.4", "6*sin(0.5236*t+0.26)", 12, 1,
         particle="sweep_attack", delay=4)
f3 += sphere(4, 1.5, 3, "explosion_large")
f3 += sphere(5, 6, 14, "explosion_normal", delay=2)
f3 += petal_burst(6, 28, 1.5, 1.1, 7, 2, "0.5", 0.12, color=APRICOT, delay=1)
f3 += petal_burst(11, 14, 1.2, 0.9, 7, 2, "0.7", 0.12, color=ORANGE, delay=2, phase=0.22)
f3 += two_tone_rose(12, 3.0, palette=PALE, delay=4)               # 12-15 fallen flower
f3 += sound(7, "entity.generic.explode", 0.5, 1.5)
f3 += sound(8, "entity.player.attack.sweep", 1.0, 0.8)
fall += area("grandiflora_petalfall_3", 8, 4, 300, effects=f3)

# ---------------------------------------------------------------- assemble
path = sys.argv[1]
src = open(path, encoding="utf-8").read()
head = src[:src.index("# ===============================================================\n# 우클릭")]
veil_start = src.index("# ===============================================================\n# 쉬프트 두 번")
veil_end = src.index("# ===============================================================\n# F - 낙화")
veil = src[veil_start:veil_end]
if "        40:" not in veil:
    vb = petal_burst(40, 10, 1.6, 0.6, 7, 2, "0.9", 0.12, color=APRICOT, delay=30)
    vb += petal_burst(41, 6, 1.8, 0.55, 7, 2, "1.0", 0.12, color=ORANGE, delay=31, phase=0.5)
    veil = veil.replace("\ngrandiflora_veil_resistance:", vb.rstrip("\n") + "\n\ngrandiflora_veil_resistance:", 1)
dmg = src[src.index("# ===============================================================\n# 피해"):]

out = (head
       + bar("우클릭 - 꽃잎 베기: 200도 대각선 휘두르기 + 베인 자국 (EffectLib orient 좌표: x = 앞, y = 위, z = 옆(+z 오른쪽))") + slash + "\n"
       + bar("쉬프트 + 우클릭 - 만개: 봉오리 -> 개화 + 띄우기") + bloom + "\n"
       + bar("쉬프트 + 좌클릭 - 난화: 꽃잎 모양 베기 10회로 꽃을 그림") + flurry + "\n"
       + veil
       + bar("F - 낙화 (궁극기)") + fall + "\n"
       + dmg)
open(path, "w", encoding="utf-8").write(out)

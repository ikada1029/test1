"""ARCHIVED (commit ab12274): continuous weighted blade-path version of the twin-blade combo.
Regenerate it with: python3 tools/archive/gen_dualblade_path.py MagicSpells/spells-dualblade.yml

Generate MagicSpells/spells-dualblade.yml: a stylish twin-blade sword (one item) whose
right-click is a five-hit combo; the cooldown starts only after the fifth hit.

Combo state lives in player variables, not cooldowns, so it behaves the same for ops
(ops hold magicspells.nocooldown by default, which makes every cooldown read as expired).

EffectLib orient axes: x = forward, y = up, z = side (+z = right).
Usage: python3 tools/gen_dualblade.py MagicSpells/spells-dualblade.yml
"""
import math
import sys

# ---- palette: right blade / left blade (inner, middle; the tip is always white end_rod)
RIGHT = ("E01E2E", "FF5A4A")   # crimson -> scarlet
LEFT = ("B3121F", "FF7B5C")    # deep red -> red orange
ITEM = "dualblade"
ITEM_TYPE = "276"              # diamond sword
ITEM_NAME = "&f&l[ &4&l:: &c&l&o쌍검 &4&l:: &f&l] &f&l&o(가칭)"
LOCK_TICKS = 100               # cooldown after the fifth hit (100 ticks = 5 s)
GAP = 0.5                      # minimum seconds between hits for non-op players


def eq(n, x, y, z, particles, iterations=1, period=1, particle="redstone", color=None,
       orient=True, delay=0):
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


def sound(slot, name, volume, pitch, delay=0):
    return (f"""        {slot}:
            position: caster
            effect: sound
            delay: {delay}
            sound: {name}
            volume: {volume}
            pitch: {pitch}
""")


def blade(slot, palette, d, yaw_deg, tilt_deg, delay, r_in=1.2, r_out=2.8, span=1.6, n=36,
          ticks=3, h=1.2):
    """One blade's crescent trail: the blade sweeps th = +span -> -span in a plane tilted
    tilt_deg (0 = horizontal, 90 = vertical), d = +1 starts on the right/top, -1 mirrors it,
    then the whole swing is turned yaw_deg around the player. Three strands: inner colour,
    middle colour, white tip; pinched at both ends. Uses slots slot .. slot+2."""
    cy, sy = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    sb, cb = math.sin(math.radians(tilt_deg)), math.cos(math.radians(tilt_deg))
    mid = (r_in + r_out) / 2
    s_ = f"(t/{n})"
    th = f"({span}-{round(2 * span, 4)}*{s_})"
    pinch = f"sin(3.1416*{s_})"
    out = ""
    styles = (dict(color=palette[0]), dict(color=palette[1]), dict(particle="end_rod"))
    for k, (rk, kw) in enumerate(zip((r_in, mid, r_out), styles)):
        r = f"({round(mid, 3)}+{round(rk - mid, 3)}*{pinch})"
        x0 = f"({r}*cos({th}))"
        z0 = f"({round(d * cb, 4)}*{r}*sin({th}))"
        x = f"{round(cy, 4)}*{x0}-{round(sy, 4)}*{z0}"
        z = f"{round(sy, 4)}*{x0}+{round(cy, 4)}*{z0}"
        y = f"{h}+{r}*sin({th})*{round(sb, 4)}"
        out += eq(slot + k, x, y, z, n // ticks, ticks, delay=delay, **kw)
    return out


def rising(slot, palette, yaw_deg, delay, r_in=1.0, r_out=2.6, n=36, ticks=3):
    """An upward slash in a vertical plane: from low in front up over the head."""
    cy, sy = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    mid = (r_in + r_out) / 2
    s_ = f"(t/{n})"
    th = f"(-1.1+2.5*{s_})"            # -63 deg (low) -> +80 deg (high)
    pinch = f"sin(3.1416*{s_})"
    out = ""
    styles = (dict(color=palette[0]), dict(color=palette[1]), dict(particle="end_rod"))
    for k, (rk, kw) in enumerate(zip((r_in, mid, r_out), styles)):
        r = f"({round(mid, 3)}+{round(rk - mid, 3)}*{pinch})"
        fwd = f"({r}*cos({th}))"
        out += eq(slot + k, f"{round(cy, 4)}*{fwd}", f"1.0+{r}*sin({th})", f"{round(sy, 4)}*{fwd}",
                  n // ticks, ticks, delay=delay, **kw)
    return out


def ring(slot, R, y, n, particle="end_rod", color=None, delay=0):
    a = round(6.2832 / n, 5)
    kw = dict(color=color) if color else dict(particle=particle)
    return eq(slot, f"{R}*cos({a}*t)", y, f"{R}*sin({a}*t)", n, delay=delay, orient=False, **kw)


# ------------------------------------------------------------------ one continuous blade path
# The blade tip runs on a sphere of radius R around the body centre (height H, squashed
# vertically by VY so it never digs into the ground) without ever
# stopping: the path is a chain of great-circle arcs, each starting exactly where the previous
# one ended and heading in the previous end direction turned by `turn` degrees around the tip.
# The five hits continue the same path, so the end of hit n is the start of hit n+1.
# Vectors are in the EffectLib orient frame: x = forward, y = up, z = side (+z = right).
H = 1.55                   # centre height of the blade space
R = 3.0                    # horizontal reach
VY = 0.5                   # vertical squash: the tip stays between y = H - R*VY (ground) and H + R*VY
DEG_PER_TICK = 40          # blade speed: about 0.25 s for a 200 degree arc
PER_TICK = 15              # points per strand per tick


def _norm(v):
    m = math.sqrt(sum(c * c for c in v))
    return tuple(c / m for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _arc_min_y(P, Q, sweep):
    return min(H + R * VY * (P[1] * math.cos(math.radians(a)) + Q[1] * math.sin(math.radians(a)))
               for a in range(0, int(sweep) + 1, 5))


class Blade:
    """Keeps the tip position P (unit) and heading Q (unit, perpendicular to P)."""

    def __init__(self, P, heading):
        self.P = _norm(P)
        d = sum(a * b for a, b in zip(heading, self.P))
        self.Q = _norm(tuple(h - d * p for h, p in zip(heading, self.P)))

    def plan(self, turn, sweep):
        """Turn the heading by +-turn (whichever keeps the arc higher above the ground),
        return the arc (P, Q, sweep) and advance to its end."""
        best = None
        for sgn in ((1, -1) if turn else (1,)):
            b = math.radians(turn * sgn)
            Q = tuple(q * math.cos(b) + c * math.sin(b) for q, c in zip(self.Q, _cross(self.P, self.Q)))
            y = _arc_min_y(self.P, Q, sweep)
            if best is None or y > best[0]:
                best = (y, Q)
        Q = best[1]
        f = math.radians(sweep)
        P0 = self.P
        self.P = _norm(tuple(p * math.cos(f) + q * math.sin(f) for p, q in zip(P0, Q)))
        self.Q = _norm(tuple(-p * math.sin(f) + q * math.cos(f) for p, q in zip(P0, Q)))
        return P0, Q, sweep


def draw_path(slot, palette, arcs, delay, mirror=False, width=0.7, embers=True):
    """Draw a list of (P, Q, sweep) arcs back to back as one continuous thick crescent:
    deep red inside -> red -> bright white edge, tapered at the start and end of the whole path,
    with embers off the outer edge. mirror flips left/right (z -> -z) for the second blade.

    Strong in front, light elsewhere: with xs = how far forward the tip points (-1 back .. 1 front)
      thickness scale k = 0.2 + 0.8*((1+xs)/2)^2  (1 in front, 0.4 at the side, 0.2 behind)
      behind (xs < -0.35) the deep-red inner strands and embers are hidden (moved far below),
      leaving only a thin bright line.
    Returns (text, next free slot, total ticks)."""
    out = ""
    total = sum(sw for _, _, sw in arcs)
    done = 0.0
    tick = delay
    zs = -1 if mirror else 1
    for P, Q, sweep in arcs:
        ticks = max(2, round(sweep / DEG_PER_TICK))
        n = ticks * PER_TICK

        def parts(every):
            f = f"({round(math.radians(sweep), 4)}*t*{every}/{n})"
            g = f"({round(done / total, 4)}+{round(sweep / total, 4)}*t*{every}/{n})"
            xs = f"({round(P[0], 4)}*cos({f})+{round(Q[0], 4)}*sin({f}))"
            k = f"(0.2+0.8*((1+{xs})/2)^2)"
            hide = f"((floor(0.65-{xs})+abs(floor(0.65-{xs})))/2)"
            pinch = f"(sin(3.1416*{g})^0.6)"
            return f, xs, k, hide, pinch

        def point(rr, f):
            x = f"{rr}*({round(P[0], 4)}*cos({f})+{round(Q[0], 4)}*sin({f}))"
            y = f"{H}+{VY}*{rr}*({round(P[1], 4)}*cos({f})+{round(Q[1], 4)}*sin({f}))"
            z = f"{zs}*{rr}*({round(P[2], 4)}*cos({f})+{round(Q[2], 4)}*sin({f}))"
            return x, y, z

        for fr, kw, every, hideable in ((-1.0, dict(color=palette[0]), 1, True),
                                        (-0.45, dict(color=palette[0]), 1, True),
                                        (0.1, dict(color=palette[1]), 1, False),
                                        (0.55, dict(particle="end_rod"), 2, False)):
            f, xs, k, hide, pinch = parts(every)
            rr = f"({R}+{round(fr * width, 3)}*{pinch}*{k})"
            x, y, z = point(rr, f)
            if hideable:
                y = f"{y}-80*{hide}"
            out += eq(slot, x, y, z, PER_TICK // every, ticks, delay=tick, **kw)
            slot += 1
        if embers:
            f, xs, k, hide, pinch = parts(5)
            re_ = f"({R}+{round(0.6 * width, 3)}*{k}+0.35*{k}*sin(7.3*t))"
            x, y, z = point(re_, f)
            out += eq(slot, x, f"{y}-80*{hide}", z, max(1, PER_TICK // 5), ticks, delay=tick + 1,
                      particle="flame")
            slot += 1
        done += sweep
        tick += ticks
    return out, slot, tick - delay


def front_hits(arcs, delay):
    """Where and when the tip points most forward on each arc: yields
    (tick, x, y, z, strong) for every arc; strong = that point is at least 0.6 forward."""
    tick = delay
    for P, Q, sweep in arcs:
        ticks = max(2, round(sweep / DEG_PER_TICK))
        best = max(range(0, int(sweep) + 1, 2),
                   key=lambda a: P[0] * math.cos(math.radians(a)) + Q[0] * math.sin(math.radians(a)))
        c, sn = math.cos(math.radians(best)), math.sin(math.radians(best))
        v = tuple(p * c + q * sn for p, q in zip(P, Q))
        yield (tick + round(best / DEG_PER_TICK), R * 0.9 * v[0], H + VY * R * 0.9 * v[1],
               R * 0.9 * v[2], v[0] >= 0.6)
        tick += ticks


def burst(slot, Rb, n, delay, h=H):
    """Embers and sparkles thrown out on a sphere around the body (Fibonacci points)."""
    v = f"(1-2*(t+0.5)/{n})"
    rr = f"sqrt(1-{v}^2)"
    return (eq(slot, f"{Rb}*{rr}*cos(2.39996*t)", f"{h}+0.8*{Rb}*{v}", f"{Rb}*{rr}*sin(2.39996*t)",
               n, delay=delay, particle="flame", orient=False)
            + eq(slot + 1, f"{Rb * 1.15}*{rr}*cos(2.39996*t+1)", f"{h}+0.8*{Rb * 1.15}*{v}",
                 f"{Rb * 1.15}*{rr}*sin(2.39996*t+1)", n // 2, delay=delay + 1, particle="end_rod",
                 orient=False))


# ------------------------------------------------------------------ the five hits
# One blade path through all five hits: (turn, sweep) per arc. The left blade follows the
# mirror image one tick later, so the pair keeps crossing in front of and behind the body.
# Damage is all around (the path wraps the body).
SCRIPT = [
    ("휘감아 내려베기", [(0, 200), (90, 160)], 60),             # overhead down, then around
    ("역회전 교차", [(110, 200), (80, 180)], 60),
    ("상하 연속 베기", [(90, 220), (100, 200)], 60),
    ("자이로 회전", [(50, 320)], 60),
    ("끝없는 난무", [(80, 180), (90, 180), (90, 180), (70, 240)], 150),
]
blade = Blade((-0.45, 0.85, 0.25), (1.0, 0.0, 0.0))   # start: above and behind, heading forward
HITS = []
for idx, (label, steps, dmg) in enumerate(SCRIPT):
    arcs = [blade.plan(turn, sweep) for turn, sweep in steps]
    last = idx == len(SCRIPT) - 1
    fx, slot, length = draw_path(1, RIGHT, arcs, 0, width=0.9 if last else 0.7)
    more, slot, _ = draw_path(slot, LEFT, arcs, 1, mirror=True, width=0.9 if last else 0.7)
    fx += more
    # strike flashes and swishes when either blade cuts across the front
    # (a swish on every arc, louder with a flash when it cuts across the front)
    for tk, x, y, z, strong in front_hits(arcs, 0):
        if strong:
            for zz, dl in ((z, 0), (-z, 1)):
                fx += eq(slot, str(round(x, 3)), str(round(y, 3)), str(round(zz, 3)), 1,
                         delay=tk + dl, particle="sweep_attack")
                slot += 1
        fx += sound(slot, "entity.player.attack.sweep", 1.0 if strong else 0.5,
                    round(0.85 + 0.05 * (tk % 5), 2), delay=tk)
        slot += 1
    if last:
        fx += burst(slot, 3.0, 40, length + 1)
        fx += eq(slot + 2, "2.8*cos(0.5236*t)", "1.0", "2.8*sin(0.5236*t)", 12, delay=length + 1,
                 particle="sweep_attack", orient=False)
        fx += sound(slot + 3, "entity.player.attack.crit", 0.9, 0.8, delay=length + 1)
    HITS.append((label, fx, dmg, None, 5.5 if last else 4.5))

def build():
    out = [f"""# MagicSpells 3.5 (Spigot 1.12.2) + EffectLib
# 쌍검 (가칭) - 검 하나로 표현하는 스타일리쉬한 쌍검
#   칼날 색: 진홍 {RIGHT[0]} / {RIGHT[1]}, {LEFT[0]} / {LEFT[1]}, 심은 하양
#
# 우클릭 (엔티티에 대고 눌러도 동일): 5연속 콤보, 누를 때마다 다음 베기
#   1 휘감아 내려베기 -> 2 역회전 교차 -> 3 상하 연속 베기 -> 4 자이로 회전 -> 5 끝없는 난무
#   칼끝이 몸을 휘감는 하나의 끊기지 않는 궤적: 원호마다 직전 원호의 끝에서 이어 시작하고,
#   정면을 지날 때 두껍고 강하게(휘두르기 궤적 + 소리), 옆·뒤로 돌 때는 얇고 옅게.
#   n타의 끝이 n+1타의 시작. 왼손 칼날은 좌우 대칭 궤적으로 따라와 앞뒤에서 계속 교차.
#   5타가 나간 뒤 {LOCK_TICKS // 20}초 동안 잠김 (쿨타임). 1~4타 사이에는 쿨타임 없음.
#   콤보/잠금은 플레이어 변수로 관리 -> OP(magicspells.nocooldown)도 똑같이 적용됨.
#
# 가르칠 필요 없음 (입력 스펠은 always-granted, 나머지는 helper-spell). /c reload 만 하면 됨.
# 검 받기(OP 또는 가르친 사람만): /c cast {ITEM}_give
#
# 이 파일은 tools/gen_dualblade.py 로 생성됨 (색, 이름, 잠금 시간은 스크립트 맨 위에서 변경)

predefined-items:
    {ITEM}:
        type: "{ITEM_TYPE}"
        name: "{ITEM_NAME}"
        lore:
          - "&f두 자루의 검이 몸을 휘감아 사방을 베는 &c&l&o쌍검&f이다."
          - ""
          - "     &7&o우클릭 &7:: &c&l&o5연격 &7(5타 후 {LOCK_TICKS // 20}초 재사용 대기)"
        unbreakable: true

# 플레이어별 변수 (서버 재시작 시 초기화)
variables:
    {ITEM}_combo:                       # 다음에 나갈 타 - 1 (0 = 1타)
        type: player
        default: 0
        min: 0
        max: 4
        permanent: false
    {ITEM}_locked:                      # 5타 후 잠김이면 1
        type: player
        default: 0
        min: 0
        max: 1
        permanent: false

{ITEM}_give:
    spell-class: ".instant.ConjureSpell"
    add-to-inventory: true
    items:
        - {ITEM} 1
    str-cast-self: "&c쌍검&f을 받았습니다."

# ===============================================================
# 입력 처리
# ===============================================================

# 우클릭: 잠겨 있으면 무시, 아니면 콤보 단계에 맞는 베기
{ITEM}_rm:
    spell-class: ".MultiSpell"
    always-granted: true
    right-click-cast-item: {ITEM}
    # 순서 중요: MagicSpells 는 castinstead 뒤에도 남은 모디파이어를 계속 검사하고, 대신 시전된 타가
    # 그 자리에서 combo 를 올리므로 오름차순이면 한 번에 2~5타가 연달아 나감. 그래서 내림차순.
    modifiers:
        - variableequals {ITEM}_locked:1 denied
        - variableequals {ITEM}_combo:4 castinstead {ITEM}_hit_5
        - variableequals {ITEM}_combo:3 castinstead {ITEM}_hit_4
        - variableequals {ITEM}_combo:2 castinstead {ITEM}_hit_3
        - variableequals {ITEM}_combo:1 castinstead {ITEM}_hit_2
    spells:
        - {ITEM}_hit_1(mode=full)
    str-modifier-failed: ""
    str-cast-self: ""

# 엔티티(주민, 갑옷 거치대 등)에 대고 우클릭해도 같은 콤보가 나가게 함
{ITEM}_rm_entity:
    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - rightclickentity
    cancel-default-action: true
    modifiers:
        - holdingprecise {ITEM} required
    spells:
        - {ITEM}_rm(mode=full)
    str-modifier-failed: ""

# 5타 후 잠금 해제 타이머
{ITEM}_lock:
    spell-class: ".MultiSpell"
    helper-spell: true
    spells:
        - DELAY {LOCK_TICKS}
        - {ITEM}_unlock
    str-cast-self: ""

{ITEM}_unlock:
    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {ITEM}_locked =0
    str-cast-self: ""
"""]
    for i, (label, fx, dmg, cone, radius) in enumerate(HITS, 1):
        last = i == len(HITS)
        mods = (f"        - {ITEM}_combo =0\n        - {ITEM}_locked =1\n" if last
                else f"        - {ITEM}_combo ={i}\n")
        extra = f"        - {ITEM}_lock\n" if last else ""
        cn = f"    cone: {cone}                            # 정면 기준 좌우 {cone}도\n" if cone else ""
        out.append(f"""
# ===============================================================
# {i}타 - {label}
# ===============================================================

{ITEM}_hit_{i}:
    spell-class: ".MultiSpell"
    helper-spell: true
    cooldown: {GAP}                     # 타 사이 최소 간격 (OP는 무시됨)
    variable-mods-cast:
{mods}    spells:
        - {ITEM}_hit_{i}_fx
        - {ITEM}_hit_{i}_area
{extra}    str-cast-self: ""
    str-on-cooldown: ""

{ITEM}_hit_{i}_fx:
    spell-class: ".instant.DummySpell"
    helper-spell: true
    str-cast-self: ""
    effects:
{fx}
{ITEM}_hit_{i}_area:
    spell-class: ".targeted.AreaEffectSpell"
    helper-spell: true
    horizontal-radius: {radius}
    vertical-radius: 3
{cn}    max-targets: 50
    point-blank: true
    target-caster: false
    target-invisible-players: false
    fail-if-no-targets: false
    spells:
        - {ITEM}_damage_{dmg}
    str-cast-self: ""
""")
    for dmg in sorted({h[2] for h in HITS}):
        out.append(f"""
{ITEM}_damage_{dmg}:
    spell-class: ".targeted.PainSpell"
    helper-spell: true
    damage: {dmg}
    target-players: true
""")
    return "".join(out)


if __name__ == "__main__":
    open(sys.argv[1], "w", encoding="utf-8").write(build())

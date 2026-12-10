"""Generate MagicSpells/spells-dualblade.yml: a stylish twin-blade sword (one item) whose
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


# ------------------------------------------------------------------ 3D arcs around the body
# A blade swing is a great arc around the body centre (height H). Its plane is set by
#   roll: 0 = vertical plane through forward/up (an overhead swing),
#         90 = horizontal plane (a level spin), 45 / -45 = diagonals
#   yaw:  turns the whole plane around the vertical axis (0 = facing forward)
# and the blade runs from angle th0 to th1 inside that plane, where angle 0 points forward and
# +90 points up (roll 0) or to the right (roll 90).
# Point: p = r*(cos th * e1 + sin th * e2), e1 = forward, e2 = (0, cos roll, sin roll), then yaw.
H = 1.0


def arc3d(slot, palette, yaw, roll, th0, th1, R, delay, ticks=5, n=75, width=0.7, h=H,
          embers=True):
    """One thick crescent blade trail around the body, drawn over `ticks`, fattest in the
    middle and tapered at both ends: deep red inside -> red -> bright edge (white end_rod),
    with embers flicking off the outer edge. Uses slots slot .. slot+4."""
    cyw, syw = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    t0, t1 = math.radians(th0), math.radians(th1)
    s_ = f"(t/{n})"
    th = f"({round(t0, 4)}+{round(t1 - t0, 4)}*{s_})"
    pinch = f"sin(3.1416*{s_})"

    def point(r):
        px = f"({r}*cos({th}))"
        py = f"({r}*sin({th})*{round(cr, 4)})"
        pz = f"({r}*sin({th})*{round(sr, 4)})"
        x = f"{round(cyw, 4)}*{px}-{round(syw, 4)}*{pz}"
        z = f"{round(syw, 4)}*{px}+{round(cyw, 4)}*{pz}"
        return x, f"{h}+{py}", z

    out = ""
    strands = ((-1.0, dict(color=palette[0]), n), (-0.45, dict(color=palette[0]), n),
               (0.1, dict(color=palette[1]), n), (0.55, dict(particle="end_rod"), n // 2))
    for k, (f, kw, cnt) in enumerate(strands):
        r = f"({R}+{round(f * width, 3)}*{pinch})"
        x, y, z = point(r)
        if cnt != n:  # fewer white points: stretch t so the edge still spans the whole arc
            x, y, z = (e.replace("(t/", f"(t*{n // cnt}/") for e in (x, y, z))
        out += eq(slot + k, x, y, z, cnt // ticks, ticks, delay=delay, **kw)
    if embers:
        r = f"({R}+{round(0.6 * width, 3)}+0.35*sin(7.3*t))"
        x, y, z = point(r)
        x, y, z = (e.replace("(t/", "(t*5/") for e in (x, y, z))
        out += eq(slot + 4, x, y, z, max(1, n // 5 // ticks), ticks, delay=delay + 1,
                  particle="flame")
    return out


def burst(slot, R, n, delay, h=H):
    """Embers and sparkles thrown out on a sphere around the body (Fibonacci points)."""
    v = f"(1-2*(t+0.5)/{n})"
    rr = f"sqrt(1-{v}^2)"
    return (eq(slot, f"{R}*{rr}*cos(2.39996*t)", f"{h}+0.8*{R}*{v}", f"{R}*{rr}*sin(2.39996*t)",
               n, delay=delay, particle="flame", orient=False)
            + eq(slot + 1, f"{R * 1.15}*{rr}*cos(2.39996*t+1)", f"{h}+0.8*{R * 1.15}*{v}",
                 f"{R * 1.15}*{rr}*sin(2.39996*t+1)", n // 2, delay=delay + 1, particle="end_rod",
                 orient=False))


# ------------------------------------------------------------------ the five hits
# Each hit: the two blades of the pair cut arcs in different planes, together forming a cross
# in 3D around the body. Damage is all around (the arcs wrap the body).
HITS = []

# 1: cross - an overhead vertical cut from behind over the head down to the front,
#    then a level cut wrapping from back-left around the front to back-right
fx = arc3d(1, RIGHT, 0, 0, 150, -15, 3.0, 0)
fx += arc3d(6, LEFT, 0, 90, -160, 160, 3.0, 4)
fx += sound(11, "entity.player.attack.sweep", 0.9, 0.8)
fx += sound(12, "entity.player.attack.sweep", 0.9, 1.0, delay=4)
HITS.append(("십자 베기", fx, 60, None, 4.5))

# 2: X - two diagonal planes crossing, one rising, one falling
fx = arc3d(1, RIGHT, 0, 45, -140, 150, 3.1, 0)
fx += arc3d(6, LEFT, 0, -45, 140, -150, 3.1, 3)
fx += sound(11, "entity.player.attack.sweep", 0.9, 0.9)
fx += sound(12, "entity.player.attack.sweep", 0.9, 1.1, delay=3)
HITS.append(("X 교차", fx, 60, None, 4.5))

# 3: windmill - vertical cuts on both flanks, turned 60 degrees left and right,
#    one rising from below-behind, one falling from overhead
fx = arc3d(1, RIGHT, 60, 0, -20, 200, 2.9, 0)
fx += arc3d(6, LEFT, -60, 0, 200, -20, 2.9, 2)
fx += sound(11, "entity.player.attack.sweep", 0.8, 1.1)
fx += sound(12, "entity.player.attack.strong", 0.7, 0.9, delay=3)
HITS.append(("풍차 베기", fx, 60, None, 4.5))

# 4: gyroscope - a full level spin and a full spin on a steep tilted plane, opposite directions
fx = arc3d(1, RIGHT, 0, 90, 180, -180, 3.0, 0, ticks=7, n=105)
fx += arc3d(6, LEFT, 90, 60, -180, 180, 3.2, 2, ticks=7, n=105)
fx += sound(11, "entity.player.attack.sweep", 0.9, 0.8)
fx += sound(12, "entity.player.attack.sweep", 0.9, 0.9, delay=4)
HITS.append(("자이로 회전", fx, 60, None, 4.5))

# 5: great cross - four big cuts in quick succession wrapping the body in every direction
#    (overhead, level, both diagonals), then embers burst out on a sphere
fx = arc3d(1, RIGHT, 0, 0, 160, -15, 3.6, 0, width=0.9)
fx += arc3d(6, LEFT, 0, 90, -170, 170, 3.6, 3, width=0.9)
fx += arc3d(11, RIGHT, 30, 45, -150, 160, 3.8, 6, width=0.9)
fx += arc3d(16, LEFT, -30, -45, 150, -160, 3.8, 9, width=0.9)
fx += burst(21, 3.0, 40, 15)
fx += eq(23, "2.8*cos(0.5236*t)", "1.0", "2.8*sin(0.5236*t)", 12, delay=15,
         particle="sweep_attack", orient=False)
fx += sound(24, "entity.player.attack.sweep", 1.0, 0.7)
fx += sound(25, "entity.player.attack.sweep", 1.0, 0.8, delay=3)
fx += sound(26, "entity.player.attack.sweep", 1.0, 0.9, delay=6)
fx += sound(27, "entity.player.attack.sweep", 1.0, 1.0, delay=9)
fx += sound(28, "entity.player.attack.crit", 0.9, 0.8, delay=15)
HITS.append(("대십자 난무", fx, 150, None, 5.5))

def build():
    out = [f"""# MagicSpells 3.5 (Spigot 1.12.2) + EffectLib
# 쌍검 (가칭) - 검 하나로 표현하는 스타일리쉬한 쌍검
#   칼날 색: 진홍 {RIGHT[0]} / {RIGHT[1]}, {LEFT[0]} / {LEFT[1]}, 심은 하양
#
# 우클릭 (엔티티에 대고 눌러도 동일): 5연속 콤보, 누를 때마다 다음 베기
#   1 십자 베기 -> 2 X 교차 -> 3 풍차 베기 -> 4 자이로 회전 -> 5 대십자 난무
#   두 칼날이 몸을 중심으로 위아래·사방의 여러 면을 크게 휘감아 베며, 서로 다른 면이 3차원 십자로 교차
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
    modifiers:
        - variableequals {ITEM}_locked:1 denied
        - variableequals {ITEM}_combo:1 castinstead {ITEM}_hit_2
        - variableequals {ITEM}_combo:2 castinstead {ITEM}_hit_3
        - variableequals {ITEM}_combo:3 castinstead {ITEM}_hit_4
        - variableequals {ITEM}_combo:4 castinstead {ITEM}_hit_5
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

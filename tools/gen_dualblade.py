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


# ------------------------------------------------------------------ cross slashes in 3D
# Each hit lays a cross in a different place in space, ending in a full 3D cross:
#   1 front (vertical plane) -> 2 diagonal planes -> 3 ground -> 4 overhead arches
#   5 three perpendicular rings around the body, then rays out along all axes.
# EffectLib orient frame: x = forward, y = up, z = side (+z = right).
C = 1.2                    # height of the body centre the blades swing around


def plane_arc(e1, e2, a0, a1):
    """An arc in the plane spanned by unit vectors e1, e2 from angle a0 to a1 (degrees;
    angle 0 = e1, 90 = e2). Returns (P, Q, sweep) with P the start and Q the travel direction."""
    r0 = math.radians(a0)
    P = tuple(u * math.cos(r0) + v * math.sin(r0) for u, v in zip(e1, e2))
    d = tuple(-u * math.sin(r0) + v * math.cos(r0) for u, v in zip(e1, e2))
    if a1 < a0:
        d = tuple(-c for c in d)
    return P, d, abs(a1 - a0)


def arc(slot, palette, P, Q, sweep, R, delay, ticks=5, width=0.6, h=C, embers=True):
    """A thick crescent blade trail along an arc of radius R around (0, h, 0): deep red inside ->
    red -> white edge, tapered at both ends, embers off the edge. Uses slots slot .. slot+4."""
    n = ticks * 15
    f = f"({round(math.radians(sweep), 4)}*t/{n})"
    pinch = f"sin(3.1416*t/{n})"

    def pt(r, ff):
        return (f"{r}*({round(P[0], 4)}*cos({ff})+{round(Q[0], 4)}*sin({ff}))",
                f"{h}+{r}*({round(P[1], 4)}*cos({ff})+{round(Q[1], 4)}*sin({ff}))",
                f"{r}*({round(P[2], 4)}*cos({ff})+{round(Q[2], 4)}*sin({ff}))")

    out = ""
    for k, (fr, kw, every) in enumerate(((-1.0, dict(color=palette[0]), 1),
                                        (-0.4, dict(color=palette[0]), 1),
                                        (0.15, dict(color=palette[1]), 1),
                                        (0.6, dict(particle="end_rod"), 2))):
        ff = f.replace("t/", f"t*{every}/") if every > 1 else f
        pp = pinch.replace("t/", f"t*{every}/") if every > 1 else pinch
        x, y, z = pt(f"({R}+{round(fr * width, 3)}*{pp})", ff)
        out += eq(slot + k, x, y, z, 15 // every, ticks, delay=delay, **kw)
    if embers:
        ff = f.replace("t/", "t*5/")
        x, y, z = pt(f"({R}+{round(0.7 * width, 3)}+0.3*sin(7.3*t))", ff)
        out += eq(slot + 4, x, y, z, 3, ticks, delay=delay + 1, particle="flame")
    return out


def ray(slot, palette, d, L, delay, ticks=3, h=C, r0=0.4, width=0.18):
    """A straight bar of light shooting out from the body centre along unit vector d to length L:
    two coloured strands beside a white core, drawn outward over `ticks`. Uses slots .. +2."""
    n = ticks * 12
    # a perpendicular for the side-by-side strands
    side = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
    out = ""
    for k, (off, kw) in enumerate(((-width, dict(color=palette[0])), (width, dict(color=palette[1])),
                                   (0.0, dict(particle="end_rod")))):
        u = f"({r0}+{round(L - r0, 3)}*t/{n})"
        taper = f"(1-t/{n})"
        x = f"{round(d[0], 4)}*{u}+{off * side[0]}*{taper}"
        y = f"{h}+{round(d[1], 4)}*{u}+{off * side[1]}*{taper}"
        z = f"{round(d[2], 4)}*{u}+{off * side[2]}*{taper}"
        cnt = 12 if kw.get("particle") != "end_rod" else 6
        out += eq(slot + k, x, y, z, cnt, ticks, delay=delay, **kw)
    return out


def ground_line(slot, palette, d, L, delay, ticks=4):
    """A cut carved along the ground from the feet out along horizontal unit vector d, with a
    pillar of light rising where it ends. Uses slots slot .. slot+4."""
    n = ticks * 12
    perp = (-d[2], 0.0, d[0])
    out = ""
    for k, (off, kw) in enumerate(((-0.18, dict(color=palette[0])), (0.18, dict(color=palette[1])),
                                   (0.0, dict(particle="end_rod")))):
        u = f"(0.5+{L - 0.5}*t/{n})"
        out += eq(slot + k, f"{round(d[0], 4)}*{u}+{round(off * perp[0], 3)}", "0.15",
                  f"{round(d[2], 4)}*{u}+{round(off * perp[2], 3)}",
                  12 if "color" in kw else 6, ticks, delay=delay, **kw)
    ex, ez = round(d[0] * L, 3), round(d[2] * L, 3)
    out += eq(slot + 3, f"{ex}+0.15*cos(1.7*t)", "0.1*t", f"{ez}+0.15*sin(1.7*t)", 10, 3,
              delay=delay + ticks, color=palette[1])
    out += eq(slot + 4, f"{ex}", "0.12*t", f"{ez}", 9, 3, delay=delay + ticks, particle="end_rod")
    return out


def burst(slot, Rb, n, delay, h=C):
    """Embers and sparkles thrown out on a sphere around the body (Fibonacci points)."""
    v = f"(1-2*(t+0.5)/{n})"
    rr = f"sqrt(1-{v}^2)"
    return (eq(slot, f"{Rb}*{rr}*cos(2.39996*t)", f"{h}+0.8*{Rb}*{v}", f"{Rb}*{rr}*sin(2.39996*t)",
               n, delay=delay, particle="flame", orient=False)
            + eq(slot + 1, f"{Rb * 1.15}*{rr}*cos(2.39996*t+1)", f"{h}+0.8*{Rb * 1.15}*{v}",
                 f"{Rb * 1.15}*{rr}*sin(2.39996*t+1)", n // 2, delay=delay + 1, particle="end_rod",
                 orient=False))


X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
S2 = math.sqrt(0.5)
HITS = []

# 1 front cross: one blade cuts down from over the head to the front, the other cuts level from
#   left to right; the two curved trails cross as a + right in front at chest height
fx = arc(1, RIGHT, *plane_arc(X, Y, 140, -20), 2.6, 0)
fx += arc(6, LEFT, *plane_arc(X, Z, -90, 90), 2.6, 3)
fx += eq(11, "2.6", str(C), "0", 1, delay=4, particle="sweep_attack")
fx += sound(12, "entity.player.attack.sweep", 0.9, 0.9)
fx += sound(13, "entity.player.attack.sweep", 0.9, 1.1, delay=3)
HITS.append(("정면 십자", fx, 60, 70, 4.5))

# 2 diagonal cross: both blades cut down on planes rolled +-45 degrees about the forward axis,
#   crossing as an X in front
fx = arc(1, RIGHT, *plane_arc(X, (0.0, S2, S2), 140, -40), 2.7, 0)
fx += arc(6, LEFT, *plane_arc(X, (0.0, S2, -S2), 140, -40), 2.7, 2)
fx += eq(11, "2.7", str(C), "0", 1, delay=4, particle="sweep_attack")
fx += sound(12, "entity.player.attack.sweep", 0.9, 1.0)
fx += sound(13, "entity.player.attack.crit", 0.6, 1.2, delay=4)
HITS.append(("사선 십자", fx, 60, 70, 4.5))

# 3 ground cross: the blades split the ground forward/back and left/right, a pillar of light
#   rising at each of the four ends
fx = ground_line(1, RIGHT, X, 4.0, 0)
fx += ground_line(6, RIGHT, (-1.0, 0.0, 0.0), 4.0, 0)
fx += ground_line(11, LEFT, Z, 4.0, 2)
fx += ground_line(16, LEFT, (0.0, 0.0, -1.0), 4.0, 2)
fx += sound(21, "entity.player.attack.sweep", 0.9, 0.7)
fx += sound(22, "block.anvil.land", 0.3, 1.6, delay=4)
HITS.append(("지면 십자", fx, 60, None, 4.5))

# 4 canopy cross: two arches over the head on vertical planes turned +-45 degrees,
#   crossing above the head like the ribs of a dome
fx = arc(1, RIGHT, *plane_arc((S2, 0.0, S2), Y, 10, 170), 2.6, 0)
fx += arc(6, LEFT, *plane_arc((S2, 0.0, -S2), Y, 10, 170), 2.6, 2)
fx += eq(11, "0", str(round(C + 2.6, 2)), "0", 1, delay=5, particle="sweep_attack")
fx += eq(12, "0.12*sin(2.1*t)", f"{round(C + 2.6, 2)}+0.1*cos(1.3*t)", "0.12*cos(2.1*t)", 8, 1,
         delay=5, particle="flame")
fx += sound(13, "entity.player.attack.sweep", 0.9, 1.2)
fx += sound(14, "block.note.chime", 0.5, 1.4, delay=5)
HITS.append(("천개 십자", fx, 60, None, 4))

# 5 solid cross: three perpendicular rings wrap the body (level, front-vertical, side-vertical),
#   then bars of light shoot out forward, back, left, right and up, and embers burst
fx = arc(1, RIGHT, *plane_arc(X, Z, 0, 360), 3.0, 0, ticks=7, width=0.8)
fx += arc(6, LEFT, *plane_arc(X, Y, -20, 200), 3.0, 3, ticks=6, width=0.8)
fx += arc(11, RIGHT, *plane_arc(Z, Y, -20, 200), 3.0, 6, ticks=6, width=0.8)
slot = 16
for d in (X, (-1.0, 0.0, 0.0), Z, (0.0, 0.0, -1.0), Y):
    fx += ray(slot, LEFT, d, 4.5, 13)
    slot += 3
fx += burst(slot, 3.2, 40, 16)
fx += eq(slot + 2, "3.0*cos(0.5236*t)", str(C), "3.0*sin(0.5236*t)", 12, delay=16,
         particle="sweep_attack", orient=False)
fx += sound(slot + 3, "entity.player.attack.sweep", 1.0, 0.7)
fx += sound(slot + 4, "entity.player.attack.sweep", 1.0, 0.85, delay=3)
fx += sound(slot + 5, "entity.player.attack.sweep", 1.0, 1.0, delay=6)
fx += sound(slot + 6, "entity.player.attack.crit", 1.0, 0.8, delay=13)
fx += sound(slot + 7, "entity.generic.explode", 0.4, 1.6, delay=16)
HITS.append(("입체 십자", fx, 150, None, 6))

def build():
    out = [f"""# MagicSpells 3.5 (Spigot 1.12.2) + EffectLib
# 쌍검 (가칭) - 검 하나로 표현하는 스타일리쉬한 쌍검
#   칼날 색: 진홍 {RIGHT[0]} / {RIGHT[1]}, {LEFT[0]} / {LEFT[1]}, 심은 하양
#
# 우클릭 (엔티티에 대고 눌러도 동일): 5연속 콤보, 누를 때마다 다음 베기
#   1 정면 십자 -> 2 사선 십자 -> 3 지면 십자 -> 4 천개 십자 -> 5 입체 십자
#   타마다 십자가 놓이는 면이 바뀌다가(정면, 대각선, 바닥, 머리 위) 마지막에 3차원 십자로 완성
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
          - "&f두 자루의 검이 공간에 십자를 새기는 &c&l&o쌍검&f이다."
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

# 콤보 단계는 1틱 뒤에 올림 (DELAY 1 -> step): 우클릭 한 번을 처리하는 동안 변수가 바뀌면
# 남은 모디파이어가 다음 타까지 연달아 시전하므로, 처리가 끝난 뒤에 바꿈.
{ITEM}_hit_{i}:
    spell-class: ".MultiSpell"
    helper-spell: true
    cooldown: {GAP}                     # 타 사이 최소 간격 (OP는 무시됨)
    spells:
        - {ITEM}_hit_{i}_fx
        - {ITEM}_hit_{i}_area
        - DELAY 1
        - {ITEM}_step_{i}
{extra}    str-cast-self: ""
    str-on-cooldown: ""

{ITEM}_step_{i}:
    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
{mods}    str-cast-self: ""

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

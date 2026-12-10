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
RIGHT = ("3FA9FF", "7FD4FF")   # sky blue
LEFT = ("9B5CFF", "C9A2FF")    # violet
ITEM = "dualblade"
ITEM_TYPE = "276"              # diamond sword
ITEM_NAME = "&f&l[ &b&l:: &b&l&o쌍검 &d&l:: &f&l] &f&l&o(가칭)"
LOCK_TICKS = 100               # cooldown after the fifth hit (100 ticks = 5 s)
GAP = 0.25                     # minimum seconds between hits for non-op players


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


# ------------------------------------------------------------------ the five hits
HITS = []

# 1: twin diagonals - right blade, left blade one tick later just below and parallel
fx = blade(1, RIGHT, 1, 0, 35, 0)
fx += blade(4, LEFT, 1, 0, 35, 2, h=0.8)
fx += sound(7, "entity.player.attack.sweep", 0.8, 1.2)
fx += sound(8, "entity.player.attack.sweep", 0.6, 1.4, delay=2)
HITS.append(("쌍 사선", fx, 60, 60, 4.5))

# 2: X cross - both blades at once on opposite diagonals
fx = blade(1, RIGHT, 1, 0, 40, 0, r_out=3.0)
fx += blade(4, LEFT, -1, 0, 40, 0, r_out=3.0)
fx += eq(7, "2.2", "1.2", "0", 1, particle="sweep_attack", delay=2)
fx += sound(8, "entity.player.attack.sweep", 0.9, 1.0)
fx += sound(9, "entity.player.attack.crit", 0.6, 1.4, delay=2)
HITS.append(("X자 교차", fx, 60, 60, 4.5))

# 3: scissors - chest height right-to-left, waist height left-to-right
fx = blade(1, RIGHT, 1, 0, 0, 0, h=1.5, span=1.4)
fx += blade(4, LEFT, -1, 0, 0, 1, h=0.7, span=1.4)
fx += sound(7, "entity.player.attack.sweep", 0.8, 1.3)
fx += sound(8, "entity.player.attack.sweep", 0.6, 1.6, delay=1)
HITS.append(("가위 베기", fx, 60, 60, 4.5))

# 4: V rising - two upward slashes splayed 18 degrees apart
fx = rising(1, RIGHT, 18, 0)
fx += rising(4, LEFT, -18, 1)
fx += eq(7, "1.8", "2.2", "0", 1, particle="sweep_attack", delay=3)
fx += sound(8, "entity.player.attack.sweep", 0.9, 1.5)
fx += sound(9, "entity.player.attack.strong", 0.6, 1.2, delay=2)
HITS.append(("V자 올려베기", fx, 60, 60, 4.5))

# 5: twin spin - full turns in opposite directions, slightly tilted, then a closing ring
fx = blade(1, RIGHT, 1, 0, 10, 0, r_in=1.3, r_out=3.4, span=3.1416, n=90, ticks=4, h=1.3)
fx += blade(4, LEFT, -1, 0, -10, 1, r_in=1.3, r_out=3.4, span=3.1416, n=90, ticks=4, h=0.9)
fx += eq(7, "2.6*cos(0.5236*t)", "1.1", "2.6*sin(0.5236*t)", 12, 1, particle="sweep_attack",
         delay=3, orient=False)
fx += ring(8, 3.8, "1.1", 60, delay=5)
fx += ring(9, 3.6, "1.1", 60, color=RIGHT[1], delay=5)
fx += sound(10, "entity.player.attack.sweep", 1.0, 0.8)
fx += sound(11, "entity.player.attack.crit", 0.8, 1.0, delay=3)
fx += sound(12, "block.note.chime", 0.7, 1.6, delay=5)
HITS.append(("쌍회전 난무", fx, 150, None, 5))


def build():
    out = [f"""# MagicSpells 3.5 (Spigot 1.12.2) + EffectLib
# 쌍검 (가칭) - 검 하나로 표현하는 스타일리쉬한 쌍검
#   오른손 칼날: 하늘색 {RIGHT[0]} -> {RIGHT[1]} -> 하양 / 왼손 칼날: 보라 {LEFT[0]} -> {LEFT[1]} -> 하양
#
# 우클릭 (엔티티에 대고 눌러도 동일): 5연속 콤보, 누를 때마다 다음 베기
#   1 쌍 사선 -> 2 X자 교차 -> 3 가위 베기 -> 4 V자 올려베기 -> 5 쌍회전 난무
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
          - "&f두 자루의 검이 번갈아 춤추는 &b&l&o쌍검&f이다."
          - ""
          - "     &7&o우클릭 &7:: &b&l&o5연격 &7(5타 후 {LOCK_TICKS // 20}초 재사용 대기)"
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
    str-cast-self: "&b쌍검&f을 받았습니다."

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

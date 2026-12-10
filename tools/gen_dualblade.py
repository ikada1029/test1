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


# ------------------------------------------------------------------ cross / rotation parts
# Front plane: x = D (distance ahead), a direction alpha in the y-z plane
# (alpha 90 = vertical, 0 = horizontal, 45 / 135 = diagonals).

def cross_line(slot, palette, alpha_deg, D, h, L, delay, ticks=6, n=60, bow=0.5, width=0.16):
    """One straight cut across the front plane, drawn from one end to the other over `ticks`,
    slightly bowed toward the player and tapered at both ends. Three strands side by side:
    inner colour, middle colour, white core. Uses slots slot .. slot+2."""
    ca, sa = math.cos(math.radians(alpha_deg)), math.sin(math.radians(alpha_deg))
    s_ = f"(t/{n})"
    u = f"({L}-{2 * L}*{s_})"                     # position along the cut: +L -> -L
    pinch = f"sin(3.1416*{s_})"
    out = ""
    for k, (off, kw) in enumerate(((-width, dict(color=palette[0])), (width, dict(color=palette[1])),
                                   (0.0, dict(particle="end_rod")))):
        o = f"({off}*{pinch})"                    # sideways offset, perpendicular in the plane
        x = f"{D}-{bow}*{pinch}"
        y = f"{h}+{u}*{round(sa, 4)}+{o}*{round(ca, 4)}"
        z = f"{u}*{round(ca, 4)}-{o}*{round(sa, 4)}"
        cnt = n if kw.get("particle") != "end_rod" else n // 2
        out += eq(slot + k, x, y, z, cnt // ticks, ticks, delay=delay, **kw)
    return out


def spin_cross(slot, palette, D, h, L, alpha0, turn_deg, frames, delay, period=1, pts=10):
    """A + cross in the front plane that turns by turn_deg over `frames`: each frame draws both
    arms at the current angle, so the trail sweeps a disc. Uses slots slot .. slot+1."""
    per = 2 * pts                                  # points per arm, both directions from the centre
    tau = f"floor(t/{2 * per})"
    i = f"(t-{2 * per}*{tau})"
    arm = f"floor({i}/{per})"                      # 0 or 1 -> the two perpendicular arms
    j = f"({i}-{per}*{arm})"
    u = f"({L}*({j}-{pts})/{pts})"
    ang = f"({round(math.radians(alpha0), 4)}+{round(math.radians(turn_deg) / max(1, frames - 1), 5)}*{tau}+1.5708*{arm})"
    out = eq(slot, f"{D}", f"{h}+{u}*sin({ang})", f"{u}*cos({ang})", 2 * per, frames, period=period,
             delay=delay, color=palette[1])
    # white core only on the last frame
    tau2 = "floor(t/" + str(2 * per) + ")"
    ang2 = f"({round(math.radians(alpha0 + turn_deg), 4)}+1.5708*floor((t-{2 * per}*{tau2})/{per}))"
    j2 = f"((t-{2 * per}*{tau2})-{per}*floor((t-{2 * per}*{tau2})/{per}))"
    u2 = f"({L}*({j2}-{pts})/{pts})"
    out += eq(slot + 1, f"{D}-0.05", f"{h}+{u2}*sin({ang2})", f"{u2}*cos({ang2})", 2 * per, 1,
              delay=delay + (frames - 1) * period, particle="end_rod")
    return out


def disc(slot, palette, D, h, R, frames, delay, turns=1.5, arms=3, period=1):
    """A glowing disc spinning in the front plane: spiral arms that turn `turns` times over
    `frames`, an outer ring in the bright colour and a white rim on the last frame."""
    per_arm = 8
    per = arms * per_arm
    tau = f"floor(t/{per})"
    i = f"(t-{per}*{tau})"
    a = f"floor({i}/{per_arm})"
    j = f"({i}-{per_arm}*{a})"
    r = f"({R}*(0.15+0.85*{j}/{per_arm - 1}))"
    ang = f"(2.0944*{a}+2.2*{r}/{R}+{round(6.2832 * turns / max(1, frames - 1), 5)}*{tau})"
    out = eq(slot, f"{D}", f"{h}+{r}*sin({ang})", f"{r}*cos({ang})", per, frames, period=period,
             delay=delay, color=palette[0])
    ring_n = 24
    out += eq(slot + 1, f"{D}", f"{h}+{R}*sin(0.2618*t+0.4*floor(t/{ring_n}))",
              f"{R}*cos(0.2618*t+0.4*floor(t/{ring_n}))", ring_n, frames, period=period,
              delay=delay, color=palette[1])
    out += eq(slot + 2, f"{D}-0.05", f"{h}+{R * 1.08}*sin(0.2618*t)", f"{R * 1.08}*cos(0.2618*t)",
              24, 1, delay=delay + (frames - 1) * period, particle="end_rod")
    return out


def orbit(slot, palette, phase, frames, delay, turns=1.5, h=1.1, r_in=1.3, r_out=2.9, tilt=0.0):
    """A blade revolving around the player like a wheel spoke: each frame draws a short arc
    (0.7 rad) of three strands at the current angle; the trail paints a ring."""
    seg = 8
    per = 3 * seg
    tau = f"floor(t/{per})"
    i = f"(t-{per}*{tau})"
    st = f"floor({i}/{seg})"                       # strand 0..2
    j = f"({i}-{seg}*{st})"
    r = f"({r_in}+{round((r_out - r_in) / 2, 3)}*{st})"
    ang = f"({phase}+{round(6.2832 * turns / max(1, frames - 1), 5)}*{tau}-0.7*{j}/{seg - 1})"
    y = f"{h}+{tilt}*{r}*sin({ang})"
    return eq(slot, f"{r}*cos({ang})", y, f"{r}*sin({ang})", per, frames, delay=delay,
              color=palette[0])


def sparks(slot, D, h, n, delay, spread=1.2):
    """A few flame embers flicking around a point in front."""
    return eq(slot, f"{D}+{spread}*0.5*sin(3.7*t)", f"{h}+{spread}*0.6*cos(2.3*t)",
              f"{spread}*sin(5.1*t)", n, delay=delay, particle="flame")


# ------------------------------------------------------------------ the five hits
HITS = []

# 1: cross slash - a vertical cut, then a horizontal cut, small spinning disc where they cross
fx = cross_line(1, RIGHT, 90, 2.2, 1.3, 1.4, 0)
fx += cross_line(4, LEFT, 0, 2.2, 1.3, 1.4, 6)
fx += disc(7, RIGHT, 2.25, 1.3, 0.45, 10, 11, turns=1.2)
fx += sparks(10, 2.2, 1.3, 6, 11)
fx += sound(11, "entity.player.attack.sweep", 0.8, 0.9)
fx += sound(12, "entity.player.attack.sweep", 0.8, 1.0, delay=6)
fx += sound(13, "block.note.chime", 0.5, 0.9, delay=11)
HITS.append(("십자베기", fx, 60, 50, 4.5))

# 2: turning cross - an X, which then turns 45 degrees into a +, its trail sweeping a disc
fx = cross_line(1, RIGHT, 45, 2.3, 1.3, 1.5, 0, ticks=5)
fx += cross_line(4, LEFT, 135, 2.3, 1.3, 1.5, 0, ticks=5)
fx += spin_cross(7, RIGHT, 2.35, 1.3, 1.5, 45, 45, 10, 6)
fx += sparks(9, 2.3, 1.3, 6, 15)
fx += sound(10, "entity.player.attack.sweep", 0.9, 0.85)
fx += sound(11, "entity.player.attack.sweep", 0.6, 1.1, delay=6)
fx += sound(12, "entity.player.attack.crit", 0.5, 0.8, delay=15)
HITS.append(("회전 십자", fx, 60, 50, 4.5))

# 3: spinning disc thrust - a disc whirls in front, then a long light line pierces through it
fx = disc(1, RIGHT, 1.8, 1.3, 0.9, 16, 0, turns=2.5)
fx += eq(4, "0.6+6.4*t/48", "1.3", "0", 6, 8, delay=8, color=LEFT[1])          # the piercing line
fx += eq(5, "0.6+6.4*t/24", "1.3", "0", 3, 8, delay=8, particle="end_rod")
fx += sparks(6, 1.8, 1.3, 10, 10, spread=1.6)
fx += sound(7, "entity.player.attack.sweep", 0.7, 0.7)
fx += sound(8, "entity.player.attack.strong", 0.8, 1.2, delay=8)
HITS.append(("회전 원판 찌르기", fx, 60, 25, 7))

# 4: twin wheel - both blades revolve around the player one and a half times
fx = orbit(1, RIGHT, 0.0, 18, 0, h=1.25)
fx += orbit(2, LEFT, 3.1416, 18, 0, h=0.85)
x = "3.05*cos(0.2618*t)"
fx += eq(3, x, "1.05", "3.05*sin(0.2618*t)", 24, 1, delay=17, particle="end_rod", orient=False)
fx += eq(4, "2.4*cos(0.7854*t)", "1.05", "2.4*sin(0.7854*t)", 8, 1, delay=17,
         particle="sweep_attack", orient=False)
fx += sound(5, "entity.player.attack.sweep", 0.7, 0.8)
fx += sound(6, "entity.player.attack.sweep", 0.7, 0.9, delay=8)
fx += sound(7, "entity.player.attack.sweep", 0.9, 1.0, delay=16)
HITS.append(("쌍륜", fx, 60, None, 4.5))

# 5: great cross - a huge + carved in front, which spins like a shuriken and bursts
fx = cross_line(1, RIGHT, 90, 3.0, 1.6, 2.6, 0, ticks=7, n=84, bow=0.8, width=0.24)
fx += cross_line(4, LEFT, 0, 3.0, 1.6, 2.6, 7, ticks=7, n=84, bow=0.8, width=0.24)
fx += spin_cross(7, RIGHT, 3.05, 1.6, 2.6, 0, 180, 16, 14, pts=12)
fx += disc(9, LEFT, 3.1, 1.6, 0.9, 12, 16, turns=2.0)
fx += eq(12, "3.0", "1.6+3.0*sin(0.2618*t)", "3.0*cos(0.2618*t)", 24, 1, delay=30,
         particle="end_rod")                                                    # closing rim
fx += eq(13, "3.0", "1.6", "0", 2, 1, delay=30, particle="explosion_normal")
fx += sparks(14, 3.0, 1.6, 16, 30, spread=2.4)
fx += sound(15, "entity.player.attack.sweep", 1.0, 0.7)
fx += sound(16, "entity.player.attack.sweep", 1.0, 0.8, delay=7)
fx += sound(17, "entity.player.attack.crit", 0.8, 0.9, delay=14)
fx += sound(18, "entity.generic.explode", 0.4, 1.6, delay=30)
HITS.append(("대십자", fx, 150, 60, 6))

def build():
    out = [f"""# MagicSpells 3.5 (Spigot 1.12.2) + EffectLib
# 쌍검 (가칭) - 검 하나로 표현하는 스타일리쉬한 쌍검
#   칼날 색: 진홍 {RIGHT[0]} / {RIGHT[1]}, {LEFT[0]} / {LEFT[1]}, 심은 하양
#
# 우클릭 (엔티티에 대고 눌러도 동일): 5연속 콤보, 누를 때마다 다음 베기
#   1 십자베기 -> 2 회전 십자 -> 3 회전 원판 찌르기 -> 4 쌍륜 -> 5 대십자
#   십자베기와 회전을 중심으로 한 묵직한 연출 (한 타 0.4~0.9초)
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
          - "&f두 자루의 검이 십자를 새기며 도는 &c&l&o쌍검&f이다."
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

"""Generate MagicSpells/spells-crossblade.yml: a one-handed sword whose right-click is a
five-cut combo in plain swordsmanship (down and level cuts only). Every cut sweeps a big 3D arc
from behind the shoulder, through the front, to the opposite low side; the long-lived white
edge of each cut lingers, so consecutive cuts overlap into crosses:
  1 diagonal (right-high to left-low)  2 opposite diagonal  -> X
  3 level cut (right to left)          4 vertical down-cut  -> +
  5 cross flurry: level, vertical, both diagonals in quick succession -> an eight-point star
The cooldown starts only after the fifth cut. Combo state lives in player variables, stepped
one tick after each cut, so it also applies to ops and only one cut fires per click.

EffectLib orient axes: x = forward, y = up, z = side (+z = right).
Usage: python3 tools/gen_crossblade.py MagicSpells/spells-crossblade.yml
"""
import math
import sys

PALETTE = ("B3121F", "FF5A4A")          # deep red inside -> red; the edge is white end_rod
ITEM = "crossblade"
ITEM_TYPE = "276"                       # diamond sword
ITEM_NAME = "&f&l[ &4&l:: &c&l&o십자검 &4&l:: &f&l] &f&l&o(가칭)"
LOCK_TICKS = 100                        # cooldown after the fifth cut (5 s)
GAP = 0.4                               # minimum seconds between cuts for non-op players
C = 1.25                                # height of the body centre the blade swings around
R = 2.6                                 # blade reach
X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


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


def tilt(deg, side=1):
    """Unit vector up-and-to-the-side at `deg` above horizontal (side +1 = right, -1 = left)."""
    r = math.radians(deg)
    return (0.0, math.sin(r), side * math.cos(r))


class Cut:
    """One sword cut: an arc in the plane spanned by forward (X) and e2, from angle a0 to a1
    (angle 0 = straight ahead, 90 = along e2). It passes straight ahead at angle 0."""

    def __init__(self, e2, a0, a1, ticks, width=0.6, h=C, r=R):
        self.e2, self.a0, self.a1, self.ticks, self.width, self.h, self.r = e2, a0, a1, ticks, width, h, r

    def _pt(self, rad, ang):
        e1, e2 = X, self.e2
        return (f"{rad}*({e1[0]}*cos({ang})+{round(e2[0], 4)}*sin({ang}))",
                f"{self.h}+{rad}*({e1[1]}*cos({ang})+{round(e2[1], 4)}*sin({ang}))",
                f"{rad}*({e1[2]}*cos({ang})+{round(e2[2], 4)}*sin({ang}))")

    def draw(self, slot, delay):
        """Thick tapered crescent: two deep-red strands, a red strand and a white edge that
        lingers (end_rod), embers off the edge, and a sweep flash as the blade passes the front.
        Uses slots slot .. slot+5."""
        n = self.ticks * 15
        a0, a1 = math.radians(self.a0), math.radians(self.a1)
        out = ""
        for k, (fr, kw, every) in enumerate(((-1.0, dict(color=PALETTE[0]), 1),
                                            (-0.45, dict(color=PALETTE[0]), 1),
                                            (0.1, dict(color=PALETTE[1]), 1),
                                            (0.55, dict(particle="end_rod"), 2))):
            s_ = f"(t*{every}/{n})"
            ang = f"({round(a0, 4)}+{round(a1 - a0, 4)}*{s_})"
            rad = f"({self.r}+{round(fr * self.width, 3)}*sin(3.1416*{s_}))"
            x, y, z = self._pt(rad, ang)
            out += eq(slot + k, x, y, z, 15 // every, self.ticks, delay=delay, **kw)
        s_ = f"(t*5/{n})"
        ang = f"({round(a0, 4)}+{round(a1 - a0, 4)}*{s_})"
        x, y, z = self._pt(f"({self.r}+{round(0.7 * self.width, 3)}+0.3*sin(7.3*t))", ang)
        out += eq(slot + 4, x, y, z, 3, self.ticks, delay=delay + 1, particle="flame")
        front = delay + round(self.ticks * (self.a0 / (self.a0 - self.a1)))
        out += eq(slot + 5, f"{round(self.r * 0.9, 2)}", f"{self.h}", "0", 1, delay=front,
                  particle="sweep_attack")
        return out, front


def star(slot, delay, h=C, d=2.5, L=1.3):
    """An eight-point flash (a cross plus an X) in the front plane where the cuts crossed."""
    out = ""
    for k, deg in enumerate((0, 45, 90, 135)):
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        u = f"({L}*(t-10)/10)"
        out += eq(slot + k, f"{d}", f"{h}+{u}*{round(s, 4)}", f"{u}*{round(c, 4)}", 21,
                  delay=delay, particle="end_rod")
    out += eq(slot + 4, f"{d}+0.4*sin(3.7*t)", f"{h}+0.9*cos(2.3*t)", "0.9*sin(5.1*t)", 14,
              delay=delay, particle="flame")
    return out


# ------------------------------------------------------------------ the five cuts
HITS = []

# 1 diagonal down-cut: from over the right shoulder down through the front to the lower left
fx, front = Cut(tilt(40, 1), 150, -40, 5).draw(1, 0)
fx += sound(7, "entity.player.attack.sweep", 0.9, 0.9, delay=front)
HITS.append(("대각 내려베기", fx, 60, 70, 4.5))

# 2 opposite diagonal: from over the left shoulder to the lower right (crosses cut 1 as an X)
fx, front = Cut(tilt(40, -1), 150, -40, 5).draw(1, 0)
fx += sound(7, "entity.player.attack.sweep", 0.9, 1.0, delay=front)
HITS.append(("역대각 내려베기", fx, 60, 70, 4.5))

# 3 level cut: from behind the right side, across the chest, to behind the left side
fx, front = Cut(Z, 110, -110, 5, h=1.35).draw(1, 0)
fx += sound(7, "entity.player.attack.sweep", 0.9, 1.1, delay=front)
HITS.append(("수평 베기", fx, 60, 70, 4.5))

# 4 vertical down-cut: from behind over the head straight down the front (crosses cut 3 as a +)
fx, front = Cut(Y, 150, -25, 5).draw(1, 0)
fx += sound(7, "entity.player.attack.sweep", 1.0, 0.8, delay=front)
fx += sound(8, "entity.player.attack.strong", 0.7, 1.0, delay=front)
HITS.append(("세로 내려베기", fx, 60, 70, 4.5))

# 5 cross flurry: level, vertical, then both diagonals, three ticks each, then an eight-point star
fx = ""
slot = 1
t = 0
for cut in (Cut(Z, -110, 110, 3, width=0.75, h=1.35),          # level, left to right this time
            Cut(Y, 150, -25, 3, width=0.75),
            Cut(tilt(40, 1), 150, -40, 3, width=0.75),
            Cut(tilt(40, -1), 150, -40, 3, width=0.75)):
    part, front = cut.draw(slot, t)
    fx += part
    fx += sound(slot + 6, "entity.player.attack.sweep", 1.0, round(0.9 + 0.08 * (slot // 7), 2),
                delay=front)
    slot += 7
    t += 3
fx += star(slot, t + 1)
fx += sound(slot + 5, "entity.player.attack.crit", 1.0, 0.8, delay=t + 1)
fx += sound(slot + 6, "block.note.chime", 0.6, 1.5, delay=t + 1)
HITS.append(("십자 연격", fx, 150, 80, 5))


def build():
    out = [f"""# MagicSpells 3.5 (Spigot 1.12.2) + EffectLib
# 십자검 (가칭) - 한 손 검. 큰 3차원 궤적의 베기가 겹쳐 십자를 이루는 검술.
#   칼날 색: 진홍 {PALETTE[0]} -> {PALETTE[1]} -> 하얀 날 끝(잔상이 2~3초 남아 다음 베기와 겹침)
#
# 우클릭 (엔티티에 대고 눌러도 동일): 5연속 콤보, 누를 때마다 다음 베기
#   1 대각 내려베기 -> 2 역대각 내려베기 (X) -> 3 수평 베기 -> 4 세로 내려베기 (+) -> 5 십자 연격 (米)
#   모든 베기는 어깨 뒤에서 몸 앞을 지나 반대편 아래로 크게 휘감음. 위로 올려베는 동작은 없음.
#   5타 후 {LOCK_TICKS // 20}초 잠김 (쿨타임). 1~4타 사이에는 쿨타임 없음.
#   콤보/잠금은 플레이어 변수 + 1틱 뒤 갱신 -> OP 에게도 적용, 한 번 클릭에 한 타만.
#
# 가르칠 필요 없음 (입력 스펠은 always-granted, 나머지는 helper-spell). /c reload 만 하면 됨.
# 검 받기(OP 또는 가르친 사람만): /c cast {ITEM}_give
#
# 이 파일은 tools/gen_crossblade.py 로 생성됨 (색, 이름, 잠금 시간은 스크립트 맨 위에서 변경)

predefined-items:
    {ITEM}:
        type: "{ITEM_TYPE}"
        name: "{ITEM_NAME}"
        lore:
          - "&f베는 자리마다 붉은 십자가 남는 &c&l&o십자검&f이다."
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
    str-cast-self: "&c십자검&f을 받았습니다."

# ===============================================================
# 입력 처리
# ===============================================================

# 우클릭: 잠겨 있으면 무시, 아니면 콤보 단계에 맞는 베기 (내림차순으로 검사)
{ITEM}_rm:
    spell-class: ".MultiSpell"
    always-granted: true
    right-click-cast-item: {ITEM}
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
        out.append(f"""
# ===============================================================
# {i}타 - {label}
# ===============================================================

# 콤보 단계는 1틱 뒤에 올림 (DELAY 1 -> step): 우클릭 한 번을 처리하는 동안 변수가 바뀌지 않게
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
    cone: {cone}                        # 정면 기준 좌우 {cone}도
    max-targets: 50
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

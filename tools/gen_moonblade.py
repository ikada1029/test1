"""Generate MagicSpells/spells-moonblade.yml: the moon sword (MagicSpells 3.5 + EffectLib, 1.12.2).

F cycles the moon phase: crescent (초승) -> half (반월) -> full (만월) -> new (삭) -> crescent.
Each phase changes every input:
  left = basic attack (five-cut combo, resets after 1.5 s idle), right = strong basic attack,
  sneak + left = skill, sneak + right = ultimate, double sneak = utility.
Full moon is pure white; the less lit the phase, the more blue supports from underneath.

Phases are added one at a time; a phase not built yet answers with an action-bar note.
Built so far: crescent.

State lives in player variables (cooldowns included) so ops are bound too (ops hold
magicspells.nocooldown, which makes real cooldowns read as expired). Variables that a click
reads are changed one tick later, so one click never chains into several spells.
Usage: python3 tools/gen_moonblade.py MagicSpells/spells-moonblade.yml
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moonfx import (BLUE, K, Slots, X, Y, Z, crescent, eq, half_moon, moon_icon, phase_wash,  # noqa: E402
                    sound, spiral_flight, tilt)

I = "moonblade"
ITEM_TYPE = "276"                                  # diamond sword
ITEM_NAME = "&f&l[ &b&l:: &f&l&o월광검 &b&l:: &f&l] &7&o(가칭)"
PHASES = ["crescent", "half", "full", "new"]
PHASE_KO = {"crescent": "초승", "half": "반월", "full": "만월", "new": "삭"}
PHASE_TAG = {"crescent": "c", "half": "h", "full": "f", "new": "n"}
PHASE_BAR = {"crescent": "&9&l☾ &b&l초승 &7- 참격", "half": "&b&l◐ &f&l반월 &7- 베기",
             "full": "&f&l○ &f&l만월 &7- 대검", "new": "&1&l● &9&l삭 &7- 기동"}
BUILT = {"crescent"}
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


def area(name, dmg, radius, cone=None, vradius=3):
    cn = f"    cone: {cone}\n" if cone else ""
    return spell(name, f"""    spell-class: ".targeted.AreaEffectSpell"
    helper-spell: true
    horizontal-radius: {radius}
    vertical-radius: {vradius}
{cn}    max-targets: 50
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


def dmg(n):
    DAMAGES.add(n)
    return n


# ======================================================================================== crescent
def crescent_phase():
    out = []
    pal = BLUE["crescent"]
    # ---- left: five crescent-shaped cuts (diag, opposite diag, level, vertical, wide level + wave)
    cuts = [(tilt(40, 1), 140, -35, 2.4), (tilt(40, -1), 140, -35, 2.4), (Z, 110, -110, 2.5), (Y, 150, -25, 2.4),
            (Z, -120, 120, 2.7)]
    for k, (v, a0, a1, r) in enumerate(cuts, 1):
        sl = Slots()
        fx = half_moon(sl, 0, (0.0, 1.25, 0.0), X, v, r=r, a0=a0, a1=a1, ticks=3, thick=0.6 if k < 5 else 0.75,
                       chord=False, pal=pal, tip_pow=1.5)
        fx += sound(sl(), "entity.player.attack.sweep", 0.7, round(1.4 + 0.08 * k, 2))
        if k == 5:
            fx += crescent(sl, 2, D0=1.5, speed=1.4, frames=4, Rw=1.3, thick=0.4, roll=0, per=10)
            fx += sound(sl(), "entity.player.attack.sweep", 0.6, 1.9, delay=2)
        out.append(fx_spell(f"{I}_c_l{k}_fx", fx))
        out.append(area(f"{I}_c_l{k}_area", dmg(40 if k < 5 else 70), 3.5 if k < 5 else 6, cone=70 if k < 5 else 30))
    out.append(combo("c", "초승 좌클릭: 초승달 베기 5연격"))

    # ---- right: one big crescent piercing 14 blocks, leaving a thin moonlit trail
    sl = Slots()
    fx = crescent(sl, 0, D0=1.0, speed=1.7, frames=8, Rw=2.3, thick=0.7, roll=0, per=12)
    fx += eq(sl(), "1.0+13*t/40", "1.3+0.05*sin(5*t)", "0", 10, 4, period=2, delay=2, particle="end_rod")
    fx += eq(sl(), "14.5+0.6*sin(3*t)", "1.3+0.6*cos(4*t)", "0.8*sin(5*t)", 12, delay=8, particle="crit_magic")
    fx += eq(sl(), "14.5", "1.3", "0", 16, delay=8, particle="fireworks_spark")
    fx += sound(sl(), "entity.player.attack.sweep", 1.0, 1.3)
    fx += sound(sl(), "block.note.chime", 0.6, 1.8, delay=8)
    out.append(fx_spell(f"{I}_c_r_fx", fx))
    out.append(area(f"{I}_c_r_area", dmg(90), 14, cone=8))
    out.append(skill(f"{I}_c_r", "r", [f"{I}_c_r_fx", f"{I}_c_r_area"], "초승 우클릭: 관통하는 큰 초승달"))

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
    out.append(area(f"{I}_c_sl_area", dmg(50), 8))
    out.append(skill(f"{I}_c_sl", "sl", [f"{I}_c_sl_fx", "DELAY 6", f"{I}_c_sl_area", "DELAY 8", f"{I}_c_sl_area",
                                          "DELAY 8", f"{I}_c_sl_area"], "초승 쉬프트+좌클릭: 월선 - 초승달로 그리는 나선"))

    # ---- sneak + right (ultimate): 월하참 - a sky crescent rains crescent blades on the area ahead
    sl = Slots()
    cx, r_area, sky = 10.0, 5.0, 9.0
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
    fx += eq(sl(), f"{cx}+(1+1.0*floor(t/40))*cos(0.157*t)", "0.15", "(1+1.0*floor(t/40))*sin(0.157*t)", 40, 6,
             delay=42, color=pal[1])
    fx += eq(sl(), f"{cx}+3*sin(2.39996*t)", "0.5+2.0*abs(cos(1.7*t))", "3*cos(2.39996*t)", 40, delay=42,
             particle="fireworks_spark")
    fx += sound(sl(), "entity.lightning.impact", 0.7, 1.6, delay=42)
    fx += sound(sl(), "entity.generic.explode", 0.7, 1.3, delay=42)
    out.append(fx_spell(f"{I}_c_sr_fx", fx))
    # damage: the area ahead (5 - 15 blocks) is approximated by a narrow 30-degree cone of radius 15
    out.append(area(f"{I}_c_sr_rain", dmg(60), 15, cone=30, vradius=4))
    out.append(area(f"{I}_c_sr_fall", dmg(150), 15, cone=30, vradius=4))
    out.append(skill(f"{I}_c_sr", "sr", [f"{I}_c_sr_fx", "DELAY 20", f"{I}_c_sr_rain", "DELAY 8", f"{I}_c_sr_rain",
                                          "DELAY 8", f"{I}_c_sr_rain", "DELAY 6", f"{I}_c_sr_fall"],
                     "초승 쉬프트+우클릭 (궁극): 월하참 - 하늘의 초승달에서 초승달 칼날이 쏟아짐"))

    # ---- double sneak: step back, then a crescent wave from where you land (about 3 back)
    sl = Slots()
    fx = eq(sl(), "-0.3*t/6", "0.2+0.3*sin(t)", "0.4*sin(2*t)", 6, 4, delay=0, color=pal[0])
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
    out.append(area(f"{I}_c_ss_area", dmg(60), 9, cone=15))
    out.append(skill(f"{I}_c_ss", "ss", [f"{I}_c_ss_fx", f"{I}_c_ss_leap", "DELAY 5", f"{I}_c_ss_area"],
                     "초승 쉬프트 두 번: 뒤로 물러나며 초승달 검기"))
    return out


# ============================================================================================ shared
def combo(tag, title):
    """Five-hit basic combo for one phase: dispatcher (descending checks) + per-hit spells. The
    step variable and idle timer are changed one tick after the hit."""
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
        out.append(spell(f"{I}_{tag}_l{k}", f"""    spell-class: ".MultiSpell"
    helper-spell: true
    cooldown: {GAP}
    spells:
        - {I}_{tag}_l{k}_fx
        - {I}_{tag}_l{k}_area
        - DELAY 1
        - {I}_{tag}_l{k}_step
    str-cast-self: ""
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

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
from moonfx import STAR_BEATS, STAR_STEPS, danwol_art, sweep_field, shadow_star, ultimate, BLUE, K, Slots, Stroke, basic, eq, moon_icon, sound

I = "moonblade"
ITEM_TYPE = "276"                                  # diamond sword
ITEM_NAME = "&f&l단월검"
PHASES = ["crescent", "half", "full", "new"]
PHASE_KO = {"crescent": "초승", "half": "반월", "full": "만월", "new": "삭"}
PHASE_TAG = {"crescent": "c", "half": "h", "full": "f", "new": "n"}
PHASE_BAR = {"crescent": "&9&l☾ &b&l초승 &7- 참격", "half": "&b&l◐ &f&l반월 &7- 베기",
             "full": "&f&l○ &f&l만월 &7- 대검", "new": "&1&l● &9&l삭 &7- 기동"}
BUILT = {"crescent", "half", "full", "new"}
TICK = 5                                           # the bookkeeping passive runs every 5 ticks
IDLE = 6                                           # combo resets after 6 * 5 ticks = 1.5 s idle
CD = {'d_r':2,'d_sl':5,'d_sr':15,'d_ss':4,"r":1, "sl":8, "sr":30, "ss":6}  # seconds; step 0.25


def spell(name, body, comment=""):
    c = "".join(f"# {line}\n" for line in comment.splitlines()) if comment else ""
    return f"{c}{name}:\n{body}\n"


def fx_spell(name, fx):
    return spell(name, f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    str-cast-self: ""
    effects:
{fx}""")


def area(name, dmg, radius, cone=None, vradius=3, rmin=0.0, extra=()):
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
{"".join(f"        - {e}{chr(10)}" for e in extra)}    str-cast-self: \"\"""")


def skill(name, cd_key, steps, comment=""):
    """A cooldown-gated MultiSpell: denied while its cooldown variable is above 0, sets it on cast."""
    lines = "".join(f"        - {s}\n" for s in steps)
    return spell(name, f"""    spell-class: ".MultiSpell"
    helper-spell: true
    modifiers:
        - variablemorethan {I}_cd_{cd_key}:0 denied
    str-modifier-failed: "&7[단월검] 재사용 대기 중"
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
        # Suppress the recursive damage event only during the synchronous damage call.
        if any(x in name for x in ("_area","_pre","_hit","_strike")):
            out.append(I+"_busy_clear(mode=full)")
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


# Character-specific attacks. Times are absolute ticks from the accepted input.
TITLES={
 'c':('잔월','비월','쌍월회귀','월우','퇴월'),
 'h':('윤무','반월횡단','역류','천지양단','수월'),
 'f':('중천','진각','월추','낙월','월륜'),
 'n':('잔흔','일섬','삼연영','무월','그림자 걸음')}

def damage_zone(name,tag,amount,r,angle=None,inner=0,push=None):
    trial = {'c_r_route_hit6':0,'c_r_route_hit8':0,'h_sl_route_hit14':1,'f_l5_area':2,'n_r_route_hit1':3}.get(name[len(I)+1:])
    if trial is not None:
        return area(name,amount,r,cone=angle,vradius=5 if r>7 else 3,rmin=inner).replace(
            f'{I}_damage_{amount}',f'{I}_trial_hit{trial}(mode=full)')
    DAMAGES.add(amount)
    return area(name,amount,r,cone=angle,vradius=8 if "_sr_" in name else 5 if r>7 else 3,rmin=inner,
                extra=(I+'_'+push,) if push else ())

def personal_hit(name,tag,amount,rng=4):
    return strike(name,amount,rng)

def timed(name,events):
    mods=""
    lines="\n".join(f"        - {key}" for key in seq(events))
    return spell(name,f'''    spell-class: ".MultiSpell"
    helper-spell: true
{mods}    spells:
{lines}
    str-modifier-failed: ""
    str-cast-self: ""''')

def ability(tag,key):
    base=f'{I}_{tag}_{key}'
    root=base+'_route'
    out=[]
    events=[]
    def fx(t,s,part='fx'):
        out.append(fx_spell(root+'_'+part,s.fx))
        events.append((t,root+'_'+part))
    def hit(t,value,r,angle=None,inner=0,push=None):
        nm=root+'_hit'+str(t)
        out.append(damage_zone(nm,tag,value,r,angle,inner,push))
        events.append((t,nm))
    def aux(t,name):
        events.append((t,I+'_'+name))
    def move(t,vel,up,rot=0):
        nm=root+'_move'
        out.append(leap(nm,vel,up,rot))
        events.append((t,nm))
    s=Stroke(tag)
    if key in ('sl','sr') or (key=='ss' and tag in 'cn'):
        aux(0,'blade_proc(mode=full)')
    if tag=='c':
        if key=='r':
            # Traveling hit bands, each receiver normally lies in one band only.
            end=8
            s.cut(0,2.35,32,125,3,.46)
            s.bolt(1,1.5,end,wide=2.1,roll=.8,ticks=end)
            hit(3,86,3.45,39)
            hit(6,86,6.45,22,3.45)
            hit(end,86,end,16,6.45)
        elif key=='sl':
            end=9
            s.cut(0,2.4,12,145,3)
            for side in [-1,1]:
                s.bolt(2,1.5,end,1.35,side*1.1,1.5,side*.8,7)
                s.path(9,152,8,2,f'{end}-({end}-1)*@','1.1+0.6*sin(3.14159*@)',
                       f'({side})*(1.1+1.8*sin(3.14159*@))*(1-@)')
            s.cut(16,3,-12,156,3,.45,rev=True)
            hit(7,76,end,30)
            hit(18,84,end,28)
            s.snd(18,'crit',1.4)
        elif key=='sr':
            ultimate(s,tag,hit,aux)
        else:
            s.bolt(0,1,6,wide=1.55,ticks=4)
            hit(3,64,6.5,28)
            move(4,8,3,180)
    elif tag=='h':
        if key=='r':
            r=4.1
            s.cut(2,r,5,204,5,.5)
            hit(5,95,r,103,push='knock')
            s.spark(5,3.7)
        elif key=='sl':
            r=4.25
            s.cut(0,r,14,203,5,.45)
            hit(3,68,r,103)
            half=math.radians(101.5)
            s.path(5,45,6,1,f'{r}*cos({half:.5f}+0.15*sin(3.14159*@))',
                   f'1.25-0.2*@-{r}*0.242*sin({half:.5f})*cos(3.14159*@)',
                   f'-{r}*0.97*sin({half:.5f}+0.15*sin(3.14159*@))')
            s.cut(11,r,-14,358,6,.56,1.05,True)
            s.snd(14,'crit',1.2)
            hit(14,89,r)
        elif key=='sr':
            ultimate(s,tag,hit,aux)
        else:
            s.path(0,54,3,2,1.05,'1.1+1.08*sin(3.14159*@)','1.08*cos(3.14159*@)')
            s.line(2,(1.05,1.1,-1.08),(1.05,1.1,1.08),1)
            s.snd(0,'item.armor.equip_iron',1.35)
            aux(0,'parry_on')
            aux(16,'parry_off')
    elif tag=='f':
        if key=='r':
            s.gather(0,1,2,.95,5)
            s.cut(5,4.25,4,238,6,1)
            s.quake(8,2.6,2.2)
            hit(8,112,4.7,120,push='knock_big')
        elif key=='sl':
            s.gather(0,.3,1.2,1,3)
            move(2,7,8)
            # Light carried by the blade throughout the ascent and descent.
            # Each local strip runs from the current blade tip to its preceding position.
            # The height model matches the preview's 20-tick leap, not a terrain trace.
            for tick in range(4,19,2):
                trail=Stroke(tag)
                u=round((tick-2)/20,3)
                dy=f'({round(2.4*u-1.2,4)})*@-0.12*@^2'
                trail.path(0,17,1,2,'0.1-0.67*@',f'1.25+{dy}',0.42)
                trail.path(0,12,1,0,'0.1-0.67*@',f'1.15+{dy}',0.46)
                trail.spark(0,.1,1.25,.42,4)
                fx(tick,trail,'air'+str(tick))
            land=Stroke(tag)
            land.cut(0,2.2,90,161,4,.86)
            land.quake(4,0,5.25)
            fx(18,land,'land')
            hit(22,142,5.5)
        elif key=='sr':
            ultimate(s,tag,hit,aux)
        else:
            s.seal(0,-.45,1.65,1.18)
            aux(0,'f_ss_resist')
    else:
        if key=='r':
            # One wide snapshot before displacement: no second damage on overlap.
            hit(1,92,6.5,68)
            move(1,8,1)
            for j in (-1,1):
                s.line(0,(0,1,j*.46),(6.4,1.18,0),1,2,88)
                s.line(1,(.25,.8,0),(4.6,1.28,j*2.1),0,3,64)
            s.edge(0,2.15,length=4.5,slope=-.29)
            s.line(0,(.2,1.25,0),(6.5,1.14,0),2,2,103)
            s.snd(1,'crit',1.6)
            fin=Stroke(tag)
            fin.edge(0,1.8,slope=-.35)
            fin.edge(1,1.9,slope=.35)
            fx(5,fin,'end')
        elif key=='sl':
            for i,side in enumerate(('back','right','left')):
                t=1+i*10
                aux(t,'n_step_'+side+'(mode=full)')
                flash=Stroke(tag)
                flash.edge(0,1.2,length=3.5,slope=[.55,-.55,.02][i],reverse=i==1)
                flash.spark(1,1.2)
                if i<2:
                    flash.path(3,40,6,1,'1.2+0.8*sin(3.14159*@)','1.25+0.5*sin(6.28318*@)',f'({1 if i==0 else -1})*1.55*@')
                fx(t+1,flash,'cut'+str(i))
                nm=root+'_strike'+str(i)
                val=[44,44,82][i]
                out.append(personal_hit(nm,tag,val,3.8))
                events.append((t+2,nm+'(mode=full)'))
            s.gather(0,.4,1,.55,2)
        elif key=='sr':
            ultimate(s,tag,hit,aux)
        else:
            move(0,8,3,180)
            aux(0,'n_ss_guard')
            s.edge(0,1.2,slope=.18)
            aux(7,'n_step_back(mode=full)')
            flash=Stroke(tag)
            flash.edge(0,1.25,slope=-.35)
            fx(8,flash,'end')
            out.append(personal_hit(root+'_hit',tag,82))
            events.append((9,root+'_hit(mode=full)'))
    fx(0,s)
    entry=I+'_n_star_start' if base==I+'_n_sr' else root
    out.append(skill(base,key,[entry+'(mode=full)'],TITLES[tag][('l','r','sl','sr','ss').index(key)]))
    out.append(timed(root,events))
    if tag=='h' and key=='sl':
        out.append(damage_zone(I+'_free_reflux_hit',tag,89,4.25))
        out.append(timed(I+'_free_reflux',[(t,I+'_free_reflux_hit' if key2==root+'_hit14' else key2) for t,key2 in events]))
    return out


def phase(tag):
    out=[]
    hits={}
    for k in range(1,6):
        root=f"{I}_{tag}_l{k}"
        dmg,r,cone={'c':(40,3.3,68),'h':(45,3.6,90),'f':(60,4,90),'n':(35,3,69)}[tag]
        if k==5:
            dmg,r,cone={'c':(70,4.3,48),'h':(50,4,100),'f':(110,5.5,None),'n':(60,3.4,78)}[tag]
        fx,t=basic(tag,k,round(r-.47,2) if tag!='f' or k!=5 else 3.65)
        out.append(fx_spell(root+'_fx',fx))
        out.append(link_area(root+'_area',dmg,r,cone))
        hits[k]=[(t,root+'_area')]
        if k==5 and tag=='h':
            out.append(link_area(root+'_pre',35,r,cone))
            hits[k]=[(t,root+'_pre'),(t+10,root+'_area')]
    combo_text=combo(tag,TITLES[tag][0],hits)
    out.append(combo_text)
    for key in ('r','sl','sr','ss'):
        out.extend(ability(tag,key))
    return out

def support():
    out=[potion(I+'_f_ss_resist',11,1,100),potion(I+'_n_ss_guard',11,2,10),
         potion(I+'_n_sr_vanish',14,0,23),shadowstep(I+'_n_step_back',(-1.2,0)),
         shadowstep(I+'_n_step_right',(0,1.4),yaw=-90),shadowstep(I+'_n_step_left',(0,-1.4),yaw=90)]
    for key,val in [('on',1),('off',0)]:
        out.append(spell(I+'_parry_'+key,f'''    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_parry ={val}
    str-cast-self: ""'''))
    s=Stroke('h')
    s.cut(0,2,24,165,3,.52)
    s.spark(1,1.1,n=20)
    s.snd(0,'block.anvil.land',1.8)
    out.append(fx_spell(I+'_parry_fx',s.fx))
    out.append(spell(I+'_parry_counter',f'''    spell-class: ".targeted.PainSpell"
    helper-spell: true
    damage: 120
    target-players: true
    variable-mods-cast:
        - {I}_busy =1
    str-cast-self: ""'''))
    out.append(spell(I+'_parry',f'''    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - takedamage entity_attack,projectile
    cancel-default-action: true
    modifiers:
        - holdingprecise {I} required
        - variableequals {I}_parry:1 required
    spells:
        - {I}_blade_proc(mode=full)
        - {I}_parry_fx
        - {I}_parry_counter
        - {I}_busy_clear(mode=full)
        - {I}_parry_off
    str-modifier-failed: ""'''))
    return out


TRIALS = ['trial0','trial1','trial2','trial3']
CLOCKS = {**dict.fromkeys(TRIALS,3),'echo':5,'blade':30,'dan':30.25,'casting':5}


def link_area(name, damage, radius, cone):
    return damage_zone(name,name.split('_')[-3],damage,radius,cone)


def link_rules():
    out = []
    for j,value in enumerate([86,89,110,92]):
        out.append(spell(f'{I}_trial_hit{j}',f"""    spell-class: ".targeted.PainSpell"
    helper-spell: true
    damage: {value}
    target-players: true
    variable-mods-cast:
        - {I}_trial{j} =3
    str-cast-self: ''"""))
    for name in [*CLOCKS,'wait']:
        out.append(spell(f"{I}_{name}_dec", f'''    spell-class: ".instant.DummySpell"
    helper-spell: true
    modifiers:
        - variablemorethan {I}_{name}:0 required
    variable-mods-cast:
        - {I}_{name} -{1 if name=="wait" else 0.25}
    str-modifier-failed: ""
    str-cast-self: ""'''))
    # Only a successful first acquisition calls the corresponding bonus.
    for phase,idx,counter,duration,title in [
            ('crescent',4,'echo',5,'월영 · 5초간 삭 평타 추가 / 공속 +50%'),
            ('half',1,'blade',30,'월흔 · 최대 30초 / 만월 전환 시 종료')]:
        reset=f"        - {I}_beat =0\n" if counter=='echo' else ''
        out.append(spell(f'{I}_prime_{phase}',f'''    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_{counter} ={duration}
{reset}    effects:
        1:
            position: caster
            effect: actionbartext
            message: "&b✦ &f{title}"
        2:
            position: caster
            effect: sound
            sound: block.note.chime
            volume: 0.6
            pitch: 1.8
    str-cast-self: ""
    str-modifier-failed: ""'''))
    out.append(spell(I+'_forget', '    spell-class: ".instant.DummySpell"\n    helper-spell: true\n    variable-mods-cast:\n'+
                     ''.join(f'        - {I}_{w} =0\n' for w in TRIALS)+'    str-cast-self: ""'))
    # One shared per-player gate for every basic attack. 10/3 and 20/3 ticks per swing.
    out.append(spell(I+'_pulse', f'''    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - ticks 1
    spells:
        - {I}_wait_dec(mode=full)
    str-cast-self: ""'''))
    for speed,base,cycle in [('light',5,(3,3,4)),('heavy',10,(6,7,7))]:
        name=I+'_pace_'+speed
        out.append(spell(name, f'''    spell-class: ".MultiSpell"
    helper-spell: true
    modifiers:
        - variablemorethan {I}_echo:0 castinstead {name}_fast
    spells:
        - {name}_base
    str-cast-self: ""
    str-modifier-failed: ""'''))
        out.append(spell(name+'_base',f'''    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_wait ={base}
    str-cast-self: ""
    str-modifier-failed: ""'''))
        out.append(spell(name+'_fast', f'''    spell-class: ".MultiSpell"
    helper-spell: true
    modifiers:
        - variableequals {I}_beat:2 castinstead {name}_2
        - variableequals {I}_beat:1 castinstead {name}_1
    spells:
        - {name}_0
    str-cast-self: ""
    str-modifier-failed: ""'''))
        for j,gap in enumerate(cycle):
            out.append(spell(f'{name}_{j}',f'''    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_beat ={(j+1)%3}
        - {I}_wait ={gap}
    str-cast-self: ""'''))
    for k in range(1,6):
        # Do not invoke the input dispatcher or advance the combo a second time.
        out.append(gated(f'{I}_echo{k}','echo',[(1,f'{I}_n_l{k}_fx'),(4 if k==5 else 2,f'{I}_n_l{k}_area')]))
    s=Stroke('c')
    s.cut(0,3.35,-27,144,3,.52,1.42,True)
    s.spark(1,3.35,1.45)
    out.append(fx_spell(I+'_blade_fx',s.fx))
    out.append(area(I+'_blade_area',40,3.9,cone=73))
    DAMAGES.add(40)
    out.append(gated(I+'_blade_proc','blade',[(1,I+'_blade_fx'),(2,I+'_blade_area')]))
    # Free casts enter the underlying moves, bypassing only the manual skill cooldowns.
    out.append(timed(I+'_prime_full',[(0,I+'_free_reflux')]))
    out.append(timed(I+'_prime_new',[(0,I+'_lock_target(mode=full)')]))
    out.append(leap(I+'_drop',0,8))
    out.append(spell(I+'_lock_target',f'''    spell-class: ".TargetedMultiSpell"
    helper-spell: true
    require-entity-target: true
    point-blank: false
    target-caster: false
    target-players: true
    target-non-players: true
    range: 14
    stop-on-fail: true
    spells:
        - {I}_n_step_back(mode=full)
        - {I}_drop_start
        - DELAY 23
        - {I}_shadow_follow(mode=full)
    str-no-target: "&7[단월검] 14블록 안의 대상을 조준하세요."
    str-cast-self: ""'''))
    # Jump vertically after acquiring the target so the forward leap cannot overshoot it.
    drop=[(0,I+'_blade_proc(mode=full)'),(0,I+'_f_sl_route_fx'),(2,I+'_drop')]
    drop += [(t,f'{I}_f_sl_route_air{t}') for t in range(4,19,2)]
    drop += [(18,I+'_f_sl_route_land'),(22,I+'_f_sl_route_hit22')]
    out.append(timed(I+'_drop_start',drop))
    out.append(timed(I+'_shadow_depart',[(0,I+'_blade_proc(mode=full)'),(0,I+'_n_ss_route_move'),
                  (0,I+'_n_ss_guard'),(0,I+'_n_ss_route_fx')]))
    out.append(spell(I+'_shadow_follow',f'''    spell-class: ".TargetedMultiSpell"
    helper-spell: true
    require-entity-target: true
    stop-on-fail: true
    target-players: true
    target-non-players: true
    range: 14
    target-modifiers:
        - healthabove 0 required
        - distancelessthan 14 required
    spells:
        - {I}_shadow_depart
        - DELAY 7
        - {I}_n_step_back(mode=full)
        - DELAY 1
        - {I}_n_ss_route_end
        - DELAY 1
        - {I}_n_ss_route_hit(mode=full)
        - {I}_busy_clear(mode=full)
    str-cast-self: ""
    str-modifier-failed: ""'''))
    return ''.join(out)


def gated(name,condition,events):
    gate=f'    modifiers:\n        - variablemorethan {I}_{condition}:0 required\n'
    return timed(name,events).replace('    spells:\n',gate+'    spells:\n',1)


def swing(tag,k,hits):
    name=f'{I}_{tag}_l{k}'
    pace='heavy' if tag=='f' else 'light'
    ev=[(0,f'{I}_pace_{pace}(mode=full)'),(0,name+'_fx'),(0,f'{I}_echo{k}(mode=full)'),
        (0,I+'_blade_proc(mode=full)'),(1,name+'_step')]+hits
    return timed(name,ev).replace('    spells:\n',f'    modifiers:\n        - variableequals {I}_wait:0 required\n    spells:\n',1)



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
        out.append(swing(tag,k,hits[k]))
        out.append(spell(f"{I}_{tag}_l{k}_step", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_combo ={nxt}
        - {I}_idle ={IDLE}
    str-cast-self: \"\""""))
    return "".join(out)


def dispatch(name, kind, default_full=True, extra_first="", comment=""):
    """Route an input to the current phase's spell (phase 0 crescent is the default)."""
    lines = f'        - variablemorethan {I}_casting:0 denied\n' + extra_first
    lines+=f'        - variablemorethan {I}_dan:0 castinstead {I}_d_{kind}\n        - variablemorethan {I}_dan:0 denied\n'
    for p, ph in enumerate(PHASES):
        if p == 0:
            continue
        target = f"{I}_{PHASE_TAG[ph]}_{kind}" if ph in BUILT else f"{I}_wip"
        lines += f"        - variableequals {I}_phase:{p} castinstead {target}\n"
    first = f"{I}_{PHASE_TAG['crescent']}_{kind}"
    return lines, first


def dan_rules(target,guarded,assign):
    out=[]
    d=I+'_d_'
    root=I+'_eclipse'
    for name,fx in danwol_art().items():
        out.append(fx_spell(d+name+'_fx',fx))
    def state(name,updates,msg,pitch):
        body=assign(d+name,''.join(f'        - {I}_{key} ={value}\n' for key,value in updates.items()))
        out.append(body+f'''    effects:
        1:
            position: caster
            effect: actionbartext
            message: "{msg}"
'''+sound(2,'block.note.chime',.85,pitch))
    clean=dict(combo=0,armed=0,idle=0,wait=0,echo=0,blade=0,parry=0,**dict.fromkeys(TRIALS,0))
    state('enter',dict(clean,casting=0,dan=30.25),'&b✦ &f&l단월 &7· &b30초',1.9)
    state('exit',dict(clean,casting=0,dan=0),'&7단월 종료 &f· 이전 위상 복귀',.7)
    # enter/exit are scheduled exactly 600 ticks apart. A quarter-second margin on
    # the watchdog prevents the 5-tick housekeeping task from expiring the form early.
    out.append(timed(d+'cycle',[(56,d+'enter'),(656,d+'exit')]))
    out.append(guarded(fx_spell(d+'locked','''        1:
            position: caster
            effect: actionbartext
            message: "&b단월 &7· 위상 전환 불가"
''').replace('    effects:', '    str-modifier-failed: ""\n    effects:'),f'        - variablemorethan {I}_dan:0 required\n'))
    def hit(name,t,damage,r,cone=None,anchor=False):
        DAMAGES.add(damage)
        key=d+name+'_pulse'+str(t)
        body=area(key,damage,r,cone,vradius=min(6,r))
        if anchor:
            body=body.replace('point-blank: true','point-blank: false').replace(f'    entity-target-modifiers:\n        - distancelessthan {r} required\n','')
        out.append(body)
        return [(t,root+'_begin'),(t,key),(t,root+'_end')]
    def allowed(key):
        return f'        - variablemorethan {I}_cd_d_{key}:0 denied\n'
    def cost(key):
        key2=d+key+'_cost'
        out.append(assign(key2,f'        - {I}_cd_d_{key} ={CD["d_"+key]}\n        - {I}_armed =0\n'))
        return key2
    # One combo counter; preserve the vanilla phase while the override is active.
    chain=[
        [(1,29,3.6,76),(2,27,3.8,82)],
        [(1,38,3.8,83),(3,39,6.6,26)],
        [(4,109,5.3,91)],
        [(0,21,3.7,85),(1,23,4,82),(2,27,4.3,82)],
        [(2,47,4.5,None),(6,68,5,None),(7,41,8,23)]]
    for j,beats in enumerate(chain):
        name='l'+str(j+1)
        gap=(3,4,6,3,9)[j]
        out.append(assign(d+name+'_start',f'        - {I}_wait ={gap}\n        - {I}_combo ={(j+1)%5}\n        - {I}_idle ={IDLE}\n'))
        events=[(0,d+name+'_start'),(0,d+name+'_fx')]
        for t,val,r,cone in beats:events+=hit(name,t,val,r,cone)
        out.append(guarded(timed(d+name,events),f'        - variableequals {I}_wait:0 required\n'))
    gate=f'        - variableequals {I}_wait:0 required\n'
    gate+=''.join(f'        - variableequals {I}_combo:{k} castinstead {d}l{k+1}\n' for k in range(4,0,-1))
    out.append(guarded(timed(d+'l',[(0,d+'l1(mode=full)')]),gate))
    for k,beats in [('sl',[(2,53,5,120),(6,52,9.5,32),(11,61,5.5,None),(13,32,4,90),(22,148,7.5,105)]),
                    ('ss',[(0,42,3.75,117),(1,58,7.6,38)])]:
        events=[(0,cost(k)),(0,d+k+'_fx')]
        if k=='sl':events.append((14,d+'hammer_fx'))
        else:events.extend([(0,I+'_n_ss_guard'),(2,I+'_n_ss_route_move')])
        for t,v,r,c in beats:events+=hit(k,t,v,r,c)
        out.append(guarded(timed(d+k,events),allowed(k)))
    # The basic Danwol right click still uses a single, aimed shadowstep.
    events=[(0,cost('r')),(0,d+'r_fx'),(5,I+'_n_step_back(mode=full)'),(5,d+'cross_fx')]
    for t,v,r in [(4,42,2.6),(6,35,3),(8,36,3),(11,76,4.4)]:
        events+=hit('r',t,v,r,anchor=True)
    out.append(target(d+'r',events,'false',allowed('r')).replace('range: 14','range: 10').replace('14블록 안의 적','10블록 안의 적'))
    cost('sr')
    return ''.join(out)




def eclipse_rules():
    out=[]
    root=I+'_eclipse'
    check=''.join(f'        - variableequals {I}_seal{j}:1 required\n' for j in range(4))
    def guarded(body,mods):
        return body.replace('    helper-spell: true\n','    helper-spell: true\n    modifiers:\n'+mods,1)
    def assign(name,lines):
        return spell(name,'    spell-class: ".instant.DummySpell"\n    helper-spell: true\n    variable-mods-cast:\n'+lines+'    str-cast-self: ""')
    for j in range(4):
        gate=f'        - variablemorethan {I}_trial{j}:0 required\n        - variableequals {I}_seal{j}:0 required\n'
        out.append(assign(root+f'_add{j}',f'        - {I}_seal{j} =1\n')+f"""    effects:
        1:
            position: caster
            effect: actionbartext
            delay: 4
            message: "&b✦ 단월 &7| &f{PHASE_KO[PHASES[j]]} 월광 획득"
""")
        out.append(guarded(timed(root+f'_earn{j}',[(0,root+f'_add{j}(mode=full)'),(0,I+'_prime_'+PHASES[(j+1)%4]+'(mode=full)'),(0,root+'_ready(mode=full)')]),gate))
    glow=eq(1,'0.95*cos(t*0.31)','0.5+0.02*t','0.95*sin(t*0.31)',16,6,color='89DAFF')
    glow+=sound(2,'block.note.chime',.72,1.2)+sound(3,'block.note.chime',.72,1.8,4)
    glow+= '        4:\n            position: caster\n            effect: actionbartext\n            delay: 8\n            message: "&b✦ &f개기월식 준비 완료 &b[Shift + F]"\n'
    out.append(guarded(fx_spell(root+'_ready',glow).replace('    effects:', '    str-modifier-failed: ""\n    effects:'),check))
    out.append(assign(root+'_spend',f'        - {I}_casting =5\n'+''.join(f'        - {I}_seal{j} =0\n' for j in range(4))))
    out.append(potion(root+'_guard',11,3,56))
    out.append(timed(root+'_open',[(0,root+'_spend(mode=full)'),(0,root+'_guard'),(0,I+'_blade_proc(mode=full)'),(0,I+'_d_cycle')]))
    out.append(assign(root+'_begin',f'        - {I}_busy =1\n'))
    out.append(assign(root+'_end',f'        - {I}_busy =0\n'))
    # Each entity-bound action gets the very same target. A location spell is resolved
    # at the victim's current feet by TargetedMultiSpell, never via a new raycast.
    def target(name,events,stop,mods=''):
        lines=[]
        last=0
        for tick,key in sorted(events,key=lambda item:item[0]):
            if tick>last:lines.append('DELAY '+str(tick-last))
            lines.append(key)
            last=tick
        li=''.join('        - '+x+'\n' for x in lines)
        body=spell(name,f'''    spell-class: ".TargetedMultiSpell"
    helper-spell: true
    require-entity-target: true
    point-blank: false
    check-individual-cooldowns: false
    stop-on-fail: {stop}
    target-caster: false
    target-players: true
    target-non-players: true
    range: 14
    spells:
{li}    str-no-target: "&b단월 &7| 14블록 안의 적을 조준하세요."
    str-modifier-failed: ""
    str-cast-self: ""''')
        return guarded(body,mods) if mods else body
    # Original frame of reference stays fixed even if the player moves.
    def field(name,events,gate,fx):
        body=target(name,events,'false',gate)
        body=body.replace('require-entity-target: true','require-entity-target: false').replace('point-blank: false','point-blank: true')
        body=body.replace('    str-no-target: "&b단월 &7| 14블록 안의 적을 조준하세요."','    str-no-target: ""')
        return body+'    effects:\n'+fx
    def zone(key,rad,depth,child):
        return spell(key,f'''    spell-class: ".targeted.AreaEffectSpell"
    helper-spell: true
    point-blank: false
    horizontal-radius: {rad}
    vertical-radius: {depth}
    max-targets: 50
    target-caster: false
    target-players: true
    target-non-players: true
    target-invisible-players: false
    fail-if-no-targets: false
    spells:
        - {child}
    str-cast-self: ""''')
    def stun(key,ms):
        return spell(key,f'''    spell-class: ".targeted.StunSpell"
    helper-spell: true
    target-players: true
    target-non-players: true
    target-caster: false
    duration: {ms}
    str-cast-self: ""''')
    def wave(key,t,val,r,depth):
        DAMAGES.add(val)
        out.append(zone(key,r,depth,f'{I}_damage_{val}'))
        return [(t,root+'_begin'),(t,key),(t,root+'_end')]
    out.append(dan_rules(target,guarded,assign))
    for major,name,r,depth,ms,beats,mods in [
        (True,root,14,8,2750,[(4,50),(7,50),(10,55),(14,55),(18,55),(22,55),(26,60),(30,60),(35,70),(40,70),(49,420)],check),
        (False,I+'_d_sr',11,6,1650,[(1,20),(2,20),(4,39),(5,21),(7,21),(9,44),(10,91),(13,44),(14,42),(16,46),(18,23),(20,23),(21,45),(23,45),(25,45),(30,225)],f'        - variablemorethan {I}_cd_d_sr:0 denied\n')]:
        out.append(stun(name+'_hold',ms))
        out.append(zone(name+'_capture',r,depth,name+'_hold'))
        events=[(0,root+'_open' if major else name+'_cost'),(0,name+'_capture')]
        for t,val in beats:
            events+=wave(name+('_impact' if major else '_pulse')+str(t),t,val,r,depth)
        out.append(field(name,events,mods,sweep_field(major)))
    # Automatic acquisition for new moon. Retain the original stationary cast if no target is found.
    star=I+'_n_star'
    points,fx=shadow_star()
    out.append(assign(star+'_yes',f'        - {I}_star =1\n'))
    out.append(assign(star+'_no',f'        - {I}_star =0\n'))
    out.append(stun(star+'_hold',1200))
    events=[(0,star+'_yes'),(0,star+'_hold'),(0,I+'_blade_proc(mode=full)')]
    for idx,pos in enumerate(points+[points[0],(-1.35,0)]):
        key=star+'_step'+str(idx)
        out.append(shadowstep(key,pos,14,0))
        events.append((STAR_STEPS[idx],key+'(mode=full)'))
    for t,value in STAR_BEATS:
        key=star+('_finish' if t==STAR_BEATS[-1][0] else '_cut'+str(t))
        events+=wave(key,t,value,10.5,8)
    out.append(target(star,events,'false')+'    effects:\n'+fx)
    pick=zone(star+'_pick',10.5,4,star+'(mode=full)').replace('point-blank: false','point-blank: true').replace('max-targets: 50','max-targets: 1')
    out.append(pick.replace('    spells:',f'    entity-target-modifiers:\n        - distancelessthan 10.5 required\n    spells:'))
    out.append(guarded(timed(star+'_empty',[(0,I+'_n_sr_route(mode=full)')]),f'        - variableequals {I}_star:0 required\n'))
    out.append(timed(star+'_start',[(0,star+'_no'),(0,star+'_pick(mode=full)'),(0,star+'_empty(mode=full)')]))


    labels=('초승 우클릭 · 3.5~8블록','반월 Shift+좌 · 역류 2타','만월 좌클릭 · 5타','삭 우클릭 · 돌진')


    def notify(name,msg,gate):
        fx=f"""        1:
            position: caster
            effect: actionbartext
            message: "{msg}"
"""
        body=fx_spell(name,fx).replace('    effects:', '    str-modifier-failed: ""\n    effects:')
        return guarded(body,gate)
    # Report the first unfilled link, once per explicit key press, before spending any seals.
    buttons=[(0,I+'_ss_off(mode=full)')]
    filled=''
    for j,label in enumerate(labels):
        helper=root+f'_missing{j}'
        gate=filled+f'        - variableequals {I}_seal{j}:0 required\n'
        out.append(notify(helper,f'&b단월 &7| &f{label} &e미충전 &7· 적중 후 3초 안에 F',gate))
        buttons.append((0,helper+'(mode=full)'))
        filled+=f'        - variableequals {I}_seal{j}:1 required\n'
    buttons.append((0,root+'(mode=full)'))
    out.append(guarded(timed(root+'_input',buttons),f'        - sneaking required\n        - variablemorethan {I}_casting:0 denied\n        - variablemorethan {I}_dan:0 denied\n'))
    return ''.join(out)



def build():
    DAMAGES.clear()
    out = [f"""# MagicSpells 3.5 (Spigot 1.12.2) + EffectLib
# 단월검 월궤 2.7 · 네 기술 적중과 전환으로 충전 후 Shift+F 개기월식 → 피니시 후 30초간 단월 - F 로 달의 위상을 바꾸면 모든 입력이 바뀌는 검
#   초승(참격) -> 반월(베기) -> 만월(대검) -> 삭(기동) -> 초승
#   좌클릭 = 기본 공격 5연격 (1.5초 안 누르면 1타로), 우클릭 = 강화 기본 공격,
#   쉬프트+좌클릭 = 스킬, 쉬프트+우클릭 = 궁극기, 쉬프트 두 번 = 보조
#   월광 신규 획득 시에만 발동. 월영 5초 / 월흔 최대 30초(만월 전환 즉시 종료) / 역류 / 지정 월추와 그림자 걸음.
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
          - "&1&m━━━━&9&m━━━━&b&m━━━━&f&m━━━━&b&m━━━━&9&m━━━━&1&m━━━━"
          - "  &b☾ 초승   &3·   &b◐ 반월   &3·   &f○ 만월   &3·   &9● 삭"
          - ""
          - "  &b달이 차면 &f검에 빛이 깃들고"
          - "  &9달이 지면 &b그림자가 날을 세운다."
          - ""
          - "  &b좌클릭 &f기본 공격     &b우클릭 &f강화 공격"
          - "  &bShift + 좌 &f스킬        &bShift + 우 &f궁극기"
          - "  &bShift 두 번 &f보조       &bF &f위상 전환"
          - "  &9Shift + F  &b개기월식  &9◇  &f&l단월"
          - "&1&m━━━━&9&m━━━━&b&m━━━━&f&m━━━━&b&m━━━━&9&m━━━━&1&m━━━━"
        unbreakable: true

# 플레이어별 변수 (서버 재시작 시 초기화). 쿨타임과 강화 시간은 초 단위.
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
    for key, units in dict(CLOCKS,star=1,wait=10,beat=2,seal0=1,seal1=1,seal2=1,seal3=1).items():
        out.append(f'''    {I}_{key}:
        type: player
        default: 0
        min: 0
        max: {units}
        permanent: false
''')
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
    str-cast-self: "&b단월검&f을 받았습니다."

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

    # Keep swap cancellation on the holding-only passive, even if charges are missing.
    out.append(spell(I+'_f_route',f'''    spell-class: ".MultiSpell"
    helper-spell: true
    modifiers:
        - sneaking denied
        - variablemorethan {I}_casting:0 denied
        - variablemorethan {I}_dan:0 denied
    spells:
        - {I}_phase_next(mode=full)
    str-modifier-failed: ""
    str-cast-self: ""'''))
    # F: phase change
    out.append(spell(f"{I}_f", f"""    spell-class: ".PassiveSpell"
    always-granted: true
    triggers:
        - swaphanditem
    cancel-default-action: true
    modifiers:
        - holdingprecise {I} required
    spells:
        - {I}_d_locked(mode=full)
        - {I}_eclipse_input(mode=full)
        - {I}_f_route(mode=full)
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
        fx = moon_icon(sl, 0, K[prev], K[ph], pal=pal, frames=3, rows=6, m=3, R=0.34, c=(1.1,2.35,-0.75))
        fx += eq(sl(), "0.65*cos(2.4*t)", "0.1+0.07*t", "0.65*sin(2.4*t)", 6, 3, delay=1, color=pal[1])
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
        - {I}_eclipse_earn{(p-1)%4}(mode=full)
        - {I}_forget
    str-cast-self: \"\""""))
        out.append(fx_spell(f"{I}_to_{ph}_fx", fx))
        end_blade = f"\n        - {I}_blade =0" if ph == "full" else ""
        out.append(spell(f"{I}_to_{ph}_set", f"""    spell-class: ".instant.DummySpell"
    helper-spell: true
    variable-mods-cast:
        - {I}_phase ={p}{end_blade}
    str-cast-self: \"\""""))

    # bookkeeping every 5 ticks: idle countdown -> combo reset, cooldown countdowns, busy clear
    subs = [f"{I}_idle_dec", f"{I}_combo_reset", f"{I}_busy_clear"] + [f"{I}_cd_{k}_dec" for k in CD] + [f"{I}_{key}_dec(mode=full)" for key in CLOCKS]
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
        - {I}_cd_{k} -0.25
    str-cast-self: \"\""""))

    out.append("""
# ===============================================================
# 초승 - 참격
# ===============================================================

""")
    for tag in "chfn":
        out.extend(phase(tag))
    out.extend(support())
    for nm, h, v in (("knock", 8, 3), ("knock_big", 14, 4)):      # strong attacks knock the target back
        out.append(spell(f"{I}_{nm}", f"""    spell-class: ".targeted.ForcetossSpell"
    helper-spell: true
    horizontal-force: {h}
    vertical-force: {v}
    str-cast-self: \"\""""))
    out.append(eclipse_rules())
    out.append(link_rules())

    for d in sorted(DAMAGES):
        out.append(spell(f"{I}_damage_{d}", f"""    spell-class: ".targeted.PainSpell"
    helper-spell: true
    damage: {d}
    target-players: true"""))
    return "".join(out)


if __name__ == "__main__":
    text = build()
    open(sys.argv[1], "w", encoding="utf-8").write(text)

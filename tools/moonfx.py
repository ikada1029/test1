"""Shared particle-effect builders for the moon sword (MagicSpells 3.5 + EffectLib, 1.12.2).

Every builder returns YAML text for entries under a spell's `effects:` and takes a Slots counter
for the entry keys. EffectLib orient frame: x = forward, y = up, z = side (+z = right).
Notes learned on the server:
  * 1.12 redstone dust darkens colours by a random 60-100 %, so pale tones are kept light.
  * end_rod lingers 2-3 s; fireworks_spark and dust fade much sooner (used for moving trails).
  * moving shapes are drawn `sub` times per tick so their trail is continuous, not a comb.
"""
import math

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

class Slots:
    def __init__(self):
        self.n = 0

    def __call__(self, k=1):
        s = self.n + 1
        self.n += k
        return s

BLUE = {"crescent": ("2F7FE8", "4FB4FF", "9FD8FF"),
        "half": ("6FB8FF", "A8D8FF", "DDF0FF"),
        "new": ("1E3FC8", "2E5BFF", "4F86FF")}
WHITE = ("D8EAFF", "EEF6FF", "FFFFFF")
SPACING = 0.15             # target gap between neighbouring points along a crescent or arc
K = {"crescent": 0.55, "half": 0.0, "full": -1.0, "new": 1.0}   # moon-icon terminator per phase
X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def moon_icon(sl, delay, k0, k1, frames=6, c=(2.2, 2.1, 0.0), R=0.45, pal=BLUE["half"], rows=9, m=6):
    """The moon disc in the plane facing the player, its terminator sliding from k0 to k1
    (k: -1 full, 0 half, 0.55 crescent, 1 new). Lit side white (end_rod), shadow side blue dust,
    with a faint blue rim."""
    per = rows * m
    tau = f"floor(t/{per})"
    i = f"(t-{per}*{tau})"
    row = f"floor({i}/{m})"
    jj = f"({i}-{m}*{row})"
    yy = f"({R}*(({row}+0.5)/{rows}*2-1))"
    half = f"sqrt({R * R}-{yy}^2)"
    k = f"({k0}+{round(k1 - k0, 3)}*{tau}/{max(1, frames - 1)})"
    zt = f"({k}*{half})"
    lit_z = f"({zt}+({half}-{zt})*{jj}/{m - 1})"
    sh_z = f"(-{half}+({zt}+{half})*{jj}/{m - 1})"
    # lit side: white dust (fades in about a second, so a quick second F press does not overlap the
    # previous moon as long-lived end_rod would) plus a few sparkles
    out = eq(sl(), f"{c[0]}", f"{c[1]}+{yy}", lit_z, per, frames, delay=delay, color="FFFFFF")
    out += eq(sl(), f"{c[0]}-0.02", f"{c[1]}+{yy}", lit_z, per // 3, 2, period=max(1, frames // 2),
              delay=delay + frames - 2, particle="fireworks_spark")
    out += eq(sl(), f"{c[0]}+0.02", f"{c[1]}+{yy}", sh_z, per, frames, delay=delay, color=pal[0])
    out += eq(sl(), f"{c[0]}+0.04", f"{c[1]}+{R * 1.12}*sin(0.2618*t)", f"{R * 1.12}*cos(0.2618*t)", 24,
              delay=delay + frames - 1, color=pal[2])
    return out

# Coordinates are relative to the cast: +x forward, +y up, +z right.
PALETTES = dict(c=("2060C5","4DCFFF","E1FFFF"), h=("3B89C8","9AEAFF","FFFFFF"),
                f=("95B4D8","DCEBFF","FFFFFF"), n=("3434C1","7C93FF","E2EBFF"))

class Stroke:
    """One cast-local timeline. @ is distance along the stroke, from 0 to 1."""
    def __init__(self, tag):
        self.sl=Slots()
        self.tag=tag
        self.p=PALETTES[tag]
        self.fx=""

    def path(self,d,n,ticks,c,x,y,z):
        per=max(2,math.ceil(n/ticks))
        axes=[str(v).replace('@',f'(t/{per*ticks-1})') for v in (x,y,z)]
        kw=dict(color=self.p[c]) if isinstance(c,int) else dict(particle=c)
        self.fx+=eq(self.sl(),*axes,per,ticks,delay=d,**kw)

    def snd(self,d,kind='sweep',pitch=1.25,volume=.65):
        name=kind if '.' in kind else 'entity.player.attack.'+kind
        self.fx+=sound(self.sl(),name,volume,pitch,delay=d)

    def line(self,d,a,b,c=2,ticks=1,n=36):
        # Long strokes need extra samples even when emitted in a single tick.
        pitch = .080 if c == 2 else .095 if c == 1 else .115
        n=max(n,1+math.ceil(math.dist(a,b)/pitch))
        self.path(d,n,ticks,c,*[f'{round(x,4)}+({round(y-x,4)})*@' for x,y in zip(a,b)])

    def cut(self,d,r,tilt=0,span=145,ticks=3,w=.42,y=1.25,rev=False,off=0):
        # An unbroken leading edge and an uneven translucent-looking inner gradient.
        a=f'({round(math.radians(span),5)}*(@-0.5))' if rev else f'({round(math.radians(span),5)}*(0.5-@))'
        up,side=round(math.sin(math.radians(tilt)),5),round(math.cos(math.radians(tilt)),5)
        n=max(40,1+math.ceil(r*math.radians(span)/(.079 if span>=300 else .069)))
        for col,k,density in ((2,0,1),(1,.33,.82),(0,1,.46)):
            rad=f'({r}-{round(k*w,3)}*sin(3.14159*@)*(0.55+0.8*@))' if k else str(r)
            self.path(d,n*density,ticks,col,f'{off}+{rad}*cos({a})',
                      f'{y}+({up})*{rad}*sin({a})',f'({side})*{rad}*sin({a})')
        # A narrow, offset light seam fills the gap to the first blue band.
        if w>=.4 and span<300:
            band=f'({r}-0.088*sin(3.14159*@))'
            self.path(d,n*.54,ticks,2,f'{off}+{band}*cos({a})',
                      f'{y}+({up})*{band}*sin({a})',f'({side})*{band}*sin({a})')
        if self.tag in 'cf':
            self.path(d+1,16,2,0,f'{off}+({r}-{w}*(0.7+0.37*sin(t*2.4)))*cos({a})',
                      f'{y}+({up})*({r}-{w})*sin({a})+0.12*sin(2.1*t)',f'({side})*({r}-{w})*sin({a})')
        self.snd(d,'sweep',{'c':1.5,'h':1.15,'f':.7,'n':1.82}[self.tag])

    def spark(self,d,x,y=1.2,z=0,n=12):
        self.path(d,n,2,'crit_magic' if self.tag in 'cn' else 'fireworks_spark',
                  f'{x}+0.75*@',f'{y}+0.7*@*sin(2.4*t)',f'{z}+0.8*@*cos(2.4*t)')

    def edge(self,d,x=2.3,y=1.2,z=0,length=4,slope=.45,reverse=False):
        q='(0.5-@)' if reverse else '(@-0.5)'
        for c,j,n in [(2,0,82),(1,.084,55),(0,.21,32)]:
            self.path(d,n,2,c,f'{x}+0.28*sin(3.14159*@)',
                      f'{y}+({slope})*{length}*{q}-{j}*sin(3.14159*@)',f'{z}+{length}*{q}')
        self.snd(d,'sweep',1.85,.48)

    def halo(self,d,x,y,r,vertical=False,color=1,n=86,ticks=3):
        n=max(n,1+math.ceil(math.tau*r/(.085 if color!=0 else .115)))
        u=f'{r}*cos(6.28318*@)'
        self.path(d,n,ticks,color,str(x) if vertical else f'{x}+{u}',
                  f'{y}+{u}' if vertical else y,f'{r}*sin(6.28318*@)')

    def bolt(self,d,start,end,y=1.25,z=0,wide=1.25,roll=.28,ticks=5):
        # Only the nose travels the full distance. The two sides bend inward at the tip.
        for sign in (-1,1):
            self.path(d,max(44,math.ceil((end-start+1)/.086)),ticks,1,f'{start}+{round(end-start,3)}*@',
                      f'{y}+({round(sign*roll,3)})*sin(3.14159*@)',
                      f'{z}+({round(sign*wide*.46,3)})*sin(3.14159*@)')
        # A traveling white ridge makes the tip legible before the final crescent.
        self.path(d,math.ceil((end-start)/.072),ticks,2,f'{start}+{round(end-start,3)}*@',y,z)
        for c,k in [(2,1),(1,1.18),(0,1.39)]:
            self.path(d+ticks-1,84 if c==2 else 57,1,c,f'{end}-{k}*(2*@-1)^2',
                      f'{y}+({roll})*(2*@-1)',f'{z}+{wide}*(2*@-1)')
        self.snd(d,'entity.arrow.shoot',1.65)
        self.spark(d+ticks-1,end,y,z)

    def quake(self,d,x,r):
        self.halo(d,x,.12,r,color=2,n=min(210,round(45*r)),ticks=3)
        self.path(d,48,3,0,f'{x}+{r}*@*cos(2.4*t)','0.12+0.42*sin(t)^2',f'{r}*@*sin(2.4*t)')
        for j in range(9):
            a=j*2.39996
            dx,dz=round(.68*r*math.cos(a),3),round(.68*r*math.sin(a),3)
            self.line(d+1,(x+dx,.1,dz),(x+dx*1.32,.4+.82*(j%4)/3,dz*1.32),1,2,7)
        for j in range(6):
            a=math.pi*j/3+.22
            self.line(d+1,(x,.15,0),(x+r*.85*math.cos(a),.12,r*.85*math.sin(a)),0,2,15)
        self.snd(d,'entity.generic.explode',.72,.72)

    def gather(self,d,x,y,r,ticks):
        self.path(d,8*ticks,ticks,1,f'{x}+0.18*sin(t)',f'{y}+{r}*(1-@)*cos(2.4*t)',
                  f'{r}*(1-@)*sin(2.4*t)')
        self.snd(d,'block.note.chime',.78,.5)

    def seal(self,d,x,y,r):
        self.halo(d,x,y,r,True,2,112,4)
        self.halo(d+2,x,y,round(r*.85,3),True,0,80,3)
        for i in range(4):
            a=i*math.pi/2
            self.line(d+3,(x,y+r*.65*math.sin(a),r*.65*math.cos(a)),
                      (x,y+r*1.3*math.sin(a),r*1.3*math.cos(a)),2,n=15)
        self.gather(d,x,y,r,6)

def basic(tag,k,r):
    s=Stroke(tag)
    if tag=='c':
        ang=[31,-36,4,79,-12][k-1]
        s.cut(1,r,ang,128 if k<5 else 165,3,.47 if k<5 else .67,rev=k in (2,5))
        hit=2
        if k==5:
            s.bolt(2,1.3,r,wide=1.3,ticks=3)
            hit=4
    elif tag=='h':
        s.cut(1,r,[22,-22,0,55,8][k-1],184 if k<5 else 205,4,.32,rev=k%2==0)
        hit=3
        if k==5:
            s.path(5,30,5,1,f'{r}*cos(1.789+0.13*sin(3.14159*@))','1.74-1.18*@',f'{r}*sin(1.789+0.13*sin(3.14159*@))')
            s.cut(10,r,-8,207,4,.37,1,True)
    elif tag=='f':
        s.gather(0,.7,2.5,.8,3)
        slam=k in (1,5)
        s.cut(3,r,[90,9,-36,0,90][k-1],152 if slam else 190,5,.92,rev=k in (2,4))
        hit=7 if slam else 5
        if slam:s.quake(hit,round(r-.4,3),2 if k==1 else 3.5)
    else:
        s.edge(0,r,1.2,length=3.9,slope=[-.5,.53,0,-.17,.63][k-1],reverse=k%2==0)
        hit=1
        if k==5:
            s.edge(2,r+.1,slope=-.62,reverse=True)
            hit=3
    s.spark(hit,r)
    s.snd(hit,'crit' if k==5 else 'strong',.8 if tag=='f' else 1.45,.45)
    return s.fx,hit


def ultimate(s,tag,hit,aux):
    """Stage the silhouette, release the blade, then sweep out the boundary."""
    if tag=='c':
        # Crescent in the sky, a fan of falling blades, then one crossing sweep.
        for j in range(6):
            s.path(0,177,7,2 if j==0 else 1 if j<4 else 0,9,
                '7.4+3.4*sin(4.25*(@-0.5))',
                f'3.4*cos(4.25*(@-0.5))-{round(.31*j,2)}*sin(3.14159*@)')
        s.gather(0,9,7.4,3.5,8)
        # Falling stardust and a sequence of glints follow the moon's edge.
        s.path(3,250,10,1,'9+0.42*sin(1.5*t)','7.4+3.9*sin(4.1*(@-0.5))+0.48*sin(2.4*t)',
               '3.9*cos(4.1*(@-0.5))+0.45*cos(2.4*t)')
        for side in (-1,1):
            s.path(10,142,9,1,'1+9*@','0.25+1.5*sin(3.14159*@)',f'({side})*14*@^2')
        for i in range(21):
            ring=i//7
            a=math.radians((i%7-3)*16+(-1)**ring*3)
            r=5.6+5.35*ring
            x,z=round(r*math.cos(a),3),round(r*math.sin(a),3)
            t=7+2*ring+abs(i%7-3)*2
            s.line(t,(9,7.4,0),(x,.16,z),1,5,85)
            s.line(t+3,((x+9)*.5,3.85,z*.5),(x,.16,z),2,2,56)
            s.spark(t+5,x,.26,z,14)
        s.snd(8,'entity.arrow.shoot',1.48,.9)
        hit(15,73,18,58)
        s.cut(21,16.9,0,116,7,1.2,.78)
        s.line(22,(9,10.8,0),(9,.15,0),2,5,144)
        s.snd(27,'entity.lightning.impact',1.3,.9)
        s.path(24,380,6,1,'16*cos(2*(@-0.5))+0.9*sin(2.4*t)','0.25+2.1*sin(1.59*t)^2','16*sin(2*(@-0.5))')
        hit(28,151,18,58)
    elif tag=='h':
        # A full turn drives a pair of rising crescents into a vertical cleave.
        s.cut(1,7,8,354,7,.77)
        hit(5,64,7.5)
        for side in (-1,1):
            for j in range(3):
                s.path(7,252,9,2-j,'0.7+16.8*@',
                    f'0.22+{5.8-.26*j}*sin(3.14159*@)',
                    f'({side})*{5.1-.32*j}*sin(3.14159*@)')
            s.path(13,184,9,0,'13.2*@','0.18+0.66*sin(3.14159*@)',f'({side})*12*@^2')
        s.snd(10,'block.note.chime',.85)
        for j in range(7):
            r=round(9.1-.2*j,2)
            s.path(16,360,7,2 if j<2 else 1 if j<5 else 0,
                   f'9.1-{r}*cos(3.14159*@)',f'0.12+{r}*sin(3.14159*@)',0)
        s.snd(17,'sweep',.65,1)
        for side in (-1,1):
            s.path(19,285,7,2,'0.45+17.4*@','0.15+2.1*sin(3.14159*@)',f'({side})*7.7*sin(3.14159*@)*@')
            s.path(21,347,7,1,'1+16.6*@+0.45*cos(t*2.4)','0.25+2.85*sin(1.62*t)^2',f'({side})*(0.4+5.4*@)*sin(t*2.4)^2')
        s.path(16,300,8,1,'9.1-9.35*cos(3.14159*@)+0.38*sin(2.4*t)','0.24+9.35*sin(3.14159*@)+0.3*cos(2.4*t)','0.32*sin(1.82*t)')
        s.line(21,(0,.2,0),(18.5,.2,0),2,4,260)
        s.snd(24,'entity.lightning.impact',1.2,1)
        hit(24,175,18.5,47)
    elif tag=='f':
        # A luminous globe with latitude bands and a descending column.
        s.seal(0,8,8,3.7)
        s.path(1,1680,8,2,'8-0.65*sqrt(1-@)','8+3.52*sqrt(@)*sin(2.39996*t)','3.52*sqrt(@)*cos(2.39996*t)')
        s.path(3,425,8,1,'8+0.52*sin(1.9*t)','8+(3.96+0.45*sin(1.62*t))*sin(6.28318*@)','(3.96+0.45*sin(1.62*t))*cos(6.28318*@)')
        for i in range(3):
            s.halo(6+i*3,8,6.65-i*2,3.45-i*.42,True,2,178,4)
        for j in range(13):
            a=math.tau*j/13
            x,z=8+2.6*math.cos(a),2.6*math.sin(a)
            s.line(10+j%4,(x,8,z),(8+(x-8)*.46,.2,z*.46),1,8,92)
        s.line(15,(8,12,0),(8,.12,0),2,6,184)
        s.gather(13,8,1.4,3.2,7)
        s.quake(21,8,10.5)
        for i,r in enumerate((4,7,10,12)):
            s.halo(20+i*2,8,.22,r,False,1 if i%2 else 2,ticks=5)
        for i in range(16):
            a=math.tau*i/16
            x,z=8+8*math.cos(a),8*math.sin(a)
            s.line(22+i%3,(x,.13,z),(x+1.5*math.cos(a),1.8+i%3, z+1.5*math.sin(a)),2,4,47)
        s.path(22,600,7,1,'8+10*@*cos(2.4*t)','0.25+3.4*@*sin(1.9*t)^2','10*@*sin(2.4*t)')
        hit(21,235,20,78)
    else:
        aux(0,'n_sr_vanish')
        # Eight outer chords. After the star closes, four axes split the core.
        s.halo(0,0,.15,10.5,color=1,ticks=10)
        s.halo(3,0,.22,9.9,color=0,ticks=10)
        for i in range(8):
            a=math.pi*i/4
            b=a+math.pi*.75
            pa=(10.5*math.cos(a),.5+i*.2,10.5*math.sin(a))
            pb=(10.5*math.cos(b),2.1-i*.13,10.5*math.sin(b))
            s.line(2+i*2,pa,pb,1,3,228)
            s.line(3+i*2,(pa[0],pa[1]+.19,pa[2]),(pb[0],pb[1]+.19,pb[2]),0,3,142)
            s.spark(3+i*2,round(pa[0],4),round(pa[1],4),round(pa[2],4),21)
            if i%2==0:s.snd(2+i*2,'sweep',1.8,.58)
            s.line(21+i%3,pa,pb,2,3,255)
        for i in range(4):
            a=math.pi*i/4+.22
            x,z=10.5*math.cos(a),10.5*math.sin(a)
            s.line(17+i,(-x,.24,-z),(x,2.55,z),2,3,268)
        s.path(7,420,10,1,'0.3*sin(2.4*t)','5.65+2.52*sin(6.28318*@)','2.52*cos(6.28318*@)')
        s.path(7,305,10,0,'0.22*cos(2.4*t)','5.65+2.9*sin(6.28318*@)+0.35*sin(1.9*t)','2.9*cos(6.28318*@)+0.35*cos(1.9*t)')
        s.line(19,(0,9.4,-.85),(0,.1,.85),2,3,142)
        s.path(21,512,6,1,'10*@*cos(2.4*t)','0.25+2.6*@*sin(1.9*t)^2','10*@*sin(2.4*t)')
        s.gather(14,0,1.4,2.7,7)
        s.spark(21,0,n=58)
        s.snd(21,'block.glass.break',.75,1)
        s.snd(21,'entity.lightning.impact',1.7,.65)
        for t,val in STAR_BEATS:hit(t,val,10.5)




def danwol_art():
    """Player-facing five-beat combo plus four abilities, one Stroke per origin."""
    book={}
    def save(key,s):book[key]=s.fx
    s=Stroke('n')
    s.edge(0,1.62,length=4.25,slope=.51)
    s.edge(1,2.42,length=4.85,slope=-.58,reverse=True)
    s.spark(2,2.2,n=20)
    save('l1',s)
    s=Stroke('c')
    s.cut(0,3.42,-29,153,3,.58,rev=True)
    s.bolt(0,1.15,6.3,wide=1.84,roll=-.77,ticks=4)
    save('l2',s)
    s=Stroke('f')
    s.gather(0,1.7,1.6,.88,2)
    s.cut(1,3.85,65,152,4,.96)
    s.cut(2,3.54,69,148,4,.72)
    s.quake(4,2.55,2.7)
    save('l3',s)
    s=Stroke('n')
    for j,a in enumerate([-.64,.56,-.06]):
        s.edge(j,1.55+.62*j,1.25,0,4.7,a,j!=1)
    save('l4',s)
    s=Stroke('h')
    s.cut(0,4.2,12,320,4,.56)
    s.cut(3,4.72,-12,358,5,.7,rev=True)
    s.halo(6,0,.12,4.5,color=1)
    s.bolt(4,1.2,8,wide=2.6,roll=.35,ticks=4)
    s.snd(7,'crit',.75)
    save('l5',s)
    # R: ranged feint, blink behind, cut across the travelling edge.
    s=Stroke('c')
    s.edge(0,1.4,slope=.17)
    for j in (-1,1):
        s.bolt(0,.9,10,1.35,.5*j,1.9,j*.9,5)
    save('r',s)
    s=Stroke('n')
    s.edge(0,1.4,length=5.6,slope=-.47)
    s.edge(2,1.3,length=5.4,slope=.64,reverse=True)
    s.cut(3,3.8,-9,235,4,.72)
    s.quake(6,1.26,2.52)
    save('cross',s)
    # Shift+L: outbound fan, three returning edges then a descending blow.
    s=Stroke('h')
    s.cut(0,4.7,10,243,4,.62)
    for j in [-1,0,1]:
        s.bolt(1,1.2,9,1.35,j*1.7,1.48,j*.71,6)
        s.path(8,144,5,2,'9-8*@',f'1.25+{1.8-abs(j)}*sin(3.14159*@)',f'({j})*(1.75+2.6*sin(3.14159*@))*(1-@)')
    s.cut(9,5.2,-14,358,5,.7,rev=True)
    s.edge(12,1.7,length=6.2,slope=-.15)
    save('sl',s)
    s=Stroke('f')
    s.gather(0,2,2,1.6,4)
    for j in range(3):s.cut(3+j,4.6-.29*j,86-j*4,151,4,.95)
    s.quake(8,3,4.5)
    save('hammer',s)
    s=Stroke('c')
    s.cut(0,3.3,8,218,3,.5,rev=True)
    s.bolt(1,1.1,7.4,wide=2.14,roll=.43,ticks=5)
    for j in (-1,1):s.line(0,(0,1,j*.36),(-4.4,1.4,j*1.6),1,4)
    save('ss',s)
    return book



# These keys are shared by the moving and stationary versions of the star.
STAR_BEATS=((3,14),(7,14),(11,14),(15,13),(21,165))
STAR_STEPS=tuple(range(1,21,2))
def sweep_field(eclipse):
    # One field at the original cast location, not one copy per enemy.
    s=Stroke('c' if eclipse else 'n')
    R=14 if eclipse else 11
    def arc(t,r,az,span,lift,tilt,rev=False):
        sign=-1 if rev else 1
        a=f'({az:.5f}+({sign*span:.5f})*(@-0.5))'
        for j,(colour,delta) in enumerate(((2,0),(1,.22),(0,.58))):
            rr=f'({r}-{delta}*sin(3.14159*@))'
            s.path(t,round(r*span*(12-j*2)),4,colour,f'{rr}*cos({a})',f'{lift}+({tilt})*sin({a})-{j*.07}',f'{rr}*sin({a})')
    def ray(t,a,r,thick=False):
        x,z=round(math.cos(a),4),round(math.sin(a),4)
        for j in (-1,1):
            s.path(t,160,4,1,f'{x}*{r}*@+({-z*j*2.2})*sin(3.14159*@)',
                   f'1.3+({j})*0.84*sin(3.14159*@)',f'{z}*{r}*@+({x*j*2.2})*sin(3.14159*@)')
        s.line(t,(0,1.3,0),(x*r,1.3,z*r),2,4)
        if thick:
            s.path(t+3,110,2,2,f'({x})*({r}-5*(@-0.5)^2)-({z})*5*(@-0.5)',
                   '0.48+1.9*@',f'({z})*({r}-5*(@-0.5)^2)+({x})*5*(@-0.5)')
    def sever(t,a,r,slope):
        u,v=math.cos(a),math.sin(a)
        for j in range(3):
            s.line(t,(-u*r,1.8-slope-.14*j,-v*r),(u*r,1.8+slope-.14*j,v*r),2-j,3)
        s.spark(t+2,round(u*r,3),1.6,round(v*r,3),18)
    s.halo(0,0,.14,R,color=1,ticks=6)
    s.halo(2,0,.22,R-.36,color=0,ticks=6)
    if eclipse:
        s.cut(0,4,17,358,4,.84)
        for i in range(8):ray(1+i%4,math.pi*i/4,14,True)
        for t in [1,5]:s.snd(t,'entity.arrow.shoot',1.55)
        s.p=PALETTES['n']
        for i in range(8):
            sever(7+i,.3927*i,14,1.35*(-1)**i)
            if i%2==0:s.snd(7+i,'sweep',1.88)
        s.p=PALETTES['h']
        for i in range(3):
            for j in (0,1):
                arc(16+i*3,6+i*3.65,j*math.pi+i*.82,3.5,1.74,1.42)
                arc(25+i*3,13.3-i*3.65,j*math.pi-i*.82,3.5,1.6,-1.36,True)
            s.snd(16+3*i,'sweep',1.38-i*.18)
            s.snd(25+3*i,'sweep',1.04-i*.14)
        s.p=PALETTES['f']
        s.fx+=moon_icon(s.sl,32,-1,1,frames=10,c=(2.4,6.8,0),R=4.35,pal=BLUE['new'],rows=23,m=10)
        for t in [32,36,40,44]:s.halo(t,2.4,6.8,4.41,True,2,ticks=4)
        s.gather(35,2.4,6.8,5.2,9)
        for i,t in enumerate((34,37,39)):
            sever(t,math.pi*(.1+.32*i),12,1.5*(-1)**i)
            s.snd(t,'crit',1.71-i*.23,.61)
        s.snd(41,'block.anvil.land',.65,.62)
        for j in range(4):s.cut(43+j,8.6-.3*j,88-j*2,172,4,1.3,1.2,off=-.5)
        for side in (-1,1):
            for k in range(8):
                y=f'6.8+4.35*cos(3.14159*@)+({side*.17*k:.3f})'
                z=f'({side})*({.39*k:.3f}+4.35*sin(3.14159*@))'
                s.path(48+k,118,1,2,'2.4',y,z)
                s.line(48+k,(2.4,2.45+side*.17*k,side*.39*k),(2.4,11.15+side*.17*k,side*.39*k),1,1)
        for j in (-1,0,1):s.line(46,(2.4,12,j*.13),(0,.12,j*.13),2,4)
        s.quake(49,0,5.2)
        s.quake(51,0,9.4)
        for j in range(12):
            a=math.pi*j/6
            s.line(49+j%4,(0,.15,0),(14*math.cos(a),.3,14*math.sin(a)),1,6)
        s.halo(52,0,.2,14,color=2,ticks=5)
        s.snd(49,'entity.generic.explode',.56,1.24)
    else:
        for i,t in enumerate([0,1,3,4,6,8,9,12,13,15,17,19,20,22,24]):
            a=i*2.39996
            sever(t,a,R,(-1)**i*(1.45-.27*(i%3)))
            if i%4==0:
                arc(t,10.8-i*.48,a,4.75,1.6,1.43,i%2==1)
                s.snd(t,'sweep',1.85-.03*i)
        s.quake(10,0,5.3)
        s.p=PALETTES['c']
        for i in range(6):ray(12+i%4,math.pi*i/3,11)
        s.p=PALETTES['f']
        for i in range(6):
            a=i*math.pi/3
            x,z=7.8*math.cos(a),7.8*math.sin(a)
            t=18+i
            s.line(t,(x,8.4,z),(x,.25,z),2,5,142)
            s.line(t+2,(x-1.1*math.sin(a),5.6,z+1.1*math.cos(a)),(x+1.1*math.sin(a),5.6,z-1.1*math.cos(a)),1,2)
            s.line(24,(x,.3,z),(0,4,0),1,5)
        s.gather(22,0,4,4,6)
        for j in range(3):s.cut(26+j,6.7-.4*j,88-j*4,169,4,.92)
        s.quake(30,0,6.3)
        s.quake(32,0,10.8)
        s.snd(29,'block.anvil.land',.71,.7)
    return s.fx.replace('position: caster','position: target')


def shadow_star():
    # One shared list drives the chord origins and Shadowstep offsets.
    points=[(round(8*math.cos(i*math.pi*.75),4),round(8*math.sin(i*math.pi*.75),4)) for i in range(8)]
    s=Stroke('n')
    s.halo(0,0,.16,10.5,color=1,ticks=7)
    s.halo(2,0,.23,8,color=0,ticks=6)
    for i,(x,z) in enumerate(points):
        t=STAR_STEPS[i]
        u,v=points[(i+1)%8]
        for j in range(3):
            s.line(t,(x,.76+.18*j,z),(u,2.05-.12*j,v),2-j,2,196)
        s.spark(t+1,u,1.5,v,22)
        s.snd(t,'sweep',1.88-.09*(i%3))
    for j in range(4):
        x,z=points[j]
        s.line(16+j,(x,.4,z),(-x,2.1,-z),2,3)
    s.gather(15,0,1.4,3,5)
    s.line(19,(0,8,0),(0,.12,0),2,3,140)
    s.quake(21,0,6.6)
    s.halo(22,0,.15,10.5,color=1,ticks=4)
    return points,s.fx.replace('position: caster','position: target')

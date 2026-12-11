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

def _n(v):
    m = math.sqrt(sum(c * c for c in v))
    return tuple(c / m for c in v)

def _x(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


# per phase: (inner deep, mid, outer light) blue tones; edges are white
BLUE = {"crescent": ("2F7FE8", "4FB4FF", "9FD8FF"),
        "half": ("6FB8FF", "A8D8FF", "DDF0FF"),
        "new": ("1E3FC8", "2E5BFF", "4F86FF")}
WHITE = ("D8EAFF", "EEF6FF", "FFFFFF")
SPACING = 0.15             # target gap between neighbouring points along a crescent or arc
K = {"crescent": 0.55, "half": 0.0, "full": -1.0, "new": 1.0}   # moon-icon terminator per phase
X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def tilt(deg, side=1):
    """Unit vector up-and-to-the-side at `deg` above horizontal (side +1 = right, -1 = left)."""
    r = math.radians(deg)
    return (0.0, math.sin(r), side * math.cos(r))

def crescent(sl, delay, O=(0.0, 1.3, 0.0), d=(1.0, 0.0, 0.0), D0=1.0, speed=1.6, frames=6,
             Rw=1.6, span=65, thick=0.45, roll=12, period=1, pal=BLUE["crescent"], per=12,
             crit=True, edge=True, sub=2):
    """A crescent-moon blade wave flying from O along d: convex side forward, horn tips swept
    back; strands from the bright outer edge to the deep-blue inner edge. Each tick it is drawn
    `sub` times at evenly spaced positions between this tick and the next, so the trail is one
    continuous smear that fades as the dust shrinks (no comb of separate copies). The edge uses
    short-lived fireworks sparks instead of end_rod so the trail does not linger for seconds."""
    f = _n(d)
    s = _n(_x(f, (0.0, 1.0, 0.0))) if abs(f[1]) < 0.95 else (0.0, 0.0, 1.0)   # straight down: side = +z
    u = _x(s, f)
    r_ = math.radians(roll)
    sd = tuple(s[i] * math.cos(r_) + u[i] * math.sin(r_) for i in range(3))
    Phi = math.radians(span)
    per = max(per, int(2 * Rw * Phi / SPACING))          # keep about SPACING blocks between points
    blk = per * sub
    tau = f"floor(t/{blk})"
    q = f"floor((t-{blk}*{tau})/{per})"
    j = f"(t-{blk}*{tau}-{per}*{q})"
    ph = f"({round(Phi, 4)}*({j}/{per - 1}*2-1))"
    taper = f"cos(1.5708*({j}/{per - 1}*2-1))"
    D = f"({D0}+{speed}*({tau}+{q}/{sub}))"
    out = ""
    strands = [(-1.0, dict(color=pal[0])), (-0.4, dict(color=pal[2]))]
    if edge:
        strands.append((0.0, dict(particle="fireworks_spark")))
    for off, kw in strands:
        r = f"({Rw}+{off}*{thick}*{taper})"
        lx = f"({r}*cos({ph})-{Rw})"
        ly = f"({r}*sin({ph}))"
        x = f"{round(O[0], 3)}+{round(f[0], 4)}*({D}+{lx})+{round(sd[0], 4)}*{ly}"
        y = f"{round(O[1], 3)}+{round(f[1], 4)}*({D}+{lx})+{round(sd[1], 4)}*{ly}"
        z = f"{round(O[2], 3)}+{round(f[2], 4)}*({D}+{lx})+{round(sd[2], 4)}*{ly}"
        out += eq(sl(), x, y, z, blk, frames, period=period, delay=delay, **kw)
    if crit:   # glitter shed behind the wave
        D1 = f"({D0}+{speed}*floor(t/4))"
        x = f"{round(O[0], 3)}+{round(f[0], 4)}*({D1}-0.4-0.6*sin(3.1*t))+{round(sd[0], 4)}*{Rw}*0.8*sin(2.3*t)"
        y = f"{round(O[1], 3)}+{round(f[1], 4)}*({D1}-0.4)+{round(sd[1], 4)}*{Rw}*0.8*sin(2.3*t)+0.2*cos(4.1*t)"
        z = f"{round(O[2], 3)}+{round(f[2], 4)}*({D1}-0.4-0.6*sin(3.1*t))+{round(sd[2], 4)}*{Rw}*0.8*sin(2.3*t)"
        out += eq(sl(), x, y, z, 4, frames, period=period, delay=delay, particle="crit_magic")
    return out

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

def phase_wash(sl, delay, pal, white):
    """A ring of the new phase's colour rising around the feet, with crit_magic glitter."""
    out = eq(sl(), "1.2*cos(0.2618*t)", "0.15+0.25*floor(t/24)", "1.2*sin(0.2618*t)", 24, 4, delay=delay,
             orient=False, **(dict(particle="end_rod") if white else dict(color=pal[1])))
    out += eq(sl(), "1.0*cos(2.4*t)", "0.3+0.5*floor(t/6)", "1.0*sin(2.4*t)", 6, 4, delay=delay + 1,
              particle="crit_magic", orient=False)
    return out

def spiral_flight(sl, delay, th0, frames=18, sub=1, r0=0.8, r1=8.0, sweep=4.2, h0=1.2, h1=2.6,
                  turns=3.0, Rw=0.85, span=70, thick=0.32, pal=BLUE["crescent"]):
    """One spinning crescent flying outward along a spiral arm: radius r0 -> r1 while its angle
    goes th0 -> th0 + sweep (rad), rising gently from h0 to h1 (a shallow whirl)."""
    Phi = math.radians(span)
    per = max(10, int(2 * Rw * Phi / SPACING))
    blk = per * sub
    tau = f"floor(t/{blk})"
    q = f"floor((t-{blk}*{tau})/{per})"
    j = f"(t-{blk}*{tau}-{per}*{q})"
    sp = f"(({tau}+{q}/{sub})/{frames})"
    rr = f"({r0}+{round(r1 - r0, 3)}*{sp})"
    th = f"({round(th0, 4)}+{sweep}*{sp})"
    cy = f"({h0}+{round(h1 - h0, 3)}*{sp}^2)"
    psi = f"({round(6.2832 * turns, 4)}*{sp})"
    ph = f"({round(Phi, 4)}*({j}/{per - 1}*2-1))"
    taper = f"cos(1.5708*({j}/{per - 1}*2-1))"
    out = ""
    for off, kw in ((-0.7, dict(color=pal[1])), (0.0, dict(particle="fireworks_spark"))):
        r = f"({Rw}+{off}*{thick}*{taper})"
        lx = f"({r}*cos({ph})-{Rw})"
        ly = f"({r}*sin({ph}))"
        x = f"{rr}*cos({th})+{lx}*cos({psi})-{ly}*sin({psi})"
        z = f"{rr}*sin({th})+{lx}*sin({psi})+{ly}*cos({psi})"
        out += eq(sl(), x, cy, z, blk, frames, delay=delay, orient=False, **kw)
    # deep-blue underglow along the arm
    sp2 = f"(floor(t/2)/{frames})"
    out += eq(sl(), f"({r0}+{round(r1 - r0, 3)}*{sp2})*cos({round(th0, 4)}+{sweep}*{sp2})+0.2*sin(3*t)",
              f"({h0}+{round(h1 - h0, 3)}*{sp2}^2)-0.15",
              f"({r0}+{round(r1 - r0, 3)}*{sp2})*sin({round(th0, 4)}+{sweep}*{sp2})+0.2*cos(3*t)",
              2, frames, delay=delay, color=pal[0], orient=False)
    out += eq(sl(), f"({r0}+{round(r1 - r0, 3)}*{sp2})*cos({round(th0, 4)}+{sweep}*{sp2})",
              f"({h0}+{round(h1 - h0, 3)}*{sp2}^2)+0.3*sin(4.1*t)",
              f"({r0}+{round(r1 - r0, 3)}*{sp2})*sin({round(th0, 4)}+{sweep}*{sp2})", 1, frames, delay=delay,
              particle="crit_magic", orient=False)
    return out

def half_moon(sl, delay, C, u, v, r=2.0, a0=90, a1=-90, ticks=3, thick=0.5, chord=True, white=True,
              pal=BLUE["half"], chord_delay=None, smooth=True, tip_pow=0.7):
    """A half-moon cut around C in the plane (u, v), blade sweeping from angle a0 to a1
    (0 = u, 90 = v; points C + r*(cos a * u + sin a * v)).
    smooth=True (default): eased sweep (fast start, slowing finish), needle-thin tips with a full
    middle, a thin follow-through running 15 % past the end, a delayed faint afterglow and glitter
    drifting along the arc, and the closing diameter drawn on from the end back to the start."""
    u, v = _n(u), _n(v)
    A0, A1 = math.radians(a0), math.radians(a1)
    n = ticks * max(14, int(r * abs(A1 - A0) / SPACING / ticks))
    if smooth:
        n *= 2                                          # two sub-steps per tick: the arc grows evenly
    s_ = f"(t/{n})"
    e_ = f"(1-(1-{s_})^2)" if smooth else s_         # ease-out: fast start, slow finish
    ang = f"({round(A0, 4)}+{round(A1 - A0, 4)}*{e_})"
    taper = f"(sin(3.1416*{s_})^{tip_pow})" if smooth else f"(0.35+0.65*sin(3.1416*{s_}))"

    def pt(rad, a):
        return [f"{round(C[i], 3)}+{rad}*({round(u[i], 4)}*cos({a})+{round(v[i], 4)}*sin({a}))" for i in range(3)]
    out = ""
    styles = [(-1.0, dict(color=pal[0])), (-0.55, dict(color=pal[1])), (-0.15, dict(color=pal[2]))]
    if white:
        styles.append((0.1, dict(particle="end_rod")))
    for off, kw in styles:
        x, y, z = pt(f"({r}+{off}*{thick}*{taper})", ang)
        per = n // ticks if "color" in kw else max(4, n // ticks // 3)
        if "particle" in kw:   # fewer white points: stretch t so the edge still spans the whole arc
            k_ = n // ticks // per
            x, y, z = (e.replace("(t/", f"(t*{k_}/") for e in (x, y, z))
        out += eq(sl(), x, y, z, per, ticks, delay=delay, **kw)
    if smooth:
        # follow-through: a thin light strand continuing 15 % past the end, over 2 ticks
        ext = (A1 - A0) * 0.15
        m = max(8, int(r * abs(ext) / SPACING))
        ang2 = f"({round(A1, 4)}+{round(ext, 4)}*(1-(1-t/{m})^2))"
        x, y, z = pt(f"({r}-{round(0.3 * thick, 3)}*(1-t/{m}))", ang2)
        out += eq(sl(), x, y, z, m // 2, 2, delay=delay + ticks, color=pal[2])
        # afterglow: a faint lagging copy two ticks later, then glitter drifting off the arc
        m2 = max(10, int(r * abs(A1 - A0) / 0.3))
        ang3 = f"({round(A0, 4)}+{round(A1 - A0, 4)}*t/{m2})"
        x, y, z = pt(f"({r}-{round(0.5 * thick, 3)})", ang3)
        out += eq(sl(), x, y, z, m2, 1, delay=delay + ticks + 1, color=pal[2])
        ang4 = f"({round(A0, 4)}+{round(A1 - A0, 4)}*abs(sin(2.3*t)))"
        x, y, z = pt(f"({r}+0.1+0.25*sin(4.7*t))", ang4)
        y = f"{y}+0.06*floor(t/4)"
        out += eq(sl(), x, y, z, 4, 5, period=3, delay=delay + ticks, particle="crit_magic")
    if chord:
        e0 = [C[i] + r * (u[i] * math.cos(A0) + v[i] * math.sin(A0)) for i in range(3)]
        e1 = [C[i] + r * (u[i] * math.cos(A1) + v[i] * math.sin(A1)) for i in range(3)]
        m = max(10, int(math.dist(e0, e1) / SPACING))
        cd = delay + ticks if chord_delay is None else chord_delay
        # drawn on from the end of the arc back to its start, over 2 ticks
        for kw, k in ((dict(color=pal[1]), m), (dict(particle="end_rod"), m // 2)):
            out += eq(sl(), *[f"{round(e1[i], 3)}+{round(e0[i] - e1[i], 3)}*t/{k - 1}" for i in range(3)],
                      k // 2 if smooth else k, 2 if smooth else 1, delay=cd, **kw)
    return out

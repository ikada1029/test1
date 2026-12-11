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


# ---------------------------------------------------------------- full moon (greatsword)

def windup(sl, delay, ticks=5, at=(0.2, 1.6, 0.5)):
    """The greatsword is raised: light runs up the blade and white motes gather to it."""
    ax, ay, az = at
    out = eq(sl(), f"{ax}-0.2*t/14", f"{ay}+1.2*t/14", f"{az}", 3, ticks, delay=delay, particle="end_rod")
    k = f"(1-floor(t/6)/{ticks})"
    out += eq(sl(), f"{ax}+1.4*{k}*cos(2.4*t)", f"{ay}+0.8+0.9*{k}*sin(1.7*t)", f"{az}+1.4*{k}*sin(2.4*t)", 6, ticks,
              delay=delay, particle="fireworks_spark")
    return out

def ground_impact(sl, delay, c=(2.4, 0.0, 0.0), R=3.0, frames=5, big=False):
    """The ground shakes: a white ring racing out and slowing (two steps per tick), dust puffs
    rolling out behind it, sparks thrown up, and a flash at the centre."""
    cx, _, cz = c
    n = 40
    steps = frames * 2
    k = f"(floor(t/{n})/{steps - 1})"
    rr = f"(0.6+{round(R - 0.6, 3)}*(1-(1-{k})^2))"
    out = eq(sl(), f"{cx}+{rr}*cos(0.1571*t)", "0.12", f"{cz}+{rr}*sin(0.1571*t)", 2 * n, frames, delay=delay,
             particle="end_rod")
    m = 10
    k2 = f"(floor(t/{m})/{frames - 1})"
    rr2 = f"(0.5+{round(R - 0.8, 3)}*(1-(1-{k2})^2))"
    out += eq(sl(), f"{cx}+{rr2}*cos(0.6283*t+0.3*floor(t/{m}))", "0.3", f"{cz}+{rr2}*sin(0.6283*t+0.3*floor(t/{m}))",
              m, frames, delay=delay + 1, particle="cloud")
    out += eq(sl(), f"{cx}+0.9*sin(2.39996*t)", "0.4+1.2*abs(sin(1.7*t))", f"{cz}+0.9*cos(2.39996*t)", 16,
              delay=delay, particle="fireworks_spark")
    out += eq(sl(), f"{cx}", "0.3", f"{cz}", 2 if big else 1, delay=delay,
              particle="explosion_large" if big else "explosion_normal")
    return out

def moon_disc(sl, delay, C, u, v, R, N=150, rim=True, glow=True, ticks=4):
    """A filled full-moon disc around C in the plane (u, v): Fibonacci-spread white points, a few
    faint grey-blue 'maria' patches, a bright rim."""
    u, v = _n(u), _n(v)
    rr = f"({R}*sqrt((t+0.5)/{N}))"
    a = "(2.39996*t)"
    pts = [f"{round(C[i], 3)}+{rr}*({round(u[i], 4)}*cos({a})+{round(v[i], 4)}*sin({a}))" for i in range(3)]
    N = N // ticks * ticks
    out = eq(sl(), *pts, N // ticks, ticks, delay=delay, particle="end_rod")      # blooms outward
    delay = delay + ticks - 1
    # maria: three soft patches
    for k, (du, dv, s) in enumerate(((0.25, 0.2, 0.28), (-0.2, 0.3, 0.22), (0.05, -0.3, 0.3))):
        cc = [C[i] + R * (du * u[i] + dv * v[i]) for i in range(3)]
        r2 = f"({R * s}*sqrt((t+0.5)/14))"
        p2 = [f"{round(cc[i], 3)}+{r2}*({round(u[i], 4)}*cos({a})+{round(v[i], 4)}*sin({a}))" for i in range(3)]
        out += eq(sl(), *p2, 14, delay=delay, color="B8C8E0")
    if rim:
        m = max(24, int(2 * math.pi * R / 0.15))
        m = m // 2 * 2
        rp = [f"{round(C[i], 3)}+{R * 1.04}*({round(u[i], 4)}*cos(6.2832*t/{m})+{round(v[i], 4)}*sin(6.2832*t/{m}))" for i in range(3)]
        out += eq(sl(), *rp, m // 2, 2, delay=delay, particle="fireworks_spark" if glow else "end_rod")
    return out


# ---------------------------------------------------------------- new moon (mobility)

def afterimage(sl, delay, p, n=26):
    """An indigo silhouette of the player left at p (feet): a slim column with a head."""
    x0, _, z0 = p
    out = eq(sl(), f"{x0}+0.18*sin(2.39996*t)", f"0.1+1.5*t/{n}", f"{z0}+0.18*cos(2.39996*t)", n, delay=delay,
             color=BLUE["new"][0], orient=True)
    out += eq(sl(), f"{x0}+0.2*sin(2.39996*t)", f"1.75+0.2*cos(1.7*t)", f"{z0}+0.2*cos(2.39996*t)", 8, delay=delay,
              color=BLUE["new"][1], orient=True)
    return out

def streak(sl, a, b, delay, ticks=2, n=24, white=True):
    """A dash streak from a to b (feet level + chest), drawn over `ticks`."""
    out = ""
    for hgt, kw, cnt in ((1.0, dict(color=BLUE["new"][1]), n), (0.6, dict(color=BLUE["new"][0]), n),
                         (1.3, dict(particle="crit_magic"), n // 3)):
        tot = cnt
        out += eq(sl(), f"{a[0]}+{round(b[0] - a[0], 3)}*t/{tot - 1}", f"{hgt}",
                  f"{a[2]}+{round(b[2] - a[2], 3)}*t/{tot - 1}", cnt // ticks, ticks, delay=delay, **kw)
    if white:
        out += eq(sl(), f"{a[0]}+{round(b[0] - a[0], 3)}*t/9", "1.2", f"{a[2]}+{round(b[2] - a[2], 3)}*t/9", 10,
                  delay=delay + ticks, particle="end_rod")
    return out

def quick_cut(sl, delay, C, v, a0, a1, r=1.8, ticks=2, thick=0.45):
    """A short, fast cut around C (forward = X) in the plane (X, v)."""
    return half_moon(sl, delay, C, X, v, r=r, a0=a0, a1=a1, ticks=ticks, thick=thick, chord=False, pal=BLUE["new"],
                     tip_pow=1.4)


# ---------------------------------------------------------------- the quality standard (full-moon left click)
PHASE_LOOK = {
    # palette for the main band, palette for the lagging afterimage, wind-up ticks, glint/mote particles,
    # spark particle at the hit point
    "full": (WHITE, ("C8DCF5", "DCEAFA", "EEF6FF"), 3, "fireworks_spark", "fireworks_spark"),
    # the cut itself is white-edged in every phase (the moon's light); blue supports it from underneath,
    # more and deeper the less of the moon is lit
    "half": (("7FBFFF", "D6ECFF", "FFFFFF"), ("6FB0F0", "9CCBF5", "C8E2FA"), 2, "fireworks_spark", "fireworks_spark"),
    "crescent": (("3A86F0", "A6D4FF", "F4FAFF"), ("2F74D8", "4F9BEA", "7FBCF2"), 2, "fireworks_spark", "crit_magic"),
    "new": (("2442D6", "6A8CF5", "DCE6FF"), ("1A2FA0", "2440C8", "3A5EE0"), 1, "crit_magic", "fireworks_spark"),
}
# band thickness relative to what the caller asks (the smaller phases get a fuller band so they carry the
# same weight as the full moon's wide blade), sweep ticks, and how many blue support bands lie under it
CUT_THICK = {"full": 1.0, "half": 1.5, "crescent": 1.45, "new": 1.4}
CUT_TICKS = {"full": 5, "half": 4, "crescent": 4, "new": 3}
SUPPORT = {"full": 0, "half": 0, "crescent": 1, "new": 2}


def windup_phase(sl, delay, phase, ticks=None, at=(0.2, 1.6, 0.5)):
    """The blade is raised: a light runs up it and motes gather to it, in the phase's colours."""
    pal, _, wt, mote, _ = PHASE_LOOK[phase]
    ticks = ticks or wt
    ax, ay, az = at
    glint = dict(particle="end_rod") if phase in ("full", "half") else dict(color=pal[2])
    out = eq(sl(), f"{ax}-0.2*t/{3 * ticks}", f"{ay}+1.0*t/{3 * ticks}", f"{az}", 3, ticks, delay=delay, **glint)
    k = f"(1-floor(t/6)/{ticks})"
    out += eq(sl(), f"{ax}+1.2*{k}*cos(2.4*t)", f"{ay}+0.7+0.8*{k}*sin(1.7*t)", f"{az}+1.2*{k}*sin(2.4*t)", 6, ticks,
              delay=delay, particle=mote)
    return out


def hit_sparks(sl, delay, p, phase, n=14, big=False):
    """Sparks and glitter bursting where the blade passes the front, with a small ring."""
    _, _, _, _, spark = PHASE_LOOK[phase]
    x0, y0, z0 = p
    out = eq(sl(), f"{x0}+0.5*sin(3.1*t)", f"{y0}+0.7*sin(2.39996*t)", f"{z0}+0.7*cos(2.39996*t)", n, delay=delay,
             particle=spark)
    out += eq(sl(), f"{x0}+0.2*sin(5*t)", f"{y0}+(0.25+0.35*floor(t/16))*sin(0.3927*t)",
              f"{z0}+(0.25+0.35*floor(t/16))*cos(0.3927*t)", 16, 3, delay=delay,
              **(dict(particle="end_rod") if phase in ("full", "half") else dict(color=PHASE_LOOK[phase][0][2])))
    if big:
        out += eq(sl(), f"{x0}", f"{y0}", f"{z0}", 1, delay=delay, particle="explosion_normal")
    return out


def _arc_pt(C, u, v, rad, a):
    return [f"{round(C[i], 3)}+{rad}*({round(u[i], 4)}*cos({a})+{round(v[i], 4)}*sin({a}))" for i in range(3)]


def half_disc(sl, delay, C, u, v, r, a0, a1, N=0):
    """Half-moon accent: the rim of the swept sector flashes white; with N > 0 the sector also fills
    with light for a moment, blooming outward from the centre over two ticks (golden-angle spread)."""
    u, v = _n(u), _n(v)
    A0, A1 = math.radians(a0), math.radians(a1)
    out = ""
    if N:
        N = N // 2 * 2
        a = f"({round(A0, 4)}+{round(A1 - A0, 4)}*(t*0.618034-floor(t*0.618034)))"
        out += eq(sl(), *_arc_pt(C, u, v, f"({round(0.95 * r, 3)}*sqrt((t+0.5)/{N}))", a), N // 2, 2, delay=delay,
                  color="F2F8FF")
        out += eq(sl(), *_arc_pt(C, u, v, f"({round(0.95 * r, 3)}*sqrt((t+0.5)/{N // 2}))", a), N // 4, 2,
                  delay=delay, particle="end_rod")
    m = max(12, int(r * abs(A1 - A0) / 0.2))
    out += eq(sl(), *_arc_pt(C, u, v, f"{round(r * 1.02, 3)}", f"({round(A0, 4)}+{round(A1 - A0, 4)}*t/{m - 1})"), m,
              delay=delay + 1, color="FFFFFF")
    return out


def slash_marks(sl, delay, p, phase="crescent", n=2, L=1.7, big=False):
    """Crescent accent (참격): sharp straight cut-marks crossing in the air at the hit point, drawn
    on in two ticks - a white core, a blue underline and a few sparks."""
    pal = PHASE_LOOK[phase][0]
    x0, y0, z0 = p
    out = ""
    if big:
        n, L = n + 1, L * 1.3
    for k in range(n):
        ang = math.radians(-35 + 70 * k / max(1, n - 1)) if n > 1 else 0.0
        dy, dz = math.cos(ang), math.sin(ang)
        m = max(10, int(L / 0.1))
        for off, kw, cnt in ((0.0, dict(color="FFFFFF"), m), (-0.08, dict(color=pal[0]), m),
                             (0.0, dict(particle="fireworks_spark"), m // 3)):
            s_ = f"(t/{cnt - 1}-0.5)"
            out += eq(sl(), f"{x0}+0.1*{s_}", f"{y0}+{round(L * dy, 3)}*{s_}+{off}",
                      f"{z0}+{round(L * dz, 3)}*{s_}", cnt // 2, 2, delay=delay + k, **kw)
    return out


def razor(sl, delay, C, u, v, r, a0, a1, big=False):
    """New-moon accent: a razor-thin white flash along the whole arc the instant the blade passes,
    then indigo smoke peeling off it."""
    u, v = _n(u), _n(v)
    A0, A1 = math.radians(a0), math.radians(a1)
    m = max(16, int(r * abs(A1 - A0) / 0.12))
    ang = f"({round(A0, 4)}+{round(A1 - A0, 4)}*t/{m - 1})"
    out = eq(sl(), *_arc_pt(C, u, v, f"({r}+0.12)", ang), m, delay=delay, particle="fireworks_spark")
    out += eq(sl(), *_arc_pt(C, u, v, f"({r}+0.05)", ang), m, delay=delay, color="F0F4FF")
    k = 8 if big else 5
    ang2 = f"({round(A0, 4)}+{round(A1 - A0, 4)}*(t+0.5)/{k})"
    out += eq(sl(), *_arc_pt(C, u, v, f"({r}-0.2)", ang2), k, delay=delay + 1, particle="smoke_large")
    return out


def hq_cut(sl, delay, phase, v, a0, a1, r, ticks=None, thick=0.7, C=(0.0, 1.3, 0.0), u=X, chord=False,
           windup=True, sparks=True, big=False, tip_pow=None, white_edge=True, accent=True):
    """One cut at the full-moon-left-click standard: wind-up -> eased, tapered, white-edged main band
    with follow-through, afterglow and glitter -> a lagging afterimage band and blue support bands
    underneath -> sparks where the blade passes the front -> the phase's accent (half: the swept
    half-disc fills with light; crescent: cut-marks in the air; new: a razor flash and smoke).
    Returns (text, tick the blade passes the front)."""
    pal, ghost, wt, _, _ = PHASE_LOOK[phase]
    ticks = ticks or CUT_TICKS[phase]
    thick = round(thick * CUT_THICK[phase], 3)
    tp = tip_pow if tip_pow is not None else {"full": 0.9, "half": 0.7, "crescent": 1.3, "new": 1.2}[phase]
    w = wt if windup else 0
    t0 = delay + w
    out = windup_phase(sl, delay, phase) if windup else ""
    out += half_moon(sl, t0, C, u, v, r=r, a0=a0, a1=a1, ticks=ticks, thick=thick, chord=chord, pal=pal,
                     tip_pow=tp, white=white_edge)
    out += half_moon(sl, t0 + max(1, ticks // 2), C, u, v, r=r - 0.25, a0=a0, a1=a1, ticks=ticks,
                     thick=thick * 0.5, chord=False, white=False, pal=ghost, tip_pow=tp + 0.3)
    for k in range(SUPPORT[phase]):                    # deeper blue bands under the cut
        out += half_moon(sl, t0 + 1 + k, C, u, v, r=r - 0.45 - 0.2 * k, a0=a0, a1=a1, ticks=ticks,
                         thick=thick * 0.35, chord=False, white=False, smooth=False,
                         pal=(ghost[0], ghost[0], ghost[1]))
    # where the blade crosses straight ahead (angle 0 lies on u): the hit point and its tick
    front = t0
    p = tuple(C[i] + 0.9 * r * u[i] for i in range(3))
    if (a0 > 0 > a1) or (a0 < 0 < a1):
        frac = a0 / (a0 - a1)
        front = t0 + round(ticks * (1 - (1 - frac) ** 0.5))     # the sweep is eased (1-(1-s)^2)
        if sparks:
            out += hit_sparks(sl, front, p, phase, big=big)
    if accent:
        if phase == "half":
            out += half_disc(sl, t0 + ticks - 1, C, u, v, r, a0, a1)
        elif phase == "crescent" and big:
            out += slash_marks(sl, front, p, phase, big=True)
        elif phase == "new":
            out += razor(sl, front, C, u, v, r, a0, a1, big=big)
    return out, front


def phase_impact(sl, delay, phase, c=(2.4, 0.0, 0.0), R=3.0, big=False):
    """The other phases' answer to the full moon's ground impact, for finishers:
      half     - a half moon stands up in front (filled, flat side down) and a pale ring runs out;
      crescent - a thin crescent glyph flashes overhead and blue-white rings run out;
      new      - darkness bursts: a smoke ring rolls out behind an indigo ring and a white flash."""
    cx, _, cz = c
    pal = PHASE_LOOK[phase][0]
    out = ""
    n, steps = 40, 8
    k = f"(floor(t/{n})/{steps - 1})"
    rr = f"(0.6+{round(R - 0.6, 3)}*(1-(1-{k})^2))"
    # short-lived dust (not end_rod) so the racing ring does not leave a target of still rings behind
    out += eq(sl(), f"{cx}+{rr}*cos(0.1571*t)", "0.12", f"{cz}+{rr}*sin(0.1571*t)", 2 * n, 4, delay=delay,
              color="FFFFFF" if phase == "half" else pal[2])
    out += eq(sl(), f"{cx}+{rr}*cos(0.1571*t+0.08)", "0.08", f"{cz}+{rr}*sin(0.1571*t+0.08)", n, 4, delay=delay + 1,
              color=pal[0])
    out += eq(sl(), f"{cx}+0.9*sin(2.39996*t)", "0.4+1.2*abs(sin(1.7*t))", f"{cz}+0.9*cos(2.39996*t)", 16,
              delay=delay, particle="fireworks_spark")
    if phase == "half":
        Rm = 1.3 if not big else 1.8
        out += half_disc(sl, delay, (cx, 0.15, cz), Y, Z, Rm, -90, 90, N=120 if big else 80)
        m = max(12, int(2 * Rm / 0.12))
        out += eq(sl(), f"{cx}", "0.15", f"{cz}-{Rm}+{round(2 * Rm, 3)}*t/{m - 1}", m, delay=delay, color="FFFFFF")
        out += eq(sl(), f"{cx}", "0.3", f"{cz}", 1, delay=delay, particle="explosion_normal")
    elif phase == "crescent":
        Rw = 1.4 if not big else 1.9
        for off, kw in ((-1.0, dict(color=pal[0])), (-0.45, dict(color=pal[1])), (0.0, dict(color="FFFFFF"))):
            rad = f"({Rw}+{off}*0.45*cos(1.5708*(t/29*2-1)))"
            ph = "(1.1*(t/29*2-1))"
            out += eq(sl(), f"{cx}-{Rw}+{rad}*cos({ph})", f"2.6+{rad}*sin({ph})", f"{cz}", 30, delay=delay, **kw)
        out += eq(sl(), f"{cx}", "0.3", f"{cz}", 1, delay=delay, particle="explosion_normal")
    else:
        m = 10
        k2 = f"(floor(t/{m})/3)"
        rr2 = f"(0.5+{round(R - 0.6, 3)}*(1-(1-{k2})^2))"
        out += eq(sl(), f"{cx}+{rr2}*cos(0.6283*t+0.3*floor(t/{m}))", "0.35",
                  f"{cz}+{rr2}*sin(0.6283*t+0.3*floor(t/{m}))", m, 4, delay=delay + 1, particle="smoke_large")
        out += eq(sl(), f"{cx}+0.35*cos(0.5236*t)", "1.0+0.9*sin(0.5236*t)", f"{cz}", 12, delay=delay,
                  particle="fireworks_spark")
        out += eq(sl(), f"{cx}", "0.4", f"{cz}", 2 if big else 1, delay=delay, particle="explosion_normal")
    return out


# ---------------------------------------------------------------- right clicks: straight, forward blows
# (left click sweeps arcs around the body; right click drives one blow forward, so the two never read alike)

def rolling_crescent(sl, delay, x0=1.0, speed=1.1, frames=8, R=1.0, span=220, thick=0.35, pal=BLUE["crescent"],
                     sub=2, per=None):
    """A crescent standing upright like a wheel and rolling forward along the ground (x0 -> x0 +
    speed * frames), spinning as it rolls (top edge forward), sparks where it touches the ground."""
    Phi = math.radians(span)
    per = per or max(14, int(R * Phi / SPACING))
    blk = per * sub
    tau = f"floor(t/{blk})"
    q = f"floor((t-{blk}*{tau})/{per})"
    j = f"(t-{blk}*{tau}-{per}*{q})"
    d = f"({speed}*({tau}+{q}/{sub}))"                       # distance rolled
    xc = f"({x0}+{d})"
    rot = f"(1.5708-{d}/{R})"                               # top of the wheel turns forward
    ph = f"({rot}+{round(Phi, 4)}*({j}/{per - 1}-0.5))"
    taper = f"sin(3.1416*{j}/{per - 1})"
    out = ""
    for off, kw in ((-1.0, dict(color=pal[0])), (-0.45, dict(color=pal[1])), (0.0, dict(color="FFFFFF")),
                    (0.12, dict(particle="fireworks_spark"))):
        r = f"({R}+{off}*{thick}*{taper})"
        cnt = blk if "color" in kw else blk
        out += eq(sl(), f"{xc}+{r}*cos({ph})", f"{R + 0.05}+{r}*sin({ph})", "0", cnt, frames, delay=delay,
                  orient=True, **kw)
    # ground contact: sparks and a fading blue groove
    out += eq(sl(), f"{x0}+{speed}*floor(t/4)+0.3*sin(3*t)", "0.1+0.25*abs(sin(1.7*t))", "0.3*cos(2.3*t)", 4, frames,
              delay=delay, particle="crit_magic")
    out += eq(sl(), f"{x0}+{speed}*t/6", "0.06", "0", 6, frames, delay=delay, color=pal[1])
    return out


def thrust_line(sl, delay, x0, x1, y=1.35, ticks=2, pal=WHITE, core="FFFFFF"):
    """A straight thrust of light from x0 to x1 (forward), drawn on over `ticks`, with a blue underline
    and an afterglow that lingers one tick behind."""
    n = max(16, int((x1 - x0) / 0.1)) // ticks * ticks
    s_ = f"(t/{n - 1})"
    out = eq(sl(), f"{x0}+{round(x1 - x0, 3)}*{s_}", f"{y}", "0", n // ticks, ticks, delay=delay, color=core)
    out += eq(sl(), f"{x0}+{round(x1 - x0, 3)}*{s_}", f"{y}-0.07", "0.05*sin(9*t)", n // ticks, ticks, delay=delay,
              color=pal[0])
    out += eq(sl(), f"{x0}+{round(x1 - x0, 3)}*{s_}", f"{y}+0.06", "0", n // ticks // 3, ticks, delay=delay,
              particle="fireworks_spark")
    out += eq(sl(), f"{x0}+{round(x1 - x0, 3)}*t/{n // 2 - 1}", f"{y}", "0", n // 2, delay=delay + ticks,
              color=pal[2])
    return out


def pierce_ring(sl, delay, x, y=1.35, r0=0.3, r1=1.3, frames=3, col="FFFFFF", particle=None):
    """A ring standing across the thrust (in the side-up plane) bursting outward at x."""
    m = 24
    rr = f"({r0}+{round(r1 - r0, 3)}*floor(t/{m})/{max(1, frames - 1)})"
    kw = dict(particle=particle) if particle else dict(color=col)
    return eq(sl(), f"{x}", f"{y}+{rr}*sin(0.2618*t)", f"{rr}*cos(0.2618*t)", m, frames, delay=delay, **kw)

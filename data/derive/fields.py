"""Batch 2: electric fields of point charges, rods, arcs, rings, disks and dipoles.

Each item's `original()` must reproduce the SciBench answer key; build.py checks that before it
writes the lesion and variant answers derived from the same solver. See METHODS_LOG.md step 21.
"""
from __future__ import annotations

import math

import numpy as np

from coulomb import K, E, brentq


def field_at(p, charges):
    """Net field (2-D, N/C) at point p from point charges [(q, (x, y)), ...]."""
    p = np.asarray(p, float)
    f = np.zeros(2)
    for q, s in charges:
        r = p - np.asarray(s, float)
        f += K * q * r / np.linalg.norm(r) ** 3
    return f


def arc_field(lam, R, phi1, phi2, n=20000):
    """Field at the centre of an arc of radius R from angle phi1 to phi2 (rad), density lam."""
    phis = np.linspace(phi1, phi2, n + 1)
    mids = (phis[:-1] + phis[1:]) / 2
    dq = lam * R * (phi2 - phi1) / n
    # each element at R(cos, sin) gives a field at the centre pointing away from it
    return np.array([-np.sum(np.cos(mids)), -np.sum(np.sin(mids))]) * K * dq / R ** 2


def zeros_on_axis(charges, lo, hi, n=200001):
    """All zeros of the axial field of point charges [(q, x)] on (lo, hi), skipping the charges."""
    def ex(x):
        return sum(q * (x - xi) / abs(x - xi) ** 3 for q, xi in charges)
    xs = np.linspace(lo, hi, n)
    out = []
    for a, b in zip(xs[:-1], xs[1:]):
        if any(a <= xi <= b for _, xi in charges):
            continue
        fa, fb = ex(a), ex(b)
        if fb == 0:                 # a zero exactly on a grid point
            out.append(b)
        elif fa * fb < 0:
            out.append(brentq(ex, a, b))
    return out


# fund 22.11: q1 = 2.1e-8 C at 20 cm, q2 = -4.00 q1 at 70 cm; where is E = 0? ---------------
Q2211 = 2.1e-8


def q2211(x2=70.0, extra=None):
    charges = [(1.0, 20.0), (-4.0, x2)] + ([extra] if extra else [])
    return zeros_on_axis(charges, -2000.0, 2000.0)


# fund 22.51: bee (diameter 1.000 cm, +45.0 pC) and pollen grain (40.0 um, -/+1.00 pC) -------
def q2251(grain_d=40.0e-6, gap=0.0, Qbee=45.0e-12, q=1.00e-12, bee_r=0.500e-2):
    r_near = bee_r + gap
    r_far = r_near + grain_d
    return K * Qbee * q * (1 / r_near ** 2 - 1 / r_far ** 2)


# fund 22.73: single charge from the field at two points ------------------------------------
def q2273_variant():
    """Negative charge: E points toward it. E at (3, 3) cm along (4, -3); E at (5, 0) along +x.
    Trace from (3, 3) along +(4, -3) to y = 0; check both magnitudes are consistent."""
    x0 = 3.0 + 4.0 / 3.0 * 3.0
    r1 = math.hypot(x0 - 3.0, 3.0)
    r2 = abs(x0 - 5.0)
    e1 = 7.2 * 5.0
    consistent = math.isclose(e1 * r1 ** 2, 225.0 * r2 ** 2, rel_tol=1e-9)
    return x0, consistent


# fund 22.69: two +12 nC at two vertices of an equilateral triangle (2.0 m) --------------------
def q2269(a=2.0, at_centroid=False):
    pts = [(12e-9, (0, 0)), (12e-9, (a, 0))]
    p = (a / 2, a * math.sqrt(3) / 2) if not at_centroid else (a / 2, a * math.sqrt(3) / 6)
    return np.linalg.norm(field_at(p, pts))


# fund 22.77: -q1 at origin; where to put -4q1 so E(2.0 mm) = 0? -------------------------------
def q2277(ratio=4.0, x0=2.0, q1_sign=-1):
    d = x0 * math.sqrt(ratio)                 # distance of the second charge from x0
    # both negative: fields at x0 must oppose -> second charge on the far side (x > x0)
    if q1_sign < 0:
        return x0 + d
    # +q1 at origin: its field at x0 points +x; the -4q1 field must point -x, i.e. toward it
    # on the left of x0
    return x0 - d


# fund 22.71: 20 nC rod, 4.0 m, bent into an arc of radius 2.0 m ------------------------------
def q2271(R=2.0, L=4.0, Q=20e-9, split=False):
    theta = L / R
    lam = Q / L
    if not split:
        return np.linalg.norm(arc_field(lam, R, -theta / 2, theta / 2))
    # half +10 nC, half -10 nC (same |lambda|)
    f = arc_field(lam, R, 0, theta / 2) + arc_field(-lam, R, -theta / 2, 0)
    return np.linalg.norm(f)


# fund 22.67: 9.0 nC/m from x = 0 to x = 3.0 m ---------------------------------------------
def q2267(x_end=3.0, lam=9.0e-9, point=(4.0, 0.0), n=200000):
    xs = (np.arange(n) + 0.5) * x_end / n
    dq = lam * x_end / n
    r = np.stack([point[0] - xs, np.full_like(xs, point[1])], axis=1)
    d = np.linalg.norm(r, axis=1)
    return np.linalg.norm(np.sum(K * dq * r / d[:, None] ** 3, axis=0))


# fund 22.59: work to turn a dipole -------------------------------------------------------------
def q2259(theta0=64.0, turn=180.0, p=3.02e-25, E_=46.0):
    u = lambda t: -p * E_ * math.cos(math.radians(t))
    return u(theta0 + turn) - u(theta0)


# image 85: two coaxial rings, d = 3.00 R; E(P) = 0 at R from ring 1 ---------------------------
def ring_axial(z, R):
    return z / (z * z + R * R) ** 1.5


def q85(d=3.00, R2=1.0):
    return ring_axial(d - 1.0, R2) / ring_axial(1.0, 1.0)


# image 89: q1 = +1.00 pC at 0, q2 = -2.00 pC at d = 5.00 cm; A at -d, C at 2d ----------------
def q89(q1=1.00e-12, point=-0.05):
    return field_at((point, 0), [(q1, (0, 0)), (-2.00e-12, (0.05, 0))])[0]


# image 91: three quarter arcs in quadrant II: +Q (R), -4Q (2R), +9Q (3R) ---------------------
def q91(q3=9.0, middle_quadrant="II"):
    Q, R = 2.00e-6, 0.100
    quad = {"II": (math.pi / 2, math.pi), "I": (0.0, math.pi / 2)}
    f = np.zeros(2)
    for mult, rad, qd in ((1.0, R, "II"), (-4.0, 2 * R, middle_quadrant), (q3, 3 * R, "II")):
        a, b = quad[qd]
        f += arc_field(mult * Q / (rad * (b - a)), rad, a, b)
    return np.linalg.norm(f)


# image 92: -q at x = -3.00 m, +q at +3.00 m; P at (0, 4.00 m) --------------------------------
def q92(yP=4.00, third=False):
    q = 3.20e-19
    ch = [(-q, (-3.0, 0)), (q, (3.0, 0))] + ([(q, (0, 0))] if third else [])
    return np.linalg.norm(field_at((0, yP), ch))


# image 96: square a = 5.00 cm; q1 +10 (TL), q2 -20 (TR), q3 +20 (BR), q4 -10 (BL) -----------
def q96(q3=20e-9, swap23=False, a=0.05):
    pos = {1: (0, a), 2: (a, a), 3: (a, 0), 4: (0, 0)}
    if swap23:
        pos[2], pos[3] = pos[3], pos[2]
    qs = {1: 10e-9, 2: -20e-9, 3: q3, 4: -10e-9}
    return field_at((a / 2, a / 2), [(qs[i], pos[i]) for i in pos])


# image 99: circle R = 8.50 cm, upper half +q, lower half -q, q = 15.0 pC --------------------
def q99(R=0.0850, opposite_quarters=False):
    q = 15.0e-12
    if not opposite_quarters:
        f = arc_field(q / (math.pi * R), R, 0, math.pi) + arc_field(-q / (math.pi * R), R, math.pi, 2 * math.pi)
    else:   # +q on quadrant II only, -q on quadrant IV only; quadrants I and III empty
        f = (arc_field(q / (math.pi * R / 2), R, math.pi / 2, math.pi)
             + arc_field(-q / (math.pi * R / 2), R, 1.5 * math.pi, 2 * math.pi))
    return np.linalg.norm(f)


# image 102: disk vs ring (inner R/2) at z = 2R, same sigma; % decrease -----------------------
def disk_axial(z, R):
    return 1 - z / math.sqrt(z * z + R * R)


def q102(same_total_charge=False):
    disk = disk_axial(2.0, 1.0)
    ring = disk - disk_axial(2.0, 0.5)
    if same_total_charge:
        ring *= 1.0 / (1.0 - 0.25)
    return 100 * (1 - ring / disk)


# image 107: +1 uC at both base corners; Q at the apex ---------------------------------------
def q107(point="centre"):
    a = 1.0
    base = [(1.0, (-0.5, 0)), (1.0, (0.5, 0))]
    apex = (0, math.sqrt(3) / 2)
    c = (0, math.sqrt(3) / 6)
    p = c if point == "centre" else (0, (apex[1] + c[1]) / 2)
    ey = field_at(p, base)[1]
    per_q = field_at(p, [(1.0, apex)])[1]
    return -ey / per_q          # uC


# image 110: beads on a ring (graphs give bead 1 +, 5.0e4 N/C; bead 2 -, 4.0e4 N/C at -90 deg) --
def q110_variant(theta1=90.0, theta2=-45.0):
    e1 = 5.0e4 * -np.array([math.cos(math.radians(theta1)), math.sin(math.radians(theta1))])
    e2 = 4.0e4 * np.array([math.cos(math.radians(theta2)), math.sin(math.radians(theta2))])
    return np.linalg.norm(e1 + e2)


# image 114: arc of +Q collapsed to a point at R: factor ----------------------------------------
def q114(theta=math.pi):
    return 1.0 / (2 * math.sin(theta / 2) / theta)


# image 117: arc angle theta with E_arc = f E_part ------------------------------------------------
def q117(f=0.500, part_dist=1.0):
    """E_arc/E_part0 = 2 sin(theta/2)/theta, where E_part0 is the point charge at R. With the
    point charge at part_dist R, E_part = E_part0/part_dist^2. Returns theta in degrees,
    searching the branch above 180 deg as the original's answer does."""
    target = f / part_dist ** 2
    g = lambda t: 2 * math.sin(t / 2) / t - target
    return math.degrees(brentq(g, math.pi, 2 * math.pi - 1e-9)) if g(math.pi) > 0 > g(2 * math.pi - 1e-9) \
        else math.degrees(brentq(g, 1e-6, math.pi))


# image 118: q3 = +2e at origin, q1 = +e at (0, a), q2 = +e at (a, 0); P = (a/2, a/2) --------
def q118(a=6.00e-6, q2_sign=+1):
    ch = [(2 * E, (0, 0)), (E, (0, a)), (q2_sign * E, (a, 0))]
    return np.linalg.norm(field_at((a / 2, a / 2), ch))


# image 122: dipole (+q above, -q below) far field direction ------------------------------------
def q122(direction_deg=0.0, r=1000.0, d=1.0):
    u = (math.cos(math.radians(direction_deg)), math.sin(math.radians(direction_deg)))
    p = (r * u[0], r * u[1])
    f = field_at(p, [(1e-9, (0, d / 2)), (-1e-9, (0, -d / 2))])
    return math.degrees(math.atan2(f[1], f[0]))


def q110():
    """From the graphs: E_x(0) = -E_xs with E_x antisymmetric about 90 deg, so bead 1 is
    positive with |E1| = 5.0e4 N/C and bead 2 adds nothing in x (it is on the y axis). At 90 deg
    bead 1 gives -5.0e4 in y, so bead 2 gives E_ys + 5.0e4 = -4.0e4 N/C (pointing -y). Bead 1
    passes +90 deg, so bead 2 sits at -90 deg (and is negative)."""
    e2y = -9.0e4 + 5.0e4
    return -90.0 if e2y < 0 else 90.0


ITEMS = [
    dict(
        problem="fund:Question 22.11",
        original=lambda: q2211()[0],
        lesion=dict(quantity="position of particle 2", find=70, replace=45, unit="cm",
                    answer=lambda: q2211(x2=45.0)[0], answer_unit="cm",
                    why="Separation 50 -> 25 cm; the zero stays at twice the separation from q2 "
                        "but is measured from x = 20 cm: -30 -> -5 cm."),
        variant=dict(
            change="a third particle, +q1, at x = 120 cm; two zeros exist and the one with x < 20 cm is asked for",
            problem_text=r"Three charged particles are fixed to an $x$ axis: particle 1 of charge $q_1=2.1 \times 10^{-8} \mathrm{C}$ is at position $x=20 \mathrm{~cm}$, particle 2 of charge $q_2=-4.00 q_1$ is at position $x=70 \mathrm{~cm}$, and particle 3 of charge $q_3=+q_1$ is at position $x=120 \mathrm{~cm}$. The net electric field produced by the three particles is zero at two points on the axis (other than at infinity). What is the coordinate of the one with $x<20 \mathrm{~cm}$?",
            question="What is the coordinate of the zero-field point with x < 20 cm?",
            value=lambda: q2211(extra=(1.0, 120.0))[0], exp=0, unit=r" $\mathrm{~cm}$", answer_unit="cm",
            target="x < 20 cm where the field of the three particles vanishes",
            changed=["a third particle, +q1, at x = 120 cm", "three contributions must cancel at the zero",
                     "the zero left of particle 1 moves from -30 cm to -36.8 cm"],
            unchanged=["q1 = +2.1e-8 C at x = 20 cm; q2 = -4.00 q1 at x = 70 cm"],
            scene=["q1 = +2.1e-8 C at 20 cm; q2 = -8.4e-8 C at 70 cm; q3 = +2.1e-8 C at 120 cm"],
            evolution=["left of particle 1: q1 and q3 give fields along -x, q2 along +x",
                       "balance: -1/(20 - x)^2 + 4/(70 - x)^2 - 1/(120 - x)^2 = 0 (x in cm)",
                       "x = -36.8 cm; the other zero, at x = 177 cm, is excluded by the question"],
        ),
    ),
    dict(
        problem="fund:Question 22.51",
        original=lambda: q2251(),
        lesion=dict(quantity="diameter of the pollen grain", find=40.0, replace=400, unit="um",
                    answer=lambda: q2251(grain_d=400e-6), answer_unit="N",
                    why="The far-side charge moves from 0.504 to 0.540 cm from the bee's centre: "
                        "the net force grows about 9x, not 10x, since 1/r^2 is not linear."),
        variant=dict(
            change="the grain is held 0.500 cm away from the bee's surface instead of touching it",
            problem_text=r"Assume that a honeybee is a sphere of diameter 1.000 $\mathrm{cm}$ with a charge of $+45.0 \mathrm{pC}$ uniformly spread over its surface. A spherical pollen grain of diameter $40.0 \mu \mathrm{m}$ is held, not touching the bee, with its near side $0.500 \mathrm{~cm}$ from the bee's surface on a line through the bee's center. The bee's charge induces a charge of $-1.00 \mathrm{pC}$ on the near side of the grain and a charge of $+1.00 \mathrm{pC}$ on the far side. What is the magnitude of the net electrostatic force on the grain due to the bee?",
            question="What is the magnitude of the net electrostatic force on the grain due to the bee?",
            value=lambda: q2251(gap=0.500e-2), exp=-11, unit=r"$10^{-11} \mathrm{~N}$", answer_unit="N",
            target="net force on the grain held 0.500 cm from the bee's surface",
            changed=["near-side charge: 0.500 cm from the bee's centre becomes 1.000 cm",
                     "far-side charge: 0.504 cm becomes 1.004 cm",
                     "the difference of the two inverse squares shrinks about 8x"],
            unchanged=["bee: radius 0.500 cm, +45.0 pC on its surface (acts as a point charge outside)",
                       "grain diameter 40.0 um; induced -1.00 pC near side, +1.00 pC far side"],
            scene=["bee: sphere of radius 0.500 cm, +45.0 pC", "grain's near side 0.500 cm from the bee's surface",
                   "-1.00 pC at 1.000 cm and +1.00 pC at 1.004 cm from the bee's centre"],
            evolution=["outside the bee its field is that of a point charge at its centre",
                       "attraction k(45.0 pC)(1.00 pC)/(1.000 cm)^2 minus repulsion at 1.004 cm",
                       "net 3.22e-11 N toward the bee"],
        ),
    ),
    dict(
        problem="fund:Question 22.73",
        original=lambda: 3.0 - 4.0 / 3.0 * 3.0,
        lesion=None,
        no_lesion_reason="Over-determined: the field direction at one point and the field magnitudes at two points each fix the charge's position, so changing any single given makes the state contradict itself and leaves two defensible answers.",
        variant=dict(
            change="the particle is negative and the field data are new: the field points toward the charge",
            problem_text=r"The electric field in an $x y$ plane produced by a negatively charged particle is $7.2(4.0 \hat{\mathrm{i}}-3.0 \hat{\mathrm{j}}) \mathrm{N} / \mathrm{C}$ at the point $(3.0,3.0) \mathrm{cm}$ and $225 \hat{\mathrm{i}} \mathrm{N} / \mathrm{C}$ at the point $(5.0,0) \mathrm{cm}$. What is the $x$ coordinate of the particle?",
            question="What is the x coordinate of the particle?",
            value=lambda: q2273_variant()[0], exp=0, unit=r"$\mathrm{~cm}$ ", answer_unit="cm",
            check=lambda: q2273_variant()[1],
            target="x coordinate of a negative point charge from its field at two points",
            changed=["the particle is negative: its field points toward it, not away",
                     "field at (3.0, 3.0) cm: direction (4, -3) instead of (4, 3)",
                     "second point (5.0, 0) cm with field 225 N/C along +x"],
            unchanged=["a single point charge in the xy plane", "field at (3.0, 3.0) cm has magnitude 36 N/C"],
            scene=["single negative point charge at an unknown position",
                   "E(3.0, 3.0 cm) = 7.2(4.0, -3.0) N/C; E(5.0, 0) = 225 N/C along +x"],
            evolution=["a negative charge's field points toward it",
                       "the field at (5.0, 0) is along +x, so the charge is on the x axis at x > 5.0 cm",
                       "following (4, -3) from (3.0, 3.0) cm reaches y = 0 at x = 7.0 cm",
                       "check: 36 N/C at 5.0 cm and 225 N/C at 2.0 cm both scale as 1/r^2"],
        ),
    ),
    dict(
        problem="fund:Question 22.69",
        original=lambda: q2269(),
        lesion=dict(quantity="edge length of the triangle", find=2.0, replace=3.0, unit="m",
                    answer=lambda: q2269(a=3.0), answer_unit="N/C",
                    why="Each field falls as 1/a^2 (27 -> 12 N/C); the 60 deg geometry is kept."),
        variant=dict(
            change="the field is asked at the triangle's centre, not at the empty third vertex",
            problem_text=r"Two particles, each with a charge of $+12 \mathrm{nC}$, are at two of the vertices of an equilateral triangle with edge length $2.0 \mathrm{~m}$. What is the magnitude of the electric field at the center of the triangle?",
            question="What is the magnitude of the electric field at the center of the triangle?",
            value=lambda: q2269(at_centroid=True), exp=0, unit=r"$\mathrm{~N} / \mathrm{C}$ ", answer_unit="N/C",
            target="field magnitude at the centre of the triangle",
            changed=["field point: third vertex becomes the centre",
                     "distance to each charge: 2.0 m becomes 1.15 m",
                     "angle between the two fields: 60 deg becomes 120 deg"],
            unchanged=["two +12 nC charges at two vertices", "edge length 2.0 m"],
            scene=["equilateral triangle, edge 2.0 m; +12 nC at two vertices",
                   "field point at the centre, 2.0/sqrt(3) = 1.15 m from each charge"],
            evolution=["each charge gives 80.9 N/C at the centre, pointing away from it",
                       "the two fields are 120 deg apart; their sum has the same magnitude as each",
                       "net 80.9 N/C, pointing toward the empty vertex"],
        ),
    ),
    dict(
        problem="fund:Question 22.77",
        original=lambda: q2277(),
        lesion=dict(quantity="charge of the second particle, in units of q1", find=-4, replace=-9, unit="q1",
                    answer=lambda: q2277(ratio=9), answer_unit="mm",
                    why="Equal fields need a distance ratio sqrt(9) = 3: the particle is 6.0 mm "
                        "beyond x = 2.0 mm, at 8.0 mm."),
        variant=dict(
            change="the particle at the origin is positive (+q1): the -4q1 particle must go on the other side",
            problem_text=r"A particle of charge $+q_1$ is at the origin of an $x$ axis. At what location on the axis should a particle of charge $-4 q_1$ be placed so that the net electric field is zero at $x=2.0 \mathrm{~mm}$ on the axis?",
            question="At what location on the axis should the -4q1 particle be placed?",
            value=lambda: q2277(q1_sign=+1), exp=0, unit=r"$\mathrm{~mm}$ ", answer_unit="mm",
            target="position of -4q1 so that E(2.0 mm) = 0 with +q1 at the origin",
            changed=["charge at the origin: -q1 becomes +q1",
                     "at x = 2.0 mm the +q1 field points +x, so the -4q1 field must point -x: toward a charge on the left",
                     "the second particle moves from x = 6.0 mm to x = -2.0 mm"],
            unchanged=["second particle -4q1", "zero point at x = 2.0 mm",
                       "distance ratio 2 : 1 (4.0 mm vs 2.0 mm from the zero point)"],
            scene=["+q1 at the origin; -4q1 at an unknown x; E = 0 at x = 2.0 mm"],
            evolution=["+q1 field at 2.0 mm: along +x",
                       "-4q1 field points toward it, so it must lie left of 2.0 mm",
                       "equal magnitudes: 4.0 mm from the zero point, so x = -2.0 mm"],
        ),
    ),
    dict(
        problem="fund:Question 22.71",
        original=lambda: q2271(),
        lesion=dict(quantity="radius of the arc", find=2.0, replace=3.0, unit="m",
                    answer=lambda: q2271(R=3.0), answer_unit="N/C",
                    why="The arc now subtends 4.0/3.0 = 1.33 rad, so both the prefactor 2k lambda/R "
                        "and sin(theta/2) change."),
        variant=dict(
            change="half of the rod carries +10 nC and the other half -10 nC",
            problem_text=r"A straight rod of length $4.0 \mathrm{~m}$ is bent into a circular arc with a radius of $2.0 \mathrm{~m}$. Charge is distributed uniformly along each half of the rod: one half, from one end to the middle, carries $+10 \mathrm{nC}$, and the other half carries $-10 \mathrm{nC}$. What is the magnitude of the electric field at the center of curvature of the arc?",
            question="What is the magnitude of the electric field at the center of curvature of the arc?",
            value=lambda: q2271(split=True), exp=0, unit=r"$\mathrm{~N} / \mathrm{C}$ ", answer_unit="N/C",
            target="field at the centre of an arc whose halves carry opposite charges",
            changed=["one half of the arc is negative: +10 nC and -10 nC instead of 20 nC total",
                     "the components along the arc's bisector now cancel",
                     "the components perpendicular to the bisector add"],
            unchanged=["rod length 4.0 m, arc radius 2.0 m, so the arc subtends 2.0 rad",
                       "|lambda| = 5.0 nC/m on both halves"],
            scene=["arc of radius 2.0 m subtending 2.0 rad", "one half +10 nC, the other -10 nC, each uniform"],
            evolution=["each half spans 1.0 rad on one side of the bisector",
                       "perpendicular component per half: (k lambda/R)(1 - cos 1.0 rad)",
                       "both halves push it the same way: E = 2(k lambda/R)(1 - cos 1.0) = 20.7 N/C"],
        ),
    ),
    dict(
        problem="fund:Question 22.67",
        original=lambda: q2267(),
        lesion=dict(quantity="end of the line charge", find=3.0, replace=2.0, unit="m",
                    answer=lambda: q2267(x_end=2.0), answer_unit="N/C",
                    why="E = k lambda (1/2.0 - 1/4.0): the nearest charge is now 2.0 m away."),
        variant=dict(
            change="the field point is above the middle of the line, at (1.5 m, 2.0 m), not on the axis",
            problem_text=r"A charge (uniform linear density $=9.0 \mathrm{nC} / \mathrm{m}$ ) lies on a string that is stretched along an $x$ axis from $x=0$ to $x=3.0 \mathrm{~m}$. Determine the magnitude of the electric field at the point $x=1.5 \mathrm{~m}, y=2.0 \mathrm{~m}$.",
            question="What is the magnitude of the electric field at x = 1.5 m, y = 2.0 m?",
            value=lambda: q2267(point=(1.5, 2.0)), exp=0, unit=r" $\mathrm{~N} / \mathrm{C}$", answer_unit="N/C",
            target="field magnitude at (1.5, 2.0) m, on the perpendicular bisector of the line",
            changed=["field point: (4.0, 0) on the axis becomes (1.5, 2.0) m, above the middle",
                     "the x components of the elements now cancel in pairs; only y survives"],
            unchanged=["9.0 nC/m from x = 0 to 3.0 m"],
            scene=["line charge 9.0 nC/m on the x axis from 0 to 3.0 m",
                   "field point 2.0 m above the line's midpoint"],
            evolution=["by symmetry the field points along +y",
                       "E = (2 k lambda/d) sin(alpha), with d = 2.0 m and sin(alpha) = 1.5/2.5",
                       "E = 48.5 N/C"],
        ),
    ),
    dict(
        problem="fund:Question 22.59",
        original=lambda: q2259(),
        lesion=dict(quantity="initial angle of the dipole", find=64, replace=20, unit="deg",
                    answer=lambda: q2259(theta0=20.0), answer_unit="J",
                    why="W = 2 p E cos(theta0): cos 20 deg / cos 64 deg = 2.14."),
        variant=dict(
            change="the dipole is turned by 90 deg (to 154 deg), not 180 deg",
            problem_text=r"How much work is required to turn an electric dipole in a uniform electric field of magnitude $E=46.0 \mathrm{~N} / \mathrm{C}$ from an initial angle of $64^{\circ}$ with the field to a final angle of $154^{\circ}$, if the dipole moment has a magnitude of $p=3.02 \times 10^{-25} \mathrm{C} \cdot \mathrm{m}$?",
            question="How much work is required to turn the dipole from 64 deg to 154 deg?",
            value=lambda: q2259(turn=90.0), exp=-23, unit=r"$10^{-23} \mathrm{~J}$ ", answer_unit="J",
            target="work to turn the dipole from 64 deg to 154 deg",
            changed=["rotation 180 deg becomes 90 deg; final angle 244 deg becomes 154 deg",
                     "the two end energies are no longer equal and opposite"],
            unchanged=["p = 3.02e-25 C m; E = 46.0 N/C; initial angle 64 deg", "U = -pE cos(theta)"],
            scene=["p = 3.02e-25 C m in E = 46.0 N/C", "turned from 64 deg to 154 deg"],
            evolution=["U(64 deg) = -6.09e-24 J", "U(154 deg) = +1.25e-23 J",
                       "W = U_f - U_i = 1.86e-23 J"],
        ),
    ),
    dict(
        problem="85",
        original=lambda: q85(),
        lesion=dict(quantity="ring separation, in units of R", find=3.00, replace=5.00, unit="R",
                    answer=lambda: q85(d=5.00), answer_unit="none",
                    why="P stays R from ring 1 but is now 4R from ring 2, where the ring field "
                        "z/(z^2 + R^2)^(3/2) is much weaker: q1/q2 = 0.161."),
        variant=dict(
            change="ring 2 has radius 2.00R instead of R",
            problem_text=r"Figure 22-47 shows two parallel nonconducting rings with their central axes along a common line. Ring 1 has uniform charge $q_1$ and radius $R$; unlike in the figure, ring 2 has uniform charge $q_2$ and radius $2.00 R$. The rings are separated by distance $d=3.00 R$. The net electric field at point $P$ on the common line, at distance $R$ from ring 1, is zero. What is the ratio $q_1 / q_2$ ?",
            question="What is the ratio q1/q2?",
            value=lambda: q85(R2=2.0), exp=0, unit=" ", answer_unit="none",
            target="q1/q2 with ring 2 of radius 2.00R",
            changed=["ring 2 radius: R becomes 2.00R",
                     "ring 2's field at P: z/(z^2 + (2R)^2)^(3/2) with z = 2R"],
            unchanged=["separation 3.00R; P between the rings, R from ring 1 and 2R from ring 2",
                       "the fields oppose for same-sign charges"],
            scene=["ring 1: radius R; ring 2: radius 2.00R; coaxial, 3.00R apart",
                   "P on the axis, R from ring 1"],
            evolution=["ring 1 at z = R: q1/(2^(3/2) R^2)", "ring 2 at z = 2R with radius 2R: 2 q2/(8^(3/2) R^2)",
                       "q1/q2 = 0.0884/0.354 = 0.250"],
        ),
    ),
    dict(
        problem="89",
        original=lambda: q89(),
        lesion=dict(quantity="charge of particle 1", find=1.00, replace=3.00, unit="pC",
                    answer=lambda: q89(q1=3.00e-12), answer_unit="N/C (x component)",
                    why="q1's contribution triples (-3.60 -> -10.8 N/C) while q2's (+1.80) stays: "
                        "the net is -8.99, not 3x -1.80."),
        variant=dict(
            change="the field is asked at point C (d to the right of particle 2) instead of A",
            problem_text=r"In Fig. 22-69, particle 1 of charge $q_1=1.00 \mathrm{pC}$ and particle 2 of charge $q_2=-2.00 \mathrm{pC}$ are fixed at a distance $d=5.00 \mathrm{~cm}$ apart. In unit-vector notation, what is the net electric field at point $C$?",
            question="In unit-vector notation, what is the net electric field at point C?",
            value=lambda: q89(point=0.10), exp=0, unit=r"$\mathrm{~N} / \mathrm{C} \hat{\mathrm{i}} $ ", answer_unit="N/C (x component)",
            target="net field at point C, d to the right of particle 2",
            changed=["field point: A (d left of q1) becomes C (d right of q2)",
                     "now q2 is the nearer charge, at 5.00 cm; q1 is 10.0 cm away"],
            unchanged=["q1 = +1.00 pC, q2 = -2.00 pC, 5.00 cm apart, q1 on the left"],
            scene=["q1 = +1.00 pC at x = 0; q2 = -2.00 pC at x = 5.00 cm",
                   "C at x = 10.0 cm (figure)"],
            evolution=["q1 at C: 0.899 N/C along +x (away from q1)",
                       "q2 at C: 7.19 N/C along -x (toward q2)",
                       "net (-6.29 N/C) i"],
        ),
    ),
    dict(
        problem="91",
        original=lambda: q91(),
        lesion=dict(quantity="charge on the outer arc, in units of Q", find=9, replace=27, unit="Q",
                    answer=lambda: q91(q3=27), answer_unit="N/C",
                    why="Per-arc contributions are q/r^2: +1, -1, +3 (was +1, -1, +1). The middle "
                        "arc still cancels the inner one, so the net is 3 single-arc units."),
        variant=dict(
            change="the middle arc (-4Q, radius 2R) lies in the first quadrant instead of the second",
            problem_text=r"Figure 22-49 shows three circular arcs centered on the origin of a coordinate system. On each arc, the uniformly distributed charge is given in terms of $Q=2.00 \mu \mathrm{C}$. The radii are given in terms of $R=10.0 \mathrm{~cm}$. Unlike in the figure, the middle arc (radius $2R$, charge $-4Q$) spans the first quadrant, from the positive $x$ axis to the positive $y$ axis; the other two arcs are as drawn. What is the magnitude of the net electric field at the origin due to the arcs?",
            question="What is the magnitude of the net electric field at the origin due to the arcs?",
            value=lambda: q91(middle_quadrant="I"), exp=6, unit=r"$10^6 \mathrm{~N} / \mathrm{C}$ ", answer_unit="N/C",
            target="net field at the origin with the -4Q arc moved to the first quadrant",
            changed=["middle arc: quadrant II becomes quadrant I",
                     "its field (toward it, magnitude one unit) now points along +45 deg",
                     "it no longer cancels the inner arc; the fields are perpendicular"],
            unchanged=["inner arc +Q (R) and outer arc +9Q (3R) in quadrant II",
                       "each arc contributes one unit 2 sqrt(2) kQ/(pi R^2) = 1.62e6 N/C"],
            scene=["+Q on radius R and +9Q on radius 3R, quadrant II", "-4Q on radius 2R, quadrant I"],
            evolution=["quadrant II arcs: 2 units along -45 deg (away from them)",
                       "quadrant I arc (negative): 1 unit along +45 deg (toward it)",
                       "perpendicular: net sqrt(5) units = 3.62e6 N/C"],
        ),
    ),
    dict(
        problem="92",
        original=lambda: q92(),
        lesion=dict(quantity="height of P above the x axis", find=4.00, replace=6.00, unit="m",
                    answer=lambda: q92(yP=6.00), answer_unit="N/C",
                    why="Distance becomes sqrt(45) = 6.71 m and the x fraction 3/6.71: the net "
                        "falls by (5/6.71)^3, not (4/6)^2."),
        variant=dict(
            change="a third particle, +q, at the origin, directly below P",
            problem_text=r"Figure 22-37 shows two charged particles on an $x$ axis: $-q=-3.20 \times 10^{-19} \mathrm{C}$ at $x=-3.00 \mathrm{~m}$ and $q=3.20 \times 10^{-19} \mathrm{C}$ at $x=+3.00 \mathrm{~m}$. A third particle, not shown, of charge $+q$ is at the origin. What is the magnitude of the net electric field produced at point $P$ at $y=4.00 \mathrm{~m}$ ?",
            question="What is the magnitude of the net electric field produced at P?",
            value=lambda: q92(third=True), exp=-10, unit=r"$10^{-10} \mathrm{~N} / \mathrm{C} $ ", answer_unit="N/C",
            target="net field at P with a third charge +q at the origin",
            changed=["third particle +q at the origin, 4.00 m below P",
                     "it adds 1.80e-10 N/C along +y, perpendicular to the original net field"],
            unchanged=["-q at x = -3.00 m and +q at x = +3.00 m; P at (0, 4.00) m",
                       "their net at P: 1.38e-10 N/C along -x"],
            scene=["-q at (-3.00, 0) m, +q at (3.00, 0) m, +q at (0, 0); q = 3.20e-19 C", "P at (0, 4.00) m"],
            evolution=["the pair gives 1.38e-10 N/C along -x", "the origin charge gives kq/(4.00 m)^2 = 1.80e-10 N/C along +y",
                       "net sqrt(1.38^2 + 1.80^2) e-10 = 2.27e-10 N/C"],
        ),
    ),
    dict(
        problem="96",
        original=lambda: q96()[1],
        lesion=dict(quantity="edge length of the square", find=5.00, replace=4.00, unit="cm",
                    answer=lambda: q96(a=0.04)[1], answer_unit="N/C (y component)",
                    why="Each corner is now 2.83 cm from the centre: every field grows by "
                        "(5/4)^2; the cancellations are unchanged."),
        variant=dict(
            change="particles 2 and 3 swap corners: -20 nC at the bottom right, +20 nC at the top right",
            problem_text=r"In Fig. 22-35, the four particles form a square of edge length $a=5.00 \mathrm{~cm}$ and have charges $q_1=+10.0 \mathrm{nC}, q_2=-20.0 \mathrm{nC}, q_3=+20.0 \mathrm{nC}$, and $q_4=-10.0 \mathrm{nC}$. Unlike in the figure, particles 2 and 3 have swapped places: particle 2 is at the bottom right corner and particle 3 at the top right corner. In unit-vector notation, what net electric field do the particles produce at the square's center?",
            question="In unit-vector notation, what net electric field do the particles produce at the square's center?",
            value=lambda: q96(swap23=True)[1], exp=5, unit=r"$10^5 \mathrm{~N} / \mathrm{C} \hat{\mathrm{j}}$ ", answer_unit="N/C (y component)",
            target="net field at the centre after particles 2 and 3 swap corners",
            changed=["q2 (-20 nC) now at the bottom right, q3 (+20 nC) at the top right",
                     "the 20 nC charges' fields now point down (away from +20 above, toward -20 below)",
                     "the net field reverses and grows: along -y"],
            unchanged=["square of side 5.00 cm; q1 +10 nC top left, q4 -10 nC bottom left",
                       "each corner 3.54 cm from the centre"],
            scene=["q1 +10 nC (top left), q3 +20 nC (top right), q2 -20 nC (bottom right), q4 -10 nC (bottom left)"],
            evolution=["10 nC charges: 7.19e4 N/C each; 20 nC: 1.44e5 N/C each",
                       "x components still cancel",
                       "y components: q1 -5.08e4, q3 -1.02e5 (away from both), q2 -1.02e5, q4 -5.08e4 (toward both)",
                       "net (-3.05e5 N/C) j"],
        ),
    ),
    dict(
        problem="99",
        original=lambda: q99(),
        lesion=dict(quantity="radius of the circle", find=8.50, replace=12.0, unit="cm",
                    answer=lambda: q99(R=0.120), answer_unit="N/C",
                    why="E = 4kq/(pi R^2): (8.50/12.0)^2 = 0.502."),
        variant=dict(
            change="each rod is a quarter circle: +q on the second quadrant, -q on the fourth; the rest of the circle is empty",
            problem_text=r"In Fig. 22-51, two curved plastic rods, one of charge $+q$ and the other of charge $-q$, lie on a circle of radius $R=8.50 \mathrm{~cm}$ in an $x y$ plane, with the charge distributed uniformly on both rods. Unlike in the figure, each rod is only a quarter circle: the $+q$ rod spans the second quadrant and the $-q$ rod spans the fourth quadrant, and the first and third quadrants of the circle are empty. If $q=15.0 \mathrm{pC}$, what is the magnitude of the electric field $\vec{E}$ produced at $P$, the center of the circle?",
            question="What is the magnitude of the electric field produced at P, the centre of the circle?",
            value=lambda: q99(opposite_quarters=True), exp=0, unit=r"$\mathrm{~N} / \mathrm{C}$ ", answer_unit="N/C",
            target="field at the centre from +q and -q quarter arcs in opposite quadrants",
            changed=["each rod: a semicircle becomes a quarter circle (charge density doubles)",
                     "+q in quadrant II, -q in quadrant IV: diametrically opposite",
                     "both fields point along -45 deg and add"],
            unchanged=["R = 8.50 cm; q = 15.0 pC on each rod", "a +q arc's field points away from it, a -q arc's toward it"],
            scene=["+15.0 pC on the quadrant II arc, -15.0 pC on the quadrant IV arc, radius 8.50 cm"],
            evolution=["quarter arc at its centre: 2 sqrt(2) k q/(pi R^2) = 16.8 N/C along its bisector",
                       "+q (quadrant II): field toward quadrant IV; -q (quadrant IV): field toward it, also quadrant IV",
                       "net 33.6 N/C along -45 deg"],
        ),
    ),
    dict(
        problem="102",
        original=lambda: q102(),
        lesion=None,
        no_lesion_reason="Both numeric givens are 2.00 (P at 2.00R; inner radius R/2.00), so a changed value cannot be applied unambiguously.",
        variant=dict(
            change="the ring keeps the disk's total charge, not its surface charge density",
            problem_text=r"Suppose you design an apparatus in which a uniformly charged disk of radius $R$ is to produce an electric field. The field magnitude is most important along the central perpendicular axis of the disk, at a point $P$ at distance $2.00 R$ from the disk (Fig. 22-57a). Cost analysis suggests that you switch to a ring of the same outer radius $R$ but with inner radius $R / 2.00$ (Fig. 22-57b). Assume that the ring will carry the same total charge as the original disk, spread uniformly over the ring. If you switch to the ring, by what percentage will you decrease the electric field magnitude at $P$ ?",
            question="By what percentage will the electric field magnitude at P decrease?",
            value=lambda: q102(same_total_charge=True), exp=0, unit=r"$\%$ ", answer_unit="%",
            target="percentage drop at P when the ring keeps the disk's total charge",
            changed=["the ring keeps the total charge: sigma rises by 4/3 (area falls to 3/4)",
                     "ring field = (4/3)(disk field - inner-disk field)"],
            unchanged=["P at 2.00R on the axis; ring inner radius R/2, outer R",
                       "disk axial field (sigma/2 eps0)[1 - z/sqrt(z^2 + R^2)]"],
            scene=["disk of radius R vs ring R/2 to R, same total charge", "P on the axis at 2.00R"],
            evolution=["disk: 0.1056 (units of sigma/2 eps0)", "inner disk: 0.0299; same-sigma ring 0.0757",
                       "scaled by 4/3: 0.1009", "decrease 4.4%"],
        ),
    ),
    dict(
        problem="107",
        original=lambda: q107(),
        lesion=None,
        no_lesion_reason="The two given charges share one value (+1.00 uC), so changing one of them cannot be applied unambiguously.",
        variant=dict(
            change="the field must vanish halfway between the centre and particle 3, not at the centre",
            problem_text=r"In Fig. 22-66, particle 1 (of charge $+1.00 \mu \mathrm{C}$ ), particle 2 (of charge $+1.00 \mu \mathrm{C}$), and particle 3 (of charge $Q$ ) form an equilateral triangle of edge length $a$. For what value of $Q$ (both sign and magnitude) does the net electric field produced by the particles vanish at the point halfway between the center of the triangle and particle 3?",
            question="For what value of Q does the net field vanish halfway between the centre and particle 3?",
            value=lambda: q107(point="mid"), exp=0, unit=r"$\mu \mathrm{C}$ ", answer_unit="uC",
            target="Q that zeroes the field halfway between the centre and particle 3",
            changed=["field point: the centre becomes the midpoint between the centre and particle 3",
                     "particles 1 and 2 are now farther away, at a steeper angle; particle 3 is closer"],
            unchanged=["equilateral triangle of edge a; +1.00 uC at the two base corners; Q at the apex",
                       "the answer does not depend on a"],
            scene=["+1.00 uC at the base corners, Q at the apex", "field point on the symmetry axis, a/sqrt(3) above the base"],
            evolution=["base charges: their x components cancel; the y sum is 2.59 k(1 uC)/a^2 toward particle 3",
                       "particle 3, a/(2 sqrt(3)) away, must push back: Q > 0",
                       "12 kQ/a^2 = 2.59 k(1 uC)/a^2: Q = +0.216 uC"],
        ),
    ),
    dict(
        problem="110",
        original=lambda: q110(),
        lesion=None,
        no_lesion_reason="The answer is set by the graphs' shape (E_x antisymmetric about 90 deg; bead 1's path), not by a number: changing E_xs or E_ys leaves it at -90 deg.",
        variant=dict(
            change="bead 2 is moved to -45 deg; the field at the origin is asked with bead 1 at 90 deg",
            problem_text=r"Two charged beads are on the plastic ring in Fig. 22-44a. Bead 2, which is not shown, is fixed in place on the ring, which has radius $R=60.0 \mathrm{~cm}$. Bead 1, which is not fixed in place, is initially on the $x$ axis at angle $\theta=0^{\circ}$. It is then moved to the opposite side, at angle $\theta=180^{\circ}$, through the first and second quadrants of the $x y$ coordinate system. Figure 22-44b gives the $x$ component of the net electric field produced at the origin by the two beads as a function of $\theta$, and Fig. 22-44c gives the $y$ component of that net electric field. The vertical axis scales are set by $E_{x s}=5.0 \times 10^4 \mathrm{~N} / \mathrm{C}$ and $E_{y s}=-9.0 \times 10^4 \mathrm{~N} / \mathrm{C}$. Suppose bead 2, keeping its charge, is then moved along the ring to $\theta=-45^{\circ}$. With bead 1 at $\theta=90^{\circ}$, what is the magnitude of the net electric field at the origin?",
            question="With bead 2 moved to -45 deg and bead 1 at 90 deg, what is the magnitude of the net electric field at the origin?",
            value=lambda: q110_variant(), exp=4, unit=r"$10^4 \mathrm{~N} / \mathrm{C}$", answer_unit="N/C",
            target="net field at the origin with bead 2 moved to -45 deg and bead 1 at 90 deg",
            changed=["bead 2: -90 deg becomes -45 deg (charge unchanged)",
                     "the target is a field magnitude, not bead 2's angle"],
            unchanged=["graphs b and c, read for the original positions",
                       "bead 1 positive, 5.0e4 N/C at the origin; bead 2 negative, 4.0e4 N/C"],
            scene=["ring R = 60.0 cm; graphs give E_xs = 5.0e4 N/C and E_ys = -9.0e4 N/C",
                   "bead 1 at 90 deg; bead 2 now at -45 deg"],
            evolution=["from the graphs: bead 1 is positive (5.0e4 N/C); bead 2 at -90 deg is negative (4.0e4 N/C)",
                       "bead 1 at 90 deg: (0, -5.0e4) N/C",
                       "bead 2 at -45 deg, field toward it: (2.83e4, -2.83e4) N/C",
                       "net (2.83e4, -7.83e4), magnitude 8.32e4 N/C"],
        ),
    ),
    dict(
        problem="114",
        original=lambda: q114(),
        lesion=None,
        no_lesion_reason="No numeric given: the answer (pi/2) follows from the geometry alone.",
        variant=dict(
            change="the rod is a quarter circle instead of a half circle",
            problem_text=r"Figure 22-52a shows a nonconducting rod with a uniformly distributed charge $+Q$. Unlike in the figure, the rod forms a quarter circle (not a half circle) with radius $R$, and produces an electric field of magnitude $E_{\mathrm{arc}}$ at its center of curvature $P$. If the arc is collapsed to a point at distance $R$ from $P$ (Fig. 22-52b), by what factor is the magnitude of the electric field at $P$ multiplied?",
            question="By what factor is the magnitude of the electric field at P multiplied?",
            value=lambda: q114(theta=math.pi / 2), exp=0, unit=" ", answer_unit="none",
            target="E_point/E_arc for a quarter-circle arc",
            changed=["arc angle: pi becomes pi/2", "E_arc = 2kQ sin(pi/4)/(R^2 pi/2)"],
            unchanged=["charge +Q, radius R; the collapsed charge is at distance R"],
            scene=["+Q on a quarter-circle arc of radius R, P at its centre", "the same +Q as a point at R"],
            evolution=["E_arc = 2kQ sin(theta/2)/(theta R^2) = 0.900 kQ/R^2", "E_point = kQ/R^2",
                       "factor 1/0.900 = 1.11"],
        ),
    ),
    dict(
        problem="117",
        original=lambda: q117(),
        lesion=dict(quantity="required ratio E_arc/E_part", find=0.500, replace=0.750, unit="none",
                    answer=lambda: q117(f=0.750), answer_unit="deg",
                    why="sin(theta/2)/theta = 0.375 must be solved again: 146 deg."),
        variant=dict(
            change="the comparison particle is at 2.00R from P, not R",
            problem_text=r"In Fig. 22-64a, a particle of charge $+Q$ produces an electric field of magnitude $E_{\text {part }}$ at point $P$; unlike in the figure, the particle is at distance $2.00 R$ from $P$. In Fig. 22-64b, that same amount of charge is spread uniformly along a circular arc that has radius $R$ and subtends an angle $\theta$. The charge on the arc produces an electric field of magnitude $E_{\mathrm{arc}}$ at its center of curvature $P$. For what value of $\theta$ does $E_{\text {arc }}=0.500 E_{\text {part }}$ ?",
            question="For what value of theta does E_arc = 0.500 E_part?",
            value=lambda: q117(part_dist=2.0), exp=0, unit=r"$^{\circ}$ ", answer_unit="deg",
            target="arc angle with E_arc = 0.500 E_part, the particle at 2.00R",
            changed=["particle distance: R becomes 2.00R, so E_part falls to kQ/(4R^2)",
                     "condition: sin(theta/2)/theta = 0.0625"],
            unchanged=["arc of radius R carrying +Q; field at its centre 2kQ sin(theta/2)/(R^2 theta)",
                       "required ratio 0.500"],
            scene=["point charge +Q at 2.00R from P", "arc of radius R, angle theta, charge +Q, centred on P"],
            evolution=["E_arc/E_part = 8 sin(theta/2)/theta = 0.500", "sin(theta/2)/theta = 0.0625",
                       "solved numerically: theta = 5.57 rad = 319 deg"],
        ),
    ),
    dict(
        problem="118",
        original=lambda: q118(),
        lesion=dict(quantity="distance a", find=6.00, replace=4.00, unit="um",
                    answer=lambda: q118(a=4.00e-6), answer_unit="N/C",
                    why="Only q3 contributes; it is now a/sqrt(2) = 2.83 um from P: (6/4)^2 = 2.25x."),
        variant=dict(
            change="particle 2 is negative (-e): the fields of particles 1 and 2 no longer cancel at P",
            problem_text=r"In Fig. 22-42, the three particles are fixed in place and have charges $q_1=+e$, $q_2=-e$, and $q_3=+2 e$. Distance $a=6.00 \mu \mathrm{m}$. What is the magnitude of the net electric field at point $P$ due to the particles?",
            question="What is the magnitude of the net electric field at point P due to the particles?",
            value=lambda: q118(q2_sign=-1), exp=0, unit=r" $\mathrm{~N} / \mathrm{C}$", answer_unit="N/C",
            target="net field at P with q2 = -e",
            changed=["q2: +e becomes -e",
                     "at P the fields of q1 (away) and q2 (toward) both point from q1 to q2: they add, 160 N/C",
                     "that sum is perpendicular to q3's field"],
            unchanged=["q3 = +2e at the origin; q1 at (0, a), q2 at (a, 0); a = 6.00 um",
                       "P at (a/2, a/2); q3 gives 160 N/C along the diagonal"],
            scene=["q3 = +2e at (0, 0); q1 = +e at (0, a); q2 = -e at (a, 0); a = 6.00 um", "P at (a/2, a/2)"],
            evolution=["q1 and q2: 80 N/C each, both along (1, -1)/sqrt2: 160 N/C",
                       "q3: 160 N/C along (1, 1)/sqrt2", "perpendicular: net 160 sqrt2 = 226 N/C"],
        ),
    ),
    dict(
        problem="122",
        original=lambda: q122(),
        lesion=None,
        no_lesion_reason="No numeric given: the direction follows from the geometry alone.",
        variant=dict(
            change="P is at distance r along a line 45 deg above the +x axis, not on the bisector",
            problem_text=r"Figure 22-45 shows an electric dipole. Unlike in the figure, point $P$ is not on the $x$ axis: it is at distance $r \gg d$ from the dipole's center, along a line at $45^{\circ}$ above the positive direction of the $x$ axis. What is the direction (relative to the positive direction of the $x$ axis) of the dipole's electric field at $P$?",
            question="What is the direction of the dipole's field at P, relative to the +x axis?",
            value=lambda: q122(45.0), exp=0, unit=r"$^{\circ}$ ", answer_unit="deg",
            target="direction of the far field of a +y dipole at 45 deg above +x",
            changed=["P moves off the bisector to 45 deg above +x",
                     "the field now has a radial part 2kp cos(45)/r^3 as well as the transverse part kp sin(45)/r^3"],
            unchanged=["dipole: +q above, -q below; p along +y", "r >> d"],
            scene=["dipole moment along +y at the origin", "P at distance r along 45 deg"],
            evolution=["polar angle from the dipole axis: 45 deg", "E_r = 2kp cos45/r^3, E_theta = kp sin45/r^3",
                       "E = (kp/r^3)(3 sin45 cos45, 3 sin^2 45 - 1) = (1.5, 0.5) kp/r^3",
                       "direction atan(0.5/1.5) = 18.4 deg"],
        ),
    ),
]

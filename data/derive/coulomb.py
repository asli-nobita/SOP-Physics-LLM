"""Batch 1: Coulomb's law (forces between point charges) and one Newtonian-gravity analogue.

Each item's `original()` must reproduce the SciBench answer key; build.py checks that before it
writes the lesion and variant answers derived from the same solver. See METHODS_LOG.md step 21.
"""
from __future__ import annotations

import math

import numpy as np

K = 8.99e9      # N m^2 / C^2, as in Halliday/Resnick/Walker
E = 1.602e-19   # C
G = 6.67e-11    # N m^2 / kg^2


def brentq(f, a, b, tol=1e-12):
    """Bisection on a sign change in [a, b] (named for scipy's; scipy is not installed)."""
    fa = f(a)
    if fa * f(b) > 0:
        raise ValueError(f"no sign change in [{a}, {b}]")
    for _ in range(200):
        m = (a + b) / 2
        fm = f(m)
        if fa * fm <= 0:
            b = m
        else:
            a, fa = m, fm
        if b - a < tol * max(1.0, abs(m)):
            break
    return (a + b) / 2


def force_on(target, others):
    """Net Coulomb force (2-D vector, N) on charge `target` = (q, (x, y)) from `others`."""
    q0, p0 = target[0], np.asarray(target[1], float)
    f = np.zeros(2)
    for q, p in others:
        r = p0 - np.asarray(p, float)
        f += K * q0 * q * r / np.linalg.norm(r) ** 3
    return f


def field_zero_on_axis(charges, lo, hi):
    """x in (lo, hi) on the x axis where the net field of point charges on the axis vanishes."""
    def ex(x):
        return sum(q * (x - xi) / abs(x - xi) ** 3 for q, xi in charges)
    return brentq(ex, lo, hi)


# --------------------------------------------------------------------------------------------
# fund 21.19: +q and +4.00q, 9.00 cm apart; place particle 3 so all three stay in place
# --------------------------------------------------------------------------------------------

def q2119(ratio=4.00, L=9.00, sign2=+1):
    """x of particle 3 (cm), particle 1 at the origin. sign2=-1 makes particle 2 negative."""
    if sign2 > 0:                       # same signs: between, nearer the smaller charge
        return L / (1 + math.sqrt(ratio))
    d = L / (math.sqrt(ratio) - 1)      # opposite signs: outside, beyond particle 1
    return -d


def q2119_check_equilibrium():
    """Variant: with q3 = -4q at x = -9 cm, all three net forces vanish."""
    q = 1e-9
    pts = [(q, (0.0, 0)), (-4 * q, (0.09, 0)), (-4 * q, (-0.09, 0))]
    return max(abs(force_on(p, [o for o in pts if o is not p])[0]) for p in pts)


# --------------------------------------------------------------------------------------------
# fund 21.61: 80 nC at (0, 3 mm) and (0, -3 mm); 18 nC at (4 mm, 0)
# --------------------------------------------------------------------------------------------

def q2161(x3=4.00e-3, y2=-3.00e-3, Q1=80e-9, Q2=80e-9, q=18e-9):
    return force_on((q, (x3, 0)), [(Q1, (0, 3.00e-3)), (Q2, (0, y2))])


# --------------------------------------------------------------------------------------------
# fund 21.67: -5.00q at x = 0, +2.00q at x = L; where is the net force on particle 3 zero?
# --------------------------------------------------------------------------------------------

def q2167(q1=-5.00, q2=+2.00):
    """x in units of L."""
    charges = [(q1, 0.0), (q2, 1.0)]
    if q1 * q2 < 0:     # outside, beyond the smaller magnitude (particle 2 here)
        return field_zero_on_axis(charges, 1.0 + 1e-9, 1e3)
    return field_zero_on_axis(charges, 1e-9, 1.0 - 1e-9)


# --------------------------------------------------------------------------------------------
# fund 21.47: +6.0 uC at 8.0 m, -4.0 uC at 16 m; Q at 24 m nulls the field at a test point
# --------------------------------------------------------------------------------------------

def q2147(x_neg=16.0, x_test=0.0):
    """Q (uC) at x = 24 m that zeroes the field at x_test."""
    def ex(q, xi):          # x component of the field at x_test, in units of k uC/m^2
        r = x_test - xi
        return q * r / abs(r) ** 3
    existing = ex(6.0, 8.0) + ex(-4.0, x_neg)
    per_uc = ex(1.0, 24.0)
    return -existing / per_uc


# --------------------------------------------------------------------------------------------
# fund 21.63: +30 nC at 0, -40 nC at 72 cm, 42 uC particle released; a = 100 km/s^2; mass?
# --------------------------------------------------------------------------------------------

def q2163(x=0.28, q_far=-40e-9):
    f = force_on((42e-6, (x, 0)), [(30e-9, (0, 0)), (q_far, (0.72, 0))])
    return abs(f[0]) / 1.0e5


# --------------------------------------------------------------------------------------------
# fund 21.9: two identical spheres attract 0.108 N at 50 cm; after sharing, repel 0.0360 N
# --------------------------------------------------------------------------------------------

def q219(F1=0.108, F2=0.0360, r=0.500, n_share=2):
    """Negative initial charge (C). After connection the total charge S is shared equally among
    n_share identical spheres; the two originals then each hold S/n_share."""
    prod = -F1 * r ** 2 / K                         # q1 q2
    each = math.sqrt(F2 * r ** 2 / K)               # charge on each original after sharing
    S = n_share * each
    return (S - math.sqrt(S ** 2 - 4 * prod)) / 2


# --------------------------------------------------------------------------------------------
# image 82: +1.0 uC at 0, -3.0 uC at +10.0 cm; where is the net force on particle 3 zero?
# --------------------------------------------------------------------------------------------

def q82(q1=1.0, extra=None):
    """x in cm. `extra` = (q, x) adds a fixed particle on the axis (variant)."""
    charges = [(q1, 0.0), (-3.0, 10.0)] + ([extra] if extra else [])
    if extra is None:
        return field_zero_on_axis(charges, -1e4, -1e-9)
    return field_zero_on_axis(charges, *VARIANT82_BRACKET)


VARIANT82_EXTRA = (+1.0, -10.0)       # particle 4: +1.0 uC at x = -10.0 cm


def q82_variant_roots():
    """All zeros of the net field on the axis for the variant (to prove the answer unique)."""
    charges = [(1.0, 0.0), (-3.0, 10.0), VARIANT82_EXTRA]
    xs = np.linspace(-500, 500, 400001)
    xs = xs[np.all([np.abs(xs - xi) > 1e-3 for _, xi in charges], axis=0)]
    e = np.array([sum(q * (x - xi) / abs(x - xi) ** 3 for q, xi in charges) for x in xs])
    roots = []
    for a, b, ea, eb in zip(xs[:-1], xs[1:], e[:-1], e[1:]):
        if ea * eb < 0 and not any(a < xi < b for _, xi in charges):
            roots.append(brentq(lambda x: sum(q * (x - xi) / abs(x - xi) ** 3
                                              for q, xi in charges), a, b))
    return roots


VARIANT82_BRACKET = (-10.0 + 1e-6, -1e-6)   # set after inspecting q82_variant_roots()


# --------------------------------------------------------------------------------------------
# image 86: particles 1, 2, 3 on the x axis; net force on 3 is zero; ratio q1/q2
# --------------------------------------------------------------------------------------------

def q86(d13=2.0, d23=1.0, between=False):
    """q1/q2 given the distances from particle 3; `between` = 3 lies between 1 and 2."""
    mag = (d13 / d23) ** 2
    return +mag if between else -mag


# --------------------------------------------------------------------------------------------
# image 101: square of side a; q1 = -q2 = 100 nC, q3 = -q4 = 200 nC; Fx on particle 3
# --------------------------------------------------------------------------------------------

def q101(a=0.050, q4=-200e-9, swap24=False):
    pos = {1: (0, a), 2: (a, a), 4: (a, 0)}
    if swap24:
        pos[2], pos[4] = pos[4], pos[2]
    qs = {1: 100e-9, 2: -100e-9, 4: q4}
    return force_on((200e-9, (0, 0)), [(qs[i], pos[i]) for i in (1, 2, 4)])[0]


# --------------------------------------------------------------------------------------------
# image 104: CsCl cell, edge 0.40 nm; net force on the central Cl-
# --------------------------------------------------------------------------------------------

def q104(edge=0.40e-9, missing=()):
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    c = np.array([0.5, 0.5, 0.5]) * edge
    f = np.zeros(3)
    for n, corner in enumerate(corners):
        if corner in missing:
            continue
        r = c - np.array(corner, float) * edge
        f += K * (-E) * (+E) * r / np.linalg.norm(r) ** 3
    return np.linalg.norm(f)


# --------------------------------------------------------------------------------------------
# image 119: +4e at height d1 above the floor; +6e on the floor, d2 to the right; Fx on 2
# --------------------------------------------------------------------------------------------

def q119(d1=2.00e-3, d2=6.00e-3, with_particle3=False):
    others = [(4 * E, (0, d1))]
    if with_particle3:
        others.append((-4 * E, (0, 0)))
    return force_on((6 * E, (d2, 0)), others)[0]


# --------------------------------------------------------------------------------------------
# image 121: q1 = q2 = +3.20e-19 C at y = +-17.0 cm; q3 moves along x from 0 to 5.0 m;
#            where is |F| on q3 smallest?
# --------------------------------------------------------------------------------------------

def q121(q2=+3.20e-19):
    xs = np.linspace(0.0, 5.0, 50001)
    mags = [np.linalg.norm(force_on((6.40e-19, (x, 0)), [(3.20e-19, (0, 0.17)),
                                                        (q2, (0, -0.17))])) for x in xs]
    return float(xs[int(np.argmin(mags))])


# --------------------------------------------------------------------------------------------
# image 148: 6.0 kg at the origin; 4.0 kg at +y (a = 2.0 cm) and at -x (2a); |F| on particle 1
# --------------------------------------------------------------------------------------------

def q148(y2=0.020, p3=(-0.040, 0.0)):
    m1, m2, m3 = 6.0, 4.0, 4.0
    f = np.zeros(2)
    for m, p in ((m2, (0, y2)), (m3, p3)):
        r = np.asarray(p, float)
        f += G * m1 * m * r / np.linalg.norm(r) ** 3
    return np.linalg.norm(f)


def q148_lesion_both_readings():
    """Lesion a: 2.0 -> 1.0 cm. If the model's scene states particle 3's position directly
    (-4.0 cm), only particle 2 moves; if it writes 2a, both move. Both answers are returned so
    build.py can check they agree within tolerance."""
    return q148(y2=0.010), q148(y2=0.010, p3=(-0.020, 0.0))


# ============================================================================================
# Items: lesion + variant per problem. Values are in the unit the model is shown (the key's
# base unit, after SciBench's power of ten is stripped). Variants: `exp` puts a power of ten
# in the unit, SciBench style, so `value` is the full number and answer_number = value/10^exp.
# ============================================================================================

ITEMS = [
    dict(
        problem="fund:Question 21.19",
        original=lambda: q2119(),
        lesion=dict(quantity="charge of particle 2, in units of q", find=4.00, replace=9.00,
                    unit="q", answer=lambda: q2119(ratio=9.00), answer_unit="cm",
                    why="Force balance on particle 3: (x/(L-x))^2 = 1/9, so x = L/4. The "
                        "balance must be redone; the answer does not scale with the change."),
        variant=dict(
            change="particle 2 is negative (-4.00q): particle 3 must sit outside the pair",
            problem_text=r"Particle 1 of charge $+q$ and particle 2 of charge $-4.00 q$ are held at separation $L=9.00 \mathrm{~cm}$ on an $x$ axis, with particle 1 at the origin and particle 2 at $x=+9.00 \mathrm{~cm}$. If particle 3 of charge $q_3$ is to be located such that the three particles remain in place when released, what must be the $x$ coordinate of particle 3?",
            question="What must be the x coordinate of particle 3?",
            value=lambda: q2119(sign2=-1), exp=0, unit=r"$\mathrm{~cm}$", answer_unit="cm",
            target="x coordinate of particle 3 so that all three stay in place, particle 2 now negative",
            changed=["particle 2's charge: +4.00q becomes -4.00q",
                     "between the pair both forces on particle 3 now point the same way, so it must lie outside the pair, beyond the smaller charge (left of particle 1)",
                     "q3 becomes -4.00q (was -4q/9)"],
            unchanged=["particle 1: +q at the origin", "separation 9.00 cm",
                       "all three particles must be in equilibrium"],
            scene=["particle 1 (+q) at x = 0; particle 2 (-4.00q) at x = +9.00 cm",
                   "particle 3, of unknown charge, somewhere on the x axis"],
            evolution=["between the pair the forces on particle 3 from +q and -4.00q point the same way: no balance there",
                       "outside, the balance point is nearer the smaller charge: left of particle 1",
                       "1/d^2 = 4/(d + 9.00 cm)^2 gives d = 9.00 cm, so x = -9.00 cm",
                       "equilibrium of particle 1 requires q3 = -4.00q; particle 2 is then balanced too"],
            notes="All three net forces vanish with q3 = -4.00q at x = -9.00 cm (checked by script). The equilibrium is unstable, as in the original.",
            check=lambda: q2119_check_equilibrium() < 1e-12,
        ),
    ),
    dict(
        problem="fund:Question 21.61",
        original=lambda: q2161()[0],
        lesion=dict(quantity="x coordinate of particle 3", find=4.00, replace=6.00, unit="mm",
                    answer=lambda: q2161(x3=6.00e-3)[0], answer_unit="N (x component; y is 0)",
                    why="Distance becomes sqrt(6^2 + 3^2) = 6.71 mm and the angle changes: both "
                        "the magnitude of each force and its x fraction must be redone."),
        variant=dict(
            change="particle 2 moved from (0, -3.00 mm) to (0, -6.00 mm): the y components no longer cancel",
            problem_text=r"Three charged particles form a triangle: particle 1 with charge $Q_1=80.0 \mathrm{nC}$ is at $x y$ coordinates $(0,3.00 \mathrm{~mm})$, particle 2 with charge $Q_2=80.0 \mathrm{nC}$ is at $(0,-6.00 \mathrm{~mm})$, and particle 3 with charge $q=18.0 \mathrm{nC}$ is at $(4.00 \mathrm{~mm}, 0)$. What is the magnitude of the net electrostatic force on particle 3 due to the other two particles?",
            question="What is the magnitude of the net electrostatic force on particle 3 due to the other two particles?",
            value=lambda: float(np.linalg.norm(q2161(y2=-6.00e-3))), exp=0, unit=r" $\mathrm{~N}$", answer_unit="N",
            target="magnitude of the net force on particle 3 with particle 2 moved to (0, -6.00 mm)",
            changed=["particle 2: (0, -3.00 mm) becomes (0, -6.00 mm)",
                     "particle 3 is now 7.21 mm from particle 2 (was 5.00 mm)",
                     "the y components no longer cancel; the net force has a -y component"],
            unchanged=["Q1 = Q2 = +80.0 nC; q = +18.0 nC", "particle 1 at (0, 3.00 mm); particle 3 at (4.00 mm, 0)",
                       "both forces on particle 3 are repulsive"],
            scene=["Q1 = +80.0 nC at (0, 3.00) mm; Q2 = +80.0 nC at (0, -6.00) mm; q = +18.0 nC at (4.00, 0) mm"],
            evolution=["force from Q1: 0.518 N along (4, -3)/5, i.e. (0.414, -0.311) N",
                       "force from Q2: r = 7.21 mm, 0.249 N along (4, 6)/7.21, i.e. (0.138, 0.207) N",
                       "net force (0.552, -0.104) N",
                       "magnitude 0.562 N"],
        ),
    ),
    dict(
        problem="fund:Question 21.67",
        original=lambda: q2167(),
        lesion=dict(quantity="charge of particle 2, in units of q", find=2.00, replace=4.00,
                    unit="q", answer=lambda: q2167(q2=4.00), answer_unit="L",
                    why="5/x^2 = 4/(x - L)^2 gives x = 9.47 L: the balance point moves far out as "
                        "the two magnitudes approach each other. Not a rescaling."),
        variant=dict(
            change="particle 2 is negative (-2.00q): both charges have the same sign, so particle 3 sits between them",
            problem_text=r"In Fig. 21-26, particle 1 of charge $-5.00 q$ and particle 2 of charge $-2.00 q$ are held at separation $L$ on an $x$ axis. If particle 3 of unknown charge $q_3$ is to be located such that the net electrostatic force on it from particles 1 and 2 is zero, what must be the $x$ coordinate of particle 3?",
            question="What must be the x coordinate of particle 3?",
            value=lambda: q2167(q2=-2.00), exp=0, unit=r" $L$", answer_unit="L",
            target="x coordinate where the net force on particle 3 vanishes, with both charges negative",
            changed=["particle 2's charge: +2.00q becomes -2.00q",
                     "same-sign charges: the balance point lies between them, not outside",
                     "it lies nearer the smaller magnitude (particle 2)"],
            unchanged=["particle 1: -5.00q at the origin; particle 2 at x = L", "particle 3 has unknown charge"],
            scene=["particle 1 (-5.00q) at the origin; particle 2 (-2.00q) at x = L"],
            evolution=["same signs: the two forces on particle 3 oppose only between the charges",
                       "5/x^2 = 2/(L - x)^2 gives x/(L - x) = sqrt(2.5) = 1.58",
                       "x = 0.613 L"],
        ),
    ),
    dict(
        problem="fund:Question 21.47",
        original=lambda: q2147(),
        lesion=dict(quantity="position of the -4.0 uC charge", find=16.0, replace=12.0, unit="m",
                    answer=lambda: q2147(x_neg=12.0), answer_unit="uC",
                    why="The -4.0 uC field at the origin grows from 4/256 to 4/144: Q = -576 "
                        "(6/64 - 4/144) = -38 uC."),
        variant=dict(
            change="the field must vanish at x = 12 m (between the two charges), not at the origin",
            problem_text=r"Point charges of $+6.0 \mu \mathrm{C}$ and $-4.0 \mu \mathrm{C}$ are placed on an $x$ axis, at $x=8.0 \mathrm{~m}$ and $x=16 \mathrm{~m}$, respectively. What charge must be placed at $x=24 \mathrm{~m}$ so that any charge placed at $x=12 \mathrm{~m}$ would experience no electrostatic force?",
            question="What charge must be placed at x = 24 m so that any charge placed at x = 12 m would experience no electrostatic force?",
            value=lambda: q2147(x_test=12.0), exp=0, unit=r" $\mu \mathrm{C}$", answer_unit="uC",
            target="charge at x = 24 m that makes the field at x = 12 m zero",
            changed=["test point: the origin becomes x = 12 m, between the two charges",
                     "at x = 12 m both existing fields point in +x (away from +6.0 uC, toward -4.0 uC)",
                     "the needed charge is positive (it must push the field toward -x)"],
            unchanged=["+6.0 uC at x = 8.0 m; -4.0 uC at x = 16 m; unknown Q at x = 24 m",
                       "condition: zero net field at the test point"],
            scene=["+6.0 uC at x = 8.0 m; -4.0 uC at x = 16 m; unknown Q at x = 24 m",
                   "the net field at x = 12 m must be zero"],
            evolution=["+6.0 uC, 4 m away: field along +x, proportional to 6/16",
                       "-4.0 uC, 4 m away: field along +x (toward it), proportional to 4/16",
                       "existing field 0.625 k uC/m^2 along +x; Q, 12 m to the right, must give -x, so Q > 0",
                       "Q/144 = 0.625, Q = +90 uC"],
        ),
    ),
    dict(
        problem="fund:Question 21.63",
        original=lambda: q2163(),
        lesion=dict(quantity="release position of the 42 uC particle", find=28, replace=50, unit="cm",
                    answer=lambda: q2163(x=0.50), answer_unit="kg",
                    why="Distances become 0.50 m and 0.22 m: the attraction to -40 nC now "
                        "dominates; both forces must be recomputed."),
        variant=dict(
            change="the particle is released at x = -28 cm, outside the pair, where the two forces oppose",
            problem_text=r"Two point charges of $30 \mathrm{nC}$ and $-40 \mathrm{nC}$ are held fixed on an $x$ axis, at the origin and at $x=72 \mathrm{~cm}$, respectively. A particle with a charge of $42 \mu \mathrm{C}$ is released from rest at $x=-28 \mathrm{~cm}$, to the left of the origin. If the initial acceleration of the particle has a magnitude of $100 \mathrm{~km} / \mathrm{s}^2$, what is the particle's mass?",
            question="What is the particle's mass?",
            value=lambda: q2163(x=-0.28), exp=-6, unit=r" $10^{-6} \mathrm{~kg}$", answer_unit="kg",
            target="mass of the particle released at x = -28 cm",
            changed=["release point: x = +28 cm becomes x = -28 cm (outside the pair)",
                     "distance to the -40 nC charge: 0.44 m becomes 1.00 m",
                     "the two forces now oppose: repulsion from +30 nC points -x, attraction to -40 nC points +x"],
            unchanged=["+30 nC at the origin; -40 nC at x = 72 cm", "particle charge +42 uC, released from rest",
                       "initial acceleration 100 km/s^2"],
            scene=["+30 nC at x = 0; -40 nC at x = 72 cm",
                   "+42 uC particle released from rest at x = -28 cm; |a| = 100 km/s^2"],
            evolution=["repulsion from +30 nC, 0.28 m away: 0.144 N along -x",
                       "attraction to -40 nC, 1.00 m away: 0.0151 N along +x",
                       "net 0.129 N along -x",
                       "m = F/a = 1.29e-6 kg"],
        ),
    ),
    dict(
        problem="fund:Question 21.9",
        original=lambda: q219() * 1e6,
        lesion=dict(quantity="initial attractive force", find=0.108, replace=0.216, unit="N",
                    answer=lambda: q219(F1=0.216) * 1e6, answer_unit="uC",
                    why="q1 q2 doubles in magnitude to -6.00e-12 C^2 while q1 + q2 stays 2.00 uC: "
                        "the quadratic must be re-solved (roots +3.65 and -1.65 uC)."),
        variant=dict(
            change="a third identical, uncharged sphere shares the charge before the wires are removed",
            problem_text=r"Two identical conducting spheres, fixed in place, attract each other with an electrostatic force of $0.108 \mathrm{~N}$ when their center-to-center separation is $50.0 \mathrm{~cm}$. A third identical conducting sphere, initially uncharged, is then connected to both of them by thin conducting wires. The wires are removed and the third sphere is taken far away. The two original spheres, still $50.0 \mathrm{~cm}$ apart, now repel each other with an electrostatic force of $0.0360 \mathrm{~N}$. Of the initial charges on the two original spheres, with a positive net charge, what was the negative charge on one of them?",
            question="Of the initial charges on the two original spheres, what was the negative charge on one of them?",
            value=lambda: q219(n_share=3) * 1e6, exp=0, unit=r"$ \mu \mathrm{C}$", answer_unit="uC",
            target="the negative initial charge, when a third identical sphere takes a share",
            changed=["stage 2: the total charge is shared among three identical spheres, not two",
                     "after sharing each original sphere holds S/3, so the total S = 3.00 uC (was 2.00 uC)",
                     "the third sphere carries away 1.00 uC"],
            unchanged=["identical conducting spheres, 50.0 cm apart",
                       "initial attraction 0.108 N, so q1 q2 = -3.00e-12 C^2",
                       "final repulsion 0.0360 N, so each original holds 1.00 uC afterwards"],
            scene=["two identical conducting spheres 50.0 cm apart attract with 0.108 N",
                   "a third identical uncharged sphere is wired to both, then removed",
                   "the two then repel with 0.0360 N; net initial charge positive"],
            evolution=["stage 1: q1 q2 = -F r^2/k = -3.00e-12 C^2",
                       "stage 2: three identical spheres share S equally",
                       "stage 3: each original holds 1.00 uC, so S = 3.00 uC",
                       "q1, q2 = (3.00 +- sqrt(9.00 + 12.0))/2 uC = +3.79 and -0.792 uC"],
        ),
    ),
    dict(
        problem="82",
        original=lambda: q82(),
        lesion=dict(quantity="charge of particle 1", find=1.0, replace=2.0, unit="uC",
                    answer=lambda: q82(q1=2.0), answer_unit="cm",
                    why="2/d^2 = 3/(d + 10)^2 gives d = 44.5 cm: as the magnitudes approach each "
                        "other the balance point moves far out. Not a rescaling."),
        variant=dict(
            change="a fourth fixed particle (+1.0 uC) at x = -10.0 cm; particle 3 between it and particle 1",
            problem_text=r"In Fig. 21-26, particle 1 of charge $+1.0 \mu \mathrm{C}$ and particle 2 of charge $-3.0 \mu \mathrm{C}$ are held at separation $L=10.0 \mathrm{~cm}$ on an $x$ axis. Unlike in the figure, a fourth particle of charge $+1.0 \mu \mathrm{C}$ is also held fixed on the $x$ axis, at distance $L$ to the left of particle 1. Particle 3, of unknown charge $q_3$, is to be placed on the $x$ axis between the fourth particle and particle 1 such that the net electrostatic force on it from the other three particles is zero. What must be the $x$ coordinate of particle 3?",
            question="What must be the x coordinate of particle 3?",
            value=lambda: q82(extra=VARIANT82_EXTRA), exp=0, unit=" cm", answer_unit="cm",
            target="x of particle 3, between the added particle and particle 1, where its net force is zero",
            changed=["a fourth fixed particle, +1.0 uC, at x = -10.0 cm",
                     "particle 3 is now looked for between the fourth particle and particle 1",
                     "three contributions must balance, not two"],
            unchanged=["particle 1: +1.0 uC at the origin (on the y axis in the figure)",
                       "particle 2: -3.0 uC at x = +10.0 cm"],
            scene=["particle 4: +1.0 uC at x = -10.0 cm (not in the figure)",
                   "particle 1: +1.0 uC at x = 0; particle 2: -3.0 uC at x = +10.0 cm",
                   "particle 3 lies between x = -10.0 cm and x = 0"],
            evolution=["between particles 4 and 1, particle 4 pushes a positive test charge toward +x, particle 1 toward -x, particle 2 pulls toward +x",
                       "balance: 1/(x + 10)^2 - 1/x^2 + 3/(10 - x)^2 = 0 (x in cm, -10 < x < 0)",
                       "x = -4.56 cm",
                       "uniqueness: the only other zero on the axis is at x = -74.7 cm, outside the stated interval"],
            notes="Two zeros exist on the full axis (-74.7 cm and -4.56 cm); the text restricts particle 3 to between particle 4 and particle 1, so the answer is unique.",
        ),
    ),
    dict(
        problem="86",
        original=lambda: q86(),
        lesion=None,
        no_lesion_reason="The only given is the relation L23 = L12; the scene holds no number whose change the runner can apply automatically.",
        variant=dict(
            change="particle 3 lies between particles 1 and 2, twice as far from 1 as from 2",
            problem_text=r"In Fig. 21-23, three charged particles lie on an $x$ axis. Particles 1 and 2 are fixed in place. Unlike in the figure, particle 3 lies between particles 1 and 2, and its distance from particle 1 is twice its distance from particle 2. Particle 3 is free to move, but the net electrostatic force on it from particles 1 and 2 happens to be zero. What is the ratio $q_1 / q_2$ ?",
            question="What is the ratio q1/q2?",
            value=lambda: q86(between=True), exp=0, unit=" ", answer_unit="none",
            target="q1/q2 with particle 3 between particles 1 and 2, d13 = 2 d23",
            changed=["particle 3 moves from beyond particle 2 to between particles 1 and 2",
                     "distances: d13 = 2 d23 (was d13 = 2L, d23 = L with 3 outside)",
                     "particles 1 and 2 are now on opposite sides of particle 3, so the forces cancel only with the same sign"],
            unchanged=["particles 1 and 2 fixed on the x axis", "net force on particle 3 is zero",
                       "distance ratio 2 : 1"],
            scene=["particle 3 between particles 1 and 2 on the x axis", "d13 = 2 d23"],
            evolution=["opposite sides: the two forces oppose only if q1 and q2 have the same sign",
                       "|q1|/(2d)^2 = |q2|/d^2 gives |q1| = 4|q2|",
                       "q1/q2 = +4.00"],
            notes="The magnitude is unchanged from the original (4); only the sign flips. A model that keeps the drawn order answers -4.00, which matches_original detects.",
        ),
    ),
    dict(
        problem="101",
        original=lambda: q101(),
        lesion=dict(quantity="charge of particle 4", find=-200, replace=-400, unit="nC",
                    answer=lambda: q101(q4=-400e-9), answer_unit="N",
                    why="Only particle 4's pull doubles (0.144 -> 0.288 N); particle 2's diagonal "
                        "contribution (0.025 N) is unchanged, so the total does not double."),
        variant=dict(
            change="particles 2 and 4 swap places: -100 nC on the x axis, -200 nC on the diagonal",
            problem_text=r"In Fig. 21-25, the particles have charges $q_1=-q_2=100 \mathrm{nC}$ and $q_3=-q_4=200 \mathrm{nC}$, and distance $a=5.0 \mathrm{~cm}$. Unlike in the figure, particles 2 and 4 have swapped places: particle 2 is at the bottom right corner, on the $x$ axis, and particle 4 is at the top right corner. What is the $x$ component of the net electrostatic force on particle 3?",
            question="What is the x component of the net electrostatic force on particle 3?",
            value=lambda: q101(swap24=True), exp=0, unit=r" $\mathrm{~N}$", answer_unit="N",
            target="x component of the net force on particle 3 after particles 2 and 4 swap corners",
            changed=["particle 2 (-100 nC) now at (a, 0); particle 4 (-200 nC) now at (a, a)",
                     "the on-axis pull on particle 3 comes from -100 nC: 0.0719 N",
                     "the diagonal pull comes from -200 nC: 0.0719 N, x component 0.0509 N"],
            unchanged=["square of side 5.0 cm; particle 3 (+200 nC) at the origin; particle 1 (+100 nC) at (0, a)",
                       "particle 1 still pushes particle 3 straight down: no x component"],
            scene=["particle 3: +200 nC at (0, 0); particle 1: +100 nC at (0, a)",
                   "particle 2: -100 nC at (a, 0); particle 4: -200 nC at (a, a); a = 5.0 cm"],
            evolution=["particle 1: repulsion along -y, no x component",
                       "particle 2: attraction along +x, 0.0719 N",
                       "particle 4: attraction along the diagonal, 0.0719 N, x component 0.0509 N",
                       "net x component 0.123 N"],
        ),
    ),
    dict(
        problem="104",
        original=lambda: q104(),
        lesion=None,
        no_lesion_reason="The answer (0) is fixed by symmetry: changing the edge length or the ion charges leaves it 0, so a lesion cannot separate 'tracked' from 'unchanged'.",
        variant=dict(
            change="the two Cs+ ions at the ends of one cube edge are missing",
            problem_text=r"In crystals of the salt cesium chloride, cesium ions $\mathrm{Cs}^{+}$ form the eight corners of a cube and a chlorine ion $\mathrm{Cl}^{-}$ is at the cube's center (Fig. 21-36). The edge length of the cube is $0.40 \mathrm{~nm}$. The $\mathrm{Cs}^{+}$ ions each have a charge of $+e$, and the $\mathrm{Cl}^{-}$ ion has a charge of $-e$. Suppose the crystal has a defect: the two $\mathrm{Cs}^{+}$ ions at the two ends of one edge of the cube are missing. What is the magnitude of the net electrostatic force exerted on the $\mathrm{Cl}^{-}$ ion by the six remaining $\mathrm{Cs}^{+}$ ions?",
            question="What is the magnitude of the net electrostatic force exerted on the Cl- ion by the six remaining Cs+ ions?",
            value=lambda: q104(missing=((0, 0, 0), (1, 0, 0))), exp=-9, unit=r" $10^{-9} \mathrm{~N}$", answer_unit="N",
            target="net force on the central Cl- with the two Cs+ ions of one edge missing",
            changed=["two Cs+ ions, at the two ends of one edge, are removed",
                     "the symmetry is broken: the six remaining ions' pulls no longer cancel",
                     "equivalently, the net force is the sum of the two missing ions' pulls, reversed"],
            unchanged=["cube edge 0.40 nm; Cl- (-e) at the centre", "remaining Cs+ ions each +e",
                       "each corner is sqrt(3)/2 x 0.40 nm = 0.346 nm from the centre"],
            scene=["six Cs+ (+e) at the corners of a 0.40 nm cube; the two corners of one edge are empty",
                   "Cl- (-e) at the centre"],
            evolution=["a full cube gives zero; removing two ions leaves minus their contribution",
                       "each missing ion would pull with k e^2/(0.346 nm)^2 = 1.92e-9 N toward its corner",
                       "the two corner directions, (1,1,1)/sqrt3 and (-1,1,1)/sqrt3 from the corners, add to a vector of length 2 sqrt(2/3) = 1.633",
                       "net force 1.92e-9 x 1.633 = 3.14e-9 N, pointing away from the missing edge"],
            notes="Deliberately not the textbook's own follow-up (one ion missing, 1.9e-9 N), which a model may have memorized.",
        ),
    ),
    dict(
        problem="119",
        original=lambda: q119(),
        lesion=dict(quantity="height d1 of particle 1 above the floor", find=2.00, replace=6.00, unit="mm",
                    answer=lambda: q119(d1=6.00e-3), answer_unit="N",
                    why="Separation becomes sqrt(72) = 8.49 mm and the line of action tilts to "
                        "45 deg: both the magnitude and the x fraction change."),
        variant=dict(
            change="a third particle (-4e) sits on the floor directly below particle 1",
            problem_text=r"In Fig. 21-38, particle 1 of charge $+4 e$ is above a floor by distance $d_1=2.00 \mathrm{~mm}$ and particle 2 of charge $+6 e$ is on the floor, at distance $d_2=6.00 \mathrm{~mm}$ horizontally from particle 1. A third particle, not shown in the figure, of charge $-4 e$ sits on the floor directly below particle 1. What is the $x$ component of the net electrostatic force on particle 2 due to particles 1 and 3?",
            question="What is the x component of the net electrostatic force on particle 2 due to particles 1 and 3?",
            value=lambda: q119(with_particle3=True), exp=-23, unit=r"$10^{-23} \mathrm{~N}$", answer_unit="N",
            target="x component of the net force on particle 2 from particles 1 and 3",
            changed=["a third particle, -4e, at the origin (on the floor below particle 1)",
                     "it attracts particle 2 along -x with 1.54e-22 N",
                     "the net x component turns negative"],
            unchanged=["particle 1: +4e at 2.00 mm above the floor, on the y axis",
                       "particle 2: +6e on the floor, 6.00 mm to the right",
                       "particle 1 still pushes particle 2 with x component +1.31e-22 N"],
            scene=["particle 1: +4e at (0, 2.00) mm; particle 2: +6e at (6.00, 0) mm",
                   "particle 3: -4e at (0, 0)"],
            evolution=["particle 1 on 2: repulsion, x component +1.31e-22 N",
                       "particle 3 on 2: attraction along -x, k(24e^2)/(6.00 mm)^2 = 1.54e-22 N",
                       "net x component -2.25e-23 N"],
        ),
    ),
    dict(
        problem="121",
        original=lambda: q121(),
        lesion=None,
        no_lesion_reason="The answer (x = 0, where the force vanishes) is fixed by symmetry: no single numeric change moves it.",
        variant=dict(
            change="particle 2 is negative: the x components cancel and the y components add",
            problem_text=r"In Fig. 21-32, particles 1 and 2 are on a $y$ axis at distance $d=17.0 \mathrm{~cm}$ from the origin, particle 1 above and particle 2 below. Particle 1 has charge $q_1=+3.20 \times 10^{-19} \mathrm{C}$ and particle 2 has charge $q_2=-3.20 \times 10^{-19} \mathrm{C}$. Particle 3 of charge $q_3=+6.40 \times 10^{-19} \mathrm{C}$ is moved gradually along the $x$ axis from $x=0$ to $x=+5.0 \mathrm{~m}$. At what value of $x$ will the magnitude of the electrostatic force on the third particle from the other two particles be minimum?",
            question="At what value of x is the magnitude of the electrostatic force on the third particle from the other two a minimum?",
            value=lambda: q121(q2=-3.20e-19), exp=0, unit=r" $\mathrm{~m}$", answer_unit="m",
            target="x in [0, 5.0 m] where the force on particle 3 is smallest, with particle 2 negative",
            changed=["particle 2's charge: +3.20e-19 C becomes -3.20e-19 C",
                     "the x components now cancel and the y components add (the force points -y)",
                     "the force magnitude, 2 k q q3 d/(x^2 + d^2)^(3/2), falls monotonically with x"],
            unchanged=["particles 1 and 2 at y = +17.0 cm and -17.0 cm", "particle 3: +6.40e-19 C, moved from x = 0 to 5.0 m"],
            scene=["q1 = +3.20e-19 C at (0, +17.0 cm); q2 = -3.20e-19 C at (0, -17.0 cm)",
                   "q3 = +6.40e-19 C on the x axis, 0 <= x <= 5.0 m"],
            evolution=["at x = 0 the force is largest: both contributions point -y",
                       "for every x the x components cancel; the y components add",
                       "magnitude decreases monotonically with x",
                       "minimum at the end of the range, x = 5.0 m"],
        ),
    ),
    dict(
        problem="148",
        original=lambda: q148(),
        lesion=dict(quantity="distance a (particle 2 from particle 1)", find=2.0, replace=1.0, unit="cm",
                    answer=lambda: q148_lesion_both_readings()[0], answer_unit="N",
                    why="Particle 2's pull quadruples (4.0e-6 -> 1.6e-5 N) while particle 3's stays "
                        "small. If the scene writes particle 3's distance as 2a, it moves too: "
                        "1.65e-5 N, within 3% of 1.60e-5, so either reading grades the same."),
        variant=dict(
            change="particle 3 is on the +y axis beyond particle 2, at 2a from particle 1: the pulls are collinear",
            problem_text=r"Figure shows an arrangement of three particles, particle 1 of mass $m_1=6.0 \mathrm{~kg}$ and particles 2 and 3 of mass $m_2=m_3=4.0 \mathrm{~kg}$, and distance $a=2.0 \mathrm{~cm}$. Unlike in the figure, particle 3 is not on the $x$ axis: it is on the positive $y$ axis, beyond particle 2, at distance $2 a$ from particle 1. What is the magnitude of the net gravitational force on particle 1 due to the other particles?",
            question="What is the magnitude of the net gravitational force on particle 1 due to the other particles?",
            value=lambda: q148(p3=(0.0, 0.040)), exp=-6, unit=r" $10^{-6} \mathrm{~N}$", answer_unit="N",
            target="magnitude of the net gravitational force on particle 1, particle 3 now on the +y axis",
            changed=["particle 3: (-2a, 0) becomes (0, +2a)",
                     "both pulls now point along +y and add directly",
                     "net 5.00e-6 N along +y (was 4.1e-6 N at about 104 deg)"],
            unchanged=["masses 6.0, 4.0, 4.0 kg; a = 2.0 cm", "particle 2 at (0, a); particle 1 at the origin",
                       "pull magnitudes 4.00e-6 N and 1.00e-6 N"],
            scene=["particle 1 (6.0 kg) at the origin; particle 2 (4.0 kg) at (0, 2.0 cm); particle 3 (4.0 kg) at (0, 4.0 cm)"],
            evolution=["pull from particle 2: 4.00e-6 N along +y",
                       "pull from particle 3: 1.00e-6 N along +y",
                       "net 5.00e-6 N along +y"],
        ),
    ),
]

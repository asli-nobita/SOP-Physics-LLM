"""Batch 3: Gauss's law, flux, and conductors.

Each item's `original()` must reproduce the SciBench answer key; build.py checks that before it
writes the lesion and variant answers derived from the same solver. See METHODS_LOG.md step 21.
"""
from __future__ import annotations

import math

from coulomb import K, E

EPS0 = 8.854e-12
ME = 9.109e-31
G_ACC = 9.8


# fund 23.45: concentric shells 10.0 / 15.0 cm, +4.00e-8 / +2.00e-8 C; E at r ------------------
def q2345(r=0.120, r_in=0.100, r_out=0.150, q_in=4.00e-8, q_out=2.00e-8):
    enc = (q_in if r > r_in else 0) + (q_out if r > r_out else 0)
    return abs(K * enc / r ** 2)


# fund 23.21: conductor (+10 uC) with a cavity charge ------------------------------------------
def q2321(q_cav=3.0, q_net=10.0, want="wall"):
    """Charges in uC in, coulombs out (the key's base unit is C)."""
    wall = -q_cav
    return (wall if want == "wall" else q_net - wall) * 1e-6


# fund 23.13: vertical field, cube between 200 m and 300 m --------------------------------------
def q2313(e_top=60.0, e_bot=100.0, top_down=True, bot_down=True, edge=100.0):
    area = edge ** 2
    # outward normal: up on top, down on the bottom; field "down" is -z
    flux_top = (-e_top if top_down else e_top) * area
    flux_bot = (e_bot if bot_down else -e_bot) * area
    return EPS0 * (flux_top + flux_bot) * 1e6          # uC


# fund 23.31: cylindrical shells 3.0 / 6.0 cm, +5.0 / -7.0 uC/m ---------------------------------
def q2331(r=0.040, r_in=0.030, r_out=0.060, l_in=5.0e-6, l_out=-7.0e-6):
    enc = (l_in if r > r_in else 0) + (l_out if r > r_out else 0)
    return abs(2 * K * enc / r)


# fund 23.27: wire -3.6 nC/m inside a shell of radius 1.5 cm; sigma for zero outside field -------
def q2327(R=0.015, lam=3.6e-9, inner_shell=0.0):
    return (lam - inner_shell) / (2 * math.pi * R)


# fund 21.71: electron in a negatively charged shell -------------------------------------------
def q2171(r_over_R=0.500, sigma=6.90e-13):
    if r_over_R < 1:
        return 0.0
    field = sigma / (EPS0 * r_over_R ** 2)       # q/(4 pi eps0 r^2) with q = 4 pi R^2 sigma
    return E * field / ME


# image 83: charged ball on a thread beside a charged sheet -------------------------------------
def q83(theta=30.0, two_sheets=False, m=1.0e-6, q=2.0e-8):
    f_needed = m * G_ACC * math.tan(math.radians(theta))
    e_per_sigma = (1 / EPS0) if two_sheets else (1 / (2 * EPS0))
    return f_needed / q / e_per_sigma * 1e9       # nC/m^2


# image 84: cube (edge L, corner at origin) in E = 3.00 y j (+ extra x^2 i term) ---------------
def q84(L=1.40, ax2=0.0):
    flux_y = 3.00 * L * L ** 2            # y = L face; y = 0 face has E = 0
    flux_x = ax2 * L ** 2 * L ** 2        # x = L face; x = 0 face has E = 0
    return flux_y + flux_x


# image 88: slab, thickness 9.40 mm, rho = 5.80 fC/m^3 ----------------------------------------
def q88(x=0.0, d=9.40e-3, rho=5.80e-15, antisymmetric=False):
    if not antisymmetric:
        return abs(rho * x / EPS0)
    # rho on x < 0, -rho on x > 0: E = 0 outside, E(0) = rho (d/2)/eps0
    return abs(rho * (d / 2 - abs(x)) / EPS0)


# image 93: cube edge 2.00 m, outer corner x1 = 5.00, y1 = 4.00 m; E = -3 i - 4 y^2 j + 3 k ------
def q93(y1=4.00, edge=2.00, x_term=False, x1=5.00):
    y_lo, y_hi = y1 - edge, y1
    area = edge ** 2
    flux = -4.00 * y_hi ** 2 * area + 4.00 * y_lo ** 2 * area
    if x_term:          # E_x = -3.00 x instead of -3.00
        x_lo, x_hi = x1 - edge, x1
        flux += -3.00 * x_hi * area + 3.00 * x_lo * area
    return EPS0 * flux * 1e9          # nC


# image 94: shell a = 2.00 cm, b = 2.40 cm, rho = A/r, centre charge 45.0 fC; uniform E ---------
def q94(a=0.0200, q=45.0e-15, inner_shell_q=0.0):
    return (q + inner_shell_q) / (2 * math.pi * a ** 2)


# image 95: proton d/2 above the centre of a square of side d; flux ------------------------------
def solid_angle_rect_corner(a, b, h):
    """Solid angle of an a x b rectangle seen from height h above one of its corners."""
    return math.atan(a * b / (h * math.sqrt(a * a + b * b + h * h)))


def q95(above="centre"):
    if above == "centre":
        omega = 4 * solid_angle_rect_corner(0.5, 0.5, 0.5)
    else:
        omega = solid_angle_rect_corner(1.0, 1.0, 0.5)
    return E * omega / (4 * math.pi * EPS0) * 1e9       # in nN m^2/C (1e-9 N m^2/C)


# image 97: rod R1 = 1.30 mm, L = 11.00 m, Q1 = +3.40e-12 C; shell R2 = 10 R1, Q2 = -2 Q1 ------------
def q97(r_over_R2=2.00, r_over_R1=None, L=11.00):
    R1 = 1.30e-3
    R2 = 10.0 * R1
    Q1 = 3.40e-12
    r = r_over_R2 * R2 if r_over_R1 is None else r_over_R1 * R1
    enc = Q1 + (-2.00 * Q1 if r > R2 else 0)
    return abs(2 * K * (enc / L) / r)


# image 100: three sheets; E_x levels 0, 2.0e5, 6.0e5, 0 -------------------------------------------
def q100(e12=2.0e5, e23=6.0e5, flip2=False, want="ratio"):
    s1, s2, s3 = e12 - 0, e23 - e12, 0 - e23          # sigma_i / eps0
    if want == "ratio":
        return s3 / s2
    if flip2:
        s2 = -s2
    return (s1 + s2 - s3) / 2                           # E between sheets 2 and 3


# image 103: square 3.2 mm, E = 1800 N/C at theta to the normal, pointing into the surface ---------
def q103(theta=35.0, side=3.2e-3, to_plane=False):
    ang_to_normal = (90.0 - theta) if to_plane else theta
    return 1800 * side ** 2 * math.cos(math.radians(180 - ang_to_normal))


# image 111: cube edge 1.40 m; flux through the right face (normal +y) ------------------------------
def q111(ey=0.0, L=1.40):
    return ey * L ** 2


# image 112: sphere a = 2.00 cm (+5.00 fC), conducting shell b = 2a, c = 2.4a ---------------------
def q112(r=0.0, q2=-5.00e-15, a=0.0200):
    q1 = 5.00e-15
    if r == 0:
        return 0.0
    enc = q1 if r < 2.0 * a else (q1 + q2 if r > 2.4 * a else 0.0)
    return abs(K * enc / r ** 2)


ITEMS = [
    dict(
        problem="fund:Question 23.45",
        original=lambda: q2345(),
        lesion=dict(quantity="radius of the inner shell", find=10.0, replace=13.0, unit="cm",
                    answer=lambda: q2345(r_in=0.130), answer_unit="N/C",
                    why="r = 12.0 cm is now inside both shells: the enclosed charge, and the field, "
                        "drop to zero."),
        variant=dict(
            change="the outer shell carries -6.00e-8 C and the field is asked outside both shells, at 20.0 cm",
            problem_text=r"Two charged concentric spherical shells have radii $10.0 \mathrm{~cm}$ and $15.0 \mathrm{~cm}$. The charge on the inner shell is $4.00 \times 10^{-8} \mathrm{C}$, and that on the outer shell is $-6.00 \times 10^{-8} \mathrm{C}$. Find the magnitude of the electric field at $r=20.0 \mathrm{~cm}$.",
            question="What is the magnitude of the electric field at r = 20.0 cm?",
            value=lambda: q2345(r=0.200, q_out=-6.00e-8), exp=3, unit=r"$10^3 \mathrm{~N} / \mathrm{C}$ ", answer_unit="N/C",
            target="field magnitude at 20.0 cm, outside both shells, outer shell negative",
            changed=["outer shell charge: +2.00e-8 C becomes -6.00e-8 C",
                     "field point: 12.0 cm (between the shells) becomes 20.0 cm (outside both)",
                     "the Gaussian sphere now encloses both shells: net -2.00e-8 C, field points inward"],
            unchanged=["shell radii 10.0 cm and 15.0 cm", "inner shell +4.00e-8 C"],
            scene=["concentric shells: 10.0 cm (+4.00e-8 C) and 15.0 cm (-6.00e-8 C)", "field point r = 20.0 cm"],
            evolution=["Gaussian sphere at 20.0 cm encloses -2.00e-8 C",
                       "E = k(2.00e-8 C)/(0.200 m)^2 = 4.50e3 N/C, radially inward"],
        ),
    ),
    dict(
        problem="fund:Question 23.21",
        original=lambda: q2321(),
        lesion=dict(quantity="charge of the particle in the cavity", find=3.0, replace=5.0, unit="uC",
                    answer=lambda: q2321(q_cav=5.0), answer_unit="C",
                    why="The wall always carries minus the cavity charge. Trivial physics, but a "
                        "model that does not read its state answers -3.0."),
        variant=dict(
            change="the cavity charge is negative (-3.0 uC) and the charge on the outer surface is asked",
            problem_text=r"An isolated conductor has net charge $+10 \times 10^{-6} \mathrm{C}$ and a cavity with a particle of charge $q=-3.0 \times 10^{-6} \mathrm{C}$. What is the charge on the outer surface of the conductor?",
            question="What is the charge on the outer surface of the conductor?",
            value=lambda: q2321(q_cav=-3.0, want="outer"), exp=-6, unit=r"$10^{-6} \mathrm{C} $ ", answer_unit="C",
            target="charge on the conductor's outer surface with a -3.0 uC cavity charge",
            changed=["cavity charge: +3.0 uC becomes -3.0 uC", "the cavity wall carries +3.0 uC",
                     "asked: the outer surface, not the wall"],
            unchanged=["conductor net charge +10 uC", "zero field in the conductor's material"],
            scene=["isolated conductor, net +10 uC", "cavity with a -3.0 uC particle"],
            evolution=["Gaussian surface in the metal around the cavity encloses zero: wall = +3.0 uC",
                       "outer surface = net - wall = 10 - 3.0 = +7.0 uC"],
        ),
    ),
    dict(
        problem="fund:Question 23.13",
        original=lambda: q2313(),
        lesion=dict(quantity="field magnitude at 300 m", find=60.0, replace=20.0, unit="N/C",
                    answer=lambda: q2313(e_top=20.0), answer_unit="uC",
                    why="Net flux (100 - 20) x 1e4 = 8.0e5 N m^2/C: the charge doubles, but only "
                        "because the difference of the two fields doubles."),
        variant=dict(
            change="the field points up at 200 m (still down at 300 m)",
            problem_text=r"The electric field in a certain region of Earth's atmosphere is vertical. At an altitude of $300 \mathrm{~m}$ the field is directed down and has magnitude $60.0 \mathrm{~N} / \mathrm{C}$; at an altitude of $200 \mathrm{~m}$ the field is directed up and has magnitude $100 \mathrm{~N} / \mathrm{C}$. Find the net amount of charge contained in a cube $100 \mathrm{~m}$ on edge, with horizontal faces at altitudes of 200 and $300 \mathrm{~m}$.",
            question="What is the net charge contained in the cube?",
            value=lambda: q2313(bot_down=False), exp=0, unit=r"$\mu \mathrm{C}$ ", answer_unit="uC",
            target="charge in the cube when the field reverses between 300 m and 200 m",
            changed=["field at 200 m: down becomes up",
                     "bottom-face flux: +1.0e6 becomes -1.0e6 N m^2/C (field now enters through it)",
                     "both faces have inward flux: the cube holds negative charge"],
            unchanged=["magnitudes 60.0 N/C at 300 m and 100 N/C at 200 m", "cube edge 100 m; side faces carry no flux"],
            scene=["vertical field: 60.0 N/C down at 300 m; 100 N/C up at 200 m", "cube of edge 100 m between 200 m and 300 m"],
            evolution=["top face: -6.0e5 N m^2/C", "bottom face (outward normal down, field up): -1.0e6 N m^2/C",
                       "net -1.6e6 N m^2/C; q = eps0 x flux = -14.2 uC"],
        ),
    ),
    dict(
        problem="fund:Question 23.31",
        original=lambda: q2331(),
        lesion=dict(quantity="radius of the inner shell", find=3.0, replace=5.0, unit="cm",
                    answer=lambda: q2331(r_in=0.050), answer_unit="N/C",
                    why="r = 4.0 cm is now inside both shells: nothing is enclosed, so E = 0."),
        variant=dict(
            change="the field is asked outside both shells, at r = 8.0 cm",
            problem_text=r"Two long, charged, thin-walled, concentric cylindrical shells have radii of 3.0 and $6.0 \mathrm{~cm}$. The charge per unit length is $5.0 \times 10^{-6} \mathrm{C} / \mathrm{m}$ on the inner shell and $-7.0 \times 10^{-6} \mathrm{C} / \mathrm{m}$ on the outer shell. What is the magnitude $E$ of the electric field at radial distance $r=8.0 \mathrm{~cm}$?",
            question="What is the magnitude of the electric field at r = 8.0 cm?",
            value=lambda: q2331(r=0.080), exp=5, unit=r"$10^5 \mathrm{~N} / \mathrm{C} $ ", answer_unit="N/C",
            target="field magnitude at 8.0 cm, outside both cylinders",
            changed=["field point: 4.0 cm (between) becomes 8.0 cm (outside both)",
                     "enclosed line charge: +5.0 becomes -2.0 uC/m; the field points inward"],
            unchanged=["radii 3.0 and 6.0 cm; +5.0 uC/m inner, -7.0 uC/m outer"],
            scene=["coaxial cylinders: 3.0 cm (+5.0 uC/m), 6.0 cm (-7.0 uC/m)", "field point r = 8.0 cm"],
            evolution=["Gaussian cylinder at 8.0 cm encloses -2.0 uC/m",
                       "E = 2k(2.0e-6)/0.080 = 4.5e5 N/C, radially inward"],
        ),
    ),
    dict(
        problem="fund:Question 23.27",
        original=lambda: q2327(),
        lesion=dict(quantity="radius of the shell", find=1.5, replace=2.5, unit="cm",
                    answer=lambda: q2327(R=0.025), answer_unit="C/m^2",
                    why="The same +3.6 nC/m spreads over a larger circumference: sigma = lambda/(2 pi R)."),
        variant=dict(
            change="an inner coaxial shell of radius 0.75 cm with +1.2 nC/m already surrounds the wire",
            problem_text=r"A long, straight wire has fixed negative charge with a linear charge density of magnitude $3.6 \mathrm{nC} / \mathrm{m}$. It is surrounded by a coaxial, thin-walled nonconducting cylindrical shell of radius $0.75 \mathrm{~cm}$ carrying a positive charge of $1.2 \mathrm{nC} / \mathrm{m}$. Both are to be enclosed by a second coaxial, thin-walled nonconducting cylindrical shell of radius $1.5 \mathrm{~cm}$. The outer shell is to have positive charge on its outside surface with a surface charge density $\sigma$ that makes the net external electric field zero. Calculate $\sigma$.",
            question="What surface charge density on the outer shell makes the external field zero?",
            value=lambda: q2327(inner_shell=1.2e-9), exp=-8, unit=r"$10^{-8} \mathrm{C} / \mathrm{m}^2$ ", answer_unit="C/m^2",
            target="sigma on the outer shell with an inner +1.2 nC/m shell present",
            changed=["an inner shell (0.75 cm, +1.2 nC/m) between the wire and the outer shell",
                     "the outer shell must cancel only -3.6 + 1.2 = -2.4 nC/m"],
            unchanged=["wire -3.6 nC/m; outer shell radius 1.5 cm", "zero external field means zero net enclosed charge"],
            scene=["wire -3.6 nC/m; shell at 0.75 cm, +1.2 nC/m; outer shell at 1.5 cm, sigma unknown"],
            evolution=["net inside the outer shell: -2.4 nC/m", "sigma (2 pi 0.015 m) = 2.4 nC/m",
                       "sigma = 2.55e-8 C/m^2"],
        ),
    ),
    dict(
        problem="fund:Question 21.71",
        original=lambda: q2171(),
        lesion=None,
        no_lesion_reason="Inside a uniformly charged shell the field is zero whatever sigma or R: no single numeric change moves the answer from 0.",
        variant=dict(
            change="the acceleration is asked outside the shell, at r = 3.00R, after the electron escapes",
            problem_text=r"In a spherical metal shell of radius $R$, an electron is shot from the center directly toward a tiny hole in the shell, through which it escapes. The shell is negatively charged with a surface charge density (charge per unit area) of $6.90 \times 10^{-13} \mathrm{C} / \mathrm{m}^2$. What is the magnitude of the electron's acceleration when it reaches radial distance $r=3.00 R$?",
            question="What is the magnitude of the electron's acceleration at r = 3.00R?",
            value=lambda: q2171(r_over_R=3.00), exp=9, unit=r"$10^9 \mathrm{~m} / \mathrm{s}^2$", answer_unit="m/s^2",
            target="electron's acceleration at r = 3.00R, outside the shell",
            changed=["field point: 0.500R (inside) becomes 3.00R (outside)",
                     "outside, the shell acts as a point charge 4 pi R^2 sigma at the centre"],
            unchanged=["shell radius R; sigma = -6.90e-13 C/m^2", "electron charge and mass"],
            scene=["negatively charged shell, sigma = 6.90e-13 C/m^2, radius R", "electron at r = 3.00R"],
            evolution=["E = sigma R^2/(eps0 r^2) = sigma/(9 eps0) = 8.66e-3 N/C; R cancels",
                       "a = eE/m = 1.52e9 m/s^2, directed away from the shell (repulsion)"],
            notes="Not r = 2.00R, the textbook's own follow-up part.",
        ),
    ),
    dict(
        problem="83",
        original=lambda: q83(),
        lesion=dict(quantity="thread angle", find=30, replace=45, unit="deg",
                    answer=lambda: q83(theta=45.0), answer_unit="nC/m^2",
                    why="sigma is proportional to tan(theta): tan 45/tan 30 = 1.73."),
        variant=dict(
            change="a second vertical sheet with -sigma stands parallel to the first, on the ball's far side",
            problem_text=r"In Fig. 23-49, a small, nonconducting ball of mass $m=1.0 \mathrm{mg}$ and charge $q=2.0 \times 10^{-8} \mathrm{C}$ (distributed uniformly through its volume) hangs from an insulating thread that makes an angle $\theta=30^{\circ}$ with a vertical, uniformly charged nonconducting sheet (shown in cross section). A second large vertical nonconducting sheet, not shown, stands parallel to the first on the far side of the ball and carries surface charge density $-\sigma$. Considering the gravitational force on the ball and assuming both sheets extend far vertically and into and out of the page, calculate the surface charge density $\sigma$ of the first sheet.",
            question="What is the surface charge density sigma of the first sheet?",
            value=lambda: q83(two_sheets=True), exp=0, unit=r"$\mathrm{nC} / \mathrm{m}^2$ ", answer_unit="nC/m^2",
            target="sigma when a parallel -sigma sheet stands beyond the ball",
            changed=["a second sheet, -sigma, on the far side of the ball",
                     "between the sheets the two fields add: E = sigma/eps0, twice a single sheet's"],
            unchanged=["ball 1.0 mg, +2.0e-8 C; thread at 30 deg to the first sheet",
                       "equilibrium: tan 30 deg = qE/mg"],
            scene=["sheet +sigma (thread attached) and parallel sheet -sigma beyond the ball", "ball 1.0 mg, 2.0e-8 C, thread at 30 deg"],
            evolution=["qE = mg tan 30 deg = 5.66e-6 N", "E = sigma/eps0 between the sheets",
                       "sigma = eps0 mg tan 30/q = 2.5 nC/m^2"],
        ),
    ),
    dict(
        problem="84",
        original=lambda: q84(),
        lesion=dict(quantity="edge length of the cube", find=1.40, replace=2.00, unit="m",
                    answer=lambda: q84(L=2.00), answer_unit="N m^2/C",
                    why="Flux = 3.00 L x L^2 scales as L^3: (2.00/1.40)^3 = 2.92."),
        variant=dict(
            change="the field gains an x component, 2.00 x^2 i, so the faces perpendicular to x carry flux too",
            problem_text=r"Fig. 23-31 shows a Gaussian surface in the shape of a cube with edge length $1.40 \mathrm{~m}$. What is the net flux $\Phi$ through the surface if $\vec{E}=(2.00 x^2 \hat{i}+3.00 y \hat{j}) \mathrm{N} / \mathrm{C}$, with $x$ and $y$ in meters?",
            question="What is the net flux through the surface?",
            value=lambda: q84(ax2=2.00), exp=0, unit=r" $\mathrm{~N} \cdot \mathrm{m}^2 / \mathrm{C}$ ", answer_unit="N m^2/C",
            target="net flux through the cube with E = 2.00 x^2 i + 3.00 y j",
            changed=["field gains 2.00 x^2 i", "face x = 1.40 m now carries 2.00(1.96)(1.96) = 7.68 N m^2/C"],
            unchanged=["cube edge 1.40 m, corner at the origin, along +x, +y, +z (figure)", "y faces: 8.23 N m^2/C"],
            scene=["cube from the origin to (1.40, 1.40, 1.40) m", "E = 2.00 x^2 i + 3.00 y j N/C"],
            evolution=["faces x = 0 and y = 0: E normal component 0", "y = 1.40 m: 4.20 x 1.96 = 8.23",
                       "x = 1.40 m: 3.92 x 1.96 = 7.68", "net 15.9 N m^2/C"],
        ),
    ),
    dict(
        problem="88",
        original=lambda: q88(),
        lesion=None,
        no_lesion_reason="The field at the slab's centre is 0 by mirror symmetry for any thickness or density.",
        variant=dict(
            change="the slab's two halves carry opposite charge: +rho for x < 0, -rho for x > 0",
            problem_text=r"Figure 23-51 shows a cross section through a very large nonconducting slab of thickness $d=9.40 \mathrm{~mm}$. Unlike a uniform slab, its left half ($x<0$) has uniform volume charge density $\rho=5.80 \mathrm{fC} / \mathrm{m}^3$ and its right half ($x>0$) has uniform volume charge density $-\rho$. The origin of an $x$ axis is at the slab's center. What is the magnitude of the slab's electric field at an $x$ coordinate of 0?",
            question="What is the magnitude of the slab's electric field at x = 0?",
            value=lambda: q88(antisymmetric=True), exp=-6, unit=r"$10^{-6} \mathrm{~N} / \mathrm{C}$", answer_unit="N/C",
            target="field at the centre of a slab whose halves carry +rho and -rho",
            changed=["right half: +rho becomes -rho", "the mirror symmetry that made E(0) = 0 is gone",
                     "net charge is zero, so E = 0 outside the slab"],
            unchanged=["thickness 9.40 mm; |rho| = 5.80 fC/m^3"],
            scene=["slab from -4.70 mm to +4.70 mm; rho = +5.80 fC/m^3 for x < 0, -5.80 fC/m^3 for x > 0"],
            evolution=["outside, E = 0 (zero net charge, by symmetry of the sheets)",
                       "integrating from the left face: E(0) = rho (d/2)/eps0",
                       "E(0) = 5.80e-15 x 4.70e-3/8.854e-12 = 3.08e-6 N/C, along +x"],
        ),
    ),
    dict(
        problem="93",
        original=lambda: q93(),
        lesion=dict(quantity="y coordinate of the cube's labelled corner", find=4.00, replace=6.00, unit="m",
                    answer=lambda: q93(y1=6.00), answer_unit="nC",
                    why="The cube now spans y = 4 to 6 m: the flux is 4(36 - 16)(4.00) = 320, not "
                        "a rescaling of 192."),
        variant=dict(
            change="the field's x component grows with x (-3.00x i), so the x faces no longer cancel",
            problem_text=r"Figure 23-35 shows a closed Gaussian surface in the shape of a cube of edge length $2.00 \mathrm{~m}$, with one corner at $x_1=5.00 \mathrm{~m}, y_1=4.00 \mathrm{~m}$. The cube lies in a region where the electric field vector is given by $\vec{E}=-3.00 x \hat{i}-4.00 y^2 \hat{j}+3.00 \hat{\mathrm{k}} \mathrm{N} / \mathrm{C}$, with $x$ and $y$ in meters. What is the net charge contained by the cube?",
            question="What is the net charge contained by the cube?",
            value=lambda: q93(x_term=True), exp=0, unit=r" $\mathrm{nC}$", answer_unit="nC",
            target="charge in the cube with E_x = -3.00x",
            changed=["E_x: -3.00 becomes -3.00x", "x faces: flux -3(5)(4) + 3(3)(4) = -24 N m^2/C instead of 0"],
            unchanged=["cube edge 2.00 m, spanning x = 3 to 5 m and y = 2 to 4 m (figure)", "y faces: -192 N m^2/C",
                       "z faces still cancel"],
            scene=["cube: x from 3.00 to 5.00 m, y from 2.00 to 4.00 m (figure)", "E = -3.00x i - 4.00y^2 j + 3.00 k N/C"],
            evolution=["y faces: -256 + 64 = -192", "x faces: -60 + 36 = -24", "net -216 N m^2/C",
                       "q = eps0 x flux = -1.91 nC"],
        ),
    ),
    dict(
        problem="94",
        original=lambda: q94(),
        lesion=dict(quantity="inner radius a of the shell", find=2.00, replace=1.50, unit="cm",
                    answer=lambda: q94(a=0.0150), answer_unit="C/m^2",
                    why="A = q/(2 pi a^2): (2.00/1.50)^2 = 1.78x."),
        variant=dict(
            change="a thin shell of -15.0 fC at radius 1.00 cm also surrounds the central ball",
            problem_text=r"In Fig. 23-56, a nonconducting spherical shell of inner radius $a=2.00 \mathrm{~cm}$ and outer radius $b=2.40 \mathrm{~cm}$ has (within its thickness) a positive volume charge density $\rho=A / r$, where $A$ is a constant and $r$ is the distance from the center of the shell. In addition, a small ball of charge $q=45.0 \mathrm{fC}$ is located at that center, and a thin spherical shell of radius $1.00 \mathrm{~cm}$, concentric with the ball, carries a uniform charge of $-15.0 \mathrm{fC}$. What value should $A$ have if the electric field in the thick shell $(a \leq r \leq b)$ is to be uniform?",
            question="What value should A have for the field in the thick shell to be uniform?",
            value=lambda: q94(inner_shell_q=-15.0e-15), exp=-11, unit=r"$10^{-11} \mathrm{C} / \mathrm{m}^2$ ", answer_unit="C/m^2",
            target="A for a uniform field in the shell, with a -15.0 fC shell around the ball",
            changed=["a thin -15.0 fC shell at 1.00 cm", "charge enclosed inside a: 45.0 becomes 30.0 fC"],
            unchanged=["thick shell a = 2.00 cm, b = 2.40 cm, rho = A/r", "uniformity condition: q_inside = 2 pi A a^2"],
            scene=["+45.0 fC at the centre; -15.0 fC shell at 1.00 cm; thick shell 2.00-2.40 cm with rho = A/r"],
            evolution=["enclosed at r in the thick shell: 30.0 fC + 2 pi A (r^2 - a^2)",
                       "E independent of r requires 30.0 fC = 2 pi A a^2", "A = 1.19e-11 C/m^2"],
        ),
    ),
    dict(
        problem="95",
        original=lambda: q95(),
        lesion=None,
        no_lesion_reason="No numeric given: the flux e/(6 eps0) follows from the geometry and the proton's charge alone.",
        variant=dict(
            change="the proton is d/2 directly above one corner of the square, not its centre",
            problem_text=r"In Fig. 23-33, a proton is near a square of side $d$. Unlike in the figure, the proton is a distance $d / 2$ directly above one corner of the square. What is the magnitude of the electric flux through the square?",
            question="What is the magnitude of the electric flux through the square?",
            value=lambda: q95(above="corner"), exp=0, unit=r"$\mathrm{nN} \cdot \mathrm{m}^2 / \mathrm{C}$ ", answer_unit="nN m^2/C (1e-9 N m^2/C)",
            target="flux through a square of side d from a proton d/2 above one corner",
            changed=["proton above a corner instead of the centre",
                     "the cube-face symmetry argument no longer applies; the solid angle must be computed"],
            unchanged=["square of side d; proton at height d/2; charge e"],
            scene=["square of side d", "proton at height d/2 above one corner"],
            evolution=["flux = e Omega/(4 pi eps0), Omega = solid angle of the square seen from the proton",
                       "rectangle a x b from height h above a corner: Omega = atan(ab/(h sqrt(a^2 + b^2 + h^2))) = atan(4/3) = 0.927 sr",
                       "flux = 1.34e-9 N m^2/C"],
        ),
    ),
    dict(
        problem="97",
        original=lambda: q97(),
        lesion=dict(quantity="field point, in units of R2", find=2.00, replace=3.00, unit="R2",
                    answer=lambda: q97(r_over_R2=3.00), answer_unit="N/C",
                    why="Outside both conductors E = 2k|lambda_net|/r: 2/3 of the original."),
        variant=dict(
            change="the field is asked between the rod and the shell, at r = 3.00 R1",
            problem_text=r"Figure 23-42 is a section of a conducting rod of radius $R_1=1.30 \mathrm{~mm}$ and length $L=11.00 \mathrm{~m}$ inside a thin-walled coaxial conducting cylindrical shell of radius $R_2=10.0 R_1$ and the (same) length $L$. The net charge on the rod is $Q_1=+3.40 \times 10^{-12} \mathrm{C}$; that on the shell is $Q_2=-2.00 Q_1$. What is the magnitude $E$ of the electric field at radial distance $r=3.00 R_1$?",
            question="What is the magnitude of the electric field at r = 3.00 R1?",
            value=lambda: q97(r_over_R1=3.00), exp=0, unit=r"$\mathrm{~N} / \mathrm{C} $", answer_unit="N/C",
            target="field magnitude between the rod and the shell, at 3.00 R1",
            changed=["field point: 2.00 R2 (outside both) becomes 3.00 R1 (between them)",
                     "only the rod's charge is enclosed; the field points outward"],
            unchanged=["rod R1 = 1.30 mm, Q1 = +3.40e-12 C; shell R2 = 13.0 mm, Q2 = -6.80e-12 C; L = 11.00 m"],
            scene=["rod (1.30 mm, +3.40e-12 C) inside a shell (13.0 mm, -6.80e-12 C), both 11.00 m long", "field point r = 3.90 mm"],
            evolution=["Gaussian cylinder at 3.90 mm encloses only the rod: lambda = 3.09e-13 C/m",
                       "E = 2k lambda/r = 1.43 N/C, radially outward"],
            notes="Not 5.00 R1, the textbook's own follow-up part.",
        ),
    ),
    dict(
        problem="100",
        original=lambda: q100(),
        lesion=dict(quantity="field between sheets 1 and 2", find=2.0e5, replace=1.0e5, unit="N/C",
                    answer=lambda: q100(e12=1.0e5), answer_unit="none",
                    why="Sheet 2's jump becomes 6.0 - 1.0 = 5.0e5 while sheet 3's stays -6.0e5: "
                        "ratio -1.2. Applied only if the scene writes 2.0e5 as a single number."),
        variant=dict(
            change="sheet 2's charge is reversed; the field between sheets 2 and 3 is asked",
            problem_text=r"Figure 23-46a shows three plastic sheets that are large, parallel, and uniformly charged. Figure 23-46b gives the component of the net electric field along an $x$ axis through the sheets. The scale of the vertical axis is set by $E_s=6.0 \times 10^5 \mathrm{~N} / \mathrm{C}$. Suppose the charge density on sheet 2 is then reversed in sign, with sheets 1 and 3 unchanged. What then is the $x$ component of the net electric field between sheets 2 and 3?",
            question="After sheet 2's charge is reversed, what is the x component of the net field between sheets 2 and 3?",
            value=lambda: q100(flip2=True, want="E23"), exp=5, unit=r"$10^5 \mathrm{~N} / \mathrm{C}$", answer_unit="N/C",
            target="E_x between sheets 2 and 3 after sheet 2's charge is reversed",
            changed=["sigma2 reversed: +4.0e5 eps0 becomes -4.0e5 eps0 (in N/C x eps0)",
                     "the field must be rebuilt from the three sheets, not read off the graph"],
            unchanged=["sheets 1 and 3: sigma1/eps0 = +2.0e5, sigma3/eps0 = -6.0e5 N/C (from the graph's jumps)"],
            scene=["graph: E_x = 0, 2.0e5, 6.0e5, 0 N/C across the four regions", "sheet 2's charge then reversed"],
            evolution=["jumps give sigma/eps0 = +2.0, +4.0, -6.0 (x 1e5 N/C)",
                       "between 2 and 3: E = (s1 + s2 - s3)/2 with s2 = -4.0",
                       "E = (2.0 - 4.0 + 6.0)/2 = 2.0e5 N/C"],
        ),
    ),
    dict(
        problem="103",
        original=lambda: q103(),
        lesion=dict(quantity="angle between the field lines and the normal", find=35, replace=70, unit="deg",
                    answer=lambda: q103(theta=70.0), answer_unit="N m^2/C",
                    why="Flux = EA cos(180 - theta): cos 110 / cos 145 = 0.42."),
        variant=dict(
            change="the 35 deg angle is measured from the surface's plane, not from its normal",
            problem_text=r"The square surface shown in Fig. 23-30 measures $3.2 \mathrm{~mm}$ on each side. It is immersed in a uniform electric field with magnitude $E=1800 \mathrm{~N} / \mathrm{C}$. Unlike in the figure, the field lines make an angle of $35^{\circ}$ with the plane of the surface (not with its normal); they still point down into the surface. Take the normal to be directed \"outward,\" as though the surface were one face of a box. Calculate the electric flux through the surface.",
            question="What is the electric flux through the surface?",
            value=lambda: q103(to_plane=True), exp=0, unit=r"$\mathrm{~N} \cdot \mathrm{m}^2 / \mathrm{C}$ ", answer_unit="N m^2/C",
            target="flux with the field at 35 deg to the surface's plane",
            changed=["angle with the normal: 35 deg becomes 55 deg", "flux EA cos(180 - 55 deg)"],
            unchanged=["square 3.2 mm on a side; E = 1800 N/C; field enters the surface; outward normal up"],
            scene=["square of 3.2 mm, outward normal up", "E = 1800 N/C pointing down, 35 deg from the plane"],
            evolution=["angle to the outward normal: 180 - 55 = 125 deg", "A = 1.02e-5 m^2",
                       "flux = 1800 x 1.02e-5 x cos 125 deg = -0.0106 N m^2/C"],
        ),
    ),
    dict(
        problem="111",
        original=lambda: q111(),
        lesion=None,
        no_lesion_reason="With the field parallel to the face the flux is 0 for any field magnitude or cube size.",
        variant=dict(
            change="the field also has a y component, 2.50 j, which crosses the right face",
            problem_text=r"The cube in Fig. 23-31 has edge length $1.40 \mathrm{~m}$ and is oriented as shown in a region of uniform electric field. Find the electric flux through the right face if the electric field, in newtons per coulomb, is given by $6.00 \hat{\mathrm{i}}+2.50 \hat{\mathrm{j}}$.",
            question="What is the electric flux through the right face?",
            value=lambda: q111(ey=2.50), exp=0, unit=r"$\mathrm{~N} \cdot \mathrm{m}^2 / \mathrm{C}$", answer_unit="N m^2/C",
            target="flux through the right face with E = 6.00 i + 2.50 j",
            changed=["field gains 2.50 j", "the right face (normal +y) now has a normal field component"],
            unchanged=["cube edge 1.40 m; right face has outward normal +y (figure)", "the i component is still parallel to it"],
            scene=["cube of edge 1.40 m aligned with the axes", "right face: outward normal +y", "E = 6.00 i + 2.50 j N/C"],
            evolution=["only E_y crosses the right face", "flux = 2.50 x 1.96 = 4.90 N m^2/C"],
        ),
    ),
    dict(
        problem="112",
        original=lambda: q112(),
        lesion=None,
        no_lesion_reason="The field at the centre is 0 by symmetry for any radius or charge.",
        variant=dict(
            change="the shell's net charge is +q1 and the field is asked outside it, at r = 3.00a",
            problem_text=r"In Fig. 23-54, a solid sphere of radius $a=2.00 \mathrm{~cm}$ is concentric with a spherical conducting shell of inner radius $b=2.00 a$ and outer radius $c=2.40 a$. The sphere has a net uniform charge $q_1=+5.00 \mathrm{fC}$; the shell has a net charge $q_2=+q_1$. What is the magnitude of the electric field at radial distance $r=3.00 a$?",
            question="What is the magnitude of the electric field at r = 3.00a?",
            value=lambda: q112(r=0.0600, q2=+5.00e-15), exp=-2, unit=r"$10^{-2} \mathrm{~N} / \mathrm{C}$", answer_unit="N/C",
            target="field magnitude at r = 3.00a with the shell carrying +q1",
            changed=["shell charge: -q1 becomes +q1", "field point: the centre becomes r = 3.00a = 6.00 cm, outside the shell"],
            unchanged=["sphere a = 2.00 cm, +5.00 fC; shell b = 4.00 cm, c = 4.80 cm"],
            scene=["sphere 2.00 cm, +5.00 fC; conducting shell 4.00-4.80 cm, +5.00 fC", "field point 6.00 cm"],
            evolution=["Gaussian sphere at 6.00 cm encloses +10.0 fC",
                       "E = k(10.0e-15)/(0.0600)^2 = 2.50e-2 N/C, outward"],
        ),
    ),
]

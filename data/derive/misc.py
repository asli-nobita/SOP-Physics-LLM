"""Batch 8: oscillations, string modes, a geodesic, kinetics and calorimetry, crystals and
molecular dipoles, and centres of mass.

Each item's `original()` must reproduce the SciBench answer key; build.py checks that before it
writes the lesion and variant answers derived from the same solver. See METHODS_LOG.md step 21.
"""
from __future__ import annotations

import math

G = 9.8
NA = 6.022e23
E = 1.602e-19
DEBYE = 3.336e-30
K = 8.99e9


# class 3.40: car on a washboard road (undamped, driven through the wheels) ---------------------------
def q340(settle_cm=1.0, v_kmh=20.0, h=0.050, lam=0.20, wheelbase=2.4, m=1000.0):
    k = 100 * G / (settle_cm / 100)
    w0sq = k / m
    w = 2 * math.pi * (v_kmh / 3.6) / lam
    # the body is driven by the mean height of the front and back wheels
    phase = 2 * math.pi * wheelbase / lam
    c = math.cos(phase / 2)
    drive = h * (abs(c) if abs(c) > 1e-9 else 0.0)      # antiphase wheels: exactly no drive
    return drive * w0sq / (w0sq - w * w) * 1e3      # mm (signed)


# class 3.44: damped oscillator, amplitude to 1/e after n cycles ----------------------------------
def q344(cycles=4.0):
    # beta * n * (2 pi/w1) = 1  ->  beta = w1/(2 pi n);  w1/w0 = 1/sqrt(1 + (1/(2 pi n))^2)
    return 1 / math.sqrt(1 + (1 / (2 * math.pi * cycles)) ** 2)


# class 13.6: struck string, second harmonic vs fundamental (dB) --------------------------------------
def q136_string(profile="triangle", n=20000):
    def v0(x):          # x in units of L
        if x > 0.5:
            return 0.0
        if profile == "triangle":
            return x / 0.25 if x <= 0.25 else (0.5 - x) / 0.25
        return 1.0      # flat hammer over 0 <= x <= L/2

    def amp(mode):
        s = sum(v0((i + 0.5) / n) * math.sin(mode * math.pi * (i + 0.5) / n) for i in range(n)) / n
        return abs(s) / mode
    return 20 * math.log10(amp(1) / amp(2))


# class 6.14: shortest path around a cone between opposite rim points ---------------------------------
def q614(height=1.0, rim_radius=1.0):
    slant = math.hypot(height, rim_radius)
    flat_angle = math.pi * rim_radius / slant          # half of the unrolled angle 2 pi r/s
    return 2 * slant * math.sin(flat_angle / 2)


# thermo 18.39: first-order decomposition, 1 -> 3 moles of gas --------------------------------------------
def q1839(p_target=1.8, k=0.0019, p0=1.0, inert=0.0):
    x = (p_target - p0 - inert) / 2
    return math.log(p0 / (p0 - x)) / k


# thermo 3.5: ice into warm water ---------------------------------------------------------------------
def q35(m_ice=34.05, m_water=185.0, T_water=310.0, cp=75.3, dh_fus=6010.0, M=18.015):
    ni, nw = m_ice / M, m_water / M
    if ni * dh_fus > nw * cp * (T_water - 273.0):
        return 273.0                    # not all the ice melts
    return (nw * cp * T_water + ni * cp * 273.0 - ni * dh_fus) / ((nw + ni) * cp)


# matter 69.3: freezing point under a liquid column (Clapeyron) -----------------------------------------
def q693(T=234.3, dV=0.517e-6, dH=2292.0, rho=13600.0, h=10.0, g=9.81, want="T"):
    dT = T * dV * rho * g * h / dH
    return T + dT if want == "T" else dT


# matter 37.1: molar mass from a cubic unit cell ---------------------------------------------------------
def q371(a_nm=12.3, rho=1.287, per_cell=4):
    a_cm = a_nm * 1e-7
    return rho * a_cm ** 3 * NA / per_cell


# matter 38.3: hard-sphere density of carbon ---------------------------------------------------------
def q383(bond_pm=154.45, lattice="fcc"):
    r = bond_pm / 2 * 1e-10                     # cm
    if lattice == "fcc":
        a, n = 2 * math.sqrt(2) * r, 4
    else:
        a, n = 2 * r, 1
    return n * 12.01 / (NA * a ** 3)


# matter 35.1(a): energy to turn a water dipole near Li+ ---------------------------------------------------
def q351(r_pm=100.0, mu_D=1.85, turn="reverse"):
    field = K * E / (r_pm * 1e-12) ** 2
    mu = mu_D * DEBYE
    dU = 2 * mu * field if turn == "reverse" else mu * field
    return dU * NA / 1e3            # kJ/mol


# matter 34.5: partial charges from a dipole moment --------------------------------------------------------
def q345(mu_D=1.77, d_pm=299.0):
    return mu_D * DEBYE / (d_pm * 1e-12) / E


# image 105 / 113: centres of mass -------------------------------------------------------------------
def q105(start_deg=None, theta_deg=90.0):
    """y_cm/a of a uniform arc. Symmetric about x (original): 0. Otherwise from start to start+theta."""
    if start_deg is None:
        return 0.0
    t1, t2 = math.radians(start_deg), math.radians(start_deg + theta_deg)
    return (math.cos(t1) - math.cos(t2)) / (t2 - t1)


def q113(apex_up=True):
    height = 1 / math.sqrt(2)
    return height / 3 if apex_up else 2 * height / 3


ITEMS = [
    dict(
        problem="class:Problem 3.40",
        original=lambda: q340(),
        lesion=dict(quantity="settling per 100 kg", find=1.0, replace=0.10, unit="cm",
                    answer=lambda: q340(settle_cm=0.10), answer_unit="mm",
                    why="k grows tenfold (w0 = 31.3 rad/s), still far below the 175 rad/s drive: "
                        "-1.66 mm."),
        variant=dict(
            change="the wheelbase is 2.5 m, an odd number of half-wavelengths",
            problem_text=r"An automobile with a mass of $1000 \mathrm{~kg}$, including passengers, settles $1.0 \mathrm{~cm}$ closer to the road for every additional $100 \mathrm{~kg}$ of passengers. It is driven with a constant horizontal component of speed $20 \mathrm{~km} / \mathrm{h}$ over a washboard road with sinusoidal bumps. The amplitude and wavelength of the sine curve are $5.0 \mathrm{~cm}$ and $20 \mathrm{~cm}$, respectively. The distance between the front and back wheels is $2.5 \mathrm{~m}$. Treating the car body as a single mass on a spring that is driven by the average height of the front and back wheels, find the amplitude of the vertical oscillation of the automobile's center of mass, assuming it moves vertically as an undamped driven harmonic oscillator. Neglect the mass of the wheels and springs and assume that the wheels are always in contact with the road.",
            question="What is the amplitude of the vertical oscillation of the car's centre of mass?",
            value=lambda: abs(q340(wheelbase=2.5)), exp=0, unit=r" $ \mathrm{~mm}$", answer_unit="mm",
            target="vertical amplitude of the centre of mass with a 2.5 m wheelbase",
            changed=["wheelbase: 2.4 m (12 wavelengths) becomes 2.5 m (12.5 wavelengths)",
                     "front and back wheels now move in antiphase: the average drive height is zero",
                     "the car pitches, but its centre of mass does not bob"],
            unchanged=["k = 9.8e4 N/m; m = 1000 kg; 20 km/h; bumps 5.0 cm high, 20 cm long"],
            scene=["car on springs, k = 9.8e4 N/m, m = 1000 kg, 20 km/h", "road: amplitude 5.0 cm, wavelength 20 cm", "wheelbase 2.5 m"],
            evolution=["2.5 m / 0.20 m = 12.5 wavelengths: the wheels are half a wavelength out of phase",
                       "average of the two wheel heights: (h/2)[sin(wt) + sin(wt - 25 pi)] = 0",
                       "no net vertical drive: amplitude 0"],
            notes="The answer is 0; a model that keeps the original phase relation answers -0.16 mm.",
        ),
    ),
    dict(
        problem="class:Problem 3.44",
        original=lambda: q344(),
        lesion=None,
        no_lesion_reason="Insensitive at the grading tolerance: for any plausible cycle count the ratio stays within 5% of 1 (4 -> 1 cycle moves it by 1.2%).",
        variant=dict(
            change="heavy damping: the amplitude falls to 1/e within a quarter of a cycle",
            problem_text=r"Consider a damped harmonic oscillator. After one quarter of a cycle (of the damped motion) the amplitude of the oscillator has dropped to $1 / e$ of its initial value. Find the ratio of the frequency of the damped oscillator to its natural frequency.",
            question="What is the ratio of the damped frequency to the natural frequency?",
            value=lambda: q344(cycles=0.25), exp=0, unit="", answer_unit="none",
            target="w1/w0 when the amplitude falls to 1/e in a quarter cycle",
            changed=["decay time: four cycles becomes a quarter cycle (16x faster decay)",
                     "beta = w1/(2 pi x 0.25) = 0.637 w1: no longer small"],
            unchanged=["underdamped oscillator; w1^2 = w0^2 - beta^2"],
            scene=["underdamped oscillator; amplitude falls to 1/e after a quarter of a damped period"],
            evolution=["beta (T1/4) = 1, so beta = 2 w1/pi", "w1^2 = w0^2 - (2 w1/pi)^2",
                       "w1/w0 = 1/sqrt(1 + 4/pi^2) = 0.844"],
        ),
    ),
    dict(
        problem="class:13.6",
        original=lambda: q136_string(),
        lesion=None,
        no_lesion_reason="The givens are fractions of L (L/4, L/2) that a scene writes in varied forms (0.25L, L/4); no number can be changed unambiguously.",
        variant=dict(
            change="a flat hammer: the initial velocity is uniform over 0 <= x <= L/2",
            problem_text=r"A string is set into motion by being struck by a flat hammer. The initial velocity is uniform over $0 \leq x \leq L/2$ and zero elsewhere; the string starts with no displacement, and the region $L/2 \leq x \leq L$ is initially at rest. Determine the subsequent motion of the string. How many decibels down from the fundamental is the second harmonic?",
            question="How many decibels down from the fundamental is the second harmonic?",
            value=lambda: q136_string(profile="flat"), exp=0, unit=" dB", answer_unit="dB",
            target="second harmonic level relative to the fundamental for a flat hammer over the first half",
            changed=["initial velocity profile: triangular (peak at L/4) becomes uniform over 0 to L/2",
                     "mode amplitudes: B_n proportional to (1/n^2)(1 - cos(n pi/2))"],
            unchanged=["string fixed at both ends; zero initial displacement; L/2 to L at rest"],
            scene=["string of length L, zero initial displacement", "uniform initial velocity on 0 <= x <= L/2"],
            evolution=["B_n proportional to (1/n) integral of v0 sin(n pi x/L) = (L/(n^2 pi))(1 - cos(n pi/2))",
                       "B1 proportional to 1; B2 proportional to (1/4)(2) = 0.5", "20 log10(2) = 6.02 dB"],
        ),
    ),
    dict(
        problem="class:Problem 6.14",
        original=lambda: q614(),
        lesion=None,
        no_lesion_reason="The givens are the cone's equation and two points whose coordinates (0, +-1, 0) share digits; no single number can be changed unambiguously.",
        variant=dict(
            change="a steeper cone: z = 2(1 - sqrt(x^2 + y^2))",
            problem_text=r"Find the shortest path between the $(x, y, z)$ points $(0,-1,0)$ and $(0,1,0)$ on the conical surface $z=2\left(1-\sqrt{x^2+y^2}\right)$. What is the length of the path?",
            question="What is the length of the shortest path?",
            value=lambda: q614(height=2.0), exp=0, unit="", answer_unit="length units",
            target="geodesic length between opposite rim points of a steeper cone",
            changed=["cone height: 1 becomes 2 (apex at (0, 0, 2))",
                     "slant length: sqrt(2) becomes sqrt(5); unrolled sector angle 2 pi/sqrt(5)"],
            unchanged=["endpoints on the rim z = 0, radius 1, 180 deg apart in azimuth"],
            scene=["cone z = 2(1 - r), apex (0, 0, 2)", "endpoints (0, -1, 0) and (0, 1, 0) on the rim"],
            evolution=["slant s = sqrt(5) = 2.236", "the endpoints are pi/sqrt(5) = 1.405 rad apart in the flat sector",
                       "chord 2 sqrt(5) sin(pi/(2 sqrt 5)) = 2.89"],
        ),
    ),
    dict(
        problem="thermo:18.39",
        original=lambda: q1839(),
        lesion=dict(quantity="target total pressure", find=1.8, replace=2.5, unit="atm",
                    answer=lambda: q1839(p_target=2.5), answer_unit="s",
                    why="x = 0.75 atm decomposed, 0.25 atm left: t = ln 4/k = 730 s."),
        variant=dict(
            change="0.5 atm of inert nitrogen is present from the start",
            problem_text=r"Consider the gas phase thermal decomposition of 1.0 atm of $\left(\mathrm{CH}_3\right)_3 \mathrm{COOC}\left(\mathrm{CH}_3\right)_3(\mathrm{~g})$ to acetone $\left(\mathrm{CH}_3\right)_2 \mathrm{CO}(\mathrm{g})$ and ethane $\left(\mathrm{C}_2 \mathrm{H}_6\right)(\mathrm{g})$, which occurs with a rate constant of $0.0019 \mathrm{~s}^{-1}$. The reaction vessel also contains $0.5$ atm of inert nitrogen from the start. After initiation of the reaction, at what time would you expect the total pressure to be $1.8 \mathrm{~atm}$ ?",
            question="At what time would the total pressure be 1.8 atm?",
            value=lambda: q1839(inert=0.5), exp=0, unit=r" $\mathrm{~s}$", answer_unit="s",
            target="time to reach 1.8 atm total with 0.5 atm of inert gas present",
            changed=["0.5 atm of inert N2 added: total = 1.5 + 2x",
                     "1.8 atm now means only x = 0.15 atm has decomposed"],
            unchanged=["1.0 atm peroxide; 1 -> 3 moles of gas; first order, k = 0.0019 1/s"],
            scene=["1.0 atm peroxide + 0.5 atm N2", "first order, k = 0.0019 1/s; products: 2 acetone + 1 ethane"],
            evolution=["total pressure 1.5 + 2x = 1.8 atm: x = 0.15 atm", "0.85 atm of reactant left",
                       "t = ln(1.0/0.85)/0.0019 = 85.5 s"],
        ),
    ),
    dict(
        problem="thermo:3.5",
        original=lambda: q35(),
        lesion=dict(quantity="initial temperature of the liquid water", find=310, replace=350, unit="K",
                    answer=lambda: q35(T_water=350.0), answer_unit="K",
                    why="The warm water carries far more heat; the balance gives 325.6 K."),
        variant=dict(
            change="100.0 g of ice instead of 34.05 g: not all of it melts",
            problem_text=r"A mass of $100.0 \mathrm{~g}$ of $\mathrm{H}_2 \mathrm{O}(s)$ at $273 \mathrm{~K}$ is dropped into $185 \mathrm{~g}$ of $\mathrm{H}_2 \mathrm{O}(l)$ at $310 . \mathrm{K}$ in an insulated container at 1 bar of pressure. Calculate the temperature of the system once equilibrium has been reached. Assume that $C_{P, m}$ for $\mathrm{H}_2 \mathrm{O}(l)$ is constant at its values for $298 \mathrm{~K}$ throughout the temperature range of interest.",
            question="What is the temperature of the system at equilibrium?",
            value=lambda: q35(m_ice=100.0), exp=0, unit=r"$\mathrm{~K}$", answer_unit="K",
            target="equilibrium temperature with 100.0 g of ice",
            changed=["ice: 34.05 g becomes 100.0 g (5.55 mol)",
                     "melting it all would need 33.4 kJ; the water can give only 28.6 kJ cooling to 273 K",
                     "equilibrium is ice and water together"],
            unchanged=["185 g of water at 310 K; insulated; 1 bar; Cp = 75.3 J/(mol K); dH_fus = 6.01 kJ/mol"],
            scene=["100.0 g ice at 273 K into 185 g water at 310 K", "insulated, 1 bar"],
            evolution=["heat needed to melt all the ice: 5.55 x 6.01 = 33.4 kJ",
                       "heat available from the water down to 273 K: 10.27 x 75.3 x 37 = 28.6 kJ",
                       "not all the ice melts: T = 273 K, about 85% of the ice melts"],
        ),
    ),
    dict(
        problem="matter:69.3",
        original=lambda: q693(),
        lesion=None,
        no_lesion_reason="Insensitive at the grading tolerance: the column raises the freezing point by 0.07 K, so no plausible single change moves 234.4 K by 5% (11.7 K).",
        variant=dict(
            change="a 10.0 m column of water: ice is denser than water, so the freezing point falls; the shift is asked",
            problem_text=r"The enthalpy of fusion of ice is $6.008 \mathrm{~kJ} \mathrm{~mol}^{-1}$, and its normal freezing point is $273.15 \mathrm{~K}$ with a change in molar volume of $-1.634 \mathrm{~cm}^3 \mathrm{~mol}^{-1}$ on melting. By how much does the freezing temperature change at the bottom of a column of water (density $1.00 \mathrm{~g} \mathrm{~cm}^{-3}$) of height $10.0 \mathrm{~m}$, compared with the normal freezing point? Give a negative value for a decrease.",
            question="By how much does the freezing temperature change at the bottom of the water column?",
            value=lambda: q693(T=273.15, dV=-1.634e-6, dH=6008.0, rho=1000.0, want="dT"), exp=-3, unit=r" $10^{-3} \mathrm{~K}$", answer_unit="K",
            target="freezing-point shift at the bottom of a 10.0 m water column",
            changed=["substance: mercury becomes water", "molar volume change on melting is negative (-1.634 cm^3/mol)",
                     "pressure now lowers the freezing point; the shift itself is asked"],
            unchanged=["10.0 m column; Clapeyron dT/dp = T dV/dH"],
            scene=["10.0 m water column, rho = 1.00 g/cm^3", "ice: dH_fus = 6.008 kJ/mol, T_f = 273.15 K, dV = -1.634 cm^3/mol"],
            evolution=["extra pressure rho g h = 9.81e4 Pa",
                       "dT = T dV dp/dH = 273.15 (-1.634e-6)(9.81e4)/6008",
                       "dT = -7.29e-3 K (the freezing point falls)"],
        ),
    ),
    dict(
        problem="matter:37.1",
        original=lambda: q371(),
        lesion=dict(quantity="unit cell edge", find=12.3, replace=15.0, unit="nm",
                    answer=lambda: q371(a_nm=15.0), answer_unit="g/mol",
                    why="M grows as a^3: (15.0/12.3)^3 = 1.81x."),
        variant=dict(
            change="the crystal is body-centred cubic (2 molecules per cell) instead of face-centred",
            problem_text=r"Tobacco seed globulin forms body-centred cubic crystals with unit cell dimension of $12.3 \mathrm{~nm}$ and a density of $1.287 \mathrm{~g} \mathrm{~cm}^{-3}$. Determine its molar mass.",
            question="What is its molar mass?",
            value=lambda: q371(per_cell=2), exp=5, unit=r" $10^5 \mathrm{~g} \mathrm{~mol}^{-1}$", answer_unit="g/mol",
            target="molar mass from a body-centred cubic cell",
            changed=["lattice: fcc (4 per cell) becomes bcc (8 x 1/8 + 1 = 2 per cell)"],
            unchanged=["cell edge 12.3 nm; density 1.287 g/cm^3"],
            scene=["bcc crystal, cubic cell edge 12.3 nm", "density 1.287 g/cm^3"],
            evolution=["2 molecules per bcc cell", "cell volume 1.86e-18 cm^3",
                       "M = rho a^3 N_A/2 = 7.22e5 g/mol"],
        ),
    ),
    dict(
        problem="matter:38.3",
        original=lambda: q383(),
        lesion=dict(quantity="C-C bond length", find=154.45, replace=200, unit="pm",
                    answer=lambda: q383(bond_pm=200.0), answer_unit="g/cm^3",
                    why="Density scales as 1/r^3: (154.45/200)^3 = 0.461."),
        variant=dict(
            change="the spheres are packed in a simple cubic arrangement instead of fcc close packing",
            problem_text=r"The carbon-carbon bond length in diamond is $154.45 \mathrm{pm}$. If diamond were considered to be a simple cubic arrangement of hard spheres with radii equal to half the bond length, touching along the cube edges, what would be its expected density?",
            question="What would be the expected density?",
            value=lambda: q383(lattice="sc"), exp=0, unit=r" $\mathrm{~g} \mathrm{~cm}^{-3}$", answer_unit="g/cm^3",
            target="density of carbon spheres in a simple cubic packing",
            changed=["packing: fcc (4 per cell, a = 2 sqrt2 r) becomes simple cubic (1 per cell, a = 2r)",
                     "packing fraction falls from 0.74 to 0.52"],
            unchanged=["sphere radius 77.2 pm (half of 154.45 pm); carbon 12.01 g/mol"],
            scene=["carbon hard spheres, r = 77.2 pm", "simple cubic, touching along edges"],
            evolution=["a = 2r = 154.45 pm; 1 atom per cell", "rho = 12.01/(N_A a^3) = 5.41 g/cm^3"],
        ),
    ),
    dict(
        problem="matter:35.1(a)",
        original=lambda: q351(),
        lesion=dict(quantity="distance from the ion", find=100, replace=150, unit="pm",
                    answer=lambda: q351(r_pm=150.0), answer_unit="kJ/mol",
                    why="The ion's field falls as 1/r^2: (100/150)^2 = 0.444."),
        variant=dict(
            change="the molecule is turned through 90 deg (from aligned to perpendicular), not reversed",
            problem_text=r"Calculate the molar energy required to turn an $\mathrm{H}_2 \mathrm{O}$ molecule located $100 \mathrm{pm}$ from a $\mathrm{Li}^{+}$ ion from the orientation in which its dipole is aligned with the ion's field to one in which the dipole is perpendicular to that field. Take the magnitude of the dipole moment of water as $1.85 \mathrm{D}$.",
            question="What molar energy is required to turn the molecule from aligned to perpendicular?",
            value=lambda: q351(turn="perpendicular"), exp=0, unit=r" $\mathrm{~kJ} \mathrm{~mol}^{-1}$", answer_unit="kJ/mol",
            target="molar energy to turn the dipole from aligned to perpendicular",
            changed=["final orientation: anti-aligned becomes perpendicular", "energy change: 2 mu E becomes mu E"],
            unchanged=["1.85 D dipole, 100 pm from Li+; field 1.44e11 V/m"],
            scene=["water dipole 1.85 D, 100 pm from Li+", "turned from aligned to perpendicular"],
            evolution=["U = -mu E cos(theta): from -mu E to 0", "mu E = 8.89e-19 J per molecule",
                       "535 kJ/mol"],
        ),
    ),
    dict(
        problem="matter:34.5",
        original=lambda: q345(),
        lesion=dict(quantity="N-C distance", find=299, replace=200, unit="pm",
                    answer=lambda: q345(d_pm=200.0), answer_unit="e",
                    why="q = mu/d: the same moment over a shorter distance, 0.184 e."),
        variant=dict(
            change="the negative charge centre lies 38 pm beyond N, away from CO2",
            problem_text=r"The complex of $\mathrm{NH}_3$ and $\mathrm{CO}_2$ has the carbon atom nearest the nitrogen (299 pm away): the $\mathrm{CO}_2$ molecule is at right angles to the $\mathrm{C}-\mathrm{N}$ 'bond', and the $\mathrm{H}$ atoms of $\mathrm{NH}_3$ are pointing away from the $\mathrm{CO}_2$. The magnitude of the permanent dipole moment of this complex is reported as $1.77 \mathrm{D}$. If the C atom is the centre of the positive charge distribution, but the centre of the negative charge distribution lies on the C-N axis $38 \mathrm{pm}$ beyond the N atom (on the side away from the $\mathrm{CO}_2$), what is the magnitude of those partial charges (as multiples of $e$ )?",
            question="What is the magnitude of the partial charges, as multiples of e?",
            value=lambda: q345(d_pm=337.0), exp=0, unit=" ", answer_unit="e",
            target="partial charges with the negative centre 38 pm beyond N",
            changed=["charge separation: 299 pm becomes 299 + 38 = 337 pm"],
            unchanged=["dipole moment 1.77 D; positive centre on C; geometry of the complex"],
            scene=["dipole 1.77 D along the C-N axis", "charges separated by 337 pm"],
            evolution=["q = mu/d = 1.77 x 3.336e-30/(337e-12) = 1.75e-20 C", "q/e = 0.109"],
        ),
    ),
    dict(
        problem="105",
        original=lambda: q105(),
        lesion=None,
        no_lesion_reason="The answer (0) is fixed by the arc's symmetry about the x axis for any radius or angle.",
        variant=dict(
            change="the 90 deg arc lies entirely above the x axis, from the +x axis to the +y axis",
            problem_text=r"Find the y coordinate of the center of mass of a uniform wire bent into a circular arc of radius $a$ centered on the origin. Unlike in Figure 9-A, the arc is not symmetric about the $x$ axis: it subtends $90^{\circ}$ and runs from the positive $x$ axis to the positive $y$ axis.",
            question="What is the y coordinate of the centre of mass of the wire?",
            value=lambda: q105(start_deg=0.0, theta_deg=90.0), exp=0, unit=r" $a$", answer_unit="a",
            target="y_cm of a quarter-circle wire in the first quadrant",
            changed=["arc position: symmetric about x becomes from 0 to 90 deg",
                     "the mirror symmetry about x is gone"],
            unchanged=["uniform wire; radius a; centre of curvature at the origin; 90 deg of arc"],
            scene=["uniform wire, radius a, from angle 0 to 90 deg"],
            evolution=["y_cm = (1/theta) integral of a sin(phi) dphi over 0 to pi/2", "= a(1 - cos 90)/(pi/2)",
                       "y_cm = 2a/pi = 0.637a"],
        ),
    ),
    dict(
        problem="113",
        original=lambda: q113(),
        lesion=None,
        no_lesion_reason="No numeric given: the answer follows from the shape alone.",
        variant=dict(
            change="the triangle points down: the right-angle vertex at the origin, the hypotenuse horizontal above it",
            problem_text=r"What is the y coordinate of the center of mass of an isosceles right triangle of uniform areal density, with legs of length $a$? Unlike in Figure 9-C, the triangle points downward: its right-angle vertex is at the origin and its hypotenuse is horizontal, above the vertex, at height $a / \sqrt{2}$.",
            question="What is the y coordinate of the triangle's centre of mass?",
            value=lambda: q113(apex_up=False), exp=0, unit=r" $a$", answer_unit="a",
            target="y_cm of the inverted isosceles right triangle",
            changed=["orientation flipped: the base (hypotenuse) is now on top at y = a/sqrt2, the vertex at the origin",
                     "the centroid is one third of the height below the base, i.e. two thirds above the vertex"],
            unchanged=["isosceles right triangle with legs a; height a/sqrt2; uniform density"],
            scene=["vertex at the origin; hypotenuse horizontal at y = a/sqrt2"],
            evolution=["centroid at one third of the height from the base", "y_cm = (2/3)(a/sqrt2) = 0.471a"],
        ),
    ),
]

"""Batch 7: orbits, transfers, and effective gravity on the rotating Earth.

Each item's `original()` must reproduce the SciBench answer key; build.py checks that before it
writes the lesion and variant answers derived from the same solver. See METHODS_LOG.md step 21.
"""
from __future__ import annotations

import math

GM = 3.986e14          # Earth, m^3/s^2
R_EQ = 6378e3          # m; also the radius used with altitudes, as in the key (1900 = 8278 - 6378)
GM_SUN = 1.327e20
AU = 1.496e11
OMEGA = 7.292e-5


# class 8.42: energy from a 200 km circular orbit to a circular orbit of period tau ------------------
def q842(alt_km=200.0, tau_h=24.0, m=1.0e4):
    r1 = R_EQ + alt_km * 1e3
    r2 = (GM * (tau_h * 3600) ** 2 / (4 * math.pi ** 2)) ** (1 / 3)
    return GM * m / 2 * (1 / r1 - 1 / r2)


# class 8.24 / 8.24 (b): perigee 300 km, apogee 3500 km ---------------------------------------
def ellipse(per_km=300.0, apo_km=3500.0):
    rp, ra = R_EQ / 1e3 + per_km, R_EQ / 1e3 + apo_km
    a = (rp + ra) / 2
    e = (ra - rp) / (ra + rp)
    return a, e


def q824(theta=90.0, per_km=300.0, apo_km=3500.0):
    """Altitude (km) at true anomaly theta (deg, measured at Earth's centre from perigee)."""
    a, e = ellipse(per_km, apo_km)
    r = a * (1 - e * e) / (1 + e * math.cos(math.radians(theta)))
    return r - R_EQ / 1e3


def q824b(per_km=300.0, apo_km=3500.0, halfway="radius"):
    a, e = ellipse(per_km, apo_km)
    if halfway == "radius":
        return a - R_EQ / 1e3
    # halfway in time: mean anomaly pi/2; solve Kepler's equation E - e sin E = M
    M = math.pi / 2
    E_ = M
    for _ in range(100):
        E_ -= (E_ - e * math.sin(E_) - M) / (1 - e * math.cos(E_))
    return a * (1 - e * math.cos(E_)) - R_EQ / 1e3


# class 8.38: Hohmann transfer between circular heliocentric orbits ---------------------------
def q838(r_target_au=0.723):
    r1, r2 = AU, r_target_au * AU
    at = (r1 + r2) / 2
    v1 = math.sqrt(GM_SUN / r1)
    v2 = math.sqrt(GM_SUN / r2)
    vt1 = math.sqrt(GM_SUN * (2 / r1 - 1 / at))
    vt2 = math.sqrt(GM_SUN * (2 / r2 - 1 / at))
    return abs(v1 - vt1) + abs(v2 - vt2)


# class 10.20 / 10.20 B: effective g at a pole / on the equator ------------------------------------
def q1020_pole(R_polar_km=6357.0, altitude_km=0.0):
    r = (R_polar_km + altitude_km) * 1e3
    return GM / r ** 2


def q1020_eq(R_eq_km=6378.0, period_h=None):
    w = OMEGA if period_h is None else 2 * math.pi / (period_h * 3600)
    R = R_eq_km * 1e3
    return GM / R ** 2 - w * w * R


# image 136: speed cut to a fraction of the circular speed; new period ----------------------------
def q136(frac=0.960, r=8.00e6):
    v = frac * math.sqrt(GM / r)
    eps = v * v / 2 - GM / r
    a = -GM / (2 * eps)
    return 2 * math.pi * math.sqrt(a ** 3 / GM)


ITEMS = [
    dict(
        problem="class:Problem 8.42",
        original=lambda: q842(),
        lesion=dict(quantity="altitude of the parking orbit", find=200, replace=1000, unit="km",
                    answer=lambda: q842(alt_km=1000.0), answer_unit="J",
                    why="E = GMm/2 (1/r1 - 1/r2) with r1 = 7378 km: 2.23e11 J, not a rescaling."),
        variant=dict(
            change="the target is a circular orbit with a 12 h period instead of 24 h",
            problem_text=r"A spacecraft of mass $10,000 \mathrm{~kg}$ is parked in a circular orbit $200 \mathrm{~km}$ above Earth's surface. What is the minimum energy required (neglect the fuel mass burned) to place the satellite in a circular orbit with a period of $12 \mathrm{hr}$?",
            question="What is the minimum energy required to place the satellite in a 12 h circular orbit?",
            value=lambda: q842(tau_h=12.0), exp=11, unit=r"$10^{11} \mathrm{~J}$ ", answer_unit="J",
            target="energy from a 200 km orbit to a 12 h circular orbit",
            changed=["target period: 24 h becomes 12 h", "target radius: 4.22e7 m becomes 4.22e7 x 0.5^(2/3) = 2.66e7 m"],
            unchanged=["10,000 kg; parking orbit 200 km up (r1 = 6578 km)", "circular-orbit energy -GMm/2r"],
            scene=["10,000 kg spacecraft in a circular orbit 200 km up", "target: circular orbit, period 12 h"],
            evolution=["r2 = (GM tau^2/4 pi^2)^(1/3) = 2.66e7 m", "E1 = -3.03e11 J; E2 = -GMm/2r2 = -7.49e10 J",
                       "minimum energy 2.28e11 J"],
        ),
    ),
    dict(
        problem="class:Problem 8.24",
        original=lambda: q824(),
        lesion=dict(quantity="perigee altitude", find=300, replace=1000, unit="km",
                    answer=lambda: q824(per_km=1000.0), answer_unit="km",
                    why="Both a and e change (a = 8628 km, e = 0.145); the semi-latus rectum is "
                        "recomputed: 2070 km."),
        variant=dict(
            change="the satellite has moved 120 deg from perigee instead of 90 deg",
            problem_text=r"An Earth satellite has a perigee of $300 \mathrm{~km}$ and an apogee of $3,500 \mathrm{~km}$ above Earth's surface. How far is the satellite above Earth when it has rotated $120^{\circ}$ around Earth from perigee?",
            question="How far above Earth is the satellite after rotating 120 deg from perigee?",
            value=lambda: q824(theta=120.0), exp=0, unit=r"$\mathrm{~km}$ ", answer_unit="km",
            target="altitude 120 deg (true anomaly) past perigee",
            changed=["true anomaly: 90 deg becomes 120 deg", "r = a(1 - e^2)/(1 + e cos 120 deg): the cosine term no longer vanishes"],
            unchanged=["perigee 300 km, apogee 3500 km; Earth's centre at a focus"],
            scene=["ellipse: perigee altitude 300 km, apogee 3500 km", "true anomaly 120 deg"],
            evolution=["rp = 6678 km, ra = 9878 km; a = 8278 km, e = 0.193", "p = a(1 - e^2) = 7969 km",
                       "r = 7969/(1 - 0.0966) = 8822 km", "altitude 2444 km"],
        ),
    ),
    dict(
        problem="class:8.24 (b)",
        original=lambda: q824b(),
        lesion=dict(quantity="perigee altitude", find=300, replace=1000, unit="km",
                    answer=lambda: q824b(per_km=1000.0), answer_unit="km",
                    why="The midway radius is the new semi-major axis, 8628 km: altitude 2250 km."),
        variant=dict(
            change="halfway in time (a quarter period after perigee), not halfway in distance",
            problem_text=r"An Earth satellite has a perigee of $300$ km and an apogee of $3,500$ km above Earth's surface. How far is the satellite above Earth one quarter of an orbital period after it passes perigee, that is, halfway in time from perigee to apogee?",
            question="How far above Earth is the satellite a quarter period after perigee?",
            value=lambda: q824b(halfway="time"), exp=0, unit="$km$ ", answer_unit="km",
            target="altitude a quarter period after perigee",
            changed=["'halfway' now means half the time from perigee to apogee",
                     "the satellite is fast near perigee, so after a quarter period it is past the minor-axis point",
                     "Kepler's equation is needed: E - e sin E = pi/2"],
            unchanged=["perigee 300 km, apogee 3500 km; a = 8278 km, e = 0.193"],
            scene=["ellipse: perigee 300 km, apogee 3500 km altitude", "time since perigee: a quarter period"],
            evolution=["mean anomaly pi/2; solve E - 0.193 sin E = pi/2: E = 1.76 rad",
                       "r = a(1 - e cos E) = 8578 km", "altitude 2200 km"],
        ),
    ),
    dict(
        problem="class:Problem 8.38",
        original=lambda: q838(),
        lesion=dict(quantity="radius of the target orbit", find=0.723, replace=0.387, unit="AU",
                    answer=lambda: q838(r_target_au=0.387), answer_unit="m/s",
                    why="A transfer to Mercury's orbit: both burns are redone, 17.2 km/s."),
        variant=dict(
            change="the target is Mars's orbit (1.524 AU), outward instead of inward",
            problem_text=r"Calculate the minimum $\Delta v$ required to place a satellite already in Earth's heliocentric orbit (assumed circular) into the orbit of Mars (also assumed circular and coplanar with Earth, with radius 1.524 AU). Consider only the gravitational attraction of the Sun.",
            question="What is the minimum total delta-v from Earth's orbit to Mars's orbit?",
            value=lambda: q838(r_target_au=1.524), exp=0, unit=r"$\mathrm{~m} / \mathrm{s}$ ", answer_unit="m/s",
            target="Hohmann delta-v from Earth's orbit out to Mars's orbit",
            changed=["target: Venus (0.723 AU, inward) becomes Mars (1.524 AU, outward)",
                     "both burns now speed the satellite up (perihelion at 1 AU, aphelion at Mars)"],
            unchanged=["Earth's circular orbit at 1 AU; only the Sun's gravity; coplanar circular orbits"],
            scene=["start: circular orbit at 1 AU", "target: circular orbit at 1.524 AU"],
            evolution=["transfer ellipse a = 1.262 AU", "burn 1 at 1 AU: 29.8 to 32.7 km/s (2.94 km/s)",
                       "burn 2 at 1.524 AU: 21.5 to 24.1 km/s (2.65 km/s)", "total 5.59 km/s"],
        ),
    ),
    dict(
        problem="class:10.20",
        original=lambda: q1020_pole(),
        lesion=dict(quantity="polar radius", find=6357, replace=6000, unit="km",
                    answer=lambda: q1020_pole(R_polar_km=6000.0), answer_unit="m/s^2",
                    why="At the pole g = GM/R_p^2 (no centrifugal term): (6357/6000)^2 = 1.12x."),
        variant=dict(
            change="the field is asked 3000 km above the pole (a balloon/probe hovering there)",
            problem_text=r"Calculate the effective gravitational field vector $g$ at a point $3000$ km above Earth's surface directly over a pole. Take account of the difference in the equatorial (6378 km) and polar (6357 km) radius as well as the centrifugal force.",
            question="What is the magnitude of the effective gravitational field 3000 km above a pole?",
            value=lambda: q1020_pole(altitude_km=3000.0), exp=0, unit="$m/s^2$ ", answer_unit="m/s^2",
            target="effective g 3000 km above a pole",
            changed=["distance from the centre: 6357 km becomes 9357 km"],
            unchanged=["on the rotation axis, so the centrifugal term is still zero", "Earth's mass (GM = 3.986e14 m^3/s^2)"],
            scene=["point on Earth's rotation axis, 3000 km above the pole (r = 9357 km)"],
            evolution=["centrifugal acceleration is zero on the axis", "g = GM/r^2 = 3.986e14/(9.357e6)^2 = 4.55 m/s^2, toward the centre"],
        ),
    ),
    dict(
        problem="class:10.20 B.",
        original=lambda: q1020_eq(),
        lesion=dict(quantity="equatorial radius", find=6378, replace=6000, unit="km",
                    answer=lambda: q1020_eq(R_eq_km=6000.0), answer_unit="m/s^2",
                    why="Gravity grows as 1/R^2 (to 11.07) while the centrifugal w^2 R shrinks slightly."),
        variant=dict(
            change="Earth spins once every 2.0 h instead of once a day",
            problem_text=r"Calculate the effective gravitational field vector $\textbf{g}$ at Earth's surface at the equator, for a hypothetical Earth that rotates once every $2.0$ hours. Take account of the difference in the equatorial (6378 km) and polar (6357 km) radius as well as the centrifugal force.",
            question="What is the magnitude of the effective g at the equator if Earth rotated once every 2.0 h?",
            value=lambda: q1020_eq(period_h=2.0), exp=0, unit="$m/s^2$ ", answer_unit="m/s^2",
            target="effective g at the equator with a 2.0 h rotation period",
            changed=["rotation: once per day becomes once per 2.0 h (w = 8.73e-4 rad/s)",
                     "centrifugal term w^2 R grows from 0.034 to 4.86 m/s^2"],
            unchanged=["equatorial radius 6378 km; gravity GM/R^2 = 9.80 m/s^2"],
            scene=["point on the equator, R = 6378 km", "rotation period 2.0 h"],
            evolution=["w = 2 pi/7200 s = 8.73e-4 rad/s", "w^2 R = 4.86 m/s^2, outward",
                       "g_eff = 9.80 - 4.86 = 4.94 m/s^2"],
        ),
    ),
    dict(
        problem="136",
        original=lambda: q136(),
        lesion=dict(quantity="speed after the burn, as a percentage of the original", find=96.0, replace=90.0, unit="%",
                    answer=lambda: q136(frac=0.900), answer_unit="s",
                    why="Specific energy redone at 0.90 v: a = 6.72e6 m, T = 5.49e3 s."),
        variant=dict(
            change="the thruster is fired backward, raising the speed to 104.0% of the original",
            problem_text=r"A spaceship of mass $m=4.50 \times 10^3 \mathrm{~kg}$ is in a circular Earth orbit of radius $r=8.00 \times 10^6 \mathrm{~m}$ and period $T_0=118.6 \mathrm{~min}=7.119 \times 10^3 \mathrm{~s}$ when a thruster is fired in the backward direction to increase the speed to $104.0 \%$ of the original speed. What is the period $T$ of the resulting elliptical orbit?",
            question="What is the period of the resulting elliptical orbit?",
            value=lambda: q136(frac=1.040), exp=3, unit=r" $10^3 s$", answer_unit="s",
            target="period after a backward burn to 104.0% speed",
            changed=["forward burn (slow down) becomes backward burn (speed up)",
                     "the burn point becomes the perigee of a larger ellipse"],
            unchanged=["r = 8.00e6 m; circular speed 7.06 km/s; T0 = 7.119e3 s"],
            scene=["circular orbit r = 8.00e6 m, T0 = 7.119e3 s", "speed raised to 104.0% at the burn point"],
            evolution=["v = 7.34 km/s; specific energy -2.29e7 J/kg", "a = -GM/(2 eps) = 8.71e6 m",
                       "T = 7.119e3 s x (8.71/8.00)^(3/2) = 8.09e3 s"],
        ),
    ),
]

"""Batch 5: work, energy, friction, springs, rolling, and circular motion with forces.

Each item's `original()` must reproduce the SciBench answer key; build.py checks that before it
writes the lesion and variant answers derived from the same solver. See METHODS_LOG.md step 21.
"""
from __future__ import annotations

import math

import numpy as np

G = 9.8


def rad(d):
    return math.radians(d)


# class 2.24 B: skier's speed at the bottom of the slope (slope route) --------------------------
def q224b(segments=((100.0, 0.18),), angle=17.0):
    """v at the bottom after skiing the slope in segments of (length, mu)."""
    a = rad(angle)
    total = sum(L for L, _ in segments)
    work_friction = sum(mu * L for L, mu in segments) * math.cos(a)
    return math.sqrt(2 * G * (total * math.sin(a) - work_friction))


# matter 2.1(a): kinetic energy of a falling 1.0 g particle after 1.0 s --------------------------
def q21a(g=9.81, t=1.0, v0_up=0.0, m=1.0e-3):
    v = v0_up - g * t
    return 0.5 * m * v * v * 1e3        # mJ


# image 124: banked curve ----------------------------------------------------------------------
def q124(v=20.0, R=190.0, mu=0.0):
    """Minimum bank angle (deg) so the car does not slide outward; mu = 0 is the frictionless
    angle. With friction: tan(theta + phi) = v^2/(gR), tan(phi) = mu."""
    return math.degrees(math.atan(v * v / (G * R))) - math.degrees(math.atan(mu))


# image 125: spring-launched glider, frictionless descent, friction run-out ------------------------
def q125(h=35.0, k=3.20e3, d=5.00, m=200.0, mu=0.800, slope_deg=0.0):
    ke = 0.5 * k * d * d + m * G * h
    s = rad(slope_deg)
    return ke / (m * G * (mu * math.cos(s) + math.sin(s)))


# image 126: rolling from rest down a height h ---------------------------------------------------
def q126(h=1.20, inertia_factor=0.4):
    return math.sqrt(2 * G * h / (1 + inertia_factor))


# image 127: cheese on a frictionless track ---------------------------------------------------------
def q127(m=2.0, drop=0.80, mu_after_b=None):
    if mu_after_b is None:
        return m * G * drop
    return drop / mu_after_b          # slide distance past b: mg drop = mu mg d


# image 129: tilted push on a block; friction --------------------------------------------------
def q129(F=12.0, theta=30.0, m=8.00, mus=0.700, muk=0.400):
    fx = F * math.cos(rad(theta))
    N = m * G + F * math.sin(rad(theta))
    return fx if fx <= mus * N else muk * N


# image 134: stopping distance --------------------------------------------------------------------
def q134(v0=10.0, mu=0.60, uphill_deg=0.0):
    a = G * (math.sin(rad(uphill_deg)) + mu * math.cos(rad(uphill_deg)))
    return v0 * v0 / (2 * a)


# image 141: block on a cord wrapped around a body on a fixed axle --------------------------------
def q141(M=2.5, m=1.2, inertia_factor=0.5):
    a = m * G / (m + inertia_factor * M)
    return inertia_factor * M * a


# image 145: race car with negative lift on the verge of sliding ----------------------------------
def q145(m=600.0, R=100.0, v=28.6, mu=0.75, bank_deg=0.0):
    """Negative lift F_L (perpendicular to the track, into it). Banked track: solve
    x: (N - F_L) sin b + mu N cos b = m v^2/R ; y: (N - F_L) cos b - mu N sin b = m g."""
    b = rad(bank_deg)
    A = np.array([[math.sin(b) + mu * math.cos(b), -math.sin(b)],
                  [math.cos(b) - mu * math.sin(b), -math.cos(b)]])
    rhs = np.array([m * v * v / R, m * G])
    N, FL = np.linalg.solve(A, rhs)
    return FL


# image 146: canister compresses a spring -------------------------------------------------------
def q146(m=0.40, v=0.50, k=750.0, mu=0.0):
    # (1/2) m v^2 = (1/2) k d^2 + mu m g d
    a, b, c = 0.5 * k, mu * m * G, -0.5 * m * v * v
    return (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)


ITEMS = [
    dict(
        problem="class:2.24 B.",
        original=lambda: q224b(),
        lesion=None,
        no_lesion_reason="Over-determined: the speed follows from the slope (17 deg, 100 m, mu) or from the level run-out (70 m, mu), so changing one given leaves two contradictory answers.",
        variant=dict(
            change="the lower 50 m of the slope is icy (mu = 0.05); the run-out is dropped",
            problem_text=r"A skier weighing $90$ kg starts from rest down a hill inclined at $17^\circ$ and skis 100 m down the hill. On the first 50 m of the hill the coefficient of kinetic friction is $\mu_k = 0.18$; the last 50 m is icy, with $\mu_k = 0.05$. What velocity does the skier have at the bottom of the hill?",
            question="What velocity does the skier have at the bottom of the hill?",
            value=lambda: q224b(segments=((50.0, 0.18), (50.0, 0.05))), exp=0, unit="$m/s$ ", answer_unit="m/s",
            target="speed at the bottom of a 17 deg slope whose lower half is icy",
            changed=["friction: 0.18 over 100 m becomes 0.18 for 50 m then 0.05 for 50 m",
                     "the level run-out is gone, so the slope is the only route to the speed"],
            unchanged=["90 kg skier from rest; 17 deg slope, 100 m long"],
            scene=["17 deg slope, 100 m: mu = 0.18 on the upper 50 m, 0.05 on the lower 50 m", "start from rest"],
            evolution=["v^2 = 2g[100 sin17 - cos17 (0.18 x 50 + 0.05 x 50)]",
                       "= 19.6 (29.24 - 11.00) = 357.5 m^2/s^2", "v = 18.9 m/s"],
        ),
    ),
    dict(
        problem="matter:2.1(a)",
        original=lambda: q21a(),
        lesion=dict(quantity="acceleration of free fall", find=9.81, replace=1.62, unit="m/s^2",
                    answer=lambda: q21a(g=1.62), answer_unit="mJ",
                    why="KE = (1/2) m (g t)^2 is quadratic in g: (1.62/9.81)^2 = 0.027."),
        variant=dict(
            change="the particle is thrown straight up at 5.0 m/s instead of released",
            problem_text=r"A particle of mass $1.0 \mathrm{~g}$ is thrown straight up at $5.0 \mathrm{~m} \mathrm{~s}^{-1}$ near the surface of the Earth, where the acceleration of free fall is $g=9.81 \mathrm{~m} \mathrm{~s}^{-2}$. What will be its kinetic energy after $1.0 \mathrm{~s}$? Ignore air resistance.",
            question="What will be its kinetic energy after 1.0 s?",
            value=lambda: q21a(v0_up=5.0), exp=0, unit=r" $\mathrm{~mJ}$", answer_unit="mJ",
            target="kinetic energy 1.0 s after a 5.0 m/s upward throw",
            changed=["initial velocity: 0 becomes 5.0 m/s upward",
                     "after 1.0 s the particle has passed its apex: v = 5.0 - 9.81 = -4.81 m/s"],
            unchanged=["mass 1.0 g; g = 9.81 m/s^2; no air resistance; t = 1.0 s"],
            scene=["1.0 g particle thrown up at 5.0 m/s", "g = 9.81 m/s^2"],
            evolution=["v(1.0 s) = 5.0 - 9.81 = -4.81 m/s (moving down)", "KE = (1/2)(0.0010)(4.81)^2 = 11.6 mJ"],
        ),
    ),
    dict(
        problem="124",
        original=lambda: q124(),
        lesion=dict(quantity="radius of the track", find=190, replace=95, unit="m",
                    answer=lambda: q124(R=95.0), answer_unit="deg",
                    why="tan(theta) = v^2/(gR) doubles to 0.430: theta = 23.3 deg, not 24."),
        variant=dict(
            change="friction is present (mu_s = 0.15) and the car goes 30 m/s: the minimum bank angle is asked",
            problem_text=r"Curved portions of highways are always banked (tilted) to prevent cars from sliding off the highway. Figure represents a car of mass $m$ as it moves at a constant speed $v$ of $30 \mathrm{~m} / \mathrm{s}$ around a banked circular track of radius $R=190 \mathrm{~m}$. (It is a normal car, rather than a race car, which means that any vertical force from the passing air is negligible.) The coefficient of static friction between the tires and the track is $0.15$. What is the smallest bank angle $\theta$ for which the car does not slide up and off the track?",
            question="What is the smallest bank angle for which the car does not slide off the track?",
            value=lambda: q124(v=30.0, mu=0.15), exp=0, unit=r" $^{\circ}$", answer_unit="deg",
            target="minimum bank angle with friction mu_s = 0.15 at 30 m/s",
            changed=["friction: negligible becomes mu_s = 0.15, acting down the slope at the limit",
                     "speed: 20 becomes 30 m/s"],
            unchanged=["radius 190 m; no aerodynamic forces"],
            scene=["car at 30 m/s on a banked curve of radius 190 m", "mu_s = 0.15; on the verge of sliding up the bank"],
            evolution=["at the limit friction mu N points down the slope",
                       "tan(theta + phi) = v^2/(gR) = 0.483, with tan(phi) = 0.15",
                       "theta + phi = 25.8 deg, phi = 8.53 deg", "theta = 17.3 deg"],
        ),
    ),
    dict(
        problem="125",
        original=lambda: q125(),
        lesion=dict(quantity="initial height", find=35.0, replace=15.0, unit="m",
                    answer=lambda: q125(h=15.0), answer_unit="m",
                    why="The spring's 4.00e4 J is unchanged while mgh falls to 2.94e4 J: L = 44.3 m."),
        variant=dict(
            change="the ground-level track is replaced by a track rising at 5.0 deg, with the same friction",
            problem_text=r"Figure shows a water-slide ride in which a glider is shot by a spring along a water-drenched (frictionless) track that takes the glider from a horizontal section down to ground level. Unlike in the figure, the glider then moves up a straight track inclined at $5.0^{\circ}$ above the horizontal, where it is gradually brought to rest by friction. The total mass of the glider and its rider is $m=200 \mathrm{~kg}$, the initial compression of the spring is $d=5.00 \mathrm{~m}$, the spring constant is $k=3.20 \times 10^3 \mathrm{~N} / \mathrm{m}$, the initial height is $h=35.0 \mathrm{~m}$, and the coefficient of kinetic friction along the inclined track is $\mu_k=0.800$. Through what distance $L$ does the glider slide along the inclined track until it stops?",
            question="Through what distance does the glider slide along the inclined track until it stops?",
            value=lambda: q125(slope_deg=5.0), exp=0, unit=" m", answer_unit="m",
            target="stopping distance on a 5.0 deg uphill run-out",
            changed=["run-out: level becomes uphill at 5.0 deg",
                     "the normal force falls to mg cos 5.0 deg, and gravity now also decelerates: mg sin 5.0 deg"],
            unchanged=["kinetic energy at the bottom 1.086e5 J (spring 4.00e4 J + mgh 6.86e4 J)", "mu_k = 0.800; m = 200 kg"],
            scene=["spring k = 3.20e3 N/m compressed 5.00 m; frictionless drop of 35.0 m", "run-out rising at 5.0 deg with mu_k = 0.800"],
            evolution=["KE at the bottom 1.086e5 J",
                       "on the incline: (mu cos5 + sin5) m g L = KE, with (0.797 + 0.087) = 0.884",
                       "L = 1.086e5/(1960 x 0.884) = 62.7 m"],
        ),
    ),
    dict(
        problem="126",
        original=lambda: q126(),
        lesion=dict(quantity="vertical drop", find=1.20, replace=2.40, unit="m",
                    answer=lambda: q126(h=2.40), answer_unit="m/s",
                    why="v = sqrt(10gh/7): doubling h gives sqrt(2) = 1.41x, not 2x."),
        variant=dict(
            change="the ball is a thin-walled hollow sphere (I = (2/3)MR^2)",
            problem_text=r"A thin-walled hollow sphere, of mass $M=6.00 \mathrm{~kg}$ and radius $R$, rolls smoothly from rest down a ramp at angle $\theta=30.0^{\circ}$ (Figure). The sphere descends a vertical height $h=1.20 \mathrm{~m}$ to reach the bottom of the ramp. What is its speed at the bottom?",
            question="What is its speed at the bottom?",
            value=lambda: q126(inertia_factor=2 / 3), exp=0, unit=" m/s", answer_unit="m/s",
            target="speed of a hollow sphere after rolling down 1.20 m",
            changed=["solid ball becomes a thin hollow sphere: I = (2/5)MR^2 becomes (2/3)MR^2",
                     "a larger share of the energy goes into rotation"],
            unchanged=["mass 6.00 kg; drop 1.20 m; rolls without slipping from rest; 30.0 deg ramp"],
            scene=["thin hollow sphere, 6.00 kg, rolls from rest", "vertical drop 1.20 m"],
            evolution=["Mgh = (1/2)Mv^2 (1 + 2/3)", "v = sqrt(6gh/5) = 3.76 m/s"],
        ),
    ),
    dict(
        problem="127",
        original=lambda: q127(),
        lesion=dict(quantity="net vertical drop from a to b", find=0.80, replace=0.50, unit="m",
                    answer=lambda: q127(drop=0.50), answer_unit="J",
                    why="W = mg(net drop): only the drop matters, not the 2.0 m path."),
        variant=dict(
            change="the cheese is released from rest at a, and the level track beyond b has friction (mu_k = 0.40)",
            problem_text=r"Figure shows a $2.0 \mathrm{~kg}$ block of slippery cheese that is released from rest at point $a$ and slides along a frictionless track to point $b$. The cheese travels through a total distance of $2.0 \mathrm{~m}$ along the track, and a net vertical distance of $0.80 \mathrm{~m}$. Beyond $b$ the track is level, but there the cheese slides on a rough patch with a coefficient of kinetic friction of $0.40$. How far beyond $b$ does the cheese slide before it stops?",
            question="How far beyond b does the cheese slide before it stops?",
            value=lambda: q127(mu_after_b=0.40), exp=0, unit=" m", answer_unit="m",
            target="sliding distance past b on a rough level patch",
            changed=["released from rest at a; the question follows the cheese beyond b",
                     "the level track past b has mu_k = 0.40"],
            unchanged=["frictionless track from a to b; net drop 0.80 m; path length 2.0 m (irrelevant)"],
            scene=["2.0 kg cheese released from rest at a", "b is 0.80 m below a", "level track past b, mu_k = 0.40"],
            evolution=["at b the kinetic energy is mg(0.80 m) = 15.7 J", "friction mu m g d removes it",
                       "d = 0.80/0.40 = 2.0 m (independent of the mass)"],
        ),
    ),
    dict(
        problem="129",
        original=lambda: q129(),
        lesion=dict(quantity="angle of the push below horizontal", find=30.0, replace=60.0, unit="deg",
                    answer=lambda: q129(theta=60.0), answer_unit="N",
                    why="The block still does not move; static friction matches the horizontal "
                        "component F cos 60 = 6.00 N."),
        variant=dict(
            change="the floor is icy (mu_s = 0.100, mu_k = 0.0800): the push now overcomes static friction",
            problem_text=r"Figure shows a force of magnitude $F=12.0 \mathrm{~N}$ applied to an $8.00 \mathrm{~kg}$ block at a downward angle of $\theta=30.0^{\circ}$. The floor is icy: the coefficient of static friction between block and floor is $\mu_s=0.100$; the coefficient of kinetic friction is $\mu_k=0.0800$. What is the magnitude of the frictional force on the block?",
            question="What is the magnitude of the frictional force on the block?",
            value=lambda: q129(mus=0.100, muk=0.0800), exp=0, unit=" N", answer_unit="N",
            target="friction on the block on an icy floor",
            changed=["mu_s: 0.700 becomes 0.100; mu_k: 0.400 becomes 0.0800",
                     "maximum static friction 8.44 N is now below the 10.4 N push: the block slides",
                     "friction is kinetic: mu_k N"],
            unchanged=["F = 12.0 N at 30.0 deg below horizontal; 8.00 kg; N = 84.4 N"],
            scene=["8.00 kg block; 12.0 N push at 30.0 deg below horizontal", "mu_s = 0.100, mu_k = 0.0800"],
            evolution=["N = 78.4 + 6.0 = 84.4 N", "max static 8.44 N < 10.4 N: the block slides",
                       "kinetic friction 0.0800 x 84.4 = 6.75 N"],
        ),
    ),
    dict(
        problem="134",
        original=lambda: q134(),
        lesion=dict(quantity="initial speed", find=10.0, replace=15.0, unit="m/s",
                    answer=lambda: q134(v0=15.0), answer_unit="m",
                    why="d = v0^2/(2 mu g): (15/10)^2 = 2.25x."),
        variant=dict(
            change="the car slides up a dry 10.0 deg hill instead of along a level road",
            problem_text=r"How far does a car take to slide to a stop from an initial speed of $10.0 \mathrm{~m} / \mathrm{s}$ while sliding up a dry hill inclined at $10.0^{\circ}$, if the coefficient of kinetic friction is $\mu_k=0.60$, which is typical of regular tires on dry pavement? Neglect any effect of the air on the car, assume that the wheels lock up and the tires slide, and extend an $x$ axis in the car's direction of motion.",
            question="How far does the car slide up the hill before stopping?",
            value=lambda: q134(uphill_deg=10.0), exp=0, unit=" m", answer_unit="m",
            target="stopping distance sliding up a 10.0 deg hill",
            changed=["road: level becomes a 10.0 deg uphill slope",
                     "gravity's along-slope part now decelerates the car too; the normal force falls to mg cos 10"],
            unchanged=["v0 = 10.0 m/s; mu_k = 0.60; locked wheels; no air effects"],
            scene=["car sliding up a 10.0 deg slope at 10.0 m/s", "mu_k = 0.60"],
            evolution=["a = g(sin10 + 0.60 cos10) = 7.49 m/s^2", "d = v0^2/(2a) = 6.67 m"],
        ),
    ),
    dict(
        problem="141",
        original=lambda: q141(),
        lesion=dict(quantity="mass of the disk", find=2.5, replace=5.0, unit="kg",
                    answer=lambda: q141(M=5.0), answer_unit="N",
                    why="a = mg/(m + M/2) falls to 3.18 m/s^2 while (1/2)M doubles: T = 7.95 N."),
        variant=dict(
            change="the disk is replaced by a uniform solid sphere of the same mass and radius",
            problem_text=r"A uniform solid sphere, with mass $M=2.5 \mathrm{~kg}$ and radius $R=20 \mathrm{~cm}$, is mounted on a fixed horizontal axle through its center. A block with mass $m=1.2 \mathrm{~kg}$ hangs from a massless cord that is wrapped around the sphere's equator. Find the tension in the cord. The cord does not slip, and there is no friction at the axle.",
            question="What is the tension in the cord?",
            value=lambda: q141(inertia_factor=0.4), exp=0, unit=" N", answer_unit="N",
            target="cord tension with a solid sphere on the axle",
            changed=["disk (I = MR^2/2) becomes a solid sphere (I = 2MR^2/5)",
                     "the effective mass in a = mg/(m + I/R^2) falls from 1.25 to 1.00 kg"],
            unchanged=["M = 2.5 kg; R = 20 cm; block 1.2 kg; frictionless axle; no slipping"],
            scene=["solid sphere 2.5 kg, R = 20 cm, on a fixed axle", "1.2 kg block on a cord around the equator"],
            evolution=["a = mg/(m + 2M/5) = 11.76/2.2 = 5.35 m/s^2", "T = (2/5) M a = 5.35 N"],
        ),
    ),
    dict(
        problem="145",
        original=lambda: q145(),
        lesion=dict(quantity="coefficient of static friction", find=0.75, replace=0.60, unit="none",
                    answer=lambda: q145(mu=0.60), answer_unit="N",
                    why="mu(mg + F_L) = 4908 N needs F_L = 4908/0.60 - 5880 = 2301 N: the small "
                        "surplus over mg grows 3.5x."),
        variant=dict(
            change="the track is banked at 10.0 deg (lift perpendicular to it) and the limiting speed is 35.0 m/s",
            problem_text=r"Figure represents a Grand Prix race car of mass $m=600 \mathrm{~kg}$ as it travels in a circular arc of radius $R=100 \mathrm{~m}$. Unlike in the figure, the track is banked at $10.0^{\circ}$ toward the center of the arc. Because of the shape of the car and the wings on it, the passing air exerts a negative lift $\vec{F}_L$ on the car, directed perpendicular to the track surface, into the track. The coefficient of static friction between the tires and the track is 0.75. If the car is on the verge of sliding out of the turn when its speed is $35.0 \mathrm{~m} / \mathrm{s}$, what is the magnitude of the negative lift $\vec{F}_L$?",
            question="What is the magnitude of the negative lift on the car?",
            value=lambda: q145(bank_deg=10.0, v=35.0), exp=0, unit=" N", answer_unit="N",
            target="negative lift for a car on the verge of sliding at 35.0 m/s on a 10.0 deg banked track",
            changed=["track: flat becomes banked at 10.0 deg",
                     "the normal force now supplies part of the centripetal force; friction acts along the slope",
                     "limiting speed: 28.6 becomes 35.0 m/s (at 28.6 m/s the 10 deg bank alone holds the car)"],
            unchanged=["600 kg; R = 100 m; mu_s = 0.75; on the verge of sliding outward"],
            scene=["car 600 kg at 35.0 m/s on a curve of radius 100 m banked at 10.0 deg", "mu_s = 0.75; lift perpendicular into the track"],
            evolution=["horizontal: (N - F_L) sin10 + mu N cos10 = m v^2/R = 7350 N",
                       "vertical: (N - F_L) cos10 - mu N sin10 = m g = 5880 N",
                       "solving the pair: N = 8290 N, F_L = 1223 N"],
            notes="On a 10 deg bank at the original 28.6 m/s the required lift is negative (bank and friction alone hold the car), so the limiting speed was raised to 35.0 m/s.",
        ),
    ),
    dict(
        problem="146",
        original=lambda: q146(),
        lesion=dict(quantity="spring constant", find=750, replace=300, unit="N/m",
                    answer=lambda: q146(k=300.0), answer_unit="m",
                    why="d = v sqrt(m/k): sqrt(750/300) = 1.58x."),
        variant=dict(
            change="the counter has friction (mu_k = 0.20) that acts while the spring is compressed",
            problem_text=r"In Figure, a cumin canister of mass $m=0.40 \mathrm{~kg}$ slides across a horizontal counter with speed $v=0.50 \mathrm{~m} / \mathrm{s}$. It then runs into and compresses a spring of spring constant $k=750 \mathrm{~N} / \mathrm{m}$. Unlike in the original, the counter is not frictionless near the spring: while the spring is being compressed, the coefficient of kinetic friction between canister and counter is $0.20$. When the canister is momentarily stopped by the spring, by what distance $d$ is the spring compressed?",
            question="By what distance is the spring compressed when the canister stops?",
            value=lambda: q146(mu=0.20), exp=-2, unit=r" $10^{-2}$ m", answer_unit="m",
            target="spring compression with friction during the compression",
            changed=["friction mu_k = 0.20 during compression", "energy: (1/2)mv^2 = (1/2)kd^2 + mu m g d"],
            unchanged=["0.40 kg at 0.50 m/s; k = 750 N/m"],
            scene=["0.40 kg canister at 0.50 m/s hits a 750 N/m spring", "mu_k = 0.20 during the compression"],
            evolution=["0.050 J = 375 d^2 + 0.784 d", "d = 1.05e-2 m"],
        ),
    ),
]

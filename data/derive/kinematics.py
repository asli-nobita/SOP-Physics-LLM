"""Batch 4: kinematics, projectiles, relative velocity, Coriolis deflection, and charged particles
moving in uniform fields.

Each item's `original()` must reproduce the SciBench answer key; build.py checks that before it
writes the lesion and variant answers derived from the same solver. See METHODS_LOG.md step 21.
"""
from __future__ import annotations

import itertools
import math

from coulomb import E
from gauss import EPS0, ME

G = 9.8
OMEGA = 7.292e-5          # Earth's rotation, rad/s
MP = 1.6726e-27
M_ALPHA = 6.6447e-27


def quad_pos(a, b, c):
    """Positive root of a t^2 + b t + c = 0."""
    return (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)


# fund 3.01: best of three moves -------------------------------------------------------------
def q301(c=(-1.0, 0.0), c_len=None):
    a = (2.0, 0.0)
    b = (2.0 * math.cos(math.radians(30)), 2.0 * math.sin(math.radians(30)))
    if c_len is not None:
        c = (-c_len, 0.0)
    best = 0.0
    for sb, sc in itertools.product((1, -1), (1, -1)):
        x = a[0] + sb * b[0] + sc * c[0]
        y = a[1] + sb * b[1] + sc * c[1]
        best = max(best, math.hypot(x, y))
    return best


# fund 4.06: horizontal turn; velocity (400, 500) m/s turned by an angle in t -----------------------
def q406(t=24.0, turn_deg=180.0):
    v = math.hypot(400.0, 500.0)
    period = t * 360.0 / turn_deg
    return 2 * math.pi * v / period


# class 2.6 / 2.6 B: hay bales from a plane ---------------------------------------------------
def q26(h=80.0, v_kmh=160.0, dive_deg=0.0, margin=30.0):
    v = v_kmh / 3.6
    vx, vy = v * math.cos(math.radians(dive_deg)), v * math.sin(math.radians(dive_deg))
    t = quad_pos(G / 2, vy, -h)
    return vx * t + margin


def q26b(v_kmh=160.0, headwind_kmh=0.0, margin=30.0):
    return margin / ((v_kmh - headwind_kmh) / 3.6)


# class 2.4: juggling -------------------------------------------------------------------------
def q24(cycle=0.9, balls=4):
    flight = (balls - 1) * cycle
    return G * flight / 2


# class 2.30: balloon and the sound of the splash ------------------------------------------------
def q230(total=4.021, v0_down=0.0, c=331.0):
    def f(t):
        h = v0_down * t + G * t * t / 2
        return t + h / c - total
    lo, hi = 0.0, total
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    t = (lo + hi) / 2
    return v0_down * t + G * t * t / 2


# class 2.54 B: potato with linear drag -------------------------------------------------------
def q254b(v0=120.0, k=0.01, angle_deg=90.0):
    vy = v0 * math.sin(math.radians(angle_deg))
    return vy / k - G / k ** 2 * math.log(1 + k * vy / G)


# class 10.18 and 10.22: Coriolis deflections (first order in omega) --------------------------
def q1018(alpha=37.0, v0=800.0, lat=-50.0, heading="south"):
    """East-west miss (m) of a shell fired north or south; positive = east."""
    a, lam = math.radians(alpha), math.radians(lat)
    T = 2 * v0 * math.sin(a) / G
    vh = v0 * math.cos(a)
    vN = -vh if heading == "south" else vh
    # a_east = -2 (omega_N v_up - omega_up v_N); integrate twice over the flight
    om_n, om_u = OMEGA * math.cos(lam), OMEGA * math.sin(lam)
    int_vup = v0 * math.sin(a) * T ** 2 / 2 - G * T ** 3 / 6      # double integral of v_up
    return -2 * (om_n * int_vup - om_u * vN * T ** 2 / 2)


def q1022(h=27.0, lat=42.0, v0_up=None):
    """East deflection (mm) of a body dropped from h, or (v0_up) thrown up and caught (west, -)."""
    lam = math.radians(lat)
    if v0_up is None:
        t = math.sqrt(2 * h / G)
        return OMEGA * G * t ** 3 * math.cos(lam) / 3 * 1e3
    return -4 * OMEGA * math.cos(lam) * v0_up ** 3 / (3 * G ** 2) * 1e3


# fund 23.41: electron stopped by a charged plate -------------------------------------------
def q2341(K=1.60e-17, sigma=2.0e-6, conductor=True):
    field = sigma / EPS0 if conductor else sigma / (2 * EPS0)
    return K / (E * field) * 1e3          # mm


# fund 22.55: electron between plates -----------------------------------------------------------
def q2255(d=0.020, t=1.5e-8, travel=None):
    a = 2 * d / t ** 2
    s = d if travel is None else travel
    return math.sqrt(2 * a * s)


# image 115: electron and a positive particle released from opposite plates -------------------------
def q115(d=5.0e-2, partner="proton"):
    m, q = (MP, 1) if partner == "proton" else (M_ALPHA, 2)
    a_partner, a_e = q / m, 1 / ME             # accelerations per unit eE
    return d * a_partner / (a_partner + a_e) * 1e6     # um from the positive plate


# image 133: plane, wind, ground track ---------------------------------------------------------
def q133(v_air=215.0, v_wind=65.0, wind_deg_from_north=20.0, track="east"):
    w = math.radians(wind_deg_from_north)
    wE, wN = v_wind * math.sin(w), v_wind * math.cos(w)
    if track == "east":
        th = math.asin(wN / v_air)                 # heading south of east cancels the wind's north part
        return v_air * math.cos(th) + wE
    th = math.asin(wE / v_air)                     # heading west of north cancels the wind's east part
    return v_air * math.cos(th) + wN


# image 140: water-slide launch ---------------------------------------------------------------
def q140(D=20.0, t=2.50, theta=40.0, drop=None):
    vx = D / t
    if drop is None:
        return vx / math.cos(math.radians(theta))
    vy = (-drop + G * t * t / 2) / t
    return math.hypot(vx, vy)


# image 149: rescue capsule, line-of-sight angle from the vertical -----------------------------------
def q149(h=500.0, v=55.0, eject_back=0.0):
    t = math.sqrt(2 * h / G)
    return math.degrees(math.atan((v - eject_back) * t / h))


ITEMS = [
    dict(
        problem="fund:3.01",
        original=lambda: q301(),
        lesion=dict(quantity="length of move c", find=1.0, replace=3.0, unit="km",
                    answer=lambda: q301(c_len=3.0), answer_unit="km",
                    why="-c now adds 3.0 km east: (6.73, 1.00) km, 6.81 km."),
        variant=dict(
            change="move c points due north instead of due west",
            problem_text=r"In an orienteering class, you have the goal of moving as far (straight-line distance) from base camp as possible by making three straight-line moves. You may use the following displacements in any order: (a) $\vec{a}, 2.0 \mathrm{~km}$ due east (directly toward the east); (b) $\vec{b}, 2.0 \mathrm{~km} 30^{\circ}$ north of east (at an angle of $30^{\circ}$ toward the north from due east); (c) $\vec{c}, 1.0 \mathrm{~km}$ due north. Alternatively, you may substitute either $-\vec{b}$ for $\vec{b}$ or $-\vec{c}$ for $\vec{c}$. What is the greatest distance you can be from base camp at the end of the third displacement? (We are not concerned about the direction.)",
            question="What is the greatest distance you can be from base camp at the end of the third displacement?",
            value=lambda: q301(c=(0.0, 1.0)), exp=0, unit="km", answer_unit="km",
            target="greatest distance from camp with move c due north",
            changed=["move c: 1.0 km due west becomes 1.0 km due north",
                     "c and -c no longer change the east component; they add or remove 1.0 km north"],
            unchanged=["a: 2.0 km east; b: 2.0 km at 30 deg north of east; -b allowed", "each move used once; order free"],
            scene=["a = (2.0, 0) km; b = (1.73, 1.00) km or -b; c = (0, 1.0) km or -c"],
            evolution=["candidates: a + b + c = (3.73, 2.00); a + b - c = (3.73, 0); with -b the east total drops to 0.27",
                       "best is a + b + c: sqrt(3.73^2 + 2.00^2) = 4.23 km"],
        ),
    ),
    dict(
        problem="fund:4.06",
        original=lambda: q406(),
        lesion=dict(quantity="duration of the turn", find=24.0, replace=36.0, unit="s",
                    answer=lambda: q406(t=36.0), answer_unit="m/s^2",
                    why="Still half a circle, now in 36.0 s: period 72 s, a = 2 pi v/T = 55.9 m/s^2. "
                        "Proportional (2/3), so weaker than a nonlinear lesion; no other given exists."),
        variant=dict(
            change="the aircraft turns through a quarter circle: it leaves with velocity (-500 i + 400 j) m/s",
            problem_text=r"\"Top gun\" pilots have long worried about taking a turn too tightly. As a pilot's body undergoes centripetal acceleration, with the head toward the center of curvature, the blood pressure in the brain decreases, leading to loss of brain function. What is the magnitude of the acceleration of a pilot whose aircraft enters a horizontal circular turn with a velocity of $\vec{v}_i=(400 \hat{\mathrm{i}}+500 \hat{\mathrm{j}}) \mathrm{m} / \mathrm{s}$, turns steadily to the left (counterclockwise, seen from above), and $24.0 \mathrm{~s}$ later leaves the turn with a velocity of $\vec{v}_f=(-500 \hat{\mathrm{i}}+400 \hat{\mathrm{j}}) \mathrm{m} / \mathrm{s}$?",
            question="What is the magnitude of the pilot's acceleration?",
            value=lambda: q406(turn_deg=90.0), exp=0, unit=r" $\mathrm{m} / \mathrm{s}^2$", answer_unit="m/s^2",
            target="centripetal acceleration for a quarter turn in 24.0 s",
            changed=["exit velocity: reversed becomes rotated 90 deg counterclockwise",
                     "the turn is a quarter circle, so the period is 4 x 24.0 = 96 s (was 48 s)"],
            unchanged=["speed 640 m/s, constant", "entry velocity (400, 500) m/s; 24.0 s in the turn"],
            scene=["horizontal circle at constant speed", "v_i = (400, 500) m/s; v_f = (-500, 400) m/s after 24.0 s, turning left"],
            evolution=["v_f is v_i rotated by +90 deg: a quarter circle", "period 96 s",
                       "a = 2 pi v/T = 2 pi (640)/96 = 41.9 m/s^2"],
        ),
    ),
    dict(
        problem="class:Problem 2.6",
        original=lambda: q26(),
        lesion=dict(quantity="drop height", find=80, replace=45, unit="m",
                    answer=lambda: q26(h=45.0), answer_unit="m",
                    why="Fall time sqrt(2h/g) drops to 3.03 s: 135 m of travel plus 30 m."),
        variant=dict(
            change="the plane is in a 10 deg dive when the bales are pushed out",
            problem_text=r"In the blizzard of ' 88 , a rancher was forced to drop hay bales from an airplane to feed her cattle. The plane flew at $160 \mathrm{~km} / \mathrm{hr}$ and, at the moment of release, was in a shallow dive at $10^{\circ}$ below the horizontal, $80 \mathrm{~m}$ above the flat range. She wanted the bales of hay to land $30 \mathrm{~m}$ behind the cattle so as to not hit them. How far behind the cattle (horizontally) should she push the bales out of the airplane? Ignore air resistance.",
            question="How far behind the cattle, horizontally, should she push the bales out of the airplane?",
            value=lambda: q26(dive_deg=10.0), exp=0, unit=r"$\mathrm{~m}$ ", answer_unit="m",
            target="horizontal release distance when the plane is diving at 10 deg",
            changed=["release velocity tilted 10 deg below horizontal: 43.8 m/s forward, 7.72 m/s down",
                     "fall time shortens from 4.04 s to 3.33 s"],
            unchanged=["160 km/h; 80 m above flat ground; land 30 m short of the cattle"],
            scene=["bale leaves at 44.4 m/s, 10 deg below horizontal, 80 m up", "landing 30 m before the cattle"],
            evolution=["80 = 7.72 t + 4.9 t^2 gives t = 3.33 s", "horizontal travel 43.8 x 3.33 = 146 m",
                       "release 146 + 30 = 176 m before the cattle"],
        ),
    ),
    dict(
        problem="class:2.6 B.",
        original=lambda: q26b(),
        lesion=dict(quantity="speed of the plane", find=160, replace=120, unit="km/h",
                    answer=lambda: q26b(v_kmh=120.0), answer_unit="s",
                    why="The tolerated shift stays 30 m; at 33.3 m/s it takes 0.90 s."),
        variant=dict(
            change="160 km/h is the airspeed; a 30 km/h headwind cuts the ground speed to 130 km/h",
            problem_text=r"In the blizzard of ' 88 , a rancher was forced to drop hay bales from an airplane to feed her cattle. The plane flew horizontally with an airspeed of $160 \mathrm{~km} / \mathrm{hr}$ into a steady $30 \mathrm{~km} / \mathrm{hr}$ headwind, and dropped the bales from a height of $80 \mathrm{~m}$ above the flat range. She planned for the bales to land $30 \mathrm{~m}$ behind the cattle. To not hit the cattle, what is the largest time error she could make while pushing the bales out of the airplane? Ignore air resistance on the bales.",
            question="What is the largest time error she could make while pushing the bales out?",
            value=lambda: q26b(headwind_kmh=30.0), exp=0, unit="seconds ", answer_unit="s",
            target="largest release-time error with a 30 km/h headwind",
            changed=["ground speed: 160 km/h becomes 130 km/h (36.1 m/s)",
                     "a late release now shifts the landing point by 36.1 m per second"],
            unchanged=["80 m drop; planned landing 30 m short of the cattle"],
            scene=["airspeed 160 km/h into a 30 km/h headwind; 80 m up", "planned landing 30 m before the cattle"],
            evolution=["the release point moves at the ground speed, 36.1 m/s", "dt < 30/36.1 = 0.83 s"],
        ),
    ),
    dict(
        problem="class:Problem 2.4",
        original=lambda: q24(),
        lesion=dict(quantity="handling time per ball", find=0.9, replace=0.6, unit="s",
                    answer=lambda: q24(cycle=0.6), answer_unit="m/s",
                    why="Flight time 3 x 0.6 = 1.8 s; v = g t/2 = 8.82 m/s."),
        variant=dict(
            change="the clown juggles five balls",
            problem_text=r"A clown is juggling five balls simultaneously. Students use a video tape to determine that it takes the clown $0.9 \mathrm{~s}$ to cycle each ball through his hands (including catching, transferring, and throwing) and to be ready to catch the next ball. What is the minimum vertical speed the clown must throw up each ball?",
            question="What is the minimum vertical speed the clown must throw up each ball?",
            value=lambda: q24(balls=5), exp=0, unit=r"$\mathrm{~m} \cdot \mathrm{s}^{-1}$ ", answer_unit="m/s",
            target="launch speed when juggling five balls",
            changed=["balls: four becomes five", "while one ball flies, four others are handled: flight time 3.6 s"],
            unchanged=["0.9 s handling time per ball", "vertical throws, caught at the throwing height"],
            scene=["five balls; 0.9 s handling per ball; vertical throws"],
            evolution=["flight time (5 - 1) x 0.9 = 3.6 s", "v = g x 1.8 s = 17.6 m/s"],
        ),
    ),
    dict(
        problem="class:Problem 2.30",
        original=lambda: q230(),
        lesion=dict(quantity="time until the splash is heard", find=4.021, replace=3.000, unit="s",
                    answer=lambda: q230(total=3.000), answer_unit="m",
                    why="t_fall + h/331 = 3.000 s must be solved again: t_fall = 2.88 s, h = 40.6 m."),
        variant=dict(
            change="the balloon is thrown straight down at 5.0 m/s instead of dropped",
            problem_text=r"A student throws a water-filled balloon straight down at $5.0 \mathrm{~m} / \mathrm{s}$ from the roof of the tallest building in town trying to hit her roommate on the ground (who is too quick). The first student ducks back but hears the water splash $4.021 \mathrm{~s}$ after throwing the balloon. If the speed of sound is $331 \mathrm{~m} / \mathrm{s}$, find the height of the building, neglecting air resistance.",
            question="What is the height of the building?",
            value=lambda: q230(v0_down=5.0), exp=0, unit=r"$\mathrm{~m}$ ", answer_unit="m",
            target="building height when the balloon is thrown down at 5.0 m/s",
            changed=["initial velocity: 0 becomes 5.0 m/s downward", "h = 5.0 t + 4.9 t^2 during the fall"],
            unchanged=["splash heard 4.021 s after release; sound at 331 m/s"],
            scene=["balloon thrown down at 5.0 m/s from the roof", "splash heard after 4.021 s; sound 331 m/s"],
            evolution=["t_fall + (5.0 t_fall + 4.9 t_fall^2)/331 = 4.021 s", "t_fall = 3.76 s",
                       "h = 87.9 m"],
        ),
    ),
    dict(
        problem="class:2.54 B.",
        original=lambda: q254b(),
        lesion=dict(quantity="drag constant k", find=0.01, replace=0.05, unit="1/s",
                    answer=lambda: q254b(k=0.05), answer_unit="m",
                    why="h = v0/k - (g/k^2) ln(1 + k v0/g) with k five times larger: 528 m."),
        variant=dict(
            change="the potato is fired at 60 deg above the horizontal instead of straight up",
            problem_text=r"A potato of mass 0.5 kg moves under Earth's gravity with an air resistive force of -$kmv$. The terminal velocity of the potato when released from rest is $v = 1000$ m/s, with $k=0.01s^{-1}$. Find the maximum height of the potato if it has the same value of k, but it is shot with a student-made potato gun at $60^{\circ}$ above the horizontal with an initial speed of $120$ m/s.",
            question="What is the maximum height of the potato?",
            value=lambda: q254b(angle_deg=60.0), exp=0, unit="$m$ ", answer_unit="m",
            target="maximum height with linear drag, launched at 60 deg",
            changed=["launch: straight up becomes 60 deg above horizontal",
                     "with linear drag the vertical motion decouples: only v0y = 103.9 m/s matters for the height"],
            unchanged=["linear drag -kmv, k = 0.01 1/s; gravity 9.8 m/s^2; speed 120 m/s"],
            scene=["0.5 kg potato fired at 120 m/s, 60 deg above horizontal", "drag -kmv with k = 0.01 1/s"],
            evolution=["the drag is linear, so x and y equations are independent",
                       "h = v0y/k - (g/k^2) ln(1 + k v0y/g) with v0y = 103.9 m/s", "h = 515 m"],
        ),
    ),
    dict(
        problem="class:Problem 10.18",
        original=lambda: q1018(),
        lesion=dict(quantity="elevation angle", find=37, replace=20, unit="deg",
                    answer=lambda: q1018(alpha=20.0), answer_unit="m",
                    why="Flight time drops to 55.8 s and the mix of horizontal and vertical "
                        "Coriolis terms changes: 118 m east."),
        variant=dict(
            change="the shell is fired due north instead of due south",
            problem_text=r"A British warship fires a projectile due north near the Falkland Islands during World War I at latitude $50^{\circ} \mathrm{S}$. If the shells are fired at $37^{\circ}$ elevation with a speed of $800 \mathrm{~m} / \mathrm{s}$, by how much do the shells miss their target?",
            question="By how much do the shells miss their target?",
            value=lambda: abs(q1018(heading="north")), exp=0, unit=r" $\mathrm{~m}$", answer_unit="m",
            target="Coriolis miss distance for a shell fired due north at 50 deg S",
            changed=["heading: south becomes north",
                     "the horizontal-velocity term now deflects west, and the vertical-velocity term adds to it instead of opposing it",
                     "the miss is about 417 m west (was about 260-272 m east)"],
            unchanged=["latitude 50 deg S; 800 m/s at 37 deg elevation; air resistance ignored"],
            scene=["shell fired due north from 50 deg S", "800 m/s at 37 deg; Coriolis included"],
            evolution=["flight time 98 s", "a_east = -2(omega cos(lat) v_up - omega sin(lat) v_north), sin(lat) < 0",
                       "both terms point west for a northward shot", "miss about 417 m west"],
            notes="Computed with the same first-order Coriolis integration that gives 272 m for the original (key 260 m, within tolerance).",
        ),
    ),
    dict(
        problem="class:Problem 10.22",
        original=lambda: q1022(),
        lesion=dict(quantity="drop height", find=27, replace=60, unit="m",
                    answer=lambda: q1022(h=60.0), answer_unit="mm",
                    why="d = (1/3) omega g t^3 cos(lat) with t = sqrt(2h/g): d grows as h^(3/2)."),
        variant=dict(
            change="the lead is thrown straight up at 23 m/s and falls back to the launch height",
            problem_text=r"Shot towers were popular in the eighteenth and nineteenth centuries for dropping melted lead down tall towers to form spheres for bullets. Suppose instead that, at the base of a tower at latitude $42^{\circ} \mathrm{N}$, a lead ball is thrown straight up with a speed of $23 \mathrm{~m} / \mathrm{s}$ and falls back to the height from which it was thrown. How far from the launch point does it land? Neglect air resistance.",
            question="How far from the launch point does the lead ball land?",
            value=lambda: abs(q1022(v0_up=23.0)), exp=0, unit=r" $\mathrm{~mm}$", answer_unit="mm",
            target="Coriolis displacement of a ball thrown up at 23 m/s and caught at the launch height",
            changed=["motion: dropped from rest becomes thrown up and falling back",
                     "on the way up the deflection is west, and it is not undone on the way down",
                     "net displacement: 4 omega cos(lat) v0^3/(3 g^2) to the west"],
            unchanged=["latitude 42 deg N", "first-order Coriolis effect, no air resistance"],
            scene=["ball thrown vertically up at 23 m/s at 42 deg N", "it lands at the launch height"],
            evolution=["flight time 2 v0/g = 4.69 s", "westward drift accumulates on both legs",
                       "d = 4 omega cos42 (23)^3/(3 g^2) = 9.15 mm west"],
        ),
    ),
    dict(
        problem="fund:Question 23.41",
        original=lambda: q2341(),
        lesion=dict(quantity="initial kinetic energy", find=1.60e-17, replace=4.00e-17, unit="J",
                    answer=lambda: q2341(K=4.00e-17), answer_unit="mm",
                    why="d = K/(eE): 2.5x the energy needs 2.5x the distance (proportional)."),
        variant=dict(
            change="the plate is a large nonconducting sheet, so its field is sigma/(2 eps0)",
            problem_text=r"An electron is shot directly toward the center of a large nonconducting sheet that has a uniform surface charge density of $-2.0 \times 10^{-6} \mathrm{C} / \mathrm{m}^2$. If the initial kinetic energy of the electron is $1.60 \times 10^{-17} \mathrm{~J}$ and if the electron is to stop (due to electrostatic repulsion from the sheet) just as it reaches the sheet, how far from the sheet must the launch point be?",
            question="How far from the sheet must the launch point be?",
            value=lambda: q2341(conductor=False), exp=0, unit=r"$\mathrm{~mm}$ ", answer_unit="mm",
            target="launch distance for an electron stopped by a charged nonconducting sheet",
            changed=["conducting plate becomes a nonconducting sheet",
                     "field: sigma/eps0 becomes sigma/(2 eps0) = 1.13e5 N/C",
                     "the same kinetic energy needs twice the distance"],
            unchanged=["sigma = -2.0e-6 C/m^2; K = 1.60e-17 J; the electron just stops at the surface"],
            scene=["large nonconducting sheet, sigma = -2.0e-6 C/m^2", "electron with K = 1.60e-17 J heading straight at it"],
            evolution=["E = sigma/(2 eps0) = 1.13e5 N/C, uniform", "force eE = 1.81e-14 N against the motion",
                       "d = K/(eE) = 0.885 mm"],
        ),
    ),
    dict(
        problem="fund:Question 22.55",
        original=lambda: q2255(),
        lesion=dict(quantity="transit time", find=1.5e-8, replace=2.5e-8, unit="s",
                    answer=lambda: q2255(t=2.5e-8), answer_unit="m/s",
                    why="v = 2d/t: same 2.0 cm in a longer time (proportional, 0.6x)."),
        variant=dict(
            change="a second electron is released from rest midway between the plates",
            problem_text=r"A uniform electric field exists in a region between two oppositely charged plates. An electron is released from rest at the surface of the negatively charged plate and strikes the surface of the opposite plate, $2.0 \mathrm{~cm}$ away, in a time $1.5 \times 10^{-8} \mathrm{~s}$. A second electron is then released from rest midway between the plates. What is the speed of the second electron as it strikes the positive plate?",
            question="What is the speed of the second electron as it strikes the positive plate?",
            value=lambda: q2255(travel=0.010), exp=6, unit=r" $10^6 \mathrm{~m} / \mathrm{s}$", answer_unit="m/s",
            target="impact speed of an electron released midway between the plates",
            changed=["start: the negative plate becomes the midpoint", "travel distance 2.0 cm becomes 1.0 cm"],
            unchanged=["the field (acceleration 1.78e14 m/s^2) found from the first electron's 2.0 cm in 1.5e-8 s"],
            scene=["plates 2.0 cm apart; first electron crosses in 1.5e-8 s from rest", "second electron starts from rest at 1.0 cm"],
            evolution=["a = 2d/t^2 = 1.78e14 m/s^2", "v^2 = 2 a (0.010 m)", "v = 1.89e6 m/s"],
        ),
    ),
    dict(
        problem="115",
        original=lambda: q115(),
        lesion=dict(quantity="plate separation", find=5.0, replace=8.0, unit="cm",
                    answer=lambda: q115(d=8.0e-2), answer_unit="um",
                    why="The meeting point divides the gap in the fixed ratio m_e : m_p, so it scales "
                        "with the gap (proportional, 1.6x); the only given."),
        variant=dict(
            change="an alpha particle (charge +2e, mass 6.64e-27 kg) is released from the positive plate instead of a proton",
            problem_text=r"Two large parallel copper plates are $5.0 \mathrm{~cm}$ apart and have a uniform electric field between them as depicted in Fig. 22-60. An electron is released from the negative plate at the same time that an alpha particle (charge $+2e$, mass $6.64 \times 10^{-27} \mathrm{~kg}$) is released from the positive plate. Neglect the force of the particles on each other and find their distance from the positive plate when they pass each other.",
            question="How far from the positive plate are they when they pass each other?",
            value=lambda: q115(partner="alpha"), exp=0, unit=r"$\mu \mathrm{m}$ ", answer_unit="um",
            target="meeting point of an electron and an alpha particle released from opposite plates",
            changed=["proton becomes an alpha particle: twice the charge, about four times the mass",
                     "its acceleration is 2eE/m_alpha, half a proton's"],
            unchanged=["plates 5.0 cm apart; uniform field; both released from rest at the same moment"],
            scene=["plates 5.0 cm apart", "electron from the negative plate, alpha (+2e, 6.64e-27 kg) from the positive plate"],
            evolution=["distances covered are in the ratio of accelerations: 2/m_alpha : 1/m_e",
                       "alpha's share: 2 m_e/(2 m_e + m_alpha) = 2.74e-4",
                       "13.7 um from the positive plate"],
        ),
    ),
    dict(
        problem="133",
        original=lambda: q133(),
        lesion=dict(quantity="wind direction, degrees east of north", find=20.0, replace=60.0, unit="deg",
                    answer=lambda: q133(wind_deg_from_north=60.0), answer_unit="km/h",
                    why="The wind's north part (32.5 km/h) needs a smaller crab angle and its east part "
                        "(56.3 km/h) adds more: 269 km/h."),
        variant=dict(
            change="the plane's ground track is due north; the pilot heads west of north",
            problem_text=r"In Fig. 4-20a, a plane moves while the pilot points the plane into a steady wind that blows to the northeast. Unlike in the figure, the plane moves due north, so the pilot points the plane somewhat west of north. The plane has velocity $\vec{v}_{P W}$ relative to the wind, with an airspeed (speed relative to the wind) of $215 \mathrm{~km} / \mathrm{h}$. The wind has velocity $\vec{v}_{W G}$ relative to the ground with speed $65.0 \mathrm{~km} / \mathrm{h}$, directed $20.0^{\circ}$ east of north. What is the magnitude of the velocity $\vec{v}_{P G}$ of the plane relative to the ground?",
            question="What is the magnitude of the plane's velocity relative to the ground?",
            value=lambda: q133(track="north"), exp=0, unit="km/h", answer_unit="km/h",
            target="ground speed when the ground track is due north",
            changed=["ground track: due east becomes due north",
                     "now the wind's east part (22.2 km/h) must be cancelled; its north part (61.1 km/h) adds"],
            unchanged=["airspeed 215 km/h; wind 65.0 km/h at 20.0 deg east of north", "v_PG = v_PW + v_WG"],
            scene=["airspeed 215 km/h, heading west of north", "wind 65.0 km/h at 20.0 deg east of north", "ground velocity due north"],
            evolution=["east parts cancel: 215 sin(theta) = 65.0 sin 20 deg, theta = 5.93 deg west of north",
                       "north: 215 cos 5.93 deg + 65.0 cos 20 deg = 275 km/h"],
        ),
    ),
    dict(
        problem="140",
        original=lambda: q140(),
        lesion=dict(quantity="launch angle", find=40.0, replace=60.0, unit="deg",
                    answer=lambda: q140(theta=60.0), answer_unit="m/s",
                    why="Horizontal speed is still 8.00 m/s; v0 = 8.00/cos 60 = 16.0 m/s."),
        variant=dict(
            change="the launch angle is not given; instead the pool is 10.0 m below the launch point",
            problem_text=r"One of the most dramatic videos on the web (but entirely fictitious) supposedly shows a man sliding along a long water slide and then being launched into the air to land in a water pool. Let's attach some reasonable numbers to such a flight. The figure indicates the launch and landing sites and includes a superimposed coordinate system with its origin conveniently located at the launch site. From the video we take the horizontal flight distance as $D=20.0 \mathrm{~m}$ and the flight time as $t=2.50 \mathrm{~s}$; the launch angle cannot be read, but the landing point in the pool is $10.0 \mathrm{~m}$ below the launch point. Find the magnitude of the velocity at launch.",
            question="What is the magnitude of the velocity at launch?",
            value=lambda: q140(drop=10.0), exp=0, unit=" m/s", answer_unit="m/s",
            target="launch speed from the flight distance, time and a 10.0 m drop",
            changed=["the launch angle is no longer given", "the landing point is given as 10.0 m below the launch",
                     "the vertical launch speed comes from the drop, not from the angle"],
            unchanged=["D = 20.0 m; flight time 2.50 s; no air resistance"],
            scene=["launch from the origin; landing 20.0 m away horizontally, 10.0 m lower, after 2.50 s"],
            evolution=["vx = 20.0/2.50 = 8.00 m/s", "-10.0 = vy (2.50) - 4.9 (2.50)^2, vy = 8.25 m/s",
                       "v0 = sqrt(8.00^2 + 8.25^2) = 11.5 m/s"],
        ),
    ),
    dict(
        problem="149",
        original=lambda: q149(),
        lesion=dict(quantity="height of the plane", find=500, replace=200, unit="m",
                    answer=lambda: q149(h=200.0), answer_unit="deg",
                    why="Fall time 6.39 s, horizontal travel 351 m: tan(phi) = 351/200, phi = 60.4 deg."),
        variant=dict(
            change="the capsule is ejected backward at 20.0 m/s relative to the plane",
            problem_text=r"In Figure, a rescue plane flies at $198 \mathrm{~km} / \mathrm{h}(=55.0 \mathrm{~m} / \mathrm{s})$ and constant height $h=500 \mathrm{~m}$ toward a point directly over a victim, where a rescue capsule is to land. The capsule is released by ejecting it horizontally backward, toward the plane's tail, with a speed of $20.0 \mathrm{~m} / \mathrm{s}$ relative to the plane. What should be the angle $\phi$ of the pilot's line of sight to the victim when the capsule release is made?",
            question="What should be the angle phi of the pilot's line of sight to the victim at release?",
            value=lambda: q149(eject_back=20.0), exp=0, unit=r" $^{\circ}$", answer_unit="deg",
            target="line-of-sight angle when the capsule is ejected backward at 20.0 m/s",
            changed=["capsule's horizontal speed relative to the ground: 55.0 becomes 35.0 m/s",
                     "horizontal travel during the fall: 556 m becomes 354 m"],
            unchanged=["plane at 55.0 m/s, 500 m up", "fall time 10.1 s", "phi measured from the vertical (figure)"],
            scene=["plane at 55.0 m/s, 500 m up", "capsule ejected backward at 20.0 m/s relative to the plane"],
            evolution=["capsule ground speed 35.0 m/s", "fall time sqrt(2h/g) = 10.1 s, travel 354 m",
                       "tan(phi) = 354/500, phi = 35.3 deg"],
        ),
    ),
]

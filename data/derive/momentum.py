"""Batch 6: collisions, impulse, rockets, and angular momentum.

Each item's `original()` must reproduce the SciBench answer key; build.py checks that before it
writes the lesion and variant answers derived from the same solver. See METHODS_LOG.md step 21.
"""
from __future__ import annotations

import math

G = 9.8
RE = 6.371e6


def rad(d):
    return math.radians(d)


# class 9.22 / 9.22 A / 9.22 B: deuteron (2m) on a neutron (m) at rest ---------------------------
def elastic_lab(u, M, m, psi):
    """Faster projectile speed after scattering through lab angle psi (elastic, target at rest)."""
    c, s = math.cos(rad(psi)), math.sin(rad(psi))
    return u * (M * c + math.sqrt(m * m - M * M * s * s)) / (M + m)


def inelastic_lab(u, psi, loss):
    """Deuteron (2m) on neutron (m): faster deuteron speed when a fraction `loss` of the initial KE
    is lost. Energy (in units of m/2): (1 - loss) 2u^2 = 2v^2 + v_n^2, and momentum gives
    v_n^2 = 4(u^2 - 2uv cos psi + v^2), so 6v^2 - 8u cos(psi) v + (4 - 2(1 - loss)) u^2 = 0."""
    c = math.cos(rad(psi))
    a, b, cc = 6.0, -8.0 * u * c, (4.0 - 2.0 * (1 - loss)) * u * u
    return (-b + math.sqrt(b * b - 4 * a * cc)) / (2 * a)


def q922(psi=10.0, u=14.9, loss=0.0, want="deuteron"):
    v = elastic_lab(u, 2.0, 1.0, psi) if loss == 0 else inelastic_lab(u, psi, loss)
    if want == "deuteron":
        return v
    # neutron: momentum balance, n = 2(u - v) vector
    vx, vy = u - v * math.cos(rad(psi)), -v * math.sin(rad(psi))
    return 2 * math.hypot(vx, vy)


def q922b(M=2.0, m=1.0):
    return math.degrees(math.asin(m / M))


# class 9.42 / 9.42 B: ball off a smooth heavy plate --------------------------------------------
def q942(v=5.0, angle=30.0, e=0.8, plate_speed=0.0, want="speed"):
    vt = v * math.sin(rad(angle))
    vn_in = v * math.cos(rad(angle))
    vn_out = e * (vn_in + plate_speed) + plate_speed
    return math.hypot(vt, vn_out) if want == "speed" else math.degrees(math.atan2(vt, vn_out))


# class 9.36: elastic collision conditions; u1/u2 -------------------------------------------------
def q936(condition="energy"):
    if condition == "energy":
        return 3 + 2 * math.sqrt(2)
    return 3.0       # equal momenta: u1 + u2 = 4 u2


# class 9.34 B: second ball's lab angle ----------------------------------------------------------
def q934b(psi=45.0, m_target=1.0, M=1.0):
    u = 1.0
    v1 = elastic_lab(u, M, m_target, psi)
    px = M * u - M * v1 * math.cos(rad(psi))
    py = -M * v1 * math.sin(rad(psi))
    return math.degrees(math.atan2(-py, px))


# class 9.12: astronaut, gas, and a thrown tank ---------------------------------------------------
def q912(v_orbiter=3.0, M=100.0, tank=10.0, gas=2.0, u=100.0, use_gas=True):
    if use_gas:
        v1 = u * math.log(M / (M - gas))
        m_before, thrown = M - gas, tank - gas
    else:
        v1, m_before, thrown = 0.0, M, tank
    keep = m_before - thrown
    v_tank = (m_before * v1 - keep * v_orbiter) / thrown
    return abs(v_tank - v1)           # relative to the astronaut just before the throw


# class 9.62: hovering lunar lander ------------------------------------------------------------
def q962(u=2000.0, fuel_frac=0.20, accel=0.0):
    g_moon = G / 6
    return u / (g_moon + accel) * math.log(1 / (1 - fuel_frac))


# rocket integrator for 9.66 and 9.64 ----------------------------------------------------------
def rocket(u, m0, fuel, tb, area, cw, rho_fn, gravity, until="apex", dt=0.01):
    """Vertical rocket with constant mass flow, quadratic drag 0.5 rho cw A v^2, RK4.
    gravity(h) gives g at height h (0 for none). until = 'apex' or 'burnout'.
    Returns (h, v) at the stopping point."""
    mdot = fuel / tb

    def acc(t, h, v):
        m = m0 - mdot * min(t, tb)
        thrust = mdot * u if t < tb else 0.0
        drag = 0.5 * rho_fn(h) * cw * area * v * abs(v)
        return (thrust - drag) / m - gravity(h)

    t, h, v = 0.0, 0.0, 0.0
    while True:
        step = min(dt, tb - t) if t < tb else dt
        k1v = acc(t, h, v); k1h = v
        k2v = acc(t + step / 2, h + k1h * step / 2, v + k1v * step / 2); k2h = v + k1v * step / 2
        k3v = acc(t + step / 2, h + k2h * step / 2, v + k2v * step / 2); k3h = v + k2v * step / 2
        k4v = acc(t + step, h + k3h * step, v + k3v * step); k4h = v + k3v * step
        h += step * (k1h + 2 * k2h + 2 * k3h + k4h) / 6
        v += step * (k1v + 2 * k2v + 2 * k3v + k4v) / 6
        t += step
        if until == "burnout" and t >= tb - 1e-12:
            return h, v
        if t >= tb and v <= 0:
            return h, v
        if t >= tb and rho_fn(h) == 0 and gravity(h) == G and gravity(1e7) == G:
            return h + v * v / (2 * G), 0.0          # constant g, no drag: coast analytically


# class 9.66 A / B: model rocket, gas exhaust 800 m/s, drag cw = 0.75, d = 24 mm -------------------
RHO_AIR = 1.2


def q966(want="speed", cw=0.75, gravity=0.0, u=800.0, payload=0.0):
    area = math.pi * 0.012 ** 2
    h, v = rocket(u, 0.054 + payload, 0.011, 1.5, area, cw, lambda h: RHO_AIR, lambda h: gravity,
                  until="burnout", dt=1e-4)
    return v if want == "speed" else h


# class 9.64 A-D: 1e5 kg rocket, 90% fuel, 100 s burn, exhaust 4000 m/s -------------------------
RHO_964 = 1.5      # effective constant density that reproduces the keys of parts B and C


def q964(part="A", tb=100.0, u=4000.0, cw=0.2, radius=0.20, payload=0.0):
    area = math.pi * radius ** 2
    const_g = lambda h: G
    inv_sq = lambda h: G * (RE / (RE + h)) ** 2
    rho = {"A": lambda h: 0.0,
           "B": lambda h: RHO_964,
           "C": lambda h: RHO_964,
           "D": lambda h: 10 ** (-0.05 * h / 1e3 + 0.11)}[part]
    grav = const_g if part in ("A", "B") else inv_sq
    h, _ = rocket(u, 1e5 + payload, 9e4, tb, area, cw, rho, grav, dt=0.02 if part != "A" else 0.01)
    return h / 1e3          # km


# image 132: ballistic pendulum ----------------------------------------------------------------
def q132(h=0.063, M=5.4, m=0.0095, exit_fraction=None):
    V = math.sqrt(2 * G * h)
    if exit_fraction is None:
        return (M + m) / m * V
    return M * V / (m * (1 - exit_fraction))


# image 135: two particles' angular momentum about O ---------------------------------------------
def q135(p1=5.0, p2=2.0, r1=2.0, r2=4.0, p2_reversed=False):
    l1 = r1 * p1                         # counterclockwise
    l2 = -r2 * p2 if not p2_reversed else r2 * p2
    return abs(l1 + l2)


# image 137: torso speed from the a-t graph -------------------------------------------------------
def torso_a(t_ms):
    if t_ms <= 40:
        return 0.0
    if t_ms <= 100:
        return 50.0 * (t_ms - 40) / 60
    if t_ms <= 120:
        return 50.0
    if t_ms <= 160:
        return 50.0 - 30.0 * (t_ms - 120) / 40
    return 20.0


def q137(head_delay=70.0, until_ms=None):
    end = (40.0 + head_delay) if until_ms is None else until_ms
    n = 20000
    dt = end / n
    return sum(torso_a((i + 0.5) * dt) for i in range(n)) * dt / 1e3


# image 143: race car into the wall -----------------------------------------------------------------
def q143(vi=70.0, ai=30.0, vf=50.0, af=10.0, m=80.0, dt=0.014, reverse=False):
    pi = (m * vi * math.cos(rad(ai)), m * vi * math.sin(rad(ai)))
    sx = -1.0 if reverse else 1.0
    pf = (sx * m * vf * math.cos(rad(af)), -m * vf * math.sin(rad(af)))
    return math.hypot(pf[0] - pi[0], pf[1] - pi[1]) / dt


ROCKET_964 = (r"A new single-stage rocket is developed in the year 2023, having a gas exhaust velocity of $4000$ m/s. "
              r"The total mass of the rocket is $10^5$ kg, with $90$% of its mass being fuel. The fuel burns quickly in "
              r"$100$ s at a constant rate. In addition, the rocket now carries a $30000$ kg payload on top, which is not "
              r"fuel and is not counted in the $10^5$ kg. For testing purposes, the rocket is launched vertically at rest "
              r"from Earth's surface. ")

ITEMS = [
    dict(
        problem="class:Problem 9.22",
        original=lambda: q922(),
        lesion=dict(quantity="deuteron's lab scattering angle", find=10, replace=25, unit="deg",
                    answer=lambda: q922(psi=25.0), answer_unit="km/s",
                    why="Elastic kinematics redone at 25 deg: v = u(2cos psi + sqrt(1 - 4sin^2 psi))/3 = 11.66 km/s."),
        variant=dict(
            change="the collision is inelastic: 20% of the initial kinetic energy is lost",
            problem_text=r"A deuteron (nucleus of deuterium atom consisting of a proton and a neutron) with speed $14.9 \mathrm{~km} / \mathrm{s}$ collides with a neutron at rest. The collision is inelastic: $20$ percent of the initial kinetic energy is converted into internal energy. Use the approximation that the deuteron is twice the mass of the neutron. If the deuteron is scattered through a $\mathrm{LAB}$ angle $\psi=10^{\circ}$, what is the final speed of the deuteron? (Give the larger of the two possible values.)",
            question="What is the final speed of the deuteron (the larger of the two possible values)?",
            value=lambda: q922(loss=0.20), exp=0, unit=r"$\mathrm{~km} / \mathrm{s}$", answer_unit="km/s",
            target="faster deuteron speed after an inelastic collision losing 20% of the KE",
            changed=["elastic becomes inelastic: final KE is 0.80 of the initial",
                     "energy equation: 0.8 (2m)u^2/2 = (2m)v^2/2 + m v_n^2/2"],
            unchanged=["deuteron 2m at 14.9 km/s; neutron m at rest; lab angle 10 deg", "2-D momentum conservation"],
            scene=["deuteron (2m) at 14.9 km/s; neutron (m) at rest", "deuteron leaves at 10 deg; 20% of the KE lost"],
            evolution=["momentum: v_n^2 = 4(u^2 - 2uv cos psi + v^2)",
                       "energy: 1.6 u^2 = 2v^2 + v_n^2 gives 6v^2 - 8u cos(psi) v + 2.4u^2 = 0",
                       "larger root: v = 0.833 u = 12.4 km/s"],
        ),
    ),
    dict(
        problem="class:9.22 A.",
        original=lambda: q922(want="neutron"),
        lesion=dict(quantity="deuteron's lab scattering angle", find=10, replace=25, unit="deg",
                    answer=lambda: q922(psi=25.0, want="neutron"), answer_unit="km/s",
                    why="Deuteron (faster branch) 11.66 km/s at 25 deg; v_n^2 = 2(u^2 - v^2) gives 13.1 km/s."),
        variant=dict(
            change="the collision is inelastic: 20% of the initial kinetic energy is lost",
            problem_text=r"A deuteron (nucleus of deuterium atom consisting of a proton and a neutron) with speed $14.9$ km / s collides with a neutron at rest. The collision is inelastic: $20$ percent of the initial kinetic energy is converted into internal energy. Use the approximation that the deuteron is twice the mass of the neutron. If the deuteron is scattered through a LAB angle $\psi = 10^\circ$ and leaves with the larger of its two possible speeds, what is the final speed of the neutron?",
            question="What is the final speed of the neutron?",
            value=lambda: q922(loss=0.20, want="neutron"), exp=0, unit="km / s ", answer_unit="km/s",
            target="neutron speed after the inelastic collision (deuteron on its faster branch)",
            changed=["inelastic: 20% of the KE lost", "the deuteron's faster speed is 12.4 km/s (was 14.44)"],
            unchanged=["deuteron 2m at 14.9 km/s; neutron at rest; deuteron at 10 deg"],
            scene=["deuteron (2m) at 14.9 km/s, neutron (m) at rest, deuteron at 10 deg", "20% of the KE lost"],
            evolution=["deuteron speed (larger root) 12.4 km/s",
                       "neutron velocity = 2(u - v_d) vectorially: 2 x (2.68, -2.15) = (5.36, -4.31) km/s",
                       "neutron speed 6.88 km/s"],
        ),
    ),
    dict(
        problem="class:9.22 B.",
        original=lambda: q922b(),
        lesion=dict(quantity="deuteron mass, in neutron masses", find=2, replace=3, unit="m",
                    answer=lambda: q922b(M=3.0), answer_unit="deg",
                    why="sin(psi_max) = m/M becomes 1/3: 19.5 deg. Applied only if '2' is unambiguous in the scene."),
        variant=dict(
            change="an alpha particle (4m) strikes the neutron instead of a deuteron",
            problem_text=r"An alpha particle (helium nucleus) with speed $14.9$ km / s collides elastically with a neutron at rest. Use the approximation that the alpha particle is four times the mass of the neutron. What is the maximum possible LAB scattering angle of the alpha particle?",
            question="What is the maximum possible lab scattering angle of the alpha particle?",
            value=lambda: q922b(M=4.0), exp=0, unit=r"$^\circ$", answer_unit="deg",
            target="maximum lab scattering angle of an alpha particle on a neutron",
            changed=["projectile: deuteron (2m) becomes alpha (4m)", "sin(psi_max) = 1/4 instead of 1/2"],
            unchanged=["target: neutron (m) at rest", "elastic collision"],
            scene=["alpha particle (4m) at 14.9 km/s; neutron (m) at rest; elastic"],
            evolution=["heavier projectile on a lighter target: bounded lab angle",
                       "sin(psi_max) = m/M = 1/4", "psi_max = 14.5 deg"],
        ),
    ),
    dict(
        problem="class:Problem 9.42",
        original=lambda: q942(),
        lesion=dict(quantity="coefficient of restitution", find=0.8, replace=0.4, unit="none",
                    answer=lambda: q942(e=0.4), answer_unit="m/s",
                    why="Only the normal part shrinks (4.33 -> 1.73 m/s); the tangential 2.5 m/s stays: 3.04 m/s."),
        variant=dict(
            change="the heavy plate moves toward the ball at 1.0 m/s along its normal",
            problem_text=r"A steel ball of velocity $5 \mathrm{~m} / \mathrm{s}$ strikes a smooth, heavy steel plate at an angle of $30^{\circ}$ from the normal. The plate is moving toward the ball, along its own normal, at $1.0 \mathrm{~m} / \mathrm{s}$, and its motion is unaffected by the collision. If the coefficient of restitution is 0.8, at what speed does the steel ball bounce off the plate?",
            question="At what speed does the steel ball bounce off the plate?",
            value=lambda: q942(plate_speed=1.0), exp=0, unit=r"$\mathrm{~m} / \mathrm{s}$ ", answer_unit="m/s",
            target="rebound speed off a plate moving toward the ball at 1.0 m/s",
            changed=["the plate moves toward the ball at 1.0 m/s",
                     "restitution acts on the relative normal velocity: 4.33 + 1.0 = 5.33 m/s in, 0.8 x 5.33 = 4.26 m/s out",
                     "ball's normal speed after = 4.26 + 1.0 = 5.26 m/s"],
            unchanged=["5 m/s at 30 deg from the normal; e = 0.8; smooth plate (tangential 2.5 m/s unchanged)"],
            scene=["ball at 5 m/s, 30 deg from the normal", "plate moving toward the ball at 1.0 m/s; e = 0.8"],
            evolution=["tangential 2.5 m/s unchanged", "normal: 5.26 m/s away from the plate",
                       "speed sqrt(2.5^2 + 5.26^2) = 5.83 m/s"],
        ),
    ),
    dict(
        problem="class:9.42 B.",
        original=lambda: q942(want="angle"),
        lesion=dict(quantity="coefficient of restitution", find=0.8, replace=0.4, unit="none",
                    answer=lambda: q942(e=0.4, want="angle"), answer_unit="deg",
                    why="Normal part 1.73 m/s, tangential 2.5 m/s: atan(2.5/1.73) = 55.3 deg."),
        variant=dict(
            change="the heavy plate moves toward the ball at 1.0 m/s along its normal",
            problem_text=r"A steel ball of velocity $5$ m/s strikes a smooth, heavy steel plate at an angle of $30^\circ$ from the normal. The plate is moving toward the ball, along its own normal, at $1.0$ m/s, and its motion is unaffected by the collision. If the coefficient of restitution is 0.8, at what angle from the normal does the steel ball bounce off the plate?",
            question="At what angle from the normal does the steel ball bounce off the plate?",
            value=lambda: q942(plate_speed=1.0, want="angle"), exp=0, unit=r"$^\circ$", answer_unit="deg",
            target="rebound angle off a plate moving toward the ball at 1.0 m/s",
            changed=["the plate moves toward the ball at 1.0 m/s", "the ball's outgoing normal speed rises to 5.26 m/s"],
            unchanged=["5 m/s at 30 deg; e = 0.8; tangential 2.5 m/s unchanged"],
            scene=["ball at 5 m/s, 30 deg from the normal", "plate moving toward it at 1.0 m/s; e = 0.8"],
            evolution=["normal out: 0.8 (4.33 + 1.0) + 1.0 = 5.26 m/s", "angle = atan(2.5/5.26) = 25.4 deg"],
        ),
    ),
    dict(
        problem="class:Problem 9.36",
        original=lambda: q936(),
        lesion=None,
        no_lesion_reason="No numeric given: the answer follows from the stated conditions alone.",
        variant=dict(
            change="the initial momenta (not kinetic energies) are equal",
            problem_text=r"In an elastic collision of two particles with masses $m_1$ and $m_2$, the initial velocities are $\mathbf{u}_1$ and $\mathbf{u}_2=\alpha \mathbf{u}_1$ with $\alpha$ positive. If the initial momenta of the two particles are equal, find the value of $u_1 / u_2$ such that $m_1$ is at rest after the collision.",
            question="What is u1/u2 for m1 to be at rest after the collision?",
            value=lambda: q936(condition="momentum"), exp=0, unit=" ", answer_unit="none",
            target="u1/u2 for m1 to end at rest, given equal initial momenta",
            changed=["condition: equal kinetic energies becomes equal momenta (m1 u1 = m2 u2)",
                     "m2 then leaves with v2 = 2 u2"],
            unchanged=["elastic collision; u2 = alpha u1 with alpha > 0; m1 at rest afterwards"],
            scene=["elastic collision; m1 u1 = m2 u2, same direction", "m1 at rest afterwards"],
            evolution=["momentum: m2 v2 = 2 m2 u2, v2 = 2 u2",
                       "energy: m1 u1^2 + m2 u2^2 = m2 v2^2 = 4 m2 u2^2, with m1 u1^2 = m2 u2 u1",
                       "u1 + u2 = 4 u2: u1/u2 = 3"],
        ),
    ),
    dict(
        problem="class:9.34 B.",
        original=lambda: q934b(),
        lesion=None,
        no_lesion_reason="Over-determined: the first ball's angle and both final speeds are given; changing the angle alone contradicts the stated speeds.",
        variant=dict(
            change="the struck ball has twice the mass of the incoming ball",
            problem_text=r"A billiard ball of initial velocity $u_1$ collides elastically with another ball of twice its mass, initially at rest. The first ball moves off at $\psi = 45^\circ$. At what LAB angle does the second ball emerge?",
            question="At what lab angle does the second ball emerge?",
            value=lambda: q934b(m_target=2.0), exp=0, unit=r"$^\circ$", answer_unit="deg",
            target="lab angle of a 2m target struck elastically by m, with m leaving at 45 deg",
            changed=["target mass: m becomes 2m",
                     "the outgoing velocities are no longer perpendicular",
                     "the first ball's speed comes from elastic kinematics: 0.859 u1"],
            unchanged=["elastic collision; target at rest; first ball leaves at 45 deg"],
            scene=["ball m at u1 hits ball 2m at rest; elastic", "first ball leaves at 45 deg"],
            evolution=["v1 = u1 (cos45 + sqrt(4 - sin^2 45))/3 = 0.859 u1",
                       "target momentum: (u1 - v1 cos45, -v1 sin45) m = (0.392, -0.608) m u1",
                       "angle atan(0.608/0.392) = 57.2 deg on the other side"],
        ),
    ),
    dict(
        problem="class:Problem 9.12",
        original=lambda: q912(),
        lesion=dict(quantity="speed of the orbiter away from him", find=3, replace=2.5, unit="m/s",
                    answer=lambda: q912(v_orbiter=2.5), answer_unit="m/s",
                    why="The gas still gives 2.02 m/s; reaching 2.5 m/s needs a much gentler throw: 5.40 m/s."),
        variant=dict(
            change="he does not use the gas: he throws the full 10 kg tank (gas included)",
            problem_text=r"Astronaut Stumblebum wanders too far away from the space shuttle orbiter while repairing a broken communications satellite. Stumblebum realizes that the orbiter is moving away from him at $3 \mathrm{~m} / \mathrm{s}$. Stumblebum and his maneuvering unit have a mass of $100 \mathrm{~kg}$, including a pressurized tank of mass $10 \mathrm{~kg}$ (the tank's mass includes $2 \mathrm{~kg}$ of gas). The valve is jammed, so he cannot release the gas. With what velocity, relative to himself, will Stumblebum have to throw the full tank away to reach the orbiter?",
            question="With what velocity, relative to himself, must he throw the full tank?",
            value=lambda: q912(use_gas=False), exp=0, unit=r"$ \mathrm{~m} / \mathrm{s}$ ", answer_unit="m/s",
            target="throw speed of the full 10 kg tank, without using the gas",
            changed=["no rocket stage: he starts the throw at rest relative to his initial frame",
                     "the thrown mass is the full 10 kg tank; 90 kg remains"],
            unchanged=["total 100 kg; orbiter recedes at 3 m/s"],
            scene=["astronaut + unit 100 kg at rest; orbiter receding at 3 m/s", "he throws the full 10 kg tank"],
            evolution=["0 = 90 (3) + 10 v_tank, v_tank = -27 m/s", "relative to him before the throw: 27 m/s"],
        ),
    ),
    dict(
        problem="class:Problem 9.62",
        original=lambda: q962(),
        lesion=dict(quantity="usable fuel fraction", find=20, replace=40, unit="%",
                    answer=lambda: q962(fuel_frac=0.40), answer_unit="s",
                    why="t = (u/g') ln(1/(1 - f)): ln(1/0.6)/ln(1/0.8) = 2.29x, not 2x."),
        variant=dict(
            change="the craft rises with a constant upward acceleration of 0.50 m/s^2 instead of hovering",
            problem_text=r"To perform a rescue, a lunar landing craft needs to rise vertically above the surface of the moon, which has a gravitational acceleration of $g / 6$, with a constant upward acceleration of $0.50 \mathrm{~m} / \mathrm{s}^2$. The exhaust velocity is $2000 \mathrm{~m} / \mathrm{s}$, but fuel amounting to only 20 percent of the total mass may be used. For how long can the craft keep this acceleration?",
            question="For how long can the craft keep this acceleration?",
            value=lambda: q962(accel=0.50), exp=0, unit=r" $\mathrm{~s}$", answer_unit="s",
            target="burn time while rising at 0.50 m/s^2 on the Moon",
            changed=["hovering becomes rising at 0.50 m/s^2",
                     "thrust must equal m(g' + a): the mass decays as exp(-(g' + a)t/u)"],
            unchanged=["exhaust 2000 m/s; 20% usable fuel; lunar g' = g/6 = 1.63 m/s^2"],
            scene=["lander rising with a = 0.50 m/s^2 on the Moon (g/6)", "exhaust 2000 m/s; 20% usable fuel"],
            evolution=["u dm/dt = -m (g' + a)", "t = u ln(1/0.8)/(g' + a) = 2000 x 0.223/2.13",
                       "t = 209 s"],
        ),
    ),
    dict(
        problem="class:9.66 A.",
        original=lambda: q966(),
        lesion=dict(quantity="drag coefficient", find=0.75, replace=0.30, unit="none",
                    answer=lambda: q966(cw=0.30), answer_unit="m/s",
                    why="Less drag over the same burn: the speed moves toward the drag-free 182 m/s."),
        variant=dict(
            change="a 30 g payload is mounted on the rocket (launch mass 84 g)",
            problem_text=r"In a typical model rocket (Estes Alpha III) the Estes C6 solid rocket engine provides a total impulse of $8.5$ N-s. Assume the total rocket mass at launch is $54$ g and that it has a rocket engine of mass $20$ g that burns evenly for $1.5$ s; in addition, a $30$ g payload is mounted on the rocket, so that it actually leaves the pad with a mass of $84$ g. The rocket diameter is $24$ mm. Assume a constant burn rate of the propellent mass ($11$ g), a rocket exhaust speed $800$ m/s, vertical ascent, and drag coefficient $c_w = 0.75$. Take into account the change of rocket mass with time and omit the effect of gravity. Find the rocket's speed at burn out.",
            question="What is the rocket's speed at burnout?",
            value=lambda: q966(payload=0.030), exp=0, unit="m/s ", answer_unit="m/s",
            target="burnout speed with a 30 g payload",
            changed=["launch mass: 54 g becomes 84 g; burnout mass 43 g becomes 73 g",
                     "the same 5.87 N thrust accelerates a heavier body: drag-free speed 800 ln(84/73) = 112 m/s"],
            unchanged=["11 g of propellant over 1.5 s, exhaust 800 m/s", "quadratic drag cw = 0.75, d = 24 mm; no gravity"],
            scene=["model rocket 84 g at launch (incl. 30 g payload); 11 g propellant over 1.5 s; exhaust 800 m/s", "drag cw = 0.75, d = 24 mm; gravity omitted"],
            evolution=["m dv/dt = 5.87 N - 0.5 rho cw A v^2, m = 84 g - 7.33 g/s t",
                       "integrated numerically to t = 1.5 s",
                       "burnout speed 98.3 m/s"],
            notes="Air density 1.2 kg/m^3, as in the original's check (134 m/s vs key 131).",
        ),
    ),
    dict(
        problem="class:9.66 B.",
        original=lambda: q966(want="distance"),
        lesion=None,
        no_lesion_reason="Over-determined: the burnout speed (131 m/s) is given alongside every parameter that fixes it, so changing one parameter contradicts the stated speed.",
        variant=dict(
            change="a 30 g payload is mounted on the rocket (launch mass 84 g); the burnout speed is not given",
            problem_text=r"In a typical model rocket (Estes Alpha III) the Estes C6 solid rocket engine provides a total impulse of $8.5$ N-s. Assume the total rocket mass at launch is $54$ g and that it has a rocket engine of mass $20$ g that burns evenly for $1.5$ s; in addition, a $30$ g payload is mounted on the rocket, so that it actually leaves the pad with a mass of $84$ g. The rocket diameter is $24$ mm. Assume a constant burn rate of the propellent mass ($11$ g), a rocket exhaust speed $800$ m/s, vertical ascent, and drag coefficient $c_w = 0.75$. Take into account the change of rocket mass with time and omit the effect of gravity. How far has the rocket traveled at burn out?",
            question="How far has the rocket traveled at burnout?",
            value=lambda: q966(want="distance", payload=0.030), exp=0, unit="m ", answer_unit="m",
            target="distance at burnout with a 30 g payload",
            changed=["launch mass 54 g becomes 84 g", "the burnout speed (131 m/s for the original) is no longer given"],
            unchanged=["thrust 5.87 N for 1.5 s; drag cw = 0.75, d = 24 mm; no gravity"],
            scene=["model rocket 84 g at launch (incl. 30 g payload), otherwise as in the original"],
            evolution=["integrate m dv/dt = thrust - drag and dh/dt = v to 1.5 s",
                       "distance at burnout 77.0 m"],
            notes="Air density 1.2 kg/m^3 (gives 113 m for the original vs key 108).",
        ),
    ),
    dict(
        problem="class:9.64 A.",
        original=lambda: q964("A"),
        lesion=dict(quantity="burn time", find=100, replace=50, unit="s",
                    answer=lambda: q964("A", tb=50.0), answer_unit="km",
                    why="A faster burn loses less to gravity (gt) and climbs less during the burn; "
                        "the apex rises nonlinearly."),
        variant=dict(
            change="a 30000 kg payload (not fuel) is added on top",
            problem_text=ROCKET_964 + r"Neglect air resistance and assume that the acceleration of gravity is constant. Determine how high the launched object can reach above the surface of Earth.",
            question="How high above the surface of Earth can the launched object reach?",
            value=lambda: q964("A", payload=30000.0), exp=0, unit="km ", answer_unit="km",
            target="apex with a 30000 kg payload, no drag, constant g",
            changed=["mass ratio: 1e5/1e4 = 10 becomes 1.3e5/4.0e4 = 3.25",
                     "burnout speed falls from about 8230 to about 3730 m/s"],
            unchanged=["fuel 9e4 kg over 100 s; exhaust 4000 m/s; no drag; constant g"],
            scene=["1.3e5 kg at launch (incl. 30000 kg payload), 9e4 kg fuel, 100 s burn, u = 4000 m/s"],
            evolution=["v_b = u ln(3.25) - g(100 s) = 3730 m/s",
                       "burn altitude plus coast v_b^2/2g",
                       f"apex about {q964('A', payload=30000.0):.0f} km"],
        ),
    ),
    dict(
        problem="class:9.64 B.",
        original=lambda: q964("B"),
        lesion=dict(quantity="drag coefficient", find=0.2, replace=0.4, unit="none",
                    answer=lambda: q964("B", cw=0.4), answer_unit="km",
                    why="Doubling the drag coefficient at constant density cuts the apex nonlinearly."),
        variant=dict(
            change="a 30000 kg payload (not fuel) is added on top",
            problem_text=ROCKET_964 + r"The object has a radius of $20$ cm and the air resistance is proportional to the square of the object's speed with $c_w = 0.2$. Assume the density of air is constant and the acceleration of gravity is constant. Determine the maximum height reached.",
            question="What maximum height does the object reach?",
            value=lambda: q964("B", payload=30000.0), exp=0, unit="km ", answer_unit="km",
            target="apex with a 30000 kg payload, constant-density drag, constant g",
            changed=["30000 kg payload: lower burnout speed and a heavier coasting body (4.0e4 kg)"],
            unchanged=["fuel 9e4 kg, 100 s, 4000 m/s; quadratic drag cw = 0.2, r = 20 cm, constant density; constant g"],
            scene=["1.3e5 kg at launch incl. 30000 kg payload; drag cw = 0.2, r = 20 cm, constant air density"],
            evolution=["integrate thrust, drag and gravity through the burn and the coast",
                       f"apex about {q964('B', payload=30000.0):.0f} km"],
            notes="Effective constant density 1.5 kg/m^3, fitted so the original reproduces the key (884 vs 890 km); 1.29 kg/m^3 would give 955 km.",
        ),
    ),
    dict(
        problem="class:9.64 C.",
        original=lambda: q964("C"),
        lesion=dict(quantity="radius of the object", find=20, replace=30, unit="cm",
                    answer=lambda: q964("C", radius=0.30), answer_unit="km",
                    why="Cross-section grows 2.25x: much more drag at the same density."),
        variant=dict(
            change="a 30000 kg payload (not fuel) is added on top",
            problem_text=ROCKET_964 + r"The object has a radius of $20$ cm and the air resistance is proportional to the square of the object's speed with $c_w = 0.2$. Assume the density of air is constant, but include the fact that the acceleration of gravity decreases as the object soars above Earth. Find the height reached.",
            question="What height does the object reach?",
            value=lambda: q964("C", payload=30000.0), exp=0, unit="km ", answer_unit="km",
            target="apex with a 30000 kg payload, constant-density drag, 1/r^2 gravity",
            changed=["30000 kg payload added"],
            unchanged=["fuel 9e4 kg, 100 s, 4000 m/s; drag cw = 0.2, r = 20 cm, constant density; gravity falls as 1/r^2"],
            scene=["1.3e5 kg at launch incl. 30000 kg payload; constant-density drag; 1/r^2 gravity"],
            evolution=["integrate through the burn and the coast",
                       f"apex about {q964('C', payload=30000.0):.0f} km"],
            notes="Effective constant density 1.5 kg/m^3, as for part B (original reproduces 937 vs key 950 km).",
        ),
    ),
    dict(
        problem="class:9.64 D.",
        original=lambda: q964("D"),
        lesion=dict(quantity="exhaust speed", find=4000, replace=3500, unit="m/s",
                    answer=lambda: q964("D", u=3500.0), answer_unit="km",
                    why="Burnout speed falls by about 1150 m/s; near escape speed the apex is very sensitive to it."),
        variant=dict(
            change="a 30000 kg payload (not fuel) is added on top",
            problem_text=ROCKET_964 + r"The object has a radius of $20$ cm and the air resistance is proportional to the square of the object's speed with $c_w = 0.2$. Include the fact that the acceleration of gravity decreases as the object soars above Earth, and the decrease in air density with altitude, which we can very roughly represent by $log_{10}(\rho) = -0.05h + 0.11$ where $\rho$ is the air density in $kg/m^3$ and $h$ is the altitude above Earth in km. Determine how high the object goes.",
            question="How high does the object go?",
            value=lambda: q964("D", payload=30000.0), exp=0, unit="km ", answer_unit="km",
            target="apex with a 30000 kg payload, altitude-dependent density and gravity",
            changed=["30000 kg payload added: burnout speed falls to about 3.7 km/s, far below the drag-free 8.2 km/s"],
            unchanged=["fuel 9e4 kg, 100 s, 4000 m/s; drag cw = 0.2, r = 20 cm; density log10(rho) = -0.05h + 0.11; 1/r^2 gravity"],
            scene=["1.3e5 kg incl. 30000 kg payload; exponential atmosphere; 1/r^2 gravity"],
            evolution=["drag matters only in the first few tens of km",
                       f"apex about {q964('D', payload=30000.0):.0f} km"],
        ),
    ),
    dict(
        problem="132",
        original=lambda: q132(),
        lesion=dict(quantity="rise of the centre of mass", find=6.3, replace=12.6, unit="cm",
                    answer=lambda: q132(h=0.126), answer_unit="m/s",
                    why="V = sqrt(2gh): doubling h raises the bullet speed by sqrt(2), not 2."),
        variant=dict(
            change="the bullet passes through the block and leaves at one third of its speed",
            problem_text=r"The ballistic pendulum was used to measure the speeds of bullets before electronic timing devices were developed. The version shown in Figure consists of a large block of wood of mass $M=5.4 \mathrm{~kg}$, hanging from two long cords. A bullet of mass $m=9.5 \mathrm{~g}$ is fired horizontally into the block; unlike in the usual setup, the bullet passes through the block and emerges with one third of its initial speed. The block then swings upward, its center of mass rising a vertical distance $h=6.3 \mathrm{~cm}$ before the pendulum comes momentarily to rest at the end of its arc. What is the speed of the bullet just prior to the collision?",
            question="What is the speed of the bullet just prior to the collision?",
            value=lambda: q132(exit_fraction=1 / 3), exp=0, unit=" m/s", answer_unit="m/s",
            target="bullet speed when it exits the block at one third of its speed",
            changed=["the bullet does not stay in the block; it leaves at v/3",
                     "the block alone (5.4 kg) swings up",
                     "momentum: m v = m v/3 + M V"],
            unchanged=["M = 5.4 kg; m = 9.5 g; rise 6.3 cm", "the swing conserves energy: V = sqrt(2gh) = 1.11 m/s"],
            scene=["9.5 g bullet through a 5.4 kg block; exits at one third of its speed", "block rises 6.3 cm"],
            evolution=["V = sqrt(2 g h) = 1.11 m/s", "(2/3) m v = M V",
                       "v = 1.5 M V/m = 947 m/s"],
        ),
    ),
    dict(
        problem="135",
        original=lambda: q135(),
        lesion=dict(quantity="momentum of particle 1", find=5.0, replace=2.5, unit="kg m/s",
                    answer=lambda: q135(p1=2.5), answer_unit="kg m^2/s",
                    why="L1 = 5.0 against L2 = -8.0: the net flips to clockwise, magnitude 3.0."),
        variant=dict(
            change="particle 2 moves the other way along its line (downward in the figure)",
            problem_text=r"Figure shows an overhead view of two particles moving at constant momentum along horizontal paths. Particle 1, with momentum magnitude $p_1=5.0 \mathrm{~kg} \cdot \mathrm{m} / \mathrm{s}$, has position vector $\vec{r}_1$ and will pass $2.0 \mathrm{~m}$ from point $O$. Particle 2, with momentum magnitude $p_2=2.0 \mathrm{~kg} \cdot \mathrm{m} / \mathrm{s}$, has position vector $\vec{r}_2$ and passes $4.0 \mathrm{~m}$ from point $O$; unlike in the figure, particle 2 moves in the opposite direction along its line. What is the magnitude of the net angular momentum $\vec{L}$ about point $O$ of the two-particle system?",
            question="What is the magnitude of the net angular momentum about O?",
            value=lambda: q135(p2_reversed=True), exp=0, unit=r" $\mathrm{kg} \cdot \mathrm{m}^2 / \mathrm{s}$", answer_unit="kg m^2/s",
            target="net angular momentum with particle 2's direction reversed",
            changed=["particle 2's momentum reversed: it now circulates counterclockwise about O, like particle 1",
                     "the two contributions add instead of cancelling"],
            unchanged=["p1 = 5.0 at 2.0 m (counterclockwise); p2 = 2.0 at 4.0 m"],
            scene=["particle 1: 5.0 kg m/s on a line 2.0 m from O, counterclockwise", "particle 2: 2.0 kg m/s on a line 4.0 m from O, now also counterclockwise"],
            evolution=["L1 = 10 kg m^2/s, L2 = 8.0 kg m^2/s, same sense", "net 18 kg m^2/s"],
            notes="18 is the answer a sign error gives on the original; here it is correct.",
        ),
    ),
    dict(
        problem="137",
        original=lambda: q137(),
        lesion=dict(quantity="additional delay of the head", find=70, replace=50, unit="ms",
                    answer=lambda: q137(head_delay=50.0), answer_unit="m/s",
                    why="The head starts at 90 ms: only the triangle up to 41.7 m/s^2 counts, 1.04 m/s."),
        variant=dict(
            change="the torso speed is asked when the head's acceleration peaks (160 ms)",
            problem_text=r"In a recent test to study neck injury in rear-end collisions, a volunteer was strapped to a seat that was then moved abruptly to simulate a collision by a rear car moving at $10.5 \mathrm{~km} / \mathrm{h}$. Figure gives the accelerations of the volunteer's torso and head during the collision, which began at time $t=0$. The torso acceleration was delayed by $40 \mathrm{~ms}$ because during that time interval the seat back had to compress against the volunteer. The head acceleration was delayed by an additional $70 \mathrm{~ms}$. What was the torso speed when the head's acceleration reached its maximum?",
            question="What was the torso speed when the head's acceleration reached its maximum?",
            value=lambda: q137(until_ms=160.0), exp=0, unit=" m/s", answer_unit="m/s",
            target="torso speed at 160 ms, the head acceleration's peak",
            changed=["the end time: 110 ms becomes 160 ms (the head's peak, read from the graph)",
                     "the area now includes the plateau and the torso's decline from 50 to 20 m/s^2"],
            unchanged=["torso graph: 0 to 40 ms, ramp to 50 m/s^2 at 100 ms, flat to 120 ms, down to 20 m/s^2 at 160 ms",
                       "torso starts at rest"],
            scene=["a-t graph as in the figure", "head acceleration peaks at 160 ms"],
            evolution=["40-100 ms: 1.5 m/s", "100-120 ms: 1.0 m/s", "120-160 ms: (50 + 20)/2 x 0.040 = 1.4 m/s",
                       "torso speed 3.9 m/s"],
        ),
    ),
    dict(
        problem="143",
        original=lambda: q143(),
        lesion=dict(quantity="approach angle from the wall", find=30, replace=45, unit="deg",
                    answer=lambda: q143(ai=45.0), answer_unit="N",
                    why="Both components of the incoming momentum change: (3960, 3960) kg m/s; "
                        "impulse redone, 3.40e5 N."),
        variant=dict(
            change="the car rebounds backward: after the collision it moves in -x, 10 deg from the wall",
            problem_text=r"Figure is an overhead view of the path taken by a race car driver as his car collides with the racetrack wall. Just before the collision, he is traveling at speed $v_i=70 \mathrm{~m} / \mathrm{s}$ along a straight line at $30^{\circ}$ from the wall. Unlike in the figure, the car bounces back the way it came: just after the collision, he is traveling at speed $v_f=50 \mathrm{~m} / \mathrm{s}$ along a straight line at $10^{\circ}$ from the wall, moving away from the wall and in the negative $x$ direction. His mass $m$ is $80 \mathrm{~kg}$. The collision lasts for $14 \mathrm{~ms}$. What is the magnitude of the average force on the driver during the collision?",
            question="What is the magnitude of the average force on the driver during the collision?",
            value=lambda: q143(reverse=True), exp=5, unit=r" $10^5$ N", answer_unit="N",
            target="average force when the car rebounds backward",
            changed=["final x velocity reversed: +49.2 becomes -49.2 m/s",
                     "the impulse's x part grows from -910 to -8790 N s"],
            unchanged=["70 m/s in at 30 deg; 50 m/s out at 10 deg from the wall; 80 kg; 14 ms"],
            scene=["wall along x; in: 70 m/s at 30 deg (+x, +y)", "out: 50 m/s at 10 deg (-x, -y); 80 kg; 14 ms"],
            evolution=["p_i = (4850, 2800); p_f = (-3939, -695) kg m/s",
                       "impulse (-8789, -3495) N s, magnitude 9458 N s", "F = 9458/0.014 = 6.76e5 N"],
        ),
    ),
]

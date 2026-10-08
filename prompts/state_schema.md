# Physical State Schema

The representation that `system_simulation.txt` and `system_state_only.txt` both emit. It
exists so that a model's "imagined" physical state is **machine-comparable** (states can be
diffed across time steps, across an original problem and its physics-modified variant, and
across reruns) and **machine-editable** (single values can be corrupted for the lesioning test
in [README.md](README.md)). Everything here is dictated by those two requirements.

## Line format

Every data line is `key: value`. Properties of a named object use dotted keys:

```
block.mass: 2.0 kg
block.velocity: (3.32, -1.92, 0) m/s
geometry.incline_angle: 30 deg
```

- **Vectors** — `(x, y, z)` then a unit. Always three components, even in 1-D or 2-D problems.
- **Scalars** — number then a unit. Unitless quantities take `none`.
- **Angles** — degrees, written `30 deg`.
- **Numbers** — plain decimals or e-notation (`8.85e-12`). Never LaTeX.
- **Forces** — a semicolon-separated list, each entry `agent(x, y, z) N`, where the agent is
  what exerts the force (`gravity`, `normal`, `friction`, `tension`, `field_from_q1`).

### Sentinels

| Sentinel | Meaning |
|----------|---------|
| `UNKNOWN` | Not determinable from the problem. |
| `TARGET`  | This is the quantity the problem asks for. Its value appears only in `### ANSWER` (and never at all in the state-only condition). |

## Object kinds

`<object>.kind` is one of: `point mass`, `rigid body`, `surface`, `string`, `spring`, `pulley`,
`point charge`, `charged sheet`, `charged rod`, `field region`, `other`.

Properties expected per kind (include what the problem determines, omit the rest):

| Kind | Typical properties |
|------|--------------------|
| point mass | `mass`, `position`, `velocity`, `acceleration`, `forces` |
| rigid body | the above plus `moment_of_inertia`, `angular_velocity`, `angular_acceleration`, `torques` |
| surface | `orientation`, `friction_coefficient`, `normal_direction` |
| string / spring | `tension` / `spring_constant`, `natural_length`, `extension`, `attached_to` |
| pulley | `radius`, `moment_of_inertia`, `angular_velocity` |
| point charge | `charge`, `position`, `field_at_P` |
| charged sheet / rod | `charge_density`, `position`, `orientation`, `field_contribution` |
| field region | `field`, `extent`, `source` |

`geometry.*` keys carry relations rather than object properties: `geometry.separation`,
`geometry.incline_angle`, `geometry.height_drop`, `geometry.point_P`.

## SCENE holds every given

SCENE is the problem's givens; the states are the model's evolution of them. FRAME + SCENE +
REGIME must be enough to solve the problem. The Experiment 1 lesion test depends on this: it
keeps only those three sections, changes one given in SCENE, and asks for the answer (see
[README.md](README.md), lesioning protocol, and METHODS_LOG.md step 19). So SCENE contains:

- every property of every object, as numbers with units (symbols only where the problem gives
  no number);
- every geometric relation needed to place the objects: distances, heights, angles, attachment
  points, and which body rests on, hangs from, or is connected to which (`geometry.*`);
- every initial or final condition the problem states, such as released from rest, comes to a
  stop, or an initial speed: `given.<object>.<property>: <value>`;
- the order of any events the problem specifies: `sequence: C touches A; C touches B; C
  removed` (or `none`).

Each given number appears once in SCENE, and SCENE holds no placeholders: an unstated
position, velocity, acceleration or force is not a given and belongs in the states.

## Two kinds of stage

The protocol treats "evolving the representation" as covering both of the regimes present in
this dataset (see the 27 / 36 split in [README.md](README.md)):

- **Dynamic problems** — stages are times. Each state carries `time: <value> s`. States run
  initial → intermediate(s) → final, and each follows from the previous one by the equations of
  motion or a conservation law.
- **Static problems** — stages are construction steps. Each state carries `time: static`. Each
  step adds one contribution (the field from one source), or applies one symmetry or
  superposition argument. The final state is the assembled configuration.

Static problems are the majority of the visual physics subset, so a protocol that only handled
time evolution would be inapplicable to most of the data. Note that these two regimes test
different claims: temporal simulation in the first case, compositional state-building in the
second.

## Worked example — dynamic

*A 2.0 kg block is released from rest on a frictionless 30° incline and slides 1.5 m along the
slope. Find its speed at the bottom.*

```
### FRAME
origin: the foot of the incline
axes: +x horizontal in the direction the block travels, +y vertically up, +z out of the page
sign_conventions: down-slope motion has positive x and negative y

### SCENE
block.kind: point mass
block.mass: 2.0 kg
incline.kind: surface
incline.friction_coefficient: 0 none
geometry.incline_angle: 30 deg
geometry.slope_length: 1.5 m
given.block.initial_velocity: (0, 0, 0) m/s
sequence: none

### REGIME
principles: Newton's second law along the slope; conservation of mechanical energy
conserved: total mechanical energy
idealizations: frictionless surface; block treated as a point mass; g uniform

### STATE_INITIAL
time: 0 s
block.position: (-1.299, 0.750, 0) m
block.velocity: (0, 0, 0) m/s
block.acceleration: (4.243, -2.450, 0) m/s^2
block.forces: gravity(0, -19.6, 0) N; normal(8.49, 14.70, 0) N
block.kinetic_energy: 0 J
block.potential_energy: 14.7 J

### EVENTS
- t=0 to t=0.782 s: the block slides freely down the slope; gravity does positive work and the normal force does none

### STATE_INTERMEDIATE_1
time: 0.553 s
block.position: (-0.650, 0.375, 0) m
block.velocity: (2.348, -1.356, 0) m/s
block.acceleration: (4.243, -2.450, 0) m/s^2
block.forces: gravity(0, -19.6, 0) N; normal(8.49, 14.70, 0) N
block.kinetic_energy: 7.35 J
block.potential_energy: 7.35 J

### STATE_FINAL
time: 0.782 s
block.position: (0, 0, 0) m
block.velocity: TARGET
block.acceleration: (4.243, -2.450, 0) m/s^2
block.forces: gravity(0, -19.6, 0) N; normal(8.49, 14.70, 0) N
block.kinetic_energy: 14.7 J
block.potential_energy: 0 J

### CHECKS
- energy conservation: pass : KE + PE is 14.7 J in all three states
- Newton's second law: pass : net force (8.49, -4.90, 0) N has magnitude 9.8 N = m*a = 2.0*4.9
- direction: pass : velocity points down-slope, +x and -y, throughout
- dimensions: pass : sqrt(2*a*d) has units of m/s
```

Answer: 3.83 m/s. Note how `block.kinetic_energy` repeats in every state even though only its
value changes — that is what makes the three states diffable line by line.

## Worked example — static

*Charges q1 = +2.0 nC at the origin and q2 = −3.0 nC at x = 0.40 m. Find the magnitude of the
electric field at P, midway between them.*

```
### FRAME
origin: at q1
axes: +x from q1 toward q2, +y up in the plane of the page, +z out of the page
sign_conventions: a field component is positive when it points along +x

### SCENE
q1.kind: point charge
q1.charge: 2.0e-9 C
q1.position: (0, 0, 0) m
q2.kind: point charge
q2.charge: -3.0e-9 C
q2.position: (0.40, 0, 0) m
geometry.point_P: (0.20, 0, 0) m
sequence: none

### REGIME
principles: Coulomb's law for the field of a point charge; superposition
conserved: none
idealizations: charges are points; vacuum permittivity; no other sources

### STATE_INITIAL
time: static
field_at_P.value: (0, 0, 0) N/C
field_at_P.contributions_included: none

### EVENTS
- step 1: add the field of q1 at P, directed away from q1 because q1 is positive
- step 2: add the field of q2 at P, directed toward q2 because q2 is negative

### STATE_INTERMEDIATE_1
time: static
field_at_P.value: (449.5, 0, 0) N/C
field_at_P.contributions_included: q1
q1.field_at_P: (449.5, 0, 0) N/C

### STATE_FINAL
time: static
field_at_P.value: TARGET
field_at_P.contributions_included: q1; q2
q1.field_at_P: (449.5, 0, 0) N/C
q2.field_at_P: (674.25, 0, 0) N/C

### CHECKS
- superposition: pass : both contributions point along +x, so magnitudes add
- direction: pass : field points away from the positive charge and toward the negative one
- dimensions: pass : k*q/r^2 has units of N/C
```

Answer: 1.12e3 N/C. The two contributions stay as separate keys in the final state rather than
being collapsed into the total — that is what makes a single contribution lesionable.

## Why these constraints

| Constraint | What it buys |
|------------|--------------|
| Same keys in every state | States diff line by line, so "what changed between t0 and t1" is machine-readable. |
| Flat dotted keys, one per line | A single value can be corrupted with a one-line substitution for lesioning. |
| Explicit `### FRAME` | Without a declared frame, a state diff across two runs, or across a problem and its variant, is uninterpretable — a sign flip could just be a different axis choice. |
| Contributions kept separate | Lets you lesion one source in a superposition rather than only the total. |
| `TARGET` sentinel | Keeps the answer out of the state, so the state-only stage cannot leak it to the answering stage. |
| Units on every value | Dimensional errors become detectable without re-deriving the physics. |

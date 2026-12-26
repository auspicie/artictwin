# Articulated lorry model

**Status:** low-speed kinematic approximation.

This model is for motion planning and simulation work. It does not model tyre slip,
tyre-road friction, suspension, load transfer, rollover, aerodynamics or a real
vehicle controller.

## State

The state is the tractor rear axle position, the tractor heading and the trailer
heading:

```text
(x, y, theta, psi)
```

- `x`, `y`: tractor rear axle position in metres
- `theta`: tractor heading in radians
- `psi`: trailer heading in radians
- `delta`: front steering angle in radians
- `v`: speed in metres per second

## Equations

The tractor follows the bicycle-model equations:

```text
x_dot     = v cos(theta)
y_dot     = v sin(theta)
theta_dot = v / L_tan * tan(delta)
```

`L_tan` is the tractor wheelbase.

The trailer heading is coupled to the tractor and the relative angle:

```text
alpha = psi - theta
alpha_dot = (v / L_tan) tan(delta)
             - (v / L_trailer) sin(alpha)

psi_dot = (v / L_trailer) sin(theta - psi)
```

The sign convention is chosen so that a left tractor turn makes the trailer lag
to the right, and a right tractor turn makes it lag to the left.

The equations are integrated with fixed-step fourth-order Runge-Kutta. Small
time steps are used when speed or steering is non-zero.

## Vehicle points

The tractor hitch is placed at the tractor rear axle, plus an optional forward
offset:

```text
hitch = rear + hitch_offset * (cos(theta), sin(theta))
```

The trailer rear axle is:

```text
trailer_rear = hitch - L_trailer * (cos(psi), sin(psi))
```

The module also provides rectangles for the tractor and semitrailer. These
rectangles are intended for later route and swept-path checks.

## Exact steady-turn result

At constant steering and low speed, the tractor rear axle follows a circle:

```text
R = tractor_wheelbase / abs(tan(delta))
```

This is a mathematical result of the bicycle model. It is not the complete
turning-circle or swept-path result of a real tractor-semitrailer combination.

The Phase 3 demo at 20 degrees gives:

- tractor rear-axle radius: about 10.44 m
- model body-envelope radius after 8 s: about 23.56 m
- maximum model trailer angle: about 90 degrees

## UK turning-circle limits

This project does not claim that the 12.5 m and 5.3 m values in the original
planning note have been verified against a particular vehicle or the current
regulation.

To make a credible UK claim later, the project must:

1. use a confirmed tractor and semitrailer geometry
2. use the steering or articulation command on the road vehicle
3. calculate the outer swept body and inner swept body
4. compare against the exact UK test specification and registration date
5. report the test conditions, tolerances and vehicle state

## Limits

- no tyre slip
- no tyre-road friction limits
- no trailer articulation stop or fifth-wheel friction
- no rollover or load transfer
- no suspension or steering-lag dynamics
- no official turning-circle certification
- no real trailer-data validation

## Demo

```shell
uv run artictwin-vehicle report --steering 20
uv run artictwin-vehicle demo --steering 20 --output vehicle_demo.png
```

The demo is a 5 m/s left turn, straight run and right turn. It is useful for
checking the sign of the trailer angle and for discussing assumptions.

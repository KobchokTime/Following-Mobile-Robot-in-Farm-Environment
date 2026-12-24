"""Simulation-only radial velocity observer and motion-aware feedforward."""
from math import exp, sqrt
from types import FunctionType, MethodType

class AdaptiveFeedforward:
    def __init__(self):
        self.error = None
        self.wheel = 0.
        self.calls = 0

    def __call__(self, error_dist, speed_ff, dt, linear_gain, tolerance, max_linear_speed,
                 ff_gain, ff_max, ff_decay_s, max_decel=0., latency_s=0., prev_linear=0.):
        self.calls += 1
        # The legacy integral gain is replaced by a velocity estimate in m/s.
        if self.error is None or dt <= 0 or dt > .35:
            speed_ff = 0.
        elif dt >= .01:
            rate = (error_dist - self.error) / dt
            observation = rate + .5 * (prev_linear + self.wheel)
            # Clip implausible jumps and adapt faster to pronounced deceleration.
            observation = min(ff_max, max(0., observation))
            tau = .16 if observation < speed_ff - .35 else .35
            speed_ff += (1. - exp(-dt / tau)) * (observation - speed_ff)
        self.error, self.wheel = error_dist, prev_linear
        if error_dist < -tolerance:
            target = linear_gain * error_dist
        else:
            target = speed_ff + linear_gain * max(0., error_dist)
        if target > 0 and max_decel > 0:
            # Project walking motion over latency and half a braking interval.
            # Bound this correction even at high speed or on a bad observation.
            credit = min(.22, speed_ff * (latency_s + .5 * speed_ff / max_decel))
            left = error_dist - max(0., prev_linear) * latency_s + credit
            target = min(target, sqrt(2. * max_decel * max(0., left)))
        return max(-max_linear_speed, min(max_linear_speed, target)), speed_ff

def install(bus):
    """Replace the one callback on this trial's in-memory bus only."""
    node = bus.controller
    callbacks = bus.sub['/target_fused_prob']
    idx = callbacks.index(node.cb_fused)
    fn = node.cb_fused.__func__
    observer = AdaptiveFeedforward()
    assert 'speed_command' in fn.__code__.co_names
    new_fn = FunctionType(fn.__code__, dict(fn.__globals__, speed_command=observer),
                          fn.__name__, fn.__defaults__, fn.__closure__)
    callbacks[idx] = node.cb_fused = MethodType(new_fn, node)
    return observer


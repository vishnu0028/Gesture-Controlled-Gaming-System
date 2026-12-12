"""Pure control math; no camera or driver dependencies."""
import math


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def angle_delta(angle, neutral):
    return (angle - neutral + 180) % 360 - 180


def deadzone(x, width=0.08):
    x = clamp(x, -1, 1)
    return 0.0 if abs(x) <= width else math.copysign((abs(x)-width)/(1-width), x)


class OneEuro:
    def __init__(self, minimum=1.5, beta=0.04):
        self.minimum, self.beta = minimum, beta
        self.t = self.raw = self.filtered = None
        self.derivative = 0.0

    def __call__(self, x, t):
        if self.t is None:
            self.t, self.raw, self.filtered = t, x, x
            return x
        dt = max(t-self.t, 1e-6)
        def alpha(cutoff):
            return 1 / (1 + 1/(2*math.pi*cutoff*dt))
        a = alpha(1.0)
        self.derivative += a*((x-self.raw)/dt-self.derivative)
        a = alpha(self.minimum+self.beta*abs(self.derivative))
        self.filtered += a*(x-self.filtered)
        self.t, self.raw = t, x
        return self.filtered


def map_controls(angle, opening, calibration):
    steering = deadzone(angle/calibration['range'])
    throttle = clamp((opening-calibration['closed']) /
                     (calibration['open']-calibration['closed']), 0, 1)
    return steering, throttle

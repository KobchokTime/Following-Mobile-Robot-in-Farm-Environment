"""Round-9 probes: try to demote the real contradiction with a newer contradicting-but-skipped box."""
import math, sys
sys.argv = [sys.argv[0], sys.argv[1]]
exec(open(__file__.replace('r9_probe.py', 'r8_probe.py')).read().split('T22 = [')[0])
T22 = [(1.3, -6.9, 0.92), (1.47, -17.3, 0.886), (1.67, -26.6, 0.889), (1.82, -30.5, 0.872)]
cases = {
 "T22 robot-day boxes": T22,
 "T22 + newer unranged +5deg box (contradicts +27.9 by 22.9, unconfirmed)": T22 + [(1.97, 5.0, 'inf')],
 "T22 + newer background +5deg box 3 m (stored inf, unconfirmed)": T22 + [(1.97, 5.0, ('bg', 3.0))],
 "T22 + newer unranged +7deg box": T22 + [(1.97, 7.0, 'inf')],
 "T22 + newer unranged +5deg box at 1.85": T22 + [(1.85, 5.0, 'inf')],
 "T22 + newer unranged -60? (out of image ignored)": T22,
 "T22 + newer ranged +5deg box 1.0 m": T22 + [(1.97, 5.0, 1.0)],
}
for name, seq in cases.items():
    t_end = max(t for t, _, _ in seq)
    print(f"{name}: first far-edge publish at age {first_pub(seq, t_end)} after last box (None = blocked to 0.8 s)")

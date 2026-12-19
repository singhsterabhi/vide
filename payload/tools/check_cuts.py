"""Detect hard cuts in an export and compare with expected beat times.
Usage: check_cuts.py <video> <beat1,beat2,...>   (run with: uv run python)"""
import sys, cv2, numpy as np
cap = cv2.VideoCapture(sys.argv[1]); fps = cap.get(cv2.CAP_PROP_FPS)
beats = [float(b) for b in sys.argv[2].split(",")]
prev, d = None, []
while True:
    ok, f = cap.read()
    if not ok: break
    g = cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (90, 160)).astype(float)
    d.append(0 if prev is None else np.abs(g - prev).mean()); prev = g
d = np.array(d)
cuts = [i / fps for i in range(1, len(d)) if d[i] > 25 and d[i] > 3 * np.median(d[max(0, i - 5):i])]
print("cuts", [round(c, 3) for c in cuts])
if not cuts:
    print("no hard cuts detected"); sys.exit(0)
for b in beats:
    n = min(cuts, key=lambda c: abs(c - b))
    print(f"beat {b:.2f}  nearest cut {n:.3f}  offset {n - b:+.3f}")

"""Fit the thumb arc (radius 85 mm, 15 deg between keys, keys follow the arc) so the thumb keys land
where they are on the user's flat v7p keypad (measured 2026-11-17, relative to the middle home key K32,
cap tops seen from above)."""
import sys, os, math, json
import numpy as np
from scipy.optimize import minimize
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import keypad_v3 as kp
V7P_REL = {"T1": (26.20, -52.64), "T2": (46.25, -57.26), "T3": (67.70, -65.35)}   # +-1 mm (tilted holes)

def plan(F, k):
    return F[k].pt(0, 0, kp.CAP_TOP)[:2]

def positions(px, py, a1, R=kp.THUMB_RADIUS, step=15.0):
    kp.THUMB_PIVOT = (px, py); kp.THUMB_ANGLES = [a1, a1 - step, a1 - 2 * step]
    F = kp.build_facets()
    k32 = plan(F, "K32")
    return {k: plan(F, k) - k32 for k in V7P_REL}, F

def cost(x):
    P, _ = positions(*x)
    return sum(np.sum((P[k] - V7P_REL[k]) ** 2) for k in P)

x0 = [*kp.THUMB_PIVOT, kp.THUMB_ANGLES[0]]
r = minimize(cost, x0, method="Nelder-Mead", options=dict(xatol=1e-3, fatol=1e-4, maxiter=4000))
P, F = positions(*r.x)
out = dict(pivot=[round(v, 1) for v in r.x[:2]], angles=[round(r.x[2] - 15 * i, 1) for i in range(3)],
           rms_mm=round(math.sqrt(r.fun / 3), 2),
           per_key={k: dict(fit=[round(float(v), 1) for v in P[k]], v7p=V7P_REL[k],
                            err=round(float(np.linalg.norm(P[k] - V7P_REL[k])), 2)) for k in P})
print(json.dumps(out, indent=1))

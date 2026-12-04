"""Calibrate NASA Visible Earth 1' 8-bit elevation (GEBCO_08) against ETOPO1 10' (metres)."""
import sys, numpy as np, h5py
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
png, nc = sys.argv[1], sys.argv[2]
im = Image.open(png)
print("mode", im.mode, "size", im.size)
# region for calibration: lon 35..75, lat 28..46 (Caucasus, Anatolia, Iran, Central Asia)
lon0, lon1, lat0, lat1 = 35, 75, 28, 46
x0, x1, y0, y1 = (lon0 + 180) * 60, (lon1 + 180) * 60, (90 - lat1) * 60, (90 - lat0) * 60
a = np.asarray(im.crop((x0, y0, x1, y1)).convert("L"), dtype=np.float64)
print("crop", a.shape, "min/max", a.min(), a.max(), "share 255:", (a == 255).mean())
# block mean 10x10 -> 10' cells (cell centres at lon0+5', ...)
h, w = a.shape
blk = a.reshape(h // 10, 10, w // 10, 10).mean(axis=(1, 3))
f = h5py.File(nc, "r")
lon = f["longitude"][:]; lat = f["latitude"][:]; topo = f["topography"]
# ETOPO nodes at multiples of 10'; block centres at multiples of 10' + 5'. Average the 4 surrounding nodes.
def node(lo, la):
    i = int(round((la + 90) * 6)); j = int(round((lo + 180) * 6)); return float(topo[i, j])
E = np.zeros_like(blk)
for r in range(blk.shape[0]):
    la = lat1 - (r + 0.5) / 6
    for c in range(blk.shape[1]):
        lo = lon0 + (c + 0.5) / 6
        E[r, c] = (node(lo - 1/12, la - 1/12) + node(lo + 1/12, la - 1/12) + node(lo - 1/12, la + 1/12) + node(lo + 1/12, la + 1/12)) / 4
m = (blk > 2) & (E > 100) & (blk < 250)
x, y = blk[m], E[m]
A = np.vstack([x, np.ones_like(x)]).T
coef, res, *_ = np.linalg.lstsq(A, y, rcond=None)
pred = A @ coef
print("fit metres = %.3f * v + %.1f ; n=%d ; rmse %.1f m" % (coef[0], coef[1], len(x), np.sqrt(np.mean((pred - y) ** 2))))
# through-origin fit
k = (x @ y) / (x @ x); print("through origin k=%.3f m/step, rmse %.1f" % (k, np.sqrt(np.mean((k * x - y) ** 2))))
for lo_bin in [(0, 40), (40, 80), (80, 120), (120, 160), (160, 250)]:
    mm = (x >= lo_bin[0]) & (x < lo_bin[1])
    if mm.sum(): print("  v in", lo_bin, "n", mm.sum(), "median E/v", np.median(y[mm] / x[mm]).round(2))

"""Conservative swept-box broad phase with bounded vectorized fallback."""
from itertools import product
import numpy as np

BLOCK = 192


def candidates(a, b, radius, other=None):
    """Yield unique index batches. Other, if supplied, is a pair of bounds."""
    low, high = np.minimum(a, b), np.maximum(a, b)
    paired = other is None
    left, right = (low, high) if paired else other
    if not len(a) or not len(left):
        return
    # A known pair at the start bounds the global minimum from above.
    if paired:
        if len(a) < 2:
            return
        radius = max(radius, np.linalg.norm(np.diff(a, axis=0), axis=1).min())
    radius = max(1e-8, radius) * (1 + 1e-10)
    cell = radius * 2
    lo = np.floor(left / cell).astype(np.int64)
    hi = np.floor(right / cell).astype(np.int64)
    qlo = np.floor((low - radius) / cell).astype(np.int64)
    qhi = np.floor((high + radius) / cell).astype(np.int64)
    # Long spans or dense buckets would make hashing more expensive than tiles.
    if (len(a) < 160 or np.any(hi-lo > 4) or np.any(qhi-qlo > 5)
            or np.prod(hi-lo+1, axis=1).mean() > 10):
        yield from tiles(low, high, left, right, radius, paired)
        return

    def cells(start, stop):
        return product(*(range(int(x), int(y)+1) for x, y in zip(start, stop)))

    buckets = {}
    for j in range(len(left)):
        for key in cells(lo[j], hi[j]):
            buckets.setdefault(key, []).append(j)
    if max(map(len, buckets.values())) > 128:
        yield from tiles(low, high, left, right, radius, paired)
        return
    ii, jj = [], []
    for i in range(len(a)):
        hits = set()
        for key in cells(qlo[i], qhi[i]):
            hits.update(buckets.get(key, ()))
        for j in sorted(hits):
            if not paired or j > i:
                ii.append(i)
                jj.append(j)
        if len(ii) >= 16384 or i == len(a)-1:
            if ii:
                x, y = np.array(ii), np.array(jj)
                keep = np.all((low[x] <= right[y]+radius) & (high[x] >= left[y]-radius), axis=1)
                if keep.any():
                    yield x[keep], y[keep]
                ii.clear()
                jj.clear()


def tiles(low, high, left, right, radius, paired):
    for i in range(0, len(low), BLOCK):
        for j in range(i if paired else 0, len(left), BLOCK):
            mask = np.ones((min(BLOCK,len(low)-i),min(BLOCK,len(left)-j)), dtype=bool)
            for axis in range(3):
                mask &= low[i:i+BLOCK, None, axis] <= right[None, j:j+BLOCK, axis]+radius
                mask &= high[i:i+BLOCK, None, axis] >= left[None, j:j+BLOCK, axis]-radius
                if not mask.any():
                    break
            if paired and i == j:
                mask = np.triu(mask, 1)
            x,y = np.nonzero(mask)
            if len(x):
                yield x+i,y+j


def nearest(points):
    best = np.inf
    for i,j in candidates(points,points,0):
        best = min(best, np.linalg.norm(points[i]-points[j],axis=1).min())
    return best

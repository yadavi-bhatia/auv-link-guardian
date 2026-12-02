"""Static baselines and the two time-sensitive models.

Every model exposes `scores(df) -> (n, 3)` (higher = more likely STABLE / DEGRADED / HIGH_LOSS_RISK).

Feature blocks
- state: what the sensors read *now* (SNR, noise, range, depth, T, S, battery, ...)
- trend: how fast it is changing (SNR slopes over 10-120 s, acceleration, volatility, noise/range/temperature
  rates, extrapolated time-to-threshold)

Time-sensitive SVM  = kernel K = a*K_state + (1-a)*K_trend (sum of two RBF kernels), approximated with random
                      Fourier features so a linear SVM can train on 10^5-10^6 rows.
Time-sensitive KNN  = neighbours found in the same composite metric, then each neighbour's vote is weighted by
                      (i) kernel similarity and (ii) urgency exp(-time_to_loss/tau): past situations that were
                      closer to a loss speak louder, so a rapidly deteriorating link is flagged earlier.
Static versions     = a = 1 (state only), tau weighting off.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.kernel_approximation import RBFSampler
from sklearn.linear_model import SGDClassifier
from sklearn.preprocessing import StandardScaler

from .features import ALL, STATE, TREND

CLIP = 6.0  # standardised features are clipped to +-6 sd (robust to sensor glitches)


class Blocks:
    """Standardises the state and trend blocks and builds the composite embedding."""

    def fit(self, df: pd.DataFrame) -> "Blocks":
        self.s = StandardScaler().fit(df[STATE].to_numpy(np.float32))
        self.t = StandardScaler().fit(df[TREND].to_numpy(np.float32))
        return self

    def transform(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        zs = np.clip(self.s.transform(df[STATE].to_numpy(np.float32)), -CLIP, CLIP).astype(np.float32)
        zt = np.clip(self.t.transform(df[TREND].to_numpy(np.float32)), -CLIP, CLIP).astype(np.float32)
        return zs, zt

    def embed(self, df: pd.DataFrame, alpha: float) -> np.ndarray:
        zs, zt = self.transform(df)
        parts = [np.sqrt(alpha / zs.shape[1]) * zs]
        if alpha < 1:
            parts.append(np.sqrt((1 - alpha) / zt.shape[1]) * zt)
        return np.ascontiguousarray(np.hstack(parts), dtype=np.float32)


def balanced_weights(y: np.ndarray) -> np.ndarray:
    cls, cnt = np.unique(y, return_counts=True)
    w = {c: len(y) / (len(cls) * n) for c, n in zip(cls, cnt)}
    return np.vectorize(w.get)(y).astype(np.float32)


# ------------------------------------------------------------------------------------------------- KNN
class WeightedKNN:
    def __init__(self, alpha=1.0, k=50, tau=None, gamma=0.0, name="knn"):
        self.alpha, self.k, self.tau, self.gamma, self.name = alpha, k, tau, gamma, name

    def fit(self, df: pd.DataFrame, blocks: Blocks) -> "WeightedKNN":
        import faiss

        self.blocks = blocks
        x = blocks.embed(df, self.alpha)
        self.index = faiss.IndexHNSWFlat(x.shape[1], 32)
        self.index.hnsw.efConstruction = 80
        self.index.add(x)
        self.index.hnsw.efSearch = 96
        self.y = df["label"].to_numpy(np.int64)
        ttl = np.minimum(df["time_to_loss"].to_numpy(np.float32), 900)
        self.ttl = ttl
        urg = np.exp(-ttl / self.tau) if self.tau else np.zeros_like(ttl)
        self.boost = (1 + self.gamma * urg).astype(np.float32)
        return self

    def __getstate__(self):  # FAISS indexes are not picklable: store them as bytes
        import faiss

        st = self.__dict__.copy()
        st["index"] = faiss.serialize_index(self.index)
        return st

    def __setstate__(self, st):
        import faiss

        st["index"] = faiss.deserialize_index(st["index"])
        st["index"].hnsw.efSearch = 96
        self.__dict__.update(st)

    def _score_block(self, x):
        D, I = self.index.search(x, self.k)
        I = np.maximum(I, 0)
        h = np.maximum(np.median(D, axis=1, keepdims=True), 1e-6)  # adaptive bandwidth per query
        w = np.exp(-D / h) * self.boost[I]
        yy = self.y[I]
        s = np.stack([(w * (yy == c)).sum(1) for c in range(3)], 1) / w.sum(1, keepdims=True)
        # expected seconds-to-loss = weighted mean over neighbours that did lose the link within 15 min
        tt = self.ttl[I]
        m = tt < 900
        ttl_hat = np.where(m.any(1), (w * tt * m).sum(1) / np.maximum((w * m).sum(1), 1e-9), np.inf)
        return s.astype(np.float32), ttl_hat.astype(np.float32)

    def scores(self, df: pd.DataFrame, return_ttl=False, batch=100_000):
        x = self.blocks.embed(df, self.alpha)
        parts = [self._score_block(x[i:i + batch]) for i in range(0, len(x), batch)]
        s = np.vstack([p[0] for p in parts])
        return (s, np.concatenate([p[1] for p in parts])) if return_ttl else s


# ------------------------------------------------------------------------------------------------- SVM
class RFFSVM:
    def __init__(self, alpha=1.0, n_components=400, epochs=3, name="svm", seed=0):
        self.alpha, self.nc, self.epochs, self.name, self.seed = alpha, n_components, epochs, name, seed

    def _phi(self, df):
        zs, zt = self.blocks.transform(df)
        parts = [np.sqrt(self.alpha) * self.rs.transform(zs)]
        if self.alpha < 1:
            parts.append(np.sqrt(1 - self.alpha) * self.rt.transform(zt))
        return np.hstack(parts).astype(np.float32)

    def fit(self, df: pd.DataFrame, blocks: Blocks, chunk=50_000) -> "RFFSVM":
        self.blocks = blocks
        zs, zt = blocks.transform(df.iloc[:10])
        self.rs = RBFSampler(gamma=1.0 / zs.shape[1], n_components=self.nc, random_state=self.seed).fit(zs)
        self.rt = RBFSampler(gamma=1.0 / zt.shape[1], n_components=self.nc, random_state=self.seed + 1).fit(zt)
        y = df["label"].to_numpy()
        sw = balanced_weights(y)
        self.clf = SGDClassifier(loss="hinge", alpha=2e-6, learning_rate="optimal", random_state=self.seed)
        rng = np.random.default_rng(self.seed)
        for _ in range(self.epochs):
            order = rng.permutation(len(df))
            for i in range(0, len(df), chunk):
                ix = order[i:i + chunk]
                self.clf.partial_fit(self._phi(df.iloc[ix]), y[ix], classes=[0, 1, 2], sample_weight=sw[ix])
        return self

    def scores(self, df: pd.DataFrame, chunk=100_000) -> np.ndarray:
        return np.vstack([self.clf.decision_function(self._phi(df.iloc[i:i + chunk]))
                          for i in range(0, len(df), chunk)])


# ------------------------------------------------------------------------------------------------- GBM
class GBM:
    """Strong non-kernel reference (gradient-boosted trees on all features)."""

    def __init__(self, name="gbm"):
        self.name = name

    def fit(self, df: pd.DataFrame, blocks=None) -> "GBM":
        self.clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=63,
                                                  class_weight="balanced", random_state=0)
        self.clf.fit(df[ALL].to_numpy(np.float32), df["label"].to_numpy())
        return self

    def scores(self, df: pd.DataFrame) -> np.ndarray:
        return self.clf.predict_proba(df[ALL].to_numpy(np.float32))


class SparkLR:
    """Multinomial logistic regression trained by Spark MLlib on the *full* training split; applied in numpy."""

    def __init__(self, coef: np.ndarray, intercept: np.ndarray, name="spark_lr_full"):
        self.coef, self.intercept, self.name = coef, intercept, name

    def scores(self, df: pd.DataFrame) -> np.ndarray:
        z = df[ALL].to_numpy(np.float64) @ self.coef.T + self.intercept
        z -= z.max(1, keepdims=True)
        e = np.exp(z)
        return e / e.sum(1, keepdims=True)

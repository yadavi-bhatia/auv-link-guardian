from __future__ import annotations

import numpy as np
import pandas as pd

_MAP = {np.dtype("int8"): "tinyint", np.dtype("int32"): "int", np.dtype("int64"): "bigint",
        np.dtype("float32"): "float", np.dtype("float64"): "double", np.dtype("bool"): "boolean"}


def ddl(df: pd.DataFrame) -> str:
    return ", ".join(f"`{c}` {_MAP.get(t, 'string')}" for c, t in df.dtypes.items())


def parquet_bytes_per_row(df: pd.DataFrame) -> float:
    import io
    buf = io.BytesIO()
    df.to_parquet(buf, compression="snappy", index=False)
    return buf.tell() / len(df)

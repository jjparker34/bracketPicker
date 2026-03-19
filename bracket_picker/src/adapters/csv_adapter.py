from __future__ import annotations

from io import BytesIO

import pandas as pd


class CSVAdapter:
    """Small CSV loader used for KenPom/Torvik/odds style uploads."""

    @staticmethod
    def load(uploaded_file) -> pd.DataFrame:
        if uploaded_file is None:
            raise ValueError("No file uploaded.")
        if isinstance(uploaded_file, bytes):
            return pd.read_csv(BytesIO(uploaded_file))
        return pd.read_csv(uploaded_file)

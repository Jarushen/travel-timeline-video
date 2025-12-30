"""Journey phase detection."""

from __future__ import annotations

import pandas as pd

from .config import Config


class JourneyDetector:
    """Detect journey phases automatically."""

    def __init__(self, config: Config):
        self.config = config

    def detect_indices(self, df: pd.DataFrame) -> dict:
        """Detect key journey phase indices."""
        df = df.copy()
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp"]).reset_index(drop=True)

        key_date = pd.Timestamp(self.config.journey.key_date, tz="UTC")

        # Find last point before key date
        before = df.index[df["timestamp"] <= key_date].to_numpy()
        if len(before) == 0:
            raise RuntimeError(f"No points found before {self.config.journey.key_date}.")
        i_june7 = int(before[-1])

        # Find first Europe point after key date
        cand_eu = df.index[
            (df["timestamp"] >= key_date)
            & (df["lat"].astype(float) >= 34.0)
            & (df["lon"].astype(float) >= -15.0)
            & (df["lon"].astype(float) <= 46.0)
        ].to_numpy()
        
        if len(cand_eu) == 0:
            raise RuntimeError("Couldn't detect Europe arrival point after key date.")
        i_eu_start = int(cand_eu[0])

        # Find return to South Africa
        sa_lat_min, sa_lat_max, sa_lon_min, sa_lon_max = self.config.camera.regions["south_africa"]
        cand_sa = df.index[
            (df.index > i_eu_start)
            & (df["lat"].astype(float) >= sa_lat_min)
            & (df["lat"].astype(float) <= sa_lat_max)
            & (df["lon"].astype(float) >= sa_lon_min)
            & (df["lon"].astype(float) <= sa_lon_max)
        ].to_numpy()
        i_sa_return = int(cand_sa[0]) if len(cand_sa) else None

        # Find last Europe point
        i_eu_end = None
        if i_sa_return is not None:
            eu_mask = (
                (df.index < i_sa_return)
                & (df["mode"].astype(str) != "flight")
                & (df["lat"].astype(float) >= 34.0)
                & (df["lon"].astype(float) >= -15.0)
                & (df["lon"].astype(float) <= 46.0)
            )
            eu_cand = df.index[eu_mask].to_numpy()
            i_eu_end = int(eu_cand[-1]) if len(eu_cand) else int(i_sa_return - 1)

        return {
            "i_june7": i_june7,
            "i_eu_start": i_eu_start,
            "i_eu_end": i_eu_end,
            "i_sa_return": i_sa_return,
        }

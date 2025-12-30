"""Data preprocessing and flight detection."""

from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd

from .config import Config
from .utils import haversine_km, slerp_gc


class DataPreprocessor:
    """Preprocess travel data: clean, deduplicate, detect flights."""

    def __init__(self, config: Config):
        self.config = config

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """Full preprocessing pipeline."""
        df = self._clean_and_deduplicate(df)
        df = self._add_flights(df)
        return df

    def _clean_and_deduplicate(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove duplicates and insignificant movements."""
        # Round coordinates
        df["lat_r"] = df["lat"].round(self.config.processing.round_degrees)
        df["lon_r"] = df["lon"].round(self.config.processing.round_degrees)

        # Keep points where coordinates changed or there's a big time gap
        changed = (df["lat_r"].ne(df["lat_r"].shift())) | (
            df["lon_r"].ne(df["lon_r"].shift())
        )
        big_gap = df["timestamp"].diff().fillna(pd.Timedelta(seconds=0)) > pd.Timedelta(
            hours=3
        )
        df = df[changed | big_gap].copy().reset_index(drop=True)

        # Filter by minimum movement distance
        keep = [True]
        for i in range(1, len(df)):
            dist = haversine_km(
                df.loc[i - 1, "lat"],
                df.loc[i - 1, "lon"],
                df.loc[i, "lat"],
                df.loc[i, "lon"],
            )
            time_gap = df.loc[i, "timestamp"] - df.loc[i - 1, "timestamp"]
            keep.append(
                dist >= self.config.processing.min_move_km
                or time_gap > pd.Timedelta(hours=6)
            )

        return df[np.array(keep, dtype=bool)].copy().reset_index(drop=True)

    def _add_flights(self, df: pd.DataFrame) -> pd.DataFrame:
        """Detect and add flight segments with great circle arcs."""
        rows = []
        flight_cfg = self.config.processing.flight

        for i in range(len(df) - 1):
            a = df.iloc[i]
            b = df.iloc[i + 1]
            rows.append({**a.to_dict(), "mode": "normal"})

            dist = haversine_km(
                float(a["lat"]), float(a["lon"]), float(b["lat"]), float(b["lon"])
            )
            gap_h = (b["timestamp"] - a["timestamp"]).total_seconds() / 3600.0

            if (
                dist >= flight_cfg.distance_threshold_km
                and gap_h <= flight_cfg.max_gap_hours
            ):
                # Create flight arc
                lat_arc, lon_arc = slerp_gc(
                    float(a["lat"]),
                    float(a["lon"]),
                    float(b["lat"]),
                    float(b["lon"]),
                    flight_cfg.arc_points,
                )
                ts_arc = pd.date_range(
                    a["timestamp"], b["timestamp"], periods=flight_cfg.arc_points
                )

                for k in range(1, flight_cfg.arc_points - 1):
                    rows.append({
                        "timestamp": ts_arc[k],
                        "lat": float(lat_arc[k]),
                        "lon": float(lon_arc[k]),
                        "mode": "flight",
                    })

        rows.append({**df.iloc[-1].to_dict(), "mode": "normal"})

        out = pd.DataFrame(rows)
        out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True, errors="coerce")
        out = out.dropna(subset=["timestamp", "lat", "lon"])
        out = out.sort_values("timestamp").reset_index(drop=True)
        out["mode"] = out["mode"].fillna("normal")

        return out

    def ensure_flight_segment(
        self, df: pd.DataFrame, i_from: int, i_to: int
    ) -> pd.DataFrame:
        """Ensure a flight segment exists between two indices."""
        if i_from >= i_to:
            return df

        seg = df.iloc[i_from : i_to + 1]
        if (seg["mode"].astype(str) == "flight").any():
            return df

        lat1, lon1 = float(df.loc[i_from, "lat"]), float(df.loc[i_from, "lon"])
        lat2, lon2 = float(df.loc[i_to, "lat"]), float(df.loc[i_to, "lon"])

        if haversine_km(lat1, lon1, lat2, lon2) < self.config.processing.flight.distance_threshold_km:
            return df

        ts1 = pd.Timestamp(df.loc[i_from, "timestamp"]).tz_convert("UTC")
        ts2 = pd.Timestamp(df.loc[i_to, "timestamp"]).tz_convert("UTC")

        lat_arc, lon_arc = slerp_gc(
            lat1, lon1, lat2, lon2, self.config.processing.flight.arc_points
        )
        ts_arc = pd.date_range(ts1, ts2, periods=self.config.processing.flight.arc_points)

        arc_rows = [
            {
                "timestamp": ts_arc[k],
                "lat": float(lat_arc[k]),
                "lon": float(lon_arc[k]),
                "mode": "flight",
            }
            for k in range(1, self.config.processing.flight.arc_points - 1)
        ]

        df2 = pd.concat(
            [df.iloc[:i_to], pd.DataFrame(arc_rows), df.iloc[i_to:]], ignore_index=True
        )
        df2["timestamp"] = pd.to_datetime(df2["timestamp"], utc=True, errors="coerce")
        df2["mode"] = df2.get("mode", "normal")
        df2["mode"] = df2["mode"].fillna("normal")
        df2 = df2.dropna(subset=["timestamp", "lat", "lon"])
        df2 = df2.sort_values("timestamp").reset_index(drop=True)

        return df2

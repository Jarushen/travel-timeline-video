"""Data loading and parsing for multiple formats."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

import pandas as pd

from .config import Config


class DataLoader:
    """Load travel timeline data from various formats."""

    def __init__(self, config: Config):
        self.config = config

    def load(self) -> pd.DataFrame:
        """Load data based on configured format."""
        input_file = self.config.input.file
        
        if not input_file.exists():
            raise FileNotFoundError(f"Input file not found: {input_file}")
        
        if self.config.input.format == "csv":
            return self._load_csv(input_file)
        elif self.config.input.format == "timeline_json":
            return self._load_timeline_json(input_file)
        else:
            raise ValueError(f"Unsupported format: {self.config.input.format}")

    def _load_csv(self, path: Path) -> pd.DataFrame:
        """Load CSV file with timestamp, lat, lon columns."""
        df = pd.read_csv(path)
        
        # Validate required columns
        required = ["timestamp", "lat", "lon"]
        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(f"CSV missing required columns: {missing}")
        
        # Parse timestamps
        df["timestamp"] = pd.to_datetime(
            df["timestamp"], utc=True, format="mixed", errors="coerce"
        )
        df = df.dropna(subset=["timestamp", "lat", "lon"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        
        return df

    def _load_timeline_json(self, path: Path) -> pd.DataFrame:
        """Load Google Timeline JSON format."""
        with open(path, "rb") as f:
            data = json.load(f)
        
        rows = []
        float_re = re.compile(r"(-?\d+(?:\.\d+)?)")
        
        def parse_time(x) -> Optional[pd.Timestamp]:
            if x is None:
                return None
            try:
                t = pd.to_datetime(x, utc=True, errors="coerce")
                if pd.isna(t):
                    return None
                return t
            except Exception:
                return None

        def parse_latlng_str(s: str) -> tuple[Optional[float], Optional[float]]:
            if not isinstance(s, str):
                return None, None
            nums = float_re.findall(s)
            if len(nums) >= 2:
                return float(nums[0]), float(nums[1])
            return None, None

        def parse_latlng_any(obj) -> tuple[Optional[float], Optional[float]]:
            if isinstance(obj, str):
                return parse_latlng_str(obj)
            if isinstance(obj, dict):
                if "latLng" in obj:
                    return parse_latlng_str(obj["latLng"])
                if "latitudeE7" in obj and "longitudeE7" in obj:
                    try:
                        return (
                            float(obj["latitudeE7"]) / 1e7,
                            float(obj["longitudeE7"]) / 1e7,
                        )
                    except (ValueError, TypeError):
                        pass
            return None, None

        # Parse timeline segments
        timeline_objects = data.get("timelineObjects", [])
        
        for obj in timeline_objects:
            # Activity segments
            if "activitySegment" in obj:
                seg = obj["activitySegment"]
                start_time = parse_time(seg.get("duration", {}).get("startTimestamp"))
                end_time = parse_time(seg.get("duration", {}).get("endTimestamp"))
                
                if start_time:
                    lat, lon = parse_latlng_any(seg.get("startLocation", {}))
                    if lat is not None and lon is not None:
                        rows.append({
                            "timestamp": start_time,
                            "lat": lat,
                            "lon": lon,
                            "kind": "activityStart"
                        })
                
                if end_time:
                    lat, lon = parse_latlng_any(seg.get("endLocation", {}))
                    if lat is not None and lon is not None:
                        rows.append({
                            "timestamp": end_time,
                            "lat": lat,
                            "lon": lon,
                            "kind": "activityEnd"
                        })
                
                # Waypoints
                for wp in seg.get("waypointPath", {}).get("waypoints", []):
                    lat, lon = parse_latlng_any(wp)
                    if lat is not None and lon is not None:
                        rows.append({
                            "timestamp": start_time,
                            "lat": lat,
                            "lon": lon,
                            "kind": "pathPoint"
                        })
            
            # Place visits
            if "placeVisit" in obj:
                visit = obj["placeVisit"]
                start_time = parse_time(visit.get("duration", {}).get("startTimestamp"))
                
                if start_time:
                    lat, lon = parse_latlng_any(visit.get("location", {}))
                    if lat is not None and lon is not None:
                        rows.append({
                            "timestamp": start_time,
                            "lat": lat,
                            "lon": lon,
                            "kind": "visit"
                        })
        
        df = pd.DataFrame(rows)
        if len(df) == 0:
            raise ValueError("No valid data points found in Timeline JSON")
        
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp", "lat", "lon"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        
        return df

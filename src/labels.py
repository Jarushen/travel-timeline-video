"""City labels and location tagging."""

from __future__ import annotations

import json
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .config import Config
from .utils import ensure_zip


class LabelManager:
    """Manage city labels for the journey."""

    def __init__(self, config: Config):
        self.config = config
        self._city_names = None
        self._city_lats = None
        self._city_lons = None

    def precompute_labels(
        self, df: pd.DataFrame, plan_i: List[int], city_col: Optional[str] = None
    ) -> Dict[int, str]:
        """Precompute city labels for all frames."""
        labels: Dict[int, str] = {}
        cache = self._load_cache()

        # If CSV has city column, use it
        if city_col and city_col in df.columns:
            for f in range(0, len(plan_i), self.config.labels.update_frequency):
                i = plan_i[f]
                if str(df.loc[i, "mode"]) == "flight":
                    labels[f] = "In transit"
                else:
                    labels[f] = self._city_only_from_text(str(df.loc[i, city_col]))
            return labels

        # Otherwise, use Natural Earth populated places
        self._ensure_populated_places()

        for f in range(0, len(plan_i), self.config.labels.update_frequency):
            i = plan_i[f]
            
            if str(df.loc[i, "mode"]) == "flight":
                labels[f] = "In transit"
                continue
            
            lat = float(df.loc[i, "lat"])
            lon = float(df.loc[i, "lon"])
            key = f"{lat:.3f},{lon:.3f}"
            
            if key in cache:
                labels[f] = cache[key]
                continue
            
            name = self._nearest_city_name(lat, lon)
            cache[key] = name
            labels[f] = name

        self._save_cache(cache)
        return labels

    def get_manual_tag(self, ts_utc: pd.Timestamp) -> str:
        """Get manual tag for a timestamp if defined."""
        d = ts_utc.tz_convert(self.config.input.timezone).date()
        
        for tag in self.config.labels.manual_tags:
            start_date = pd.Timestamp(tag[0], tz=self.config.input.timezone).date()
            end_date = pd.Timestamp(tag[1], tz=self.config.input.timezone).date()
            label = tag[2]
            
            if start_date <= d <= end_date:
                return label
        
        return ""

    def pick_city_col(self, df: pd.DataFrame) -> Optional[str]:
        """Find city column in dataframe if it exists."""
        candidates = [
            "city", "town", "village", "locality",
            "place_name", "place", "location_name", "label"
        ]
        for col in candidates:
            if col in df.columns:
                return col
        return None

    def _ensure_populated_places(self):
        """Ensure Natural Earth populated places data is loaded."""
        if self._city_names is not None:
            return
        
        import geopandas as gpd
        
        ne_cfg = self.config.natural_earth
        data_dir = ne_cfg.data_dir / ne_cfg.populated_places.shapefile.split("/")[0]
        shp_path = ne_cfg.data_dir / ne_cfg.populated_places.shapefile
        zip_path = ne_cfg.data_dir / f"{data_dir.name}.zip"
        
        ensure_zip(ne_cfg.populated_places.url, zip_path, data_dir, shp_path)
        
        gdf = gpd.read_file(shp_path)
        
        # Find name column
        name_col = None
        for cand in ["NAME", "name", "NAMEASCII", "nameascii"]:
            if cand in gdf.columns:
                name_col = cand
                break
        if name_col is None:
            for c in gdf.columns:
                if "name" in c.lower():
                    name_col = c
                    break
        if name_col is None:
            raise RuntimeError("Could not find city name column in populated places dataset.")
        
        lons = gdf.geometry.x.to_numpy(dtype=float)
        lats = gdf.geometry.y.to_numpy(dtype=float)
        names = gdf[name_col].astype(str).fillna("").to_numpy()
        
        mask = (names != "") & np.isfinite(lats) & np.isfinite(lons)
        self._city_names = names[mask]
        self._city_lats = lats[mask]
        self._city_lons = lons[mask]

    def _nearest_city_name(self, lat: float, lon: float) -> str:
        """Find nearest city name using Haversine distance."""
        lat1 = np.radians(lat)
        lon1 = np.radians(lon)
        lat2 = np.radians(self._city_lats)
        lon2 = np.radians(self._city_lons)
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
        c = 2 * np.arcsin(np.sqrt(a))
        d = 6371.0 * c
        
        j = int(np.argmin(d))
        if float(d[j]) <= self.config.labels.max_distance_km:
            return self._city_only_from_text(str(self._city_names[j]))
        return ""

    def _city_only_from_text(self, s: str) -> str:
        """Extract city name from text (remove country, etc.)."""
        s = (s or "").strip()
        if not s or s.lower() == "nan":
            return ""
        return s.split(",")[0].strip()

    def _load_cache(self) -> Dict[str, str]:
        """Load city label cache."""
        self.config.labels.cache_file.parent.mkdir(parents=True, exist_ok=True)
        if self.config.labels.cache_file.exists():
            try:
                return json.loads(self.config.labels.cache_file.read_text())
            except Exception:
                return {}
        return {}

    def _save_cache(self, cache: Dict[str, str]):
        """Save city label cache."""
        self.config.labels.cache_file.parent.mkdir(parents=True, exist_ok=True)
        self.config.labels.cache_file.write_text(json.dumps(cache, indent=2))

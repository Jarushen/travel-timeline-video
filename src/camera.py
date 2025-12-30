"""Camera movement and transitions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

import numpy as np
import pandas as pd

from .config import Config
from .utils import clamp, ease_in_out, haversine_km


@dataclass(frozen=True)
class Camera:
    """Camera view bounds."""
    
    lat_min: float
    lat_max: float
    lon_min: float
    lon_max: float

    def lerp(self, other: Camera, t: float) -> Camera:
        """Linear interpolation with easing between two cameras."""
        t = ease_in_out(t)
        return Camera(
            self.lat_min + (other.lat_min - self.lat_min) * t,
            self.lat_max + (other.lat_max - self.lat_max) * t,
            self.lon_min + (other.lon_min - self.lon_min) * t,
            self.lon_max + (other.lon_max - self.lon_max) * t,
        )


class CameraController:
    """Manages camera movements and transitions."""

    def __init__(self, config: Config):
        self.config = config

    def create_camera_plan(
        self, df: pd.DataFrame, journey_indices: dict
    ) -> tuple[List[int], List[Camera], List[str]]:
        """Create complete camera movement plan."""
        frames = self.config.output.video.fps * self.config.output.video.duration_seconds
        
        # Extract journey phase indices
        i_june7 = journey_indices["i_june7"]
        i_eu_start = journey_indices["i_eu_start"]
        i_eu_end = journey_indices["i_eu_end"]
        i_sa_return = journey_indices["i_sa_return"]

        # Get region cameras
        regions = self.config.camera.regions
        SA = Camera(*regions["south_africa"])
        EU = Camera(*regions["europe"])
        WORLD = Camera(*regions["world"])

        # Calculate frame allocations
        sa_idxs, eu_idxs, sa2_idxs = self._get_region_indices(df, journey_indices)
        flight_out, flight_back = self._get_flight_indices(df, journey_indices)

        sa_seq, eu_seq, sa2_seq = self._allocate_frames(
            df, sa_idxs, eu_idxs, sa2_idxs, frames, flight_out, flight_back
        )

        # Build camera plan
        plan_i: List[int] = []
        plan_cam: List[Camera] = []
        plan_label_override: List[str] = []

        # South Africa phase
        self._add_move(sa_seq, SA, plan_i, plan_cam, plan_label_override)
        hold_idx = plan_i[-1] if plan_i else i_june7

        # Transition to world view
        trans = self.config.camera.transitions
        self._add_transition(
            SA, WORLD, hold_idx, trans.sa_to_world, plan_i, plan_cam, plan_label_override
        )
        self._add_hold(
            WORLD, hold_idx, trans.hold_world_out, plan_i, plan_cam, plan_label_override
        )

        # Flight to Europe
        fc0 = self._follow_cam_for(
            float(df.loc[int(flight_out[0]), "lat"]),
            float(df.loc[int(flight_out[0]), "lon"]),
        )
        self._add_transition(
            WORLD, fc0, hold_idx, trans.world_to_follow, plan_i, plan_cam, plan_label_override
        )

        out_seq = self._sample_by_distance(
            df, flight_out, self.config.camera.flight.frames_out
        )
        self._add_flight_sequence(
            df, out_seq, fc0, plan_i, plan_cam, plan_label_override
        )

        hold_idx = plan_i[-1]
        self._add_transition(
            plan_cam[-1], EU, hold_idx, trans.follow_to_eu, plan_i, plan_cam, plan_label_override
        )

        # Europe phase
        self._add_move(eu_seq, EU, plan_i, plan_cam, plan_label_override)

        # Return flight
        if len(flight_back):
            hold_idx = plan_i[-1]
            self._add_transition(
                EU, WORLD, hold_idx, trans.eu_to_world, plan_i, plan_cam, plan_label_override
            )
            self._add_hold(
                WORLD, hold_idx, trans.hold_world_back, plan_i, plan_cam, plan_label_override
            )

            fc1 = self._follow_cam_for(
                float(df.loc[int(flight_back[0]), "lat"]),
                float(df.loc[int(flight_back[0]), "lon"]),
            )
            self._add_transition(
                WORLD, fc1, hold_idx, trans.world_to_follow_back,
                plan_i, plan_cam, plan_label_override
            )

            back_seq = self._sample_by_distance(
                df, flight_back, self.config.camera.flight.frames_back
            )
            self._add_flight_sequence(
                df, back_seq, fc1, plan_i, plan_cam, plan_label_override
            )

            hold_idx = plan_i[-1]
            self._add_transition(
                plan_cam[-1], SA, hold_idx, trans.follow_to_sa,
                plan_i, plan_cam, plan_label_override
            )

        # Final South Africa phase
        self._add_move(sa2_seq, SA, plan_i, plan_cam, plan_label_override)

        # Trim to target frames
        plan_i = plan_i[:frames]
        plan_cam = plan_cam[:frames]
        plan_label_override = plan_label_override[:frames]

        return plan_i, plan_cam, plan_label_override

    def _get_region_indices(self, df: pd.DataFrame, journey_indices: dict):
        """Get data point indices for each region."""
        key_date = pd.Timestamp(self.config.journey.key_date, tz="UTC")
        
        # Handle slow motion regions
        sa_idxs = df.index[df["timestamp"] < key_date].to_numpy()
        
        if self.config.slow_motion.enabled and self.config.slow_motion.regions:
            # Split based on slow motion regions
            sa_pre = []
            slow_motion = []
            sa_post = []
            
            for region in self.config.slow_motion.regions:
                start = pd.Timestamp(region.start, tz="UTC")
                end = pd.Timestamp(region.end, tz="UTC")
                
                sa_pre.append(df.index[(df["timestamp"] < start) & (df["timestamp"] < key_date)].to_numpy())
                slow_motion.append(df.index[(df["timestamp"] >= start) & (df["timestamp"] < end)].to_numpy())
                sa_post.append(df.index[(df["timestamp"] >= end) & (df["timestamp"] < key_date)].to_numpy())
        
        i_eu_start = journey_indices["i_eu_start"]
        i_eu_end = journey_indices["i_eu_end"]
        i_sa_return = journey_indices["i_sa_return"]
        
        eu_idxs = df.index[
            (df.index >= i_eu_start) & (df.index <= (i_eu_end if i_eu_end is not None else i_eu_start))
        ].to_numpy()
        
        sa2_start = i_sa_return if i_sa_return is not None else (eu_idxs[-1] if len(eu_idxs) else i_eu_start)
        sa2_idxs = df.index[df.index >= sa2_start].to_numpy()
        
        return sa_idxs, eu_idxs, sa2_idxs

    def _get_flight_indices(self, df: pd.DataFrame, journey_indices: dict):
        """Get flight segment indices."""
        i_june7 = journey_indices["i_june7"]
        i_eu_start = journey_indices["i_eu_start"]
        i_eu_end = journey_indices["i_eu_end"]
        i_sa_return = journey_indices["i_sa_return"]
        
        out_seg = df.iloc[i_june7 : i_eu_start + 1]
        flight_out = out_seg.index[(out_seg["mode"].astype(str) == "flight")].to_numpy()
        if len(flight_out) == 0:
            flight_out = np.arange(i_june7, i_eu_start + 1)
        
        flight_back = np.array([], dtype=int)
        if i_sa_return is not None and i_eu_end is not None:
            back_seg = df.iloc[i_eu_end : i_sa_return + 1]
            flight_back = back_seg.index[(back_seg["mode"].astype(str) == "flight")].to_numpy()
            if len(flight_back) == 0:
                flight_back = np.arange(i_eu_end, i_sa_return + 1)
        
        return flight_out, flight_back

    def _allocate_frames(
        self, df: pd.DataFrame, sa_idxs, eu_idxs, sa2_idxs, total_frames, flight_out, flight_back
    ):
        """Allocate frames to each journey phase."""
        trans = self.config.camera.transitions
        
        fixed = (
            trans.sa_to_world + trans.hold_world_out + trans.world_to_follow
            + self.config.camera.flight.frames_out + trans.follow_to_eu
            + (trans.eu_to_world + trans.hold_world_back + trans.world_to_follow_back
               + self.config.camera.flight.frames_back + trans.follow_to_sa if len(flight_back) else 0)
        )
        
        move_frames = max(1, total_frames - fixed)
        
        counts = np.array([len(sa_idxs), len(eu_idxs), len(sa2_idxs)], dtype=float)
        weights = np.array([
            self.config.camera.weights.default,
            self.config.camera.weights.europe,
            self.config.camera.weights.default
        ], dtype=float)
        ratios = (counts * weights) / (counts * weights).sum()
        
        f_sa = int(round(move_frames * ratios[0]))
        f_eu = int(round(move_frames * ratios[1]))
        f_sa2 = max(0, move_frames - f_sa - f_eu)
        
        sa_seq = self._sample_by_distance(df, sa_idxs, f_sa)
        eu_seq = self._sample_by_distance(df, eu_idxs, f_eu)
        sa2_seq = self._sample_by_distance(df, sa2_idxs, f_sa2)
        
        return sa_seq, eu_seq, sa2_seq

    def _sample_by_distance(
        self, df: pd.DataFrame, idxs: np.ndarray, n_frames: int
    ) -> List[int]:
        """Sample points by cumulative distance."""
        if n_frames <= 0 or len(idxs) == 0:
            return []
        if len(idxs) == 1:
            return [int(idxs[0])] * n_frames

        lats = df.loc[idxs, "lat"].to_numpy(dtype=float)
        lons = df.loc[idxs, "lon"].to_numpy(dtype=float)

        seg = np.zeros(len(idxs), dtype=float)
        for j in range(1, len(idxs)):
            seg[j] = haversine_km(lats[j - 1], lons[j - 1], lats[j], lons[j])
        cum = np.cumsum(np.maximum(seg, 1e-6))

        targets = np.linspace(cum[0], cum[-1], n_frames)
        pos = np.searchsorted(cum, targets).astype(int)
        pos = np.clip(pos, 0, len(idxs) - 1)
        return [int(idxs[p]) for p in pos]

    def _follow_cam_for(
        self, lat: float, lon: float, lat_span: float = 70.0, lon_span: float = 120.0
    ) -> Camera:
        """Create camera that follows a point."""
        lat_min = clamp(lat - lat_span / 2, -80, 80 - lat_span)
        lat_max = lat_min + lat_span
        lon_min = clamp(lon - lon_span / 2, -180, 180 - lon_span)
        lon_max = lon_min + lon_span
        return Camera(lat_min, lat_max, lon_min, lon_max)

    def _smooth_cam(self, prev: Camera, target: Camera, alpha: float) -> Camera:
        """Smooth camera transition."""
        return Camera(
            prev.lat_min + alpha * (target.lat_min - prev.lat_min),
            prev.lat_max + alpha * (target.lat_max - prev.lat_max),
            prev.lon_min + alpha * (target.lon_min - prev.lon_min),
            prev.lon_max + alpha * (target.lon_max - prev.lon_max),
        )

    def _add_move(self, seq: List[int], cam: Camera, plan_i, plan_cam, plan_label_override):
        """Add movement sequence."""
        for idx in seq:
            plan_i.append(idx)
            plan_cam.append(cam)
            plan_label_override.append("")

    def _add_transition(
        self, from_cam: Camera, to_cam: Camera, hold_idx: int, n: int,
        plan_i, plan_cam, plan_label_override
    ):
        """Add camera transition."""
        for k in range(n):
            t = k / max(1, n - 1)
            plan_i.append(hold_idx)
            plan_cam.append(from_cam.lerp(to_cam, t))
            plan_label_override.append("")

    def _add_hold(self, cam: Camera, hold_idx: int, n: int, plan_i, plan_cam, plan_label_override):
        """Add camera hold."""
        for _ in range(n):
            plan_i.append(hold_idx)
            plan_cam.append(cam)
            plan_label_override.append("")

    def _add_flight_sequence(
        self, df: pd.DataFrame, seq: List[int], initial_cam: Camera,
        plan_i, plan_cam, plan_label_override
    ):
        """Add flight camera sequence with smooth following."""
        cam_state = initial_cam
        for idx in seq:
            target = self._follow_cam_for(
                float(df.loc[idx, "lat"]), float(df.loc[idx, "lon"])
            )
            cam_state = self._smooth_cam(
                cam_state, target, self.config.camera.flight.follow_smooth
            )
            plan_i.append(idx)
            plan_cam.append(cam_state)
            plan_label_override.append("In transit")

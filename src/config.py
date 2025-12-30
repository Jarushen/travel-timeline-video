"""Configuration management."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import yaml


@dataclass
class InputConfig:
    """Input data configuration."""
    file: Path
    format: str
    timezone: ZoneInfo


@dataclass
class VideoConfig:
    """Video output configuration."""
    fps: int
    duration_seconds: int
    width: int
    height: int
    dpi: int
    codec: str
    bitrate: int


@dataclass
class OutputConfig:
    """Output configuration."""
    dir: Path
    name: str
    formats: List[str]
    video: VideoConfig


@dataclass
class FlightConfig:
    """Flight detection configuration."""
    distance_threshold_km: float
    max_gap_hours: float
    arc_points: int


@dataclass
class ProcessingConfig:
    """Data processing configuration."""
    min_move_km: float
    round_degrees: int
    flight: FlightConfig


@dataclass
class CameraTransitions:
    """Camera transition frame counts."""
    sa_to_world: int
    hold_world_out: int
    world_to_follow: int
    follow_to_eu: int
    eu_to_world: int
    hold_world_back: int
    world_to_follow_back: int
    follow_to_sa: int


@dataclass
class CameraFlightConfig:
    """Camera flight settings."""
    frames_out: int
    frames_back: int
    follow_smooth: float


@dataclass
class CameraWeights:
    """Region weights for frame allocation."""
    europe: float
    default: float


@dataclass
class CameraConfig:
    """Camera configuration."""
    regions: Dict[str, List[float]]
    transitions: CameraTransitions
    flight: CameraFlightConfig
    weights: CameraWeights


@dataclass
class SlowMotionRegion:
    """Slow motion region definition."""
    name: str
    start: str
    end: str
    weight: float


@dataclass
class SlowMotionConfig:
    """Slow motion configuration."""
    enabled: bool
    regions: List[SlowMotionRegion]


@dataclass
class StyleColors:
    """Visual style colors."""
    background: str
    land: str
    border: str
    history: List[float]
    tail: List[float]
    tail_glow: List[float]
    dot: List[float]
    halo: List[float]


@dataclass
class StyleLineWidths:
    """Line widths."""
    history: float
    tail: float
    tail_glow: float


@dataclass
class StyleSizes:
    """Element sizes."""
    dot: int
    halo: int
    tail_length: int


@dataclass
class VignetteConfig:
    """Vignette effect configuration."""
    resolution: int
    strength: float
    power: float


@dataclass
class TimelineBarConfig:
    """Timeline bar configuration."""
    x: float
    y: float
    width: float
    height: float
    date_offset_y: float


@dataclass
class ClosingConfig:
    """Closing animation configuration."""
    fade_frames: int
    halo_grow: float
    cut_frames: int


@dataclass
class StyleConfig:
    """Visual style configuration."""
    colors: StyleColors
    line_widths: StyleLineWidths
    sizes: StyleSizes
    tail_dash: List[Any]
    vignette: VignetteConfig
    timeline_bar: TimelineBarConfig
    closing: ClosingConfig


@dataclass
class LabelsConfig:
    """City labels configuration."""
    update_frequency: int
    max_distance_km: float
    cache_file: Path
    manual_tags: List[List[str]]


@dataclass
class NaturalEarthDataset:
    """Natural Earth dataset configuration."""
    url: str
    shapefile: str


@dataclass
class NaturalEarthConfig:
    """Natural Earth data configuration."""
    data_dir: Path
    countries: NaturalEarthDataset
    populated_places: NaturalEarthDataset


@dataclass
class JourneyConfig:
    """Journey-specific configuration."""
    year: int
    key_date: str
    auto_detect: bool


@dataclass
class Config:
    """Main configuration."""
    input: InputConfig
    output: OutputConfig
    processing: ProcessingConfig
    camera: CameraConfig
    slow_motion: SlowMotionConfig
    style: StyleConfig
    labels: LabelsConfig
    natural_earth: NaturalEarthConfig
    journey: JourneyConfig

    @classmethod
    def from_yaml(cls, path: Path) -> Config:
        """Load configuration from YAML file."""
        with open(path) as f:
            data = yaml.safe_load(f)
        
        return cls(
            input=InputConfig(
                file=Path(data["input"]["file"]),
                format=data["input"]["format"],
                timezone=ZoneInfo(data["input"]["timezone"]),
            ),
            output=OutputConfig(
                dir=Path(data["output"]["dir"]),
                name=data["output"]["name"],
                formats=data["output"]["formats"],
                video=VideoConfig(**data["output"]["video"]),
            ),
            processing=ProcessingConfig(
                min_move_km=data["processing"]["min_move_km"],
                round_degrees=data["processing"]["round_degrees"],
                flight=FlightConfig(**data["processing"]["flight"]),
            ),
            camera=CameraConfig(
                regions=data["camera"]["regions"],
                transitions=CameraTransitions(**data["camera"]["transitions"]),
                flight=CameraFlightConfig(**data["camera"]["flight"]),
                weights=CameraWeights(**data["camera"]["weights"]),
            ),
            slow_motion=SlowMotionConfig(
                enabled=data["slow_motion"]["enabled"],
                regions=[SlowMotionRegion(**r) for r in data["slow_motion"]["regions"]],
            ),
            style=StyleConfig(
                colors=StyleColors(**data["style"]["colors"]),
                line_widths=StyleLineWidths(**data["style"]["line_widths"]),
                sizes=StyleSizes(**data["style"]["sizes"]),
                tail_dash=data["style"]["tail_dash"],
                vignette=VignetteConfig(**data["style"]["vignette"]),
                timeline_bar=TimelineBarConfig(**data["style"]["timeline_bar"]),
                closing=ClosingConfig(**data["style"]["closing"]),
            ),
            labels=LabelsConfig(
                update_frequency=data["labels"]["update_frequency"],
                max_distance_km=data["labels"]["max_distance_km"],
                cache_file=Path(data["labels"]["cache_file"]),
                manual_tags=data["labels"]["manual_tags"],
            ),
            natural_earth=NaturalEarthConfig(
                data_dir=Path(data["natural_earth"]["data_dir"]),
                countries=NaturalEarthDataset(**data["natural_earth"]["countries"]),
                populated_places=NaturalEarthDataset(**data["natural_earth"]["populated_places"]),
            ),
            journey=JourneyConfig(**data["journey"]),
        )

    def override(self, **kwargs) -> Config:
        """Override configuration values."""
        # Simple override mechanism for CLI arguments
        # You can expand this as needed
        return self

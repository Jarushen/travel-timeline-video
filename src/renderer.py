"""Video rendering."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.animation import FFMpegWriter, HTMLWriter
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from .camera import Camera
from .config import Config
from .labels import LabelManager
from .utils import ensure_zip, make_vignette


class Renderer:
    """Render travel timeline video."""

    def __init__(self, config: Config):
        self.config = config
        self.label_manager = LabelManager(config)

    def render(
        self,
        df: pd.DataFrame,
        plan_i: List[int],
        plan_cam: List[Camera],
        plan_label_override: List[str],
    ):
        """Render video in all configured formats."""
        output_dir = Path(self.config.output.dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        for fmt in self.config.output.formats:
            if fmt == "mp4":
                self._render_mp4(df, plan_i, plan_cam, plan_label_override, output_dir)
            elif fmt == "html":
                self._render_html(df, plan_i, plan_cam, plan_label_override, output_dir)
            elif fmt == "gif":
                self._render_gif(df, plan_i, plan_cam, plan_label_override, output_dir)
            else:
                print(f"Warning: Unsupported format '{fmt}'")

    def _render_mp4(
        self,
        df: pd.DataFrame,
        plan_i: List[int],
        plan_cam: List[Camera],
        plan_label_override: List[str],
        output_dir: Path,
    ):
        """Render MP4 video."""
        output_path = output_dir / f"{self.config.output.name}.mp4"
        print(f"Rendering MP4: {output_path}")

        fig, ax, elements = self._setup_figure(df)
        labels_by_frame = self._precompute_labels(df, plan_i)

        writer = FFMpegWriter(
            fps=self.config.output.video.fps,
            codec=self.config.output.video.codec,
            bitrate=self.config.output.video.bitrate,
            extra_args=[
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-profile:v", "baseline",
                "-level", "3.1"
            ],
        )

        with writer.saving(fig, str(output_path), dpi=self.config.output.video.dpi):
            self._render_frames(
                df, plan_i, plan_cam, plan_label_override, labels_by_frame, ax, elements, writer
            )

        plt.close(fig)
        print(f"Saved: {output_path.resolve()}")

    def _render_html(
        self,
        df: pd.DataFrame,
        plan_i: List[int],
        plan_cam: List[Camera],
        plan_label_override: List[str],
        output_dir: Path,
    ):
        """Render HTML animation."""
        output_path = output_dir / f"{self.config.output.name}.html"
        print(f"Rendering HTML: {output_path}")

        # Create simple HTML with timeline data
        lats = df["lat"].to_numpy(dtype=float)
        lons = df["lon"].to_numpy(dtype=float)
        timestamps = df["timestamp"].astype(str).tolist()

        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <title>{self.config.output.name}</title>
    <meta charset="utf-8">
    <style>
        body {{ margin: 0; padding: 20px; background: {self.config.style.colors.background}; }}
        #map {{ width: 100%; height: 90vh; }}
    </style>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
</head>
<body>
    <div id="map"></div>
    <script>
        const lats = {lats.tolist()};
        const lons = {lons.tolist()};
        const timestamps = {json.dumps(timestamps)};
        
        const map = L.map('map').setView([lats[0], lons[0]], 6);
        L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
            attribution: '© OpenStreetMap contributors'
        }}).addTo(map);
        
        const points = lats.map((lat, i) => [lat, lons[i]]);
        const polyline = L.polyline(points, {{color: '#00ffdc', weight: 2}}).addTo(map);
        
        const marker = L.circleMarker(points[0], {{
            radius: 8,
            fillColor: '#fff',
            color: '#00ffdc',
            weight: 2,
            fillOpacity: 1
        }}).addTo(map);
        
        let currentFrame = 0;
        function animate() {{
            if (currentFrame < points.length) {{
                marker.setLatLng(points[currentFrame]);
                map.panTo(points[currentFrame]);
                currentFrame++;
                setTimeout(animate, {1000 / self.config.output.video.fps});
            }}
        }}
        
        setTimeout(animate, 1000);
    </script>
</body>
</html>
"""
        output_path.write_text(html_content)
        print(f"Saved: {output_path.resolve()}")

    def _render_gif(
        self,
        df: pd.DataFrame,
        plan_i: List[int],
        plan_cam: List[Camera],
        plan_label_override: List[str],
        output_dir: Path,
    ):
        """Render GIF animation."""
        print("GIF rendering not yet implemented. Use 'ffmpeg' to convert MP4 to GIF:")
        mp4_path = output_dir / f"{self.config.output.name}.mp4"
        gif_path = output_dir / f"{self.config.output.name}.gif"
        print(f"  ffmpeg -i {mp4_path} -vf 'fps=10,scale=540:-1' {gif_path}")

    def _setup_figure(self, df: pd.DataFrame):
        """Setup matplotlib figure and elements."""
        import geopandas as gpd
        
        # Ensure Natural Earth data
        ne_cfg = self.config.natural_earth
        data_dir = ne_cfg.data_dir / ne_cfg.countries.shapefile.split("/")[0]
        shp_path = ne_cfg.data_dir / ne_cfg.countries.shapefile
        zip_path = ne_cfg.data_dir / f"{data_dir.name}.zip"
        ensure_zip(ne_cfg.countries.url, zip_path, data_dir, shp_path)

        video_cfg = self.config.output.video
        style = self.config.style

        fig = plt.figure(
            figsize=(video_cfg.width / video_cfg.dpi, video_cfg.height / video_cfg.dpi),
            dpi=video_cfg.dpi,
            facecolor=style.colors.background,
        )
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_facecolor(style.colors.background)

        # Draw world map
        world = gpd.read_file(shp_path)
        if getattr(world, "crs", None) is not None:
            try:
                world = world.to_crs("EPSG:4326")
            except Exception:
                pass
        world.plot(
            ax=ax,
            color=style.colors.land,
            edgecolor=style.colors.border,
            linewidth=0.55,
            zorder=0,
        )

        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(False)

        # Create plot elements
        history_line, = ax.plot(
            [], [],
            lw=style.line_widths.history,
            color=tuple(style.colors.history),
            solid_capstyle="round",
            zorder=2.0,
        )
        tail_glow, = ax.plot(
            [], [],
            lw=style.line_widths.tail_glow,
            color=tuple(style.colors.tail_glow),
            solid_capstyle="round",
            zorder=2.9,
        )
        tail_line, = ax.plot(
            [], [],
            lw=style.line_widths.tail,
            color=tuple(style.colors.tail),
            solid_capstyle="round",
            zorder=3.1,
            linestyle=tuple(style.tail_dash),
        )

        vignette = make_vignette(
            style.vignette.resolution,
            style.vignette.strength,
            style.vignette.power,
        )
        ax.imshow(
            vignette,
            origin="lower",
            extent=[0, 1, 0, 1],
            transform=ax.transAxes,
            interpolation="bilinear",
            zorder=3.6,
        )

        halo = ax.scatter(
            [], [],
            s=style.sizes.halo,
            c=[tuple(style.colors.halo)],
            edgecolors="none",
            zorder=4.5,
        )
        dot = ax.scatter(
            [], [],
            s=style.sizes.dot,
            c=[tuple(style.colors.dot)],
            edgecolors="none",
            zorder=5.0,
        )

        top_box = fig.text(
            0.5, 0.975, "",
            color=(1, 1, 1, 0.97),
            fontsize=16,
            weight="bold",
            ha="center",
            va="top",
            zorder=20,
            bbox=dict(
                boxstyle="round,pad=0.38",
                facecolor=(0, 0, 0, 0.24),
                edgecolor=(1, 1, 1, 0.14),
                linewidth=1,
            ),
        )

        pointer = ax.text(
            0, 0, "",
            fontsize=11,
            color=(1, 1, 1, 0.95),
            ha="left",
            va="bottom",
            zorder=6.0,
            bbox=dict(
                boxstyle="round,pad=0.28",
                facecolor=(0, 0, 0, 0.18),
                edgecolor=(1, 1, 1, 0.10),
                linewidth=1,
            ),
        )

        # Timeline bar
        bar = style.timeline_bar
        bar_track = Rectangle(
            (bar.x, bar.y), bar.width, bar.height,
            transform=fig.transFigure,
            facecolor=(1, 1, 1, 0.10),
            edgecolor=(1, 1, 1, 0.12),
            linewidth=1,
            zorder=18,
        )
        bar_fill = Rectangle(
            (bar.x, bar.y), 0.0, bar.height,
            transform=fig.transFigure,
            facecolor=(0.00, 1.00, 0.86, 0.55),
            edgecolor="none",
            zorder=19,
        )
        fig.patches.extend([bar_track, bar_fill])

        # Month ticks
        for m in range(2, 13):
            ts = pd.Timestamp(
                f"{self.config.journey.year}-{m:02d}-01",
                tz=self.config.input.timezone
            ).tz_convert("UTC")
            frac = self._year_fraction(ts)
            x = bar.x + bar.width * frac
            tick = Line2D(
                [x, x],
                [bar.y - 0.002, bar.y + bar.height + 0.002],
                transform=fig.transFigure,
                color=(1, 1, 1, 0.18),
                linewidth=1,
                zorder=18,
            )
            fig.lines.append(tick)

        cursor = Line2D(
            [bar.x, bar.x],
            [bar.y - 0.003, bar.y + bar.height + 0.003],
            transform=fig.transFigure,
            color=(1, 1, 1, 0.55),
            linewidth=1,
            zorder=20,
        )
        fig.lines.append(cursor)

        date_text = fig.text(
            bar.x, bar.y + bar.date_offset_y, "",
            color=(1, 1, 1, 0.97),
            fontsize=12,
            weight="bold",
            ha="center",
            va="center",
            zorder=22,
            bbox=dict(
                boxstyle="round,pad=0.26",
                facecolor=(0, 0, 0, 0.22),
                edgecolor=(1, 1, 1, 0.12),
                linewidth=1,
            ),
        )

        cut_overlay = Rectangle(
            (0, 0), 1, 1,
            transform=ax.transAxes,
            facecolor=(0, 0, 0, 0.0),
            edgecolor="none",
            zorder=30,
        )
        ax.add_patch(cut_overlay)

        elements = {
            "history_line": history_line,
            "tail_glow": tail_glow,
            "tail_line": tail_line,
            "halo": halo,
            "dot": dot,
            "top_box": top_box,
            "pointer": pointer,
            "bar_fill": bar_fill,
            "cursor": cursor,
            "date_text": date_text,
            "cut_overlay": cut_overlay,
        }

        return fig, ax, elements

    def _render_frames(
        self,
        df: pd.DataFrame,
        plan_i: List[int],
        plan_cam: List[Camera],
        plan_label_override: List[str],
        labels_by_frame: dict,
        ax,
        elements,
        writer,
    ):
        """Render all frames."""
        lats = df["lat"].to_numpy(dtype=float)
        lons = df["lon"].to_numpy(dtype=float)
        
        style = self.config.style
        bar = style.timeline_bar

        N = len(plan_i)
        for f in range(N):
            i = int(plan_i[f])
            c = plan_cam[f]

            # Set camera
            ax.set_xlim(c.lon_min, c.lon_max)
            ax.set_ylim(c.lat_min, c.lat_max)

            end = i + 1
            elements["history_line"].set_data(lons[:end], lats[:end])

            tail_start = max(0, end - style.sizes.tail_length)
            tail_x = lons[tail_start:end]
            tail_y = lats[tail_start:end]
            elements["tail_glow"].set_data(tail_x, tail_y)
            elements["tail_line"].set_data(tail_x, tail_y)

            tstamp = pd.Timestamp(df.loc[i, "timestamp"]).tz_convert("UTC")

            # Determine label
            override = plan_label_override[f]
            if override:
                label = override
            else:
                mtag = self.label_manager.get_manual_tag(tstamp)
                if mtag and str(df.loc[i, "mode"]) != "flight":
                    label = mtag
                else:
                    ff = (f // self.config.labels.update_frequency) * self.config.labels.update_frequency
                    label = labels_by_frame.get(ff, "")
                    label = label.split(",")[0].strip()

            # Update dot/halo
            elements["halo"].set_offsets([[lons[i], lats[i]]])
            elements["dot"].set_offsets([[lons[i], lats[i]]])

            # Top box
            if label:
                elements["top_box"].set_alpha(1.0)
                elements["top_box"].set_text(label)
            else:
                elements["top_box"].set_alpha(0.0)
                elements["top_box"].set_text("")

            # Pointer
            if label:
                elements["pointer"].set_alpha(1.0)
                elements["pointer"].set_text(label)
                dx = (c.lon_max - c.lon_min) * 0.02
                dy = (c.lat_max - c.lat_min) * 0.02
                elements["pointer"].set_position((lons[i] + dx, lats[i] + dy))
            else:
                elements["pointer"].set_alpha(0.0)
                elements["pointer"].set_text("")

            # Timeline
            frac = self._year_fraction(tstamp)
            elements["bar_fill"].set_width(bar.width * frac)
            xcur = bar.x + bar.width * frac
            elements["cursor"].set_xdata([xcur, xcur])

            elements["date_text"].set_text(self._date_str(tstamp))
            x_clamped = max(bar.x + 0.06, min(bar.x + bar.width - 0.06, xcur))
            elements["date_text"].set_position((x_clamped, bar.y + bar.date_offset_y))

            # Closing animation
            close_start = max(0, N - (style.closing.fade_frames + style.closing.cut_frames))
            if f >= close_start:
                t = (f - close_start) / max(1, style.closing.fade_frames - 1)
                t = float(np.clip(t, 0.0, 1.0))
                t_e = 3 * t * t - 2 * t * t * t
                bloom = 1.0 + (style.closing.halo_grow - 1.0) * t_e
                fade = 1.0 - (t ** 1.15)

                elements["halo"].set_sizes([style.sizes.halo * bloom])
                elements["dot"].set_sizes([style.sizes.dot * (0.92 + 0.08 * bloom)])
                elements["halo"].set_alpha(float(0.9 * fade))
                elements["dot"].set_alpha(float(1.0 * fade))
            else:
                elements["halo"].set_sizes([style.sizes.halo])
                elements["dot"].set_sizes([style.sizes.dot])
                elements["halo"].set_alpha(1.0)
                elements["dot"].set_alpha(1.0)

            # Final fade to black
            if f >= N - style.closing.cut_frames:
                t = (f - (N - style.closing.cut_frames)) / max(1, style.closing.cut_frames - 1)
                t = float(np.clip(t, 0.0, 1.0))
                t_e = 3 * t * t - 2 * t * t * t
                elements["cut_overlay"].set_alpha(t_e)
            else:
                elements["cut_overlay"].set_alpha(0.0)

            writer.grab_frame()
            
            if (f + 1) % 100 == 0:
                print(f"  Rendered {f + 1}/{N} frames")

    def _precompute_labels(self, df: pd.DataFrame, plan_i: List[int]) -> dict:
        """Precompute labels for frames."""
        city_col = self.label_manager.pick_city_col(df)
        return self.label_manager.precompute_labels(df, plan_i, city_col)

    def _year_fraction(self, ts_utc: pd.Timestamp) -> float:
        """Convert timestamp to fraction of year."""
        ts = ts_utc.tz_convert(self.config.input.timezone)
        start = pd.Timestamp(
            f"{self.config.journey.year}-01-01", tz=self.config.input.timezone
        )
        end = pd.Timestamp(
            f"{self.config.journey.year + 1}-01-01", tz=self.config.input.timezone
        )
        total = (end - start).total_seconds()
        cur = (ts - start).total_seconds()
        return float(np.clip(cur / total, 0.0, 1.0))

    def _date_str(self, ts_utc: pd.Timestamp) -> str:
        """Format timestamp as date string."""
        ts = ts_utc.tz_convert(self.config.input.timezone)
        return ts.strftime("%d %b")

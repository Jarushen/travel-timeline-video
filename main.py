"""Main entry point for travel timeline video generator."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.camera import CameraController
from src.config import Config
from src.data_loader import DataLoader
from src.journey import JourneyDetector
from src.preprocessor import DataPreprocessor
from src.renderer import Renderer


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Generate cinematic travel timeline videos"
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.yaml"),
        help="Path to configuration file (default: config.yaml)",
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Override input file path",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Override output directory",
    )
    parser.add_argument(
        "--format",
        choices=["mp4", "html", "gif"],
        action="append",
        help="Output format(s) (can specify multiple)",
    )
    parser.add_argument(
        "--duration",
        type=int,
        help="Video duration in seconds",
    )
    parser.add_argument(
        "--fps",
        type=int,
        help="Video frames per second",
    )
    
    args = parser.parse_args()

    # Load configuration
    if not args.config.exists():
        print(f"Error: Configuration file not found: {args.config}")
        print("Create a config.yaml file or specify --config <path>")
        return 1

    config = Config.from_yaml(args.config)

    # Apply CLI overrides
    if args.input:
        config.input.file = args.input
    if args.output:
        config.output.dir = args.output
    if args.format:
        config.output.formats = args.format
    if args.duration:
        config.output.video.duration_seconds = args.duration
    if args.fps:
        config.output.video.fps = args.fps

    print("=" * 60)
    print("Travel Timeline Video Generator")
    print("=" * 60)
    print(f"Input: {config.input.file}")
    print(f"Format: {config.input.format}")
    print(f"Output: {config.output.dir}/{config.output.name}")
    print(f"Formats: {', '.join(config.output.formats)}")
    print(f"Duration: {config.output.video.duration_seconds}s @ {config.output.video.fps} fps")
    print("=" * 60)

    try:
        # Load data
        print("\n1. Loading data...")
        loader = DataLoader(config)
        df = loader.load()
        print(f"   Loaded {len(df)} data points")

        # Preprocess
        print("\n2. Preprocessing data...")
        preprocessor = DataPreprocessor(config)
        df = preprocessor.process(df)
        print(f"   After preprocessing: {len(df)} points")

        # Detect journey phases
        print("\n3. Detecting journey phases...")
        detector = JourneyDetector(config)
        journey_indices = detector.detect_indices(df)
        
        # Ensure flight segments for key transitions
        if journey_indices["i_eu_start"]:
            df = preprocessor.ensure_flight_segment(
                df, journey_indices["i_june7"], journey_indices["i_eu_start"]
            )
            journey_indices = detector.detect_indices(df)
        
        if journey_indices["i_sa_return"] and journey_indices["i_eu_end"]:
            df = preprocessor.ensure_flight_segment(
                df, journey_indices["i_eu_end"], journey_indices["i_sa_return"]
            )
            journey_indices = detector.detect_indices(df)
        
        print(f"   Key date index: {journey_indices['i_june7']}")
        print(f"   Europe start: {journey_indices['i_eu_start']}")
        if journey_indices["i_eu_end"]:
            print(f"   Europe end: {journey_indices['i_eu_end']}")
        if journey_indices["i_sa_return"]:
            print(f"   Return home: {journey_indices['i_sa_return']}")

        # Create camera plan
        print("\n4. Planning camera movements...")
        camera_controller = CameraController(config)
        plan_i, plan_cam, plan_label_override = camera_controller.create_camera_plan(
            df, journey_indices
        )
        print(f"   Created {len(plan_i)} frame camera plan")

        # Render
        print("\n5. Rendering...")
        renderer = Renderer(config)
        renderer.render(df, plan_i, plan_cam, plan_label_override)

        print("\n" + "=" * 60)
        print("✓ Complete!")
        print("=" * 60)
        
        return 0

    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())

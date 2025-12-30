# Travel Timeline Video Generator

Generate cinematic travel timeline videos from GPS data with beautiful animations, camera movements, and city labels.

![Travel Timeline Example](https://via.placeholder.com/800x450?text=Travel+Timeline+Video)

## Features

- 🗺️ **Multiple Input Formats**: CSV, Google Timeline JSON
- 🎥 **Cinematic Camera Movements**: Smooth transitions, zoom-ins on flights, regional focus
- ✈️ **Automatic Flight Detection**: Detect and visualize flights with great circle arcs
- 🏙️ **City Labels**: Offline city detection using Natural Earth data
- 🎨 **Customizable Styling**: Colors, sizes, animations via YAML config
- 📤 **Multiple Output Formats**: MP4, HTML interactive map, GIF
- ⏱️ **Slow Motion Regions**: Emphasize specific journey sections

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/travel_timeline.git
cd travel_timeline

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Basic Usage

1. **Prepare your data**: Create a CSV file with `timestamp`, `lat`, `lon` columns:

```csv
timestamp,lat,lon
2025-01-01 00:00:00+00:00,-26.04974,28.055583
2025-01-01 02:00:00+00:00,-26.024456,28.029178
...
```

2. **Configure** (optional): Edit `config.yaml` to customize your video

3. **Generate video**:

```bash
python main.py
```

Your video will be saved to `output/travel_story_2025.mp4`

## Configuration

The `config.yaml` file controls all aspects of the video generation:

### Input Settings

```yaml
input:
  file: "timeline_points_2025.csv"
  format: "csv"  # or "timeline_json"
  timezone: "Africa/Johannesburg"
```

### Output Settings

```yaml
output:
  dir: "output"
  name: "travel_story_2025"
  formats: ["mp4", "html"]
  video:
    fps: 30
    duration_seconds: 60
    width: 1080
    height: 1920
```

### Camera Regions

Define geographic regions for camera focus:

```yaml
camera:
  regions:
    south_africa: [-35.5, -21.0, 16.0, 33.5]  # [lat_min, lat_max, lon_min, lon_max]
    europe: [33.0, 51.0, 5.0, 46.0]
    world: [-55.0, 72.0, -180.0, 180.0]
```

### Slow Motion

Slow down specific time periods:

```yaml
slow_motion:
  enabled: true
  regions:
    - name: "Road Trip"
      start: "2025-05-26"
      end: "2025-06-03"
      weight: 2.8  # Higher = slower
```

### Visual Style

Customize colors, sizes, and animations:

```yaml
style:
  colors:
    background: "#0b1220"
    land: "#18263a"
    tail: [0.00, 1.00, 0.86, 0.98]
  sizes:
    dot: 85
    tail_length: 260
```

## Command Line Options

```bash
python main.py --help

# Override input file
python main.py --input my_trip_2024.csv

# Change output directory
python main.py --output videos/

# Specify output formats
python main.py --format mp4 --format html

# Adjust duration and fps
python main.py --duration 90 --fps 60
```

## Input Data Formats

### CSV Format

Required columns: `timestamp`, `lat`, `lon`

```csv
timestamp,lat,lon
2025-01-01 00:00:00+00:00,-26.04974,28.055583
2025-01-02 10:30:00+00:00,-26.14523,28.12341
```

Optional columns: `city`, `mode` (for pre-labeled data)

### Google Timeline JSON

Export your Google Timeline data and set `format: "timeline_json"` in config.

## Project Structure

```
travel_timeline/
├── main.py                 # Entry point
├── config.yaml             # Configuration
├── requirements.txt        # Dependencies
├── README.md              # This file
├── src/
│   ├── config.py          # Configuration management
│   ├── data_loader.py     # Load various data formats
│   ├── preprocessor.py    # Data cleaning & flight detection
│   ├── journey.py         # Journey phase detection
│   ├── camera.py          # Camera movements
│   ├── labels.py          # City labeling
│   ├── renderer.py        # Video rendering
│   └── utils.py           # Utility functions
└── data/                  # Natural Earth data (auto-downloaded)
```

## How It Works

1. **Data Loading**: Reads GPS timeline data from CSV or JSON
2. **Preprocessing**: Cleans data, removes duplicates, detects flights
3. **Journey Detection**: Automatically identifies journey phases (regions, transitions)
4. **Camera Planning**: Creates cinematic camera movements with smooth transitions
5. **Labeling**: Matches locations to cities using Natural Earth database
6. **Rendering**: Generates video frames with matplotlib and FFmpeg

## Advanced Usage

### Custom Camera Movements

Edit the camera transition frames in `config.yaml`:

```yaml
camera:
  transitions:
    sa_to_world: 36        # Frames for South Africa → World zoom
    hold_world_out: 18     # Hold world view
    world_to_follow: 14    # World → Follow flight
```

### Manual City Labels

Override automatic city detection for specific dates:

```yaml
labels:
  manual_tags:
    - ["2025-05-25", "2025-05-25", "Kuruman"]
    - ["2025-05-28", "2025-06-01", "Fish River Canyon"]
```

### Export to GIF

After generating MP4, convert to GIF:

```bash
ffmpeg -i output/travel_story_2025.mp4 -vf "fps=10,scale=540:-1" output/travel_story_2025.gif
```

## Dependencies

- Python 3.10+
- pandas, numpy
- matplotlib
- geopandas, shapely
- pyyaml
- FFmpeg (for video encoding)

## Troubleshooting

**Problem**: Natural Earth data download fails  
**Solution**: Manually download from https://www.naturalearthdata.com/ and extract to `data/` folder

**Problem**: Video rendering is slow  
**Solution**: Reduce `duration_seconds`, `fps`, or video resolution in config

**Problem**: Cities not labeled correctly  
**Solution**: Adjust `max_distance_km` in labels config or use `manual_tags`

## Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

MIT License - see LICENSE file for details

## Credits

- Natural Earth for free geographic data
- Inspired by travel visualization projects worldwide

## Support

For issues, questions, or feature requests, please open an issue on GitHub.

---

**Made with ❤️ for travelers who want to relive their journeys cinematically**

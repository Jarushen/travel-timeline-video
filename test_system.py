#!/usr/bin/env python3
"""Quick test of the modular system."""

from pathlib import Path
from src.config import Config
from src.data_loader import DataLoader
from src.preprocessor import DataPreprocessor

def test_basic():
    """Test basic functionality."""
    print("Testing Travel Timeline Video Generator")
    print("=" * 60)
    
    # Load config
    print("\n1. Loading configuration...")
    config = Config.from_yaml(Path("config.yaml"))
    print(f"   ✓ Config loaded: {config.input.file}")
    
    # Check if data file exists
    if not config.input.file.exists():
        print(f"\n   ⚠ Input file not found: {config.input.file}")
        print("   Please create a CSV file with columns: timestamp, lat, lon")
        return False
    
    # Load data
    print("\n2. Loading data...")
    loader = DataLoader(config)
    df = loader.load()
    print(f"   ✓ Loaded {len(df)} data points")
    print(f"   Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    
    # Preprocess
    print("\n3. Preprocessing...")
    preprocessor = DataPreprocessor(config)
    df_processed = preprocessor.process(df)
    print(f"   ✓ After preprocessing: {len(df_processed)} points")
    flights = (df_processed.get('mode', 'normal') == 'flight').sum()
    print(f"   ✓ Detected {flights} flight points")
    
    print("\n" + "=" * 60)
    print("✓ All tests passed! Ready to generate video.")
    print("\nRun: python main.py")
    return True

if __name__ == "__main__":
    try:
        test_basic()
    except Exception as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()

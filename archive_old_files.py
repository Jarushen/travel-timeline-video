#!/usr/bin/env python3
"""Archive old version files to keep repo clean."""

from pathlib import Path
import shutil

def main():
    archive_dir = Path("archive")
    archive_dir.mkdir(exist_ok=True)
    
    # Patterns to archive
    patterns = [
        "animate_*.py",
        "make_story_video_*.py",
        "travel_animation_*.html",
        "travel_story_*.mp4",
        "Timeline.json",
    ]
    
    files_to_archive = []
    for pattern in patterns:
        files_to_archive.extend(Path(".").glob(pattern))
    
    print("Files to archive:")
    for f in files_to_archive:
        if f.is_file():
            print(f"  {f}")
    
    if not files_to_archive:
        print("No files to archive.")
        return
    
    response = input(f"\nArchive {len(files_to_archive)} files to '{archive_dir}'? [y/N]: ")
    
    if response.lower() == 'y':
        for f in files_to_archive:
            if f.is_file():
                dest = archive_dir / f.name
                shutil.move(str(f), str(dest))
                print(f"  Moved: {f} → {dest}")
        print(f"\n✓ Archived {len(files_to_archive)} files")
    else:
        print("Cancelled.")

if __name__ == "__main__":
    main()

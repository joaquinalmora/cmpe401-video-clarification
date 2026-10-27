"""Explicit stages for the preregistered follow-up; see docs/followup-evaluation-plan.md."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from clarify_video.followup import main

if __name__ == '__main__':
    main()

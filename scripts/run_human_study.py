"""Prepare or serve the fixed fresh human comparison; actual answers are manual."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from clarify_video.human_study import main
if __name__=='__main__':main()

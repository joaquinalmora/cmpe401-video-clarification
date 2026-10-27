"""Repository-local launcher, independent of editable-install .pth handling."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from clarify_video.cli import main

if __name__ == '__main__':
    main()

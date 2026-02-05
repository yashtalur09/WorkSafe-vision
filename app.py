#!/usr/bin/env python3
if __name__ == "__main__":
    import sys
    import os
    # Run the Worksafe-vision module directly
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    exec(open("Worksafe-vision/app.py").read())

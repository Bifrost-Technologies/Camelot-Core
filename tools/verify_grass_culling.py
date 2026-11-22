"""Run a read-only reload check via UE's Python commandlet."""
import runpy
import sys
from pathlib import Path
sys.argv=['apply_grass_culling.py','--verify']
runpy.run_path(str(Path(__file__).with_name('apply_grass_culling.py')),run_name='__main__')

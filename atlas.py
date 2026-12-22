"""Python adapter for the adjacent atlas.mjs client. Requires Node 24.11+."""
import json, subprocess, sys
from pathlib import Path

def atlas(*args):
    return json.loads(subprocess.check_output(
        ['node', str(Path(__file__).with_suffix('.mjs')), *args], timeout=35))

if __name__ == '__main__':
    print(json.dumps(atlas(*sys.argv[1:]), indent=2))

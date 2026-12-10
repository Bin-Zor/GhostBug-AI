"""Run with the installed wheel outside the checkout."""
import importlib.metadata
import subprocess
import sys
from pathlib import Path
from ghostbug import __version__
from ghostbug.dashboard import ROOT

assert importlib.metadata.version('ghostbug-ai')==__version__=='1.0.0'
assert all((ROOT/name).is_file() for name in ('index.html','app.js','style.css'))
assert 'V1.0' in (ROOT/'index.html').read_text(encoding='utf-8')
r=subprocess.run([sys.executable,'-m','ghostbug','--version'],capture_output=True,text=True,check=True)
assert r.stdout.strip()==__version__
print('PASS: installed wheel version, CLI and bundled dashboard assets')

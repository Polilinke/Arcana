"""Optional headless Arcana scheduler. Install through the supplied user-level Task Scheduler script."""
from __future__ import annotations
import os
import time
from pathlib import Path

if os.name=="nt":
    appdata=Path(os.environ.get("APPDATA",str(Path.home()/"AppData/Roaming")))
    os.environ.setdefault("ARCANA_DATA_DIR",str(appdata/"com.polilinke.arcana"))

from productivity.api import run_background_service
from arcana_service import _knowledge

def main():
    run_background_service()
    _knowledge()
    while True:
        time.sleep(3600)

if __name__=="__main__":
    main()

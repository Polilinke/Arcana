from __future__ import annotations

import asyncio
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if __name__ == "__main__" and sys.platform == "win32":
    import os
    appdata = Path(os.environ.get("APPDATA", str(Path.home() / "AppData/Roaming")))
    os.environ.setdefault("ARCANA_DATA_DIR", str(appdata / "com.polilinke.arcana"))

import arcana_service
from productivity.api import run_background_service


async def _start() -> None:
    await arcana_service.startup()
    run_background_service()


def main() -> None:
    """Run Arcana's local schedulers and queued task executor without its UI."""
    asyncio.run(_start())
    try:
        while True:
            time.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        asyncio.run(arcana_service.shutdown())


if __name__ == "__main__":
    main()

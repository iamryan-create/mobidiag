#!/usr/bin/env python3
"""Rebuild src/mobidiag/data/apple_devices.json from a clone of AppleDB.

    git clone --depth 1 https://github.com/littlebyteorg/appledb
    python scripts/build_apple_devices.py appledb
"""

import json
import sys
from pathlib import Path

FOLDERS = ("iPhone", "iPad", "iPod touch")
TARGET = Path(__file__).parents[1] / "src/mobidiag/data/apple_devices.json"


def main() -> None:
    devices = {}
    for folder in FOLDERS:
        for path in sorted((Path(sys.argv[1]) / "deviceFiles" / folder).rglob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            identifier = data.get("identifier")
            if isinstance(identifier, list):
                identifier = identifier[0] if identifier else None
            if not identifier or data.get("internal") or identifier in devices:
                continue
            released = data.get("released")
            devices[identifier] = {
                "name": data["name"],
                "chip": data.get("soc") or "",
                "released": min(released) if isinstance(released, list) and released else released or "",
                "colors": [[color["name"], f"#{color['hex']}"] for color in data.get("colors") or []],
            }
    ordered = dict(sorted(devices.items()))
    lines = [f"{json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}" for key, value in ordered.items()]
    TARGET.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")
    print(f"{len(devices)} devices")


if __name__ == "__main__":
    main()

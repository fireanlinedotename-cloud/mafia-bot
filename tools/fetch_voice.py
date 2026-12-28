"""Скачивает записи реплик из списка в webapp/voice.js в webapp/voice/.

Уже скачанные пропускает, ничего не генерирует и кредиты fish.audio не тратит.
"""
import re
import sys
import urllib.request
from pathlib import Path

WEBAPP = Path(__file__).resolve().parent.parent / "webapp"
BASE = "https://platform.r2.fish.audio/tasks/"


def main() -> int:
    source = (WEBAPP / "voice.js").read_text(encoding="utf-8")
    ids = sorted(set(re.findall(r"':'(\d{4}-\d\d-\d\d/[0-9a-f]{32})',", source)))
    failed = []
    for i, name in enumerate(ids):
        target = WEBAPP / "voice" / f"{name}.mp3"
        if target.exists():
            continue
        try:
            request = urllib.request.Request(BASE + name + ".mp3", headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(request, timeout=30).read()
            if len(data) < 1000 or not (data[:3] == b"ID3" or data[0] == 0xFF):
                raise ValueError(f"это не mp3 ({len(data)} байт)")
        except Exception as error:  # остальные файлы всё равно пробуем
            failed.append(f"{name}: {error}")
            if i == 0:
                break
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f"в списке {len(ids)}, не скачано {len(failed)}", *failed, sep="\n")
    return 1 if failed or not ids else 0


if __name__ == "__main__":
    sys.exit(main())

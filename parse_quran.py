#!/usr/bin/env python3
"""
Parser for Elmir Kuliev's Quran translation (.doc → per-surah JSON).

Each surah produces output/<NNN>.json — a flat list of ayah records:
  [{"sura": N, "ayat": N, "text": "..."}, ...]

Source format: plain text produced by antiword, structured as paragraphs
separated by blank lines. Surah headers are centered lines like:
  Сура N «NAME»
followed by an optional subtitle («TRANSLATION»).
Bismillah is an unnumbered paragraph before ayah 1 (except surah 1, where
it is already numbered as ayah 1, and surah 9, which has none).
"""

import json
import re
import subprocess
from pathlib import Path

SOURCE_FILE = Path("elmirkuliev_source/elmirkuliev_translation.doc")
OUTPUT_DIR = Path("output")

SURAH_RE = re.compile(r"Сура\s+(\d+)\s+«([^»]+)»")
AYAH_RE = re.compile(r"^(\d+)\.\s+(.*)", re.DOTALL)
BISMILLAH = "Во имя Аллаха, Милостивого, Милосердного!"


def extract_text(doc_path: Path) -> str:
    result = subprocess.run(
        ["antiword", "-m", "UTF-8.txt", str(doc_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"antiword failed: {result.stderr}")
    return result.stdout


def split_paragraphs(text: str) -> list[str]:
    """Split text into paragraphs and join wrapped lines within each.

    Also splits paragraphs where multiple ayahs are run together without a
    blank line between them (e.g. "нечестивцами.85. Пусть...").
    """
    paragraphs = []
    for block in re.split(r"\n{2,}", text):
        lines = [ln.strip() for ln in block.splitlines()]
        joined = " ".join(ln for ln in lines if ln)
        joined = joined.replace("\xa0", " ")
        if not joined:
            continue
        # Split on embedded ayah boundaries: sentence-end char followed by "N. "
        parts = re.split(r"(?<=[.!?»])\s*(?=\d+\.\s)", joined)
        paragraphs.extend(p.strip() for p in parts if p.strip())
    return paragraphs


def parse_quran(text: str) -> dict[int, list]:
    surahs: dict[int, list] = {}
    current_num = None

    for para in split_paragraphs(text):
        # --- Surah header ---
        m = SURAH_RE.search(para)
        if m:
            current_num = int(m.group(1))
            surahs[current_num] = []
            continue

        if current_num is None:
            continue

        # --- Skip bismillah (unnumbered paragraph before ayahs) ---
        stripped = para.strip()
        if stripped == BISMILLAH:
            continue

        # --- Ayah ---
        m = AYAH_RE.match(stripped)
        if m:
            surahs[current_num].append(
                {"sura": current_num, "ayat": int(m.group(1)), "text": m.group(2).strip()}
            )

    return surahs


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    print(f"Extracting text from {SOURCE_FILE}...")
    text = extract_text(SOURCE_FILE)

    print("Parsing...")
    surahs = parse_quran(text)

    print(f"Found {len(surahs)} surahs. Writing JSON files...")
    for num in sorted(surahs):
        records = surahs[num]
        out_path = OUTPUT_DIR / f"{num:03d}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        print(f"  {out_path}  ({len(records)} ayahs)")

    if len(surahs) != 114:
        print(f"\nWARNING: expected 114 surahs, got {len(surahs)}")
        missing = sorted(set(range(1, 115)) - set(surahs))
        if missing:
            print(f"  Missing: {missing}")

    total = sum(len(v) for v in surahs.values())
    print(f"\nTotal ayahs: {total}")


if __name__ == "__main__":
    main()

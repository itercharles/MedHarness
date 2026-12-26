"""Draw the README's demo clip from what the commands print: docs/assets/pump-demo.gif, and an .mp4 beside it on request.

    uv run --with pillow python scripts/make_demo_clip.py [--mp4 OUT.mp4]

Needs git and medharness on the PATH, a monospaced font (--font), and ffmpeg for --mp4.
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT, MARGIN, LINE, SIZE, CAPTION = 1000, 500, 24, 25, 17, 74
BACK, BAR = "#0d1117", "#1f2937"
TEXT, GREEN = "#e6edf3", "#56d364"

#: (caption, command, seconds to read its output); one that starts with ">" is a request typed to the agent
SCENES = [
    ("You ask your coding agent for a change, in one sentence.",
     "> Log every rate change, so the service team can see what happened.", 1.5),
    ("It drafts the design records: the need, the requirements, the design, the change request.",
     'grep "^title" $(git diff --name-only main -- DHF/)', 5),
    ("Each record links to the one above it and lists what to test. You review the draft.",
     "cat DHF/items/03_srs/SRS-002.yaml", 5.5),
    ("Ordinary code, never a model, checks that records, code and tests agree.",
     "medharness verify impact --cr CR-002 && medharness verify tests --cr CR-002 --junit out", 5),
    ("At release, the documents are generated. Nobody writes them.",
     "ls artifacts/specifications", 4.5),
]


def color(line: str) -> str:
    return GREEN if line.startswith("PASS") else TEXT


def output(command: str, cwd: Path) -> list[tuple[str, str]]:
    """What *command* prints for a person: the JSON a script reads is on stdout, and left out."""
    done = subprocess.run(command, shell=True, cwd=cwd, capture_output=True, text=True)
    text = done.stderr if "medharness" in command else done.stdout
    return [(part, color(line)) for line in text.splitlines()
            for part in textwrap.wrap(line, 92, subsequent_indent="    ", drop_whitespace=True) or [""]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--font", default="/System/Library/Fonts/Menlo.ttc")
    parser.add_argument("--mp4", type=Path)
    args = parser.parse_args()
    font, big = ImageFont.truetype(args.font, SIZE), ImageFont.truetype(args.font, 30)
    frames: list[tuple[Image.Image, int]] = []

    def terminal(lines: list[tuple[str, str]], caption: str, ms: int) -> None:
        image = Image.new("RGB", (WIDTH, HEIGHT), BACK)
        draw = ImageDraw.Draw(image)
        for row, (text, fill) in enumerate(lines):
            draw.text((MARGIN, MARGIN + row * LINE), text, font=font, fill=fill)
        if MARGIN + len(lines) * LINE > HEIGHT - CAPTION:
            raise SystemExit(f"{len(lines)} lines do not fit above the caption")
        draw.rectangle((0, HEIGHT - CAPTION, WIDTH, HEIGHT), fill=BAR)
        draw.text((WIDTH / 2, HEIGHT - CAPTION / 2), caption, font=font, fill=TEXT, anchor="mm")
        frames.append((image, ms))

    def card(lines: list[tuple[str, str]], ms: int) -> None:
        image = Image.new("RGB", (WIDTH, HEIGHT), BACK)
        for row, (text, fill) in enumerate(lines):
            ImageDraw.Draw(image).text((WIDTH / 2, HEIGHT / 2 + (row - (len(lines) - 1) / 2) * 52), text,
                                       font=big, fill=fill, anchor="mm")
        frames.append((image, ms))

    card([("Medical software: every change needs design records.", TEXT), ("Let your AI agent draft them.", GREEN)], 3000)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["bash", str(ROOT / "examples" / "pump-demo.sh")], cwd=tmp, check=True, capture_output=True)
        demo = Path(tmp) / "pump-demo"
        subprocess.run(["git", "checkout", "-q", "4-drafted"], cwd=demo, check=True)
        subprocess.run(["pytest", "-q", "--junit-xml=out/junit.xml"], cwd=demo, check=True, capture_output=True)
        subprocess.run(["medharness", "build", "release", "--release", "1.1.0", "--junit", "out", "--out-dir", "artifacts"],
                       cwd=demo, check=True, capture_output=True)
        for caption, command, seconds in SCENES:
            asked = command.startswith(">")
            shown, printed = (command, []) if asked else (f"$ {command}", output(command, demo))
            for end in range(0, len(shown), 5):
                terminal([(f"{shown[:end]}█", TEXT)], caption, 40)
            terminal([(shown, TEXT)], caption, 300)
            terminal([(shown, TEXT), ("", TEXT), *printed], caption, round(seconds * 1000))
    card([("The agent drafts. Code checks. You decide.", TEXT), ("pip install medharness", GREEN)], 3000)

    print(f"{len(frames)} frames, {sum(ms for _, ms in frames) / 1000:.0f} s")
    gif = ROOT / "docs" / "assets" / "pump-demo.gif"
    gif.parent.mkdir(exist_ok=True)
    # One palette for all frames: the check's output, the pass and the last card hold every color between them.
    palette = Image.new("RGB", (WIDTH, HEIGHT * 3))
    for row, image in enumerate((max(frames, key=lambda f: f[1])[0], frames[-2][0], frames[-1][0])):
        palette.paste(image, (0, HEIGHT * row))
    palette = palette.quantize(64)
    images = [image.quantize(palette=palette, dither=Image.Dither.NONE) for image, _ in frames]
    images[0].save(gif, save_all=True, append_images=images[1:], duration=[ms for _, ms in frames], loop=0, optimize=True)
    print(f"{gif.relative_to(ROOT)}: {gif.stat().st_size // 1024} KB")

    if args.mp4:
        with tempfile.TemporaryDirectory() as tmp:
            entries = []
            for number, (image, ms) in enumerate(frames):
                image.save(Path(tmp) / f"{number}.png")
                entries.append(f"file '{number}.png'\nduration {ms / 1000}\n")
            (Path(tmp) / "list.txt").write_text("".join(entries) + f"file '{len(frames) - 1}.png'\n", encoding="utf-8")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(Path(tmp) / "list.txt"),
                            "-vf", "fps=25,format=yuv420p", "-movflags", "+faststart", str(args.mp4)], check=True)
        print(args.mp4)


if __name__ == "__main__":
    main()

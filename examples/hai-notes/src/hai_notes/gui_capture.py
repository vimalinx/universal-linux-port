from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tkinter as tk
from pathlib import Path

from .core import NotesApp, utc_now
from .gui import NotesWindow


def capture_gui(app: NotesApp, output: Path, *, delay_ms: int = 700, title: str = "HAI Notes Review") -> dict[str, object]:
    """Launch the real Tk human surface and capture its X11 window for review.

    This helper is intended for CI under Xvfb. On Wayland, use the Skill-level
    compositor capture helper instead of attempting to bypass desktop consent.
    """
    if not os.environ.get("DISPLAY"):
        raise RuntimeError("DISPLAY is not set; run this command under xvfb-run or an X11 session")
    scrot = shutil.which("scrot")
    image_import = shutil.which("import")
    if not scrot and not image_import:
        raise RuntimeError("scrot or ImageMagick 'import' is required for deterministic X11 window capture")

    output = output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    root = tk.Tk()
    root.title(title)
    root.geometry("980x620+20+20")
    NotesWindow(root, app)
    result: dict[str, object] = {}
    error: list[BaseException] = []

    def perform() -> None:
        try:
            root.update_idletasks()
            window_id = hex(root.winfo_id())
            if scrot:
                argv = [scrot, "--overwrite", "--window", window_id, str(output)]
                backend = "tk+x11+scrot"
            else:
                argv = [str(image_import), "-window", window_id, str(output)]
                backend = "tk+x11+imagemagick"
            completed = subprocess.run(
                argv,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=20,
            )
            if completed.returncode != 0:
                raise RuntimeError(completed.stderr.strip() or f"{backend} capture failed")
            result.update(
                {
                    "schema": "hai-visual-capture/0.1",
                    "generatedAt": utc_now(),
                    "backend": backend,
                    "windowId": window_id,
                    "output": str(output),
                    "bytes": output.stat().st_size,
                    "stateRevision": app.list_notes()["revision"],
                }
            )
        except BaseException as exc:  # propagate after the Tk loop exits
            error.append(exc)
        finally:
            root.destroy()

    root.after(max(100, delay_ms), perform)
    root.mainloop()
    if error:
        raise error[0]
    metadata = output.with_suffix(output.suffix + ".json")
    metadata.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture the real HAI Notes GUI under X11/Xvfb.")
    parser.add_argument("--state", type=Path)
    parser.add_argument("--output", type=Path, default=Path("review/gui-screenshot.png"))
    parser.add_argument("--delay-ms", type=int, default=700)
    args = parser.parse_args(argv)
    result = capture_gui(NotesApp(args.state), args.output, delay_ms=args.delay_ms)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Local SVG-to-PNG preview rendering (platform-agnostic, zero lark-cli dependency).

Tries headless Chrome/Chromium, rsvg-convert, or optional whiteboard-cli (if LFIG_WBCLI
is set or installed) so diagrams can be visually inspected locally for Markdown, blogs,
slides, MkDocs, or Feishu.
"""
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

CHROME_CANDIDATES = (
    os.environ.get('EDITORIAL_FIGURE_CHROME', ''),
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    shutil.which('google-chrome') or '',
    shutil.which('chromium') or '',
    shutil.which('chromium-browser') or '',
)
WBCLI = shlex.split(os.environ.get('LFIG_WBCLI', ''))


class ToolError(RuntimeError):
    pass


def _svg_size(svg_path):
    txt = Path(svg_path).read_text(encoding='utf-8', errors='replace')[:2000]
    m = re.search(r'viewBox="[^"]*?\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)"', txt)
    if m:
        return int(float(m.group(1))), int(float(m.group(2)))
    wm = re.search(r'\bwidth="(\d+(?:\.\d+)?)"', txt)
    hm = re.search(r'\bheight="(\d+(?:\.\d+)?)"', txt)
    if wm and hm:
        return int(float(wm.group(1))), int(float(hm.group(2)))
    return 1200, 720


def _run(cmd, timeout=180):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError as e:
        raise ToolError(f'{cmd[0]} not found') from e
    except subprocess.TimeoutExpired as e:
        raise ToolError(f'{" ".join(cmd[:4])} timed out after {timeout}s') from e


def render_png(svg_path, png_path):
    """Render SVG to PNG locally using Chrome/Chromium, rsvg-convert, or optional LFIG_WBCLI."""
    svg_abs = os.path.abspath(svg_path)
    png_abs = os.path.abspath(png_path)
    os.makedirs(os.path.dirname(png_abs) or '.', exist_ok=True)

    if WBCLI:
        r = _run(WBCLI + ['-i', svg_abs, '-f', 'svg', '-o', png_abs])
        if r.returncode == 0 and os.path.exists(png_abs):
            return png_abs
        raise ToolError(f'LFIG_WBCLI render failed: {(r.stderr or r.stdout)[-400:]}')

    rsvg = shutil.which('rsvg-convert')
    if rsvg:
        r = _run([rsvg, '-z', '2', '-o', png_abs, svg_abs])
        if r.returncode == 0 and os.path.exists(png_abs):
            return png_abs

    chrome = next((c for c in CHROME_CANDIDATES if c and os.path.exists(c)), None)
    if chrome:
        w, h = _svg_size(svg_abs)
        cmd = [
            chrome,
            '--headless=new',
            '--disable-gpu',
            '--hide-scrollbars',
            f'--window-size={max(w, 400)},{max(h, 240)}',
            '--force-device-scale-factor=2',
            f'--screenshot={png_abs}',
            Path(svg_abs).as_uri(),
        ]
        r = _run(cmd, timeout=60)
        if r.returncode == 0 and os.path.exists(png_abs):
            return png_abs

    raise ToolError(
        'no local SVG renderer found (install Chrome/Chromium or rsvg-convert, or set LFIG_WBCLI; '
        'pass --no-render to build SVG only)'
    )

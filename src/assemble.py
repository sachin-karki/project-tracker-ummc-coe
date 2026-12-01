"""Assemble the single-file tracker: template + data JSON + embedded fonts.

Usage: python3 -I assemble.py <template.html> <data.json> <fonts_dir> <out.html>
"""
import sys, base64, pathlib

template, data_path, fonts_dir, out = sys.argv[1:5]
html = pathlib.Path(template).read_text(encoding="utf-8")
data = pathlib.Path(data_path).read_text(encoding="utf-8")
fonts = pathlib.Path(fonts_dir)

def face(family, file, style, weights):
    b64 = base64.b64encode((fonts / file).read_bytes()).decode("ascii")
    return (f'@font-face {{ font-family: "{family}"; font-style: {style}; font-weight: {weights}; '
            f'font-display: swap; src: url(data:font/woff2;base64,{b64}) format("woff2"); }}')

faces = "\n".join([
    face("Public Sans", "public-sans-latin-wght-normal.woff2", "normal", "100 900"),
    face("Source Serif 4", "source-serif-4-latin-wght-normal.woff2", "normal", "200 900"),
    face("Source Serif 4", "source-serif-4-latin-wght-italic.woff2", "italic", "200 900"),
])

# keep the JSON from closing the script element early
data = data.replace("</", "<\\/")
assert "__DATA__" in html and "/*__FONTS__*/" in html
html = html.replace("/*__FONTS__*/", faces).replace("__DATA__", data)
pathlib.Path(out).write_text(html, encoding="utf-8")
print(f"wrote {out}: {len(html.encode('utf-8'))/1024:.0f} KB")

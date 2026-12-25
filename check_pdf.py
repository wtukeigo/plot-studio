"""Check single-page PDF width and embedding with Poppler."""
import argparse
import os
import subprocess
import re
from pathlib import Path


def check(pdf, width):
    def read(cmd):
        return subprocess.check_output([cmd, str(pdf.resolve())], text=True,
                                       env=dict(os.environ, LC_ALL="C"))
    info = read("pdfinfo")
    fonts = read("pdffonts").splitlines()[2:]
    size = re.search(r"Page size:\s+([0-9.]+) x ([0-9.]+)", info)
    if not size or not re.search(r"Pages:\s+1\s*$", info, re.M):
        raise ValueError("expected a single figure page")
    mm = float(size[1])*25.4/72
    print(pdf, round(mm, 2), "mm", len(fonts), "fonts")
    if not fonts or any(row.split()[-5] != "yes" or "Type 3 " in row for row in fonts):
        raise ValueError("check missing, unembedded or Type 3 fonts")
    if width is not None and abs(mm-width) > .2:
        raise ValueError("unexpected page width")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf",type=Path,nargs="+")
    parser.add_argument("--width-mm",type=float)
    args = parser.parse_args()
    for pdf in args.pdf:
        check(pdf,args.width_mm)

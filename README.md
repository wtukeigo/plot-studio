# Plot Studio

[日本語](README.ja.md)

Turn histograms and CSV tables into figures for papers and slides. Choose a style, change colors, axes and labels, and see the result at once. Save PDF, SVG, PNG, or one Python script that draws the same figure again. Everything runs on your own Mac, offline.

![Two histograms with error bars and their ratio, with the settings on the right](docs/screenshot-en.png)

## Install

You need a Mac and Python 3.11 or later with Tk. Python from [python.org](https://www.python.org/downloads/) includes Tk; with Homebrew, also install `python-tk`. Download the source from the [latest release](https://github.com/wtukeigo/plot-studio/releases/latest), unzip it, and run this in the folder:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python studio.py
```

To open it from Spotlight, Finder or the Dock like any other app, build a small app for the Python you just prepared. This needs the Xcode Command Line Tools (`xcode-select --install`):

```bash
bash macos/install.sh
```

It creates `~/Applications/HEP Plot Studio.app`. The app uses this Python, so run the command again if you move the folder or update Python. Give another Python as an argument if you do not use `.venv`: `bash macos/install.sh /path/to/python`.

## First steps

The app opens with a made-up example of data and prediction with their ratio.

1. Choose a **Style** at the top right: paper, black and white, slides 16:9, and others. It sets the size, fonts, colors and markers together.
2. Open your data with ⌘O: a histogram from [ROOT Studio](https://github.com/wtukeigo/root-studio), or a CSV file. For a CSV you choose the columns for X, Y and the errors.
3. Add more series with ⌘L, up to seven.
4. Change labels and limits under **Axes**. Text between dollar signs is mathematics: `Energy $E$ [MeV]`.
5. Save the figure with ⌘E.

The preview has the same proportions, fonts and lines as the saved figure. A value that cannot be used is reported at the bottom, and the figure stays as it was. ⌘Z undoes every change. The language follows your system; change it in the View menu.

## Save

| | What you get |
|---|---|
| **Save figure** | PDF, SVG, or PNG at 300 dpi |
| **Copy image** | A PNG on the clipboard, to paste into slides |
| **Save project** (⌘S) | JSON with the data and all settings, to continue later |
| **Export Python** | One script with the data inside. Running it needs NumPy and Matplotlib, and writes PDF, SVG and PNG next to the script |

If [Poppler](https://poppler.freedesktop.org/) is installed, every saved PDF is checked for its width and embedded fonts. Compare the figure with the rules of your journal yourself.

## What is drawn

- A histogram shows Σw with errors √Σw². **Divide by bin width** divides both. Values outside the range are listed on the left, not drawn.
- The ratio uses the raw sums of two histograms with the same bins. Bins with a zero denominator are marked ×. Errors are propagated only if you turn on **Independent samples**; do that only when the two do not share events, so not for “before” and “after” the same cuts. Correlated errors are not supported.
- On a log axis, a value of zero cannot be drawn. Empty bins are left out.
- CSV values are drawn as they are: they are not binned, and units are not converted.

## CSV

UTF-8, with different column names in the first row. Errors are absolute and must not be negative. Leave the error columns empty if there are none.

## Test

```bash
bash tests/run.sh            # drawing and text
bash tests/run.sh --window   # also drives the real window
```

`texts.py` holds the Japanese text of the app. Japanese labels in a figure use the BIZ UD or Hiragino fonts of macOS. Tested on a Mac with Apple silicon, Python 3.12 and Tk 8.6. Intel Macs, Windows and Linux have not been tested.

Part of [hep-tools](https://github.com/wtukeigo/hep-tools), small apps for particle physics.

## License

[MIT License](LICENSE). Python and the packages are separate programs and are not included; see [THIRD_PARTY.md](THIRD_PARTY.md).

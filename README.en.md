# How Linux Works — Persian edition

<img src="docs/cover.jpg" alt="Cover of the Persian edition" width="220">

Persian translation by Mohammad Mehdinejad of *How Linux Works: What Every Superuser Should Know*, 3rd Edition, by Brian Ward.

**Official website: [howlinuxworks.ir](https://howlinuxworks.ir)**, where the latest corrections are published.

## Download

| File | Description |
|---|---|
| [**Download the book (PDF)**](https://github.com/linux-command-line/how-linux-works-fa/releases/latest/download/how-linux-works-fa.pdf) | The complete Persian translation, 727 pages including the cover |
| [Download the print cover](https://github.com/linux-command-line/how-linux-works-fa/releases/latest/download/cover_wrap.pdf) | Back cover, spine and front cover (`cover_wrap.pdf`) |

All versions are listed on the [releases page](https://github.com/linux-command-line/how-linux-works-fa/releases). The text of the book is in Persian.

[فارسی](README.md)

## Contents
- `book/src/fa/`: Persian text, one Markdown file per section
- `book/glossary/`: glossary (332 terms), readable copy in [docs/glossary.md](docs/glossary.md)
- `book/assets/`: cover, vector figures, fonts
- `tools/`: build and quality checks

## Build
Requires Python 3.10+, pandoc and Playwright Chromium.

```bash
pip install -r requirements.txt && playwright install chromium
make check pdf proof
```

## Rights
The Persian translation and project materials are licensed under [Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International (CC BY-NC-ND 4.0)](https://creativecommons.org/licenses/by-nc-nd/4.0/): non-commercial, unmodified redistribution with attribution. The original work is Copyright © 2021 Brian Ward; rights in it remain with their owners. See [LICENSE](LICENSE).

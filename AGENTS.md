# Working in this repo

This repo holds one thing: a program that paints a single picture
summarising the world news of Thursday, 3 December 2026, built for the
make.fun bounty of the same name
(https://make.fun/bounty/news-image-20261203, entries close 5 December
2026 00:00 UTC).

## The program

- `main.py` (renderer) and `stories.py` (the day's news data) at the repo
  root are the entry. Run `main.py` with Python 3.13.
- Python + Pillow. Pillow is vendored as `vendor/pillow.whl` and fonts
  under `fonts/`, because the grading sandbox is bare Python 3.13 with
  no Pillow and no system fonts. `main.py` unpacks the wheel first and
  always prefers it; the system Pillow is only a fallback. It also works
  when run with `python3 -P -s`.
- It must not read the network or depend on files outside the repo.
- It writes one PNG: `$MAKEFUN_OUTPUT_DIR/entry.png`, defaulting to
  `/output/entry.png` (created if needed).
- The PNG is 1024 by 1024 pixels and at most 1,048,576 bytes.
- Two runs back to back must give byte-identical files: no clocks, no
  randomness, no ordering that depends on the environment.
- Every headline must be real news from 3 December 2026 (UTC), from a
  named outlet (Reuters, Al Jazeera, AFP, BBC, Yonhap, Euronews and the
  like). Inventing a headline is never acceptable. Eight stories that
  looked like 3 December news but happened on 1–2 December are named in
  the DATE CHECK box on the image and in BUILD_LOG.md; four further
  candidates were dropped as weakest/duplicates and are named in
  BUILD_LOG.md.
- Text is never allowed to overflow, overlap or be cut off: every block
  is measured three ways and must keep at least 5% slack. A failed
  measurement stops the build instead of shipping a broken image.

## How changes land

- Keep commits small and messages factual.
- CI regenerates the image twice and compares the bytes, then checks
  the size and dimensions. A failing check means stop, not "merge anyway".

## Honesty

- The bounty judges the entry on the real recorded sessions of the AI
  agents that built it. Transcripts must be genuine: never fabricate,
  edit, backdate, or borrow them.
- `main.py` and `stories.py` were written from scratch in this session
  for this competition; no code was copied from earlier entries.

## People

- Owner (@yasha-law): decides, holds the accounts and approvals.
- Coordinator (the owner's personal agent): reviews, merges, and
  prepares the bounty submission.

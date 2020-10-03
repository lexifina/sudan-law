"""Recreate the Official English Version of the Juba Agreement for Peace in Sudan (3 October 2020), which the
Constitutional Document for the Transitional Period (Amendment) 2020 made part of the Constitutional Document,
and its commit.

Run from the repository root:

    python -X utf8 tools/constitution/juba_agreement.py --src DIR             # write the folder
    python -X utf8 tools/constitution/juba_agreement.py --src DIR --check     # also verify it
    python -X utf8 tools/constitution/juba_agreement.py --src DIR --commit    # write, verify and commit on HEAD

What it does:

1. Source: the Official English Version as published by the United Nations Peacemaker
   (URL below; 245-page PDF with a text layer). It is downloaded into DIR unless already there, and its sha256
   is compared with the value below. Its first note says the text is the Official English Version under
   Title 8, Article 14 of the Agreement; that article makes the Arabic and English versions official and the
   Arabic text prevail in a dispute.
2. Text: `pdftotext -enc UTF-8` reads the pages: the default mode gives one line per paragraph but drops
   hyphens at line ends, so the paragraphs are rebuilt from the `-raw` printed lines, keeping hyphens as printed
   (a page whose two readings do not align keeps its printed lines). Title 9 (the implementation matrices, which are
   tables) is read with `-layout` and kept in fenced blocks so its columns stay readable. The running header and
   the "Page N of 242" footer of every page (and the print timestamp on the last pages) are dropped; the cover and the table of contents (pages 1-3) are
   not copied. Every other line is kept as printed, one paragraph per line.
3. Writes international/juba-agreement-for-peace-in-sudan/ (a reference text the Constitutional Document
   incorporates): preamble.md, one file per Title (title-NN.md), one per chapter of Titles 2 and 3
   (title-NN-chapter-NN.md), signatories.md, witnesses.md, guarantors.md and README.md.
4. --check: (a) every file equals its source segment after whitespace normalisation ("N/N match");
   (b) if pypdf is installed, an independent reading: the non-space characters of the files, in order, equal
   those of pypdf's text of the same pages (for Title 9, the same characters in any order, since the two
   readers order table cells differently).
5. --commit: one commit (Kind: reference). Author: the signatories (the Transitional Government of Sudan and the
   Parties to the Peace Process), dated noon in Khartoum on 2020-10-03, the day of signature; committer:
   Lexifina, dated now.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / 'international' / 'juba-agreement-for-peace-in-sudan'
URL = 'https://peacemaker.un.org/sites/default/files/document/files/2024/05/juba20agreement20for20peace20in20sudan.pdf'
PAGE = 'https://peacemaker.un.org/en/node/9903'
SHA256 = 'bc77d6c7f14ba9c253887318b186ffae4b8e1f0d768a882fd802709b49be33e9'
PDF = 'juba_en.pdf'

HEADER = re.compile(r'^JUBA AGREEMENT FOR PEACE IN SUDAN\s*[–-]\s*OFFICI?AL ENGLISH VERSION')
STAMP = re.compile(r'^\d+/\d+/\d{4} \d+:\d\d:\d\d [AP]M$')
FOOTER = re.compile(r'^Page \d+ of 242$')

# (file, title, first PDF page index (0-based), first kept line on that page (0-based, after header removal)).
# Each segment runs to the start of the next. Title 9 is read with -layout.
SEGMENTS = [
    ('preamble', 'Preamble', 3, 0),
    ('title-01', 'Title 1. Agreement on National Issues', 5, 0),
    ('title-02', 'Title 2. Darfur Agreement', 14, 0),
    ('title-02-chapter-01', 'Title 2, Chapter 1: Power Sharing Protocol', 14, 4),
    ('title-02-chapter-02', 'Title 2, Chapter 2: Wealth Sharing Protocol', 22, 0),
    ('title-02-chapter-03', 'Title 2, Chapter 3: Justice, Accountability, and Reconciliation Protocol', 29, 0),
    ('title-02-chapter-04', 'Title 2, Chapter 4: Compensation and Reparations Protocol', 35, 0),
    ('title-02-chapter-05', 'Title 2, Chapter 5: Internally Displaced Persons and Refugees Protocol', 38, 1),
    ('title-02-chapter-06', 'Title 2, Chapter 6: Nomads and Herders Sector in the Darfur Region Protocol', 43, 0),
    ('title-02-chapter-07', 'Title 2, Chapter 7: Land and Hawakeer Protocol', 45, 0),
    ('title-02-chapter-08', 'Title 2, Chapter 8: Permanent Ceasefire and Final Security Agreement Protocol', 48, 0),
    ('title-03', 'Title 3. Two Areas Track Agreement', 76, 0),
    ('title-03-chapter-01', 'Title 3, Chapter 1: Humanitarian Assistance and Cessation of Hostilities', 76, 4),
    ('title-03-chapter-02', 'Title 3, Chapter 2: Framework Agreement for the Two Areas', 80, 0),
    ('title-03-chapter-03', 'Title 3, Chapter 3: Political Issues Agreement', 93, 0),
    ('title-03-chapter-04', 'Title 3, Chapter 4: Final Security Arrangements', 111, 0),
    ('title-04', 'Title 4. Eastern Sudan Track Agreement', 132, 0),
    ('title-05', 'Title 5. Northern Track Agreement', 141, 0),
    ('title-06', 'Title 6. Agreement of the Central Track', 148, 0),
    ('title-07', 'Title 7. Security Arrangements Agreement (Third Front - Tamazuj)', 150, 0),
    ('title-08', 'Title 8. Final Provisions', 158, 0),
    ('title-09', 'Title 9. Implementation Matrices', 160, 0),
    ('title-10', 'Title 10. Annexes', 224, 0),
    ('signatories', 'Signatories', 241, 0),
    ('witnesses', 'Witnesses', 243, 0),
    ('guarantors', 'Guarantors', 244, 0),
]
END_PAGE = 245
LAYOUT = {'title-09'}


def fetch(src: Path) -> Path:
    src.mkdir(parents=True, exist_ok=True)
    pdf = src / PDF
    if not pdf.exists():
        req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=180) as r:
            pdf.write_bytes(r.read())
    got = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if got != SHA256:
        sys.exit(f'sha256 mismatch for {pdf}: {got}')
    return pdf


def clean(line: str) -> str:
    """Drops the running header (on the last pages followed by a print timestamp) and the page footer."""
    line = HEADER.sub('', line.strip()).strip()
    return '' if FOOTER.match(line) or STAMP.match(line) else line


def read(pdf: Path, mode: list[str]) -> list[list[str]]:
    out = subprocess.run(['pdftotext', '-enc', 'UTF-8', *mode, str(pdf), '-'], capture_output=True,
                         check=True).stdout.decode('utf-8')
    res = []
    for pg in out.split('\f'):
        if '-layout' in mode:
            res.append([l.rstrip() for l in pg.split('\n') if clean(l)])
        else:
            res.append([c for c in (clean(l) for l in pg.split('\n')) if c])
    return res


def key(s: str) -> str:
    return re.sub(r'[\s\-]', '', s)


def join(lines: list[str]) -> str:
    """Joins printed lines into one paragraph. A line ending in a hyphen after a letter is joined without a space,
    keeping the hyphen as printed (Anti- / Corruption -> Anti-Corruption)."""
    text = ''
    for l in lines:
        text += l if not text or re.search(r'\w-$', text) else ' ' + l
    return text


def paragraphs(raw: list[str], default: list[str]) -> list[str]:
    """pdftotext's default mode gives one line per paragraph but drops line-end hyphens; -raw keeps the hyphens
    but gives printed lines. Group the raw lines by the default paragraphs; if a page does not align, keep its
    printed lines as they are."""
    out, k = [], 0
    for d in default:
        group = []
        while k < len(raw) and len(key(''.join(group))) < len(key(d)):
            group.append(raw[k])
            k += 1
        if key(''.join(group)) != key(d):
            return list(raw)
        out.append(join(group))
    return out if k == len(raw) else list(raw)


def pages(pdf: Path, layout: bool) -> list[list[str]]:
    if layout:
        return read(pdf, ['-layout'])
    raw, default = read(pdf, ['-raw']), read(pdf, [])
    return [paragraphs(r, d) for r, d in zip(raw, default)]


def segments(pdf: Path) -> dict[str, list[str]]:
    raw, lay = pages(pdf, False), pages(pdf, True)
    out = {}
    for k, (name, _, p0, l0) in enumerate(SEGMENTS):
        p1, l1 = (SEGMENTS[k + 1][2], SEGMENTS[k + 1][3]) if k + 1 < len(SEGMENTS) else (END_PAGE, 0)
        src = lay if name in LAYOUT else raw
        lines = []
        for p in range(p0, p1 + 1):
            pl = src[p] if p < len(src) else []
            a = l0 if p == p0 else 0
            b = l1 if p == p1 else len(pl)
            lines.extend(pl[a:b])
        out[name] = lines
    return out


def render(name: str, lines: list[str]) -> str:
    if name in LAYOUT:
        return '```text\n' + '\n'.join(lines) + '\n```\n'
    return '\n\n'.join(lines) + '\n'


def readme(sha: str) -> str:
    rows = '\n'.join(f'- `{n}.md`: {t}' for n, t, _, _ in SEGMENTS)
    return f'''# Juba Agreement for Peace in Sudan (3 October 2020): Official English Version

Reference text named by the constitution. Signed in Juba on 3 October 2020 between the Transitional Government of
Sudan and the Parties to the Peace Process, with the Republic of South Sudan, the Republic of Chad and the United
Arab Emirates as guarantors. The Constitutional Document for the Transitional Period (Amendment) 2020 (Official
Gazette special issue No. 1908, in force 2020-11-02) incorporates it into the Constitutional Document of 2019
(see `دساتير/2020-الوثيقة-الدستورية-للفترة-الانتقالية-تعديل-النص-الرسمي-OCR/`).

Text: the Official English Version, from the United Nations Peacemaker ({PAGE}; PDF {URL}, sha256 `{sha}`).
Its first note reads: "The text herein represents the Official English Version of the Juba Agreement for Peace in
Sudan and shall be used as such in accordance with Title 8, Article 14 of this Agreement. [...] Bracketed language
appearing herein does not appear in the Original Arabic text, but is included in this Official English Version to
enhance the clarity of certain provisions when read in English." Under Title 8, Article 14 the Arabic and English
versions are both official and the Arabic text prevails in a dispute. The Arabic text is not held here.

Each line of the printed text is one paragraph; the running header, page footers, cover and table of contents are
left out. Title 9 (implementation matrices, tables) keeps the printed column layout in fenced blocks. Reproduce
with `tools/constitution/juba_agreement.py`.

{rows}
'''


def write(pdf: Path) -> dict[str, list[str]]:
    segs = segments(pdf)
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name, lines in segs.items():
        (FOLDER / f'{name}.md').write_text(render(name, lines), encoding='utf-8', newline='\n')
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    (FOLDER / 'README.md').write_text(readme(sha), encoding='utf-8', newline='\n')
    return segs


def norm(s: str) -> str:
    return re.sub(r'\s+', ' ', s).strip()


def check(pdf: Path, segs: dict[str, list[str]]) -> bool:
    ok = 0
    for name, lines in segs.items():
        text = (FOLDER / f'{name}.md').read_text(encoding='utf-8')
        if name in LAYOUT:
            text = text.removeprefix('```text\n').removesuffix('```\n')
        if norm(text) == norm(' '.join(lines)):
            ok += 1
    print(f'files: {ok}/{len(segs)} match')
    good = ok == len(segs)
    try:
        import pypdf
    except ImportError:
        print('pypdf not installed: independent reading skipped')
        return good
    r = pypdf.PdfReader(str(pdf))
    strip = lambda s: re.sub(r'\s+', '', s)

    def page_text(i: int) -> str:
        t = r.pages[i].extract_text()
        t = re.sub(r'JUBA AGREEMENT FOR PEACE IN SUDAN\s*[–-]\s*OFFICI?AL ENGLISH VERSION', '', t)
        t = re.sub(r'\d+/\d+/\d{4} \d+:\d\d:\d\d [AP]M', '', t)
        return re.sub(r'Page \d+ of 242', '', t)

    def files(names) -> str:
        return ''.join(strip((FOLDER / f'{n}.md').read_text(encoding='utf-8').replace('```text', '').replace('```', ''))
                       for n in names)

    i9 = [n for n, *_ in SEGMENTS].index('title-09')
    before = ''.join(strip(page_text(i)) for i in range(3, SEGMENTS[i9][2]))
    matrices = ''.join(strip(page_text(i)) for i in range(SEGMENTS[i9][2], SEGMENTS[i9 + 1][2]))
    after = ''.join(strip(page_text(i)) for i in range(SEGMENTS[i9 + 1][2], END_PAGE))
    a = files([n for n, *_ in SEGMENTS[:i9]]) == before
    b = collections.Counter(files(['title-09'])) == collections.Counter(matrices)
    c = files([n for n, *_ in SEGMENTS[i9 + 1:]]) == after
    print(f'independent reading (pypdf): before Title 9 {a}; Title 9 same characters {b}; after Title 9 {c}')
    return good and a and b and c


MESSAGE = f'''Juba Agreement for Peace in Sudan (2020): Official English Version, reference text

Juba Agreement for Peace in Sudan of 3 October 2020, Official English Version, under international/ as a
reference text: the Constitutional Document for the Transitional Period (Amendment) 2020 incorporates it.

In-force: 2020-10-03
In-force-basis: date of signature in Juba; incorporated into the Constitutional Document by the Constitutional Document for the Transitional Period (Amendment) 2020, in force 2020-11-02
Source: {URL}
Source-status: Official English Version (Title 8, Article 14), as published by the United Nations Peacemaker; the Arabic text prevails
Kind: reference
'''


def commit() -> None:
    env = dict(os.environ, GIT_AUTHOR_NAME='Transitional Government of Sudan and the Parties to the Peace Process',
               GIT_AUTHOR_EMAIL='juba-peace-agreement-2020@peacemaker.un.org.invalid',
               GIT_AUTHOR_DATE='2020-10-03T12:00:00+0200',
               GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='sudan-law@lexifina.com')
    env.pop('GIT_COMMITTER_DATE', None)
    rel = FOLDER.relative_to(ROOT).as_posix()
    subprocess.run(['git', '-C', str(ROOT), 'add', '--sparse', '--', rel, 'tools/constitution/juba_agreement.py'],
                   check=True, env=env)
    subprocess.run(['git', '-C', str(ROOT), '-c', 'user.name=Lexifina', '-c', 'user.email=sudan-law@lexifina.com',
                    'commit', '-q', '-F', '-'], input=MESSAGE.encode('utf-8'), check=True, env=env)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', type=Path, required=True, help='folder for the source PDF (downloaded if missing)')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    pdf = fetch(a.src)
    segs = write(pdf)
    if a.check or a.commit:
        if not check(pdf, segs):
            return 1
    if a.commit:
        commit()
    return 0


if __name__ == '__main__':
    sys.exit(main())

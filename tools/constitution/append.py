"""Recreate the Arabic official text of the two 2025 amendments of the Constitutional Document for the
Transitional Period 2019, and their commits.

Run from the repository root, with standard-library Python:

    python tools/constitution/append.py                      # write the two folders under دساتير/
    python tools/constitution/append.py --check --src DIR    # check the sources and the folders
    python tools/constitution/append.py --check --src DIR --ocr OCRDIR   # also compare with an OCR reading
    python tools/constitution/append.py --commit             # write and commit both, oldest first, on HEAD

What it does:

1. Sources: the Official Gazette special issues that print the two amending instruments, as the Ministry
   of Justice publishes them: No. 1960 of 15 March 2025 (https://www.moj.gov.sd/files/download/425) and
   No. 1963 of 15 June 2025 (https://www.moj.gov.sd/files/download/441). --check downloads them into DIR
   unless they are already there, and compares their sha256 with the values below. Both are scans with
   no text layer, so their text is transcribed in amendment-2025-02-19.md and amendment-2025-05-18.md
   next to this script; each "### <name>" block of a transcription is one file of its folder.
2. Writes one folder per instrument, beside the 2020 amendment already in the repository:
     دساتير/2025-الوثيقة-الدستورية-للفترة-الانتقالية-تعديل-النص-الرسمي-العدد-1960/
     دساتير/2025-الوثيقة-الدستورية-للفترة-الانتقالية-تعديل-النص-الرسمي-العدد-1963/
   with ديباجة.md (title and enacting words), مادة-001.md, مادة-002.md (the opening words of article 2),
   مادة-002-بند-NN-<label>.md (one file per lettered item of article 2, in printed order),
   شهادة.md (the certificate of adoption) and README.md.
3. --check: (a) sha256 of the two PDFs; (b) every file of each folder equals its transcription block,
   whitespace normalised ("N/N match"); (c) the item labels run in the printed order; (d) with --ocr,
   the words of each transcription against a tesseract (ara) reading of the same pages, OCRDIR holding
   p425-NN.txt and q441-NN.txt for the page numbers (first line, the running header, is skipped).
4. --commit: one commit per instrument, oldest first. Author: the instrument, dated noon in Khartoum on
   the day it took effect; committer: Lexifina, dated now and never before HEAD.

The 2019 Document itself (English translation, 2019 and 2020 versions) and the 2020 amendment are not
touched. No consolidated Arabic text is written: the copy of No. 1960 lacks the items between (ت) and
(ظ) of article 2 (see the folder README).

The Arabic official text of the 2019 Document itself, one file per article, in its 2019 version and as
amended in 2020, is written and committed by charter_ar.py next to this script (see its docstring).
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
RETRIEVED = '2026-12-10'
BASE = 'دساتير/2019-الوثيقة-الدستورية-للفترة-الانتقالية'

ACTS = [
    {
        'key': '1960',
        'transcription': 'amendment-2025-02-19.md',
        'folder': 'دساتير/2025-الوثيقة-الدستورية-للفترة-الانتقالية-تعديل-النص-الرسمي-العدد-1960',
        'url': 'https://www.moj.gov.sd/files/download/425',
        'pdf': 'moj-425.pdf',
        'sha256': 'ae76233c736c4c8b7ad8b5ded36a93e60bd5b770d0db738a3be3acd6fdfc9f16',
        'ocr': ('p425', 3, 14),
        'in_force': '2025-02-19',
        'gazette': 'العدد 1960 (15 مارس 2025)',
        'gazette_en': 'special issue No. 1960 of 15 March 2025',
        'adopted_en': 'joint meeting of the Sovereignty Council and the Council of Ministers, session No. 2, '
                      '19 February 2025 (20 Sha\'ban 1446)',
        'author': 'Constitutional Document (Amendment) 2025 (19 February) <cd-amend-2025-02-19@moj.gov.sd.invalid>',
        'labels': ['أ', 'ب', 'ج', 'د', 'هـ', 'و', 'ز', 'ح', 'ط', 'ي', 'ك', 'ل', 'م', 'ن', 'س', 'ع', 'ف', 'ص',
                   'ق', 'ر', 'ش', 'ت', 'تابع', 'ظ', 'ت', 'أب', 'أج'],
        'provisions': 'articles 1 and 2; article 2 in 26 lettered items as printed, from (أ) to (أ ج), and one '
                      'unlettered fragment',
        'summary': 'adds articles 6A, 6B, 33A, 33B, 34A, 39A and a new article 79; replaces articles 7, 11, 15, '
                   '35 and 37 and chapter 7 (articles 24 and 25); amends articles 8, 10, 12, 14, 16, 17, 18, '
                   '19, 22, 36, 38, 39, 69 and 78; repeals articles 71, 72 and 74',
    },
    {
        'key': '1963',
        'transcription': 'amendment-2025-05-18.md',
        'folder': 'دساتير/2025-الوثيقة-الدستورية-للفترة-الانتقالية-تعديل-النص-الرسمي-العدد-1963',
        'url': 'https://www.moj.gov.sd/files/download/441',
        'pdf': 'moj-441.pdf',
        'sha256': '4c841c8106b8717fc93dc220ab82ba579fdb0994a915fa95af137efdbd7aef4a',
        'ocr': ('q441', 3, 3),
        'in_force': '2025-05-18',
        'gazette': 'العدد 1963 (15 يونيو 2025)',
        'gazette_en': 'special issue No. 1963 of 15 June 2025',
        'adopted_en': 'joint meeting of the Sovereignty Council and the Council of Ministers, session No. 3, '
                      '18 May 2025 (20 Dhu al-Qa\'da 1446)',
        'author': 'Constitutional Document (Amendment) 2025 (18 May) <cd-amend-2025-05-18@moj.gov.sd.invalid>',
        'labels': ['أ', 'ب', 'ج'],
        'provisions': 'articles 1 and 2; article 2 in 3 lettered items, (أ) to (ج)',
        'summary': 'replaces article 11(2) (a Sovereignty Council of nine: six nominated by the Armed Forces, '
                   'three by the signatories of the Juba Agreement) and article 12(b) (approval of the '
                   'ministers the Prime Minister appoints), and deletes from article 17 the words "and holds '
                   'no other nationality" that the February amendment had added',
    },
]


def blocks(act: dict) -> dict[str, str]:
    text = (HERE / act['transcription']).read_text(encoding='utf-8').split('\n---\n', 1)[1]
    out: dict[str, str] = {}
    for part in re.split(r'^### ', text, flags=re.M)[1:]:
        name, body = part.split('\n', 1)
        out[name.strip()] = body.strip('\n') + '\n'
    return out


def readme(act: dict, files: list[str]) -> str:
    sha_t = hashlib.sha256((HERE / act['transcription']).read_bytes()).hexdigest()
    lines = [
        '# الوثيقة الدستورية للفترة الانتقالية (تعديل) لسنة 2025: النص الرسمي',
        '',
        f'Constitutional Document for the Transitional Period (Amendment) 2025, Arabic official text, as printed '
        f'in the Official Gazette of the Republic of Sudan, {act["gazette_en"]} (الجريدة الرسمية، {act["gazette"]}).',
        '',
        f'- Adopted: {act["adopted_en"]}; in force from its signature (article 1). Dated here {act["in_force"]}, '
        'the date of the certificate signed by the President of the Sovereignty Council.',
        f'- What it does: {act["summary"]}.',
        f'- Source: {act["url"]} (Ministry of Justice), retrieved {RETRIEVED}; sha256 `{act["sha256"]}`. '
        'The PDF is a scan with no text layer.',
        f'- Text: transcribed from the scan in `tools/constitution/{act["transcription"]}` (sha256 `{sha_t}`), '
        'checked word by word against an OCR reading of the same pages; `tools/constitution/append.py` writes this '
        'folder from it. Spelling, quotation marks and Arabic-Indic digits as printed.',
        f'- Files: `ديباجة.md`, `مادة-001.md`, `مادة-002.md`, one `مادة-002-بند-NN-<label>.md` per item of '
        f'article 2 in printed order, `شهادة.md` ({len(files)} files).',
        f'- Amends: `{BASE}/` (there in English translation, as amended in 2020). No consolidated Arabic text of '
        'the Document is in the repository yet, and no English translation of the 2025 amendments was found.',
    ]
    if act['key'] == '1960':
        lines += [
            '- Gap in the source: the copy goes from page 13, which ends inside item (ت) (new article 39A, at its '
            'clause (2)(هـ)), to page 14, which opens with "(ثانيا) يعاد ترقيم البنود تبعاً لذلك." Items (ث), (خ), '
            '(ذ) and (ض) and the start of the item that line belongs to are not printed in it, though the pages '
            'are numbered in sequence; that line is kept as `مادة-002-بند-23-تابع.md`. The items run in article '
            'order, so the missing ones fall between article 39A and article 69. Page 14 labels the item '
            'repealing articles 71, 72 and 74 "(ت)" a second time.',
            '- Numbering: item (أ ج) adds a new article 79 after article 78, while the 2020 amendment had already '
            'added articles 79 and 80; the instrument does not say how the two relate.',
            '- Not the constitution of the State: the "Founding Constitution" signed in March 2025 by the Tasis '
            'alliance led by the Rapid Support Forces, for a parallel government. It is not in this repository.',
        ]
    else:
        lines += [
            '- The session number and the day and month in the certificate are handwritten in the printed form.',
        ]
    return '\n'.join(lines) + '\n'


def write(act: dict) -> list[str]:
    folder = ROOT / act['folder']
    folder.mkdir(parents=True, exist_ok=True)
    b = blocks(act)
    for name, body in b.items():
        (folder / f'{name}.md').write_text(body, encoding='utf-8', newline='\n')
    (folder / 'README.md').write_text(readme(act, list(b)), encoding='utf-8', newline='\n')
    return [f'{act["folder"]}/{n}.md' for n in b] + [f'{act["folder"]}/README.md']


def norm(s: str) -> str:
    return ' '.join(s.split())


def check(src: Path | None, ocr: Path | None) -> bool:
    ok = True
    for act in ACTS:
        if src:
            pdf = src / act['pdf']
            if not pdf.exists():
                req = urllib.request.Request(act['url'], headers={'User-Agent': 'Mozilla/5.0'})
                pdf.write_bytes(urllib.request.urlopen(req, timeout=300).read())
            h = hashlib.sha256(pdf.read_bytes()).hexdigest()
            print(f'{act["key"]}: source sha256 {"ok" if h == act["sha256"] else "DIFFERS " + h}')
            ok &= h == act['sha256']
        b = blocks(act)
        folder = ROOT / act['folder']
        same = sum(1 for n, t in b.items() if (folder / f'{n}.md').exists()
                   and norm((folder / f'{n}.md').read_text(encoding='utf-8')) == norm(t))
        extra = sorted(p.name for p in folder.glob('*.md') if p.stem not in b and p.name != 'README.md')
        print(f'{act["key"]}: {same}/{len(b)} files match the transcription; extra files: {extra or "none"}')
        ok &= same == len(b) and not extra
        items = [n for n in b if n.startswith('مادة-002-بند-')]
        labels = [n.rsplit('-', 1)[1] for n in items]
        nums = [int(n.split('-')[3]) for n in items]
        good = labels == act['labels'] and nums == list(range(1, len(items) + 1))
        print(f'{act["key"]}: {len(items)} items of article 2, labels in printed order: {good}')
        ok &= good
        if ocr:
            pre, p0, p1 = act['ocr']
            words = []
            for p in range(p0, p1 + 1):
                words += (ocr / f'{pre}-{p:02d}.txt').read_text(encoding='utf-8').splitlines()[1:]
            body = ' '.join(l for t in b.values() for l in t.splitlines() if not l.startswith('#'))
            def toks(s):
                s = re.sub('[ً-ْـ‎‏‪-‮]', '', s)
                s = re.sub('[0-9٠-٩]+', '#', s)
                return re.sub(r'[^\w#\s]', ' ', s).split()
            a, o = toks(body), toks(' '.join(words))
            sm = difflib.SequenceMatcher(None, a, o, autojunk=False)
            print(f'{act["key"]}: OCR word similarity {sm.ratio():.3f} ({len(a)} words transcribed, {len(o)} read)')
    return ok


def git(*args: str, env: dict | None = None) -> str:
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True,
                          encoding='utf-8', env=env).stdout


def message(act: dict) -> str:
    n_items = len([n for n in blocks(act) if n.startswith('مادة-002-بند-')])
    gap = (' The copy lacks items (ث) to (ض) of article 2 (a page between printed pages 13 and 14); what it '
           'prints is given in full.') if act['key'] == '1960' else ''
    return '\n'.join([
        f'الوثيقة الدستورية للفترة الانتقالية (تعديل) لسنة 2025: النص الرسمي العربي (الجريدة الرسمية، '
        f'{act["gazette"]})، {act["in_force"]}',
        '',
        f'The Arabic official text of the amending instrument, transcribed from the Gazette scan: '
        f'{act["summary"]}.{gap} {n_items} items of article 2 in {n_items} files.',
        '',
        'Kind: constitution-amendment',
        f'In-force: {act["in_force"]}',
        f'In-force-basis: article 1 (in force from the date of signature); certificate of adoption by the '
        f'{act["adopted_en"]}, signed by the President of the Sovereignty Council',
        'Act: الوثيقة الدستورية للفترة الانتقالية (تعديل) لسنة 2025 (Arabic official text of the amending instrument)',
        f'Path: {act["folder"]}',
        f'Provisions: {act["provisions"]}',
        'Text-language: Arabic (official)',
        f'Source: {act["url"]}',
        f'Source-status: official: Ministry of Justice of Sudan, Official Gazette {act["gazette_en"]} (scan, no text layer)',
        f'Text-source: transcription of the scan, tools/constitution/{act["transcription"]}',
        f'Amends: {BASE}',
    ]) + '\n'


def commit() -> None:
    for act in ACTS:
        files = write(act)
        git('add', '--sparse', '--', *files)
        head_ct = int(git('log', '-1', '--format=%ct').strip())
        now = max(int(dt.datetime.now(dt.timezone.utc).timestamp()), head_ct)
        env = dict(os.environ,
                   GIT_AUTHOR_NAME=act['author'].split(' <')[0],
                   GIT_AUTHOR_EMAIL=act['author'].split(' <')[1].rstrip('>'),
                   GIT_AUTHOR_DATE=f'{act["in_force"]}T12:00:00+02:00',
                   GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='sudan-law@lexifina.com',
                   GIT_COMMITTER_DATE=f'{now} +0000')
        subprocess.run(['git', '-c', 'user.name=Lexifina', '-c', 'user.email=sudan-law@lexifina.com', 'commit',
                        '-q', '-F', '-'], cwd=ROOT, check=True, input=message(act), text=True, encoding='utf-8',
                       env=env)
        print(git('log', '-1', '--format=%h %an %ad', '--date=short').strip())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', type=Path, help='folder for the source PDFs (downloaded if missing)')
    ap.add_argument('--ocr', type=Path, help='folder of tesseract page texts, for --check')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    if a.check:
        raise SystemExit(0 if check(a.src, a.ocr) else 1)
    if a.commit:
        commit()
        return
    for act in ACTS:
        print(f'{act["folder"]}: {len(write(act))} files')


if __name__ == '__main__':
    main()

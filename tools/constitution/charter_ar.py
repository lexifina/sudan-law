"""Recreate the Arabic official text of the Constitutional Document for the Transitional Period 2019, one file
per article, in its 2019 version and as amended in 2020, and the two commits.

Run from the repository root, with standard-library Python:

    python tools/constitution/charter_ar.py 2019          # write the folder as signed on 17 August 2019
    python tools/constitution/charter_ar.py 2020          # write the folder as amended in 2020
    python tools/constitution/charter_ar.py --check --src DIR [--ocr DIR ...]
    python tools/constitution/charter_ar.py --commit      # write and commit both versions, oldest first, on HEAD

What it does:

1. Sources: the Official Gazette issues that print the Document and its 2020 amendment, as the Ministry of
   Justice publishes them: No. 1895 of 3 October 2019 (https://www.moj.gov.sd/files/download/144) and
   No. 1908 of 2 November 2020 (https://www.moj.gov.sd/files/download/226). Both are scans with no text
   layer; their text is transcribed in charter-2019-08-17-ar.md and amendment-2020-10-18-ar.md next to this
   script. Each "### <name>" block of the charter transcription is one file of the folder.
2. Writes دساتير/2019-الوثيقة-الدستورية-للفترة-الانتقالية-النص-الرسمي/ with the same layout as the English
   folder beside it: ديباجة.md, فصل-NN.md (chapter headings), مادة-NNN.md (one per article), توقيعات.md
   (the signatures) and README.md. Version 2020 applies the ten items of the 2020 amendment (AMEND_2020
   below, each a replacement of words quoted from the amending instrument) and adds articles 79 and 80.
3. --check: (a) sha256 of the two PDFs (downloaded into DIR if missing); (b) every file of the folder equals
   its block, whitespace normalised ("N/N match"); (c) 78 articles in 16 chapters (80 after 2020);
   (d) every new wording of AMEND_2020 is quoted in the amendment transcription; (e) with --ocr, the words of
   each block (digits left out) against tesseract (ara) readings of the Gazette pages 5-28, each --ocr folder
   holding pNNN.txt (first line, the running header, skipped): words matched per reading.
4. --commit: one commit per version. Author: the instrument, dated noon in Khartoum on the day it took effect
   (17 August 2019, signature; 18 October 2020, certificate of adoption); committer: Lexifina, dated now and
   never before HEAD.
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
FOLDER = 'دساتير/2019-الوثيقة-الدستورية-للفترة-الانتقالية-النص-الرسمي'
ENGLISH = 'دساتير/2019-الوثيقة-الدستورية-للفترة-الانتقالية'
TRANSCRIPTION = 'charter-2019-08-17-ar.md'
AMENDMENT = 'amendment-2020-10-18-ar.md'
SOURCES = {
    'moj-144.pdf': ('https://www.moj.gov.sd/files/download/144',
                    '5f00ca832534dff9a2dffe38990c1056f94a9b1a13a63a813b1101d6d83b97b9'),
    'moj-226.pdf': ('https://www.moj.gov.sd/files/download/226',
                    'b92f17ef2411eedeaba969749acae8ec0fede2cc2e6d228bcb881c549b470805'),
}
JUBA = 'وأطراف العملية السلمية الموقعة على اتفاق جوبا لسلام السودان'
# (file, old words, new words): the 2020 amendment, items (1) to (9), in order.
AMEND_2020 = [
    ('مادة-004', 'تعددية، لا مركزية، تقوم', 'تعددية، فيدرالية، تقوم'),
    ('مادة-007', 'تكون مدة الفترة الانتقالية تسعة وثلاثون شهرا ميلاديا تسري من تاريخ التوقيع على هذه الوثيقة الدستورية.',
     'تبدأ الفترة الانتقالية من تاريخ التوقيع على الوثيقة الدستورية، وتمدد ليبدأ حساب التسعة وثلاثون شهرا من '
     'تاريخ التوقيع على اتفاق جوبا لسلام السودان.'),
    ('مادة-009', 'جمهورية السودان دولة لا مركزية،', 'جمهورية السودان دولة فيدرالية،'),
    ('مادة-009', 'وفق ما يقرر من تدابير لاحقة،',
     'وفق ما يقرر من تدابير لاحقة على أن يكون قيام الأقاليم وهياكلها بعد قيام مؤتمر نظام الحكم،'),
    ('مادة-009', 'وفق ما يتم اتخاذه من تدابير لاحقة.',
     'وفق ما يتم اتخاذه من تدابير لاحقة بعد قيام مؤتمر نظام الحكم.'),
    ('مادة-011', '(٢) يشكل مجلس السيادة من أحد عشرة عضوا، خمسة مدنيين تختارهم قوى إعلان الحرية والتغيير وخمسة '
     'يختارهم المجلس العسكري الانتقالي، ويكون العضو الحادي عشر مدنيا، يتم اختياره بالتوافق بين المجلس العسكري '
     'الانتقالي وقوى إعلان الحرية والتغيير.',
     '(٢) يشكل مجلس السيادة من أربعة عشر عضوا، خمسة أعضاء مدنيين تختارهم قوى اعلان الحرية والتغيير، وخمسة '
     'أعضاء يختارهم المكون العسكري، وعضو مدني يتم اختياره بالتوافق بين المكون العسكري وقوى إعلان الحرية '
     'والتغيير، وثلاثة أعضاء تختارهم أطراف العملية السلمية الموقعة على اتفاق جوبا لسلام السودان، ويجوز للجهات '
     'التي قامت بالاختيار حق تعيين واستبدال ممثليهم'),
    ('مادة-012', 'من قائمة مرشحي قوى إعلان الحرية والتغيير،',
     f'من قائمة مرشحي قوى إعلان الحرية والتغيير {JUBA}،'),
    ('مادة-012', 'بعد تعيينهم من رئيس الوزراء،',
     'بعد تعيينهم من رئيس الوزراء من قائمة مرشحي قوى اعلان الحرية والتغيير وأطراف العملية السلمية الموقعة على '
     'اتفاق جوبا لسلام السودان وفقا لما ورد في اتفاق جوبا لسلام السودان،'),
    ('مادة-014', '(هـ) الوفاة.', '(هـ) الوفاة.\n(و) استبداله من الجهة التي قامت باختياره.'),
    ('مادة-014', '(٢) في حالة خلو منصب عضو مجلس السيادة، يرشح المجلس التشريعي الانتقالي العضو البديل إذا كان '
     'العضو الذي خلا منصبه مدنيا، ويرشح القائد العام للقوات المسلحة البديل إن كان عسكريا، على أن يعتمد مجلس '
     'السيادة تعيينه.',
     '(٢) في حالة خلو منصب عضو مجلس السيادة يملأ بذات الطريقة المنصوص عليها في المادة ١١(٢).'),
    ('مادة-015', '(١) يتكون مجلس الوزراء من رئيس وعدد من الوزراء لا يتجاوز العشرين من كفاءات وطنية مستقلة '
     'بالتشاور، يعينهم رئيس الوزراء من قائمة مرشحي قوى إعلان الحرية والتغيير، ويعتمدهم مجلس السيادة، عدا وزيري '
     'الدفاع والداخلية اللذين يرشحهما الأعضاء العسكريون بمجلس السيادة.',
     '(١) يتكون مجلس الوزراء من رئيس، وعدد من الوزراء من كفاءات وطنية بالتشاور، يعينهم رئيس الوزراء من قائمة '
     'مرشحي قوى إعلان الحرية والتغيير، وأطراف العملية السلمية الموقعة على اتفاق جوبا لسلام السودان على أن يكون '
     'من بينهم نسبة ٢٥% تختارهم أطراف العملية السلمية الموقعة على اتفاق جوبا لسلام السودان، ويعتمد مجلس السيادة '
     'جميع الأعضاء ومن بينهم وزيري الدفاع والداخلية اللذين يرشحهما المكون العسكري بمجلس السيادة.'),
    ('مادة-020', 'العامة التي تلي الفترة الانتقالية.',
     'العامة التي تلي الفترة الانتقالية، على ألا يطبق ذلك الحظر على أعضاء مجلسي السيادة والوزراء من ممثلي أطراف '
     'العملية السلمية الموقعة على اتفاق جوبا لسلام السودان، ويجب عليهم الاستقالة قبل ستة أشهر من نهاية الفترة '
     'الانتقالية.'),
    ('مادة-024', 'والأعضاء العسكريين في مجلس السيادة،',
     'والأعضاء العسكريين في مجلس السيادة، ويمثل أطراف العملية السلمية الموقعة على اتفاق جوبا لسلام السودان '
     'بنسبة ٢٥% والتي تساوي ٧٥ مقعدا من عدد المقاعد الكلي البالغ ٣٠٠ مقعدا.'),
]
# Item (10): articles 79 and 80 added after article 78.
NEW_2020 = {
    'مادة-079': '# المادة 79\n\nتضمين اتفاق جوبا لسلام السودان\n\n٧٩. يعتبر اتفاق جوبا لسلام السودان المرفق بهذه '
                'الوثيقة الدستورية والموقع في ٣ أكتوبر ٢٠٢٠، بين حكومة السودان الانتقالية وأطراف العملية السلمية، '
                'جزءا لا يتجزأ منها وفي حال التعارض بينهما يزال التعارض بما يتوافق مع نصوص اتفاق جوبا لسلام '
                'السودان.\n',
    'مادة-080': '# المادة 80\n\nمجلس شركاء الفترة الانتقالية\n\n٨٠. ينشأ مجلس يسمى "مجلس شركاء الفترة الانتقالية"، '
                'تمثل فيه أطراف الاتفاق السياسي في الوثيقة الدستورية ورئيس الوزراء وأطراف العملية السلمية الموقعة '
                'على اتفاق جوبا لسلام السودان، يختص بحل التباينات في وجهات النظر بين الأطراف المختلفة وخدمة '
                'المصالح العليا للسودان وضمان نجاح الفترة الانتقالية، ويكون لمجلس شركاء الفترة الانتقالية الحق في '
                'اصدار اللوائح التي تنظم أعماله.\n',
}
VERSIONS = {
    '2019': {
        'in_force': '2019-08-17',
        'author': 'Constitutional Document for the Transitional Period 2019 <cd-2019-08-17@moj.gov.sd.invalid>',
        'source': SOURCES['moj-144.pdf'][0],
    },
    '2020': {
        'in_force': '2020-10-18',
        'author': 'Constitutional Document (Amendment) 2020 <cd-amend-2020-10-18@moj.gov.sd.invalid>',
        'source': SOURCES['moj-226.pdf'][0],
    },
}


def blocks_2019() -> dict[str, str]:
    text = (HERE / TRANSCRIPTION).read_text(encoding='utf-8').split('\n---\n', 1)[1]
    out: dict[str, str] = {}
    for part in re.split(r'^### ', text, flags=re.M)[1:]:
        name, body = part.split('\n', 1)
        out[name.strip()] = body.strip('\n') + '\n'
    return out


def blocks(version: str) -> dict[str, str]:
    b = blocks_2019()
    if version == '2020':
        for name, old, new in AMEND_2020:
            if b[name].count(old) != 1:
                raise SystemExit(f'{name}: words to amend not found once: {old[:40]}')
            b[name] = b[name].replace(old, new)
        tail = b.pop('توقيعات')
        b.update(NEW_2020)
        b['توقيعات'] = tail
    return b


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def readme(version: str, b: dict[str, str]) -> str:
    arts = len([n for n in b if n.startswith('مادة-')])
    lines = [
        '# الوثيقة الدستورية للفترة الانتقالية لسنة 2019: النص الرسمي',
        '',
        'Constitutional Document for the Transitional Period 2019, Arabic official text, one file per article, '
        'as printed in the Official Gazette of the Republic of Sudan No. 1895 of 3 October 2019 (الجريدة الرسمية، '
        'العدد 1895)' + (', as amended by the Constitutional Document for the Transitional Period (Amendment) 2020 '
                         '(Official Gazette No. 1908 of 2 November 2020).' if version == '2020' else '.'),
        '',
        f'- Version: {"as amended in 2020 (items 1 to 10 of the amending instrument applied; articles 79 and 80 added)" if version == "2020" else "as signed on 17 August 2019"}; '
        f'in force from {VERSIONS[version]["in_force"]}. {arts} articles.',
        '- In force: from signature, 17 August 2019 (article 1); promulgated by Constitutional Decree No. 38 of 2019, '
        'printed before the Document in the same Gazette issue. The 2020 amendment is in force from its signature '
        '(its article 1); its certificate of adoption is dated 18 October 2020 (1 Rabi\' al-Awwal 1442).',
        f'- Sources: https://www.moj.gov.sd/files/download/144 (sha256 `{SOURCES["moj-144.pdf"][1]}`) and '
        f'https://www.moj.gov.sd/files/download/226 (sha256 `{SOURCES["moj-226.pdf"][1]}`), Ministry of Justice, '
        f'retrieved {RETRIEVED}. Both PDFs are scans with no text layer.',
        f'- Text: transcribed from the scan in `tools/constitution/{TRANSCRIPTION}` (sha256 '
        f'`{sha(HERE / TRANSCRIPTION)}`) and checked word by word against independent tesseract (ara) readings of '
        'the same pages; words none of the readings caught (lines under signatures and underlined headings) were '
        'read from the page images. The 2020 changes are applied by `tools/constitution/charter_ar.py` from the '
        f'amending text transcribed in `tools/constitution/{AMENDMENT}`. Short-vowel and tanween marks and '
        'justification tatweel are not reproduced; spelling and Arabic-Indic digits as printed.',
        '- Files: `ديباجة.md`, `فصل-NN.md` (chapter headings), `مادة-NNN.md`, `توقيعات.md`, as in the English folder '
        f'`{ENGLISH}/`. Some articles have no heading in the Gazette (32-34, 39-41, 68-78).',
        '- The 2025 amendments (Gazette Nos. 1960 and 1963) are held as their own folders and not applied here: the '
        'copy of No. 1960 lacks a page (see its README).',
    ]
    return '\n'.join(lines) + '\n'


def write(version: str) -> list[str]:
    folder = ROOT / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    b = blocks(version)
    for name, body in b.items():
        (folder / f'{name}.md').write_text(body, encoding='utf-8', newline='\n')
    (folder / 'README.md').write_text(readme(version, b), encoding='utf-8', newline='\n')
    return [f'{FOLDER}/{n}.md' for n in b] + [f'{FOLDER}/README.md']


def norm(s: str) -> str:
    return ' '.join(s.split())


DIAC = re.compile('[ً-ْـ‎‏؜]')


def words(t: str) -> list[str]:
    return [w for w in re.findall(r'\w+', DIAC.sub('', t)) if not re.search(r'\d', w)]


def check(src: Path | None, ocr: list[Path], version: str) -> bool:
    ok = True
    if src:
        src.mkdir(parents=True, exist_ok=True)
        for name, (url, digest) in SOURCES.items():
            p = src / name
            if not p.exists():
                urllib.request.urlretrieve(url, p)
            good = sha(p) == digest
            ok &= good
            print(f'{name}: sha256 {"ok" if good else "MISMATCH"}')
    b = blocks(version)
    same = sum(norm((ROOT / FOLDER / f'{n}.md').read_text(encoding='utf-8')) == norm(t)
               for n, t in b.items() if (ROOT / FOLDER / f'{n}.md').exists())
    print(f'{version}: {same}/{len(b)} match')
    ok &= same == len(b)
    arts = sorted(n for n in b if n.startswith('مادة-'))
    want = 80 if version == '2020' else 78
    good = arts == [f'مادة-{i:03d}' for i in range(1, want + 1)] and len([n for n in b if n.startswith('فصل-')]) == 16
    print(f'articles 1-{want} and 16 chapters: {"ok" if good else "NO"}')
    ok &= good
    amend = ' ' + ' '.join(words((HERE / AMENDMENT).read_text(encoding='utf-8'))) + ' '
    found = 0
    for name, old, new in AMEND_2020:
        o, n = words(old), words(new)
        sm = difflib.SequenceMatcher(None, o, n, autojunk=False)
        runs = [' '.join(n[j1:j2]) for op, _, _, j1, j2 in sm.get_opcodes() if op in ('insert', 'replace')]
        if all(f' {r} ' in amend for r in runs):
            found += 1
        else:
            print(f'{name}: new wording not quoted in the amending text: {runs}')
    for name, body in NEW_2020.items():
        found += f' {" ".join(words(body.split(chr(10), 1)[1]))} ' in amend
    print(f'2020 changes quoted in the amending text: {found}/{len(AMEND_2020) + len(NEW_2020)}')
    ok &= found == len(AMEND_2020) + len(NEW_2020)
    if ocr:
        tw: list[str] = []
        owner: list[str] = []
        for n, t in blocks('2019').items():
            ws = words('\n'.join(x for x in t.split('\n') if not x.startswith('# ')))
            tw += ws
            owner += [n] * len(ws)
        hits = []
        for d in ocr:
            ow: list[str] = []
            for p in range(5, 29):
                ow += words((d / f'p{p:03d}.txt').read_text(encoding='utf-8').split('\n', 1)[1])
            hit = [False] * len(tw)
            for m in difflib.SequenceMatcher(None, tw, ow, autojunk=False).get_matching_blocks():
                for k in range(m.a, m.a + m.size):
                    hit[k] = True
            hits.append(hit)
        for n in dict.fromkeys(owner):
            idx = [k for k, o in enumerate(owner) if o == n]
            per = ' '.join(str(sum(h[k] for k in idx)) for h in hits)
            print(f'{n}\t{len(idx)}\t{per}\tnone {sum(not any(h[k] for h in hits) for k in idx)}')
        print(f'all\t{len(tw)}\t' + ' '.join(str(sum(h)) for h in hits) +
              f'\tnone {sum(not any(h[k] for h in hits) for k in range(len(tw)))}')
    return ok


def git(*args: str) -> str:
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True,
                          encoding='utf-8').stdout


def message(version: str) -> str:
    v = VERSIONS[version]
    n = len([x for x in blocks(version) if x.startswith('مادة-')])
    if version == '2019':
        head = ('الوثيقة الدستورية للفترة الانتقالية لسنة 2019: النص الرسمي العربي مادة مادة (الجريدة الرسمية، '
                'العدد 1895)، 2019-08-17')
        body = (f'The Arabic official text as signed, one file per article ({n} articles, 16 chapters, preamble and '
                'signatures), transcribed from the Gazette scan and checked against two independent OCR readings.')
        basis = ('in force from its date of signature (Art. 1), 17 August 2019; promulgated by Constitutional '
                 'Decree No. 38 of 2019 (Official Gazette No. 1895, 3 October 2019)')
        act = 'الوثيقة الدستورية للفترة الانتقالية لسنة 2019 / Constitutional Document for the Transitional Period 2019'
        kind = 'constitution'
    else:
        head = ('الوثيقة الدستورية للفترة الانتقالية لسنة 2019: النص الرسمي العربي كما عُدّل بالوثيقة الدستورية '
                '(تعديل) لسنة 2020، 2020-10-18')
        body = ('Applies the ten items of the 2020 amendment (Official Gazette No. 1908): articles 4, 7, 9, 11, 12, '
                f'14, 15, 20 and 24 amended; articles 79 and 80 added ({n} articles).')
        basis = ('in force from its date of signature (its Art. 1); certificate of adoption by the Sovereignty '
                 'Council and the Council of Ministers, session No. 9, dated 1 Rabi\' al-Awwal 1442 / 18 October 2020')
        act = ('الوثيقة الدستورية للفترة الانتقالية (تعديل) لسنة 2020 / Constitutional Document for the '
               'Transitional Period (Amendment) 2020')
        kind = 'amendment'
    return '\n'.join([
        head, '', body, '',
        f'Kind: {kind}',
        f'In-force: {v["in_force"]}',
        f'In-force-basis: {basis}',
        f'Act: {act}',
        f'Path: {FOLDER}',
        'Text-language: Arabic (official)',
        f'Source: {v["source"]}',
        'Source-status: official: Ministry of Justice of Sudan, Official Gazette (scan, no text layer)',
        f'Text-source: transcription of the scan, tools/constitution/{TRANSCRIPTION}'
        + (f' and {AMENDMENT}' if version == '2020' else ''),
    ]) + '\n'


def commit() -> None:
    for version in ('2019', '2020'):
        v = VERSIONS[version]
        files = write(version)
        extra = [f'tools/constitution/{x}' for x in ('charter_ar.py', 'append.py', TRANSCRIPTION, AMENDMENT)]
        git('add', '--sparse', '--', *files, *(extra if version == '2019' else []))
        head_ct = int(git('log', '-1', '--format=%ct').strip())
        now = max(int(dt.datetime.now(dt.timezone.utc).timestamp()), head_ct)
        name, email = v['author'].split(' <')
        env = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email.rstrip('>'),
                   GIT_AUTHOR_DATE=f'{v["in_force"]}T12:00:00+02:00',
                   GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='sudan-law@lexifina.com',
                   GIT_COMMITTER_DATE=f'{now} +0000')
        subprocess.run(['git', '-c', 'user.name=Lexifina', '-c', 'user.email=sudan-law@lexifina.com', 'commit',
                        '-q', '-F', '-'], cwd=ROOT, check=True, input=message(version), text=True,
                       encoding='utf-8', env=env)
        print(git('log', '-1', '--format=%h %an %ad', '--date=short').strip())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('version', nargs='?', choices=sorted(VERSIONS), default='2020')
    ap.add_argument('--src', type=Path, help='folder for the source PDFs (downloaded if missing)')
    ap.add_argument('--ocr', type=Path, action='append', default=[], help='folder of tesseract page texts')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    if a.check:
        raise SystemExit(0 if check(a.src, a.ocr, a.version) else 1)
    if a.commit:
        commit()
        return
    print(f'{FOLDER}: {len(write(a.version))} files')


if __name__ == '__main__':
    main()

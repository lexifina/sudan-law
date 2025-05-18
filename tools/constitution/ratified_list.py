"""Record in the Constitutional Document's notes.json the human-rights treaties Sudan has ratified (Art. 42(2)).

    python tools/constitution/ratified_list.py [ohchr.html] [au.pdf]

Article 42(2) makes the rights in "international and regional human rights agreements, pacts, and charters
ratified by the Republic of Sudan" an integral part of the Bill of Rights, without naming them. This reads the
OHCHR treaty body database ratification status for Sudan (UN core treaties and protocols, with ratification or
accession dates) and the African Union signature/ratification list of the African Charter on Human and Peoples'
Rights, and writes the instruments with a ratification/accession date to
دساتير/2019-الوثيقة-الدستورية-للفترة-الانتقالية/notes.json under "ratified_instruments".
Needs `pdftotext` (poppler) for the AU list. Commit with Kind: documentation.
"""
import html, json, re, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / 'دساتير' / '2019-الوثيقة-الدستورية-للفترة-الانتقالية'
OHCHR = 'https://tbinternet.ohchr.org/_layouts/15/TreatyBodyExternal/Treaty.aspx?CountryID=165&Lang=EN'
AU = 'https://au.int/sites/default/files/treaties/36390-sl-african_charter_on_human_and_peoples_rights_2.pdf'


def get(url, path):
    if path:
        return Path(path).read_bytes()
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=90).read()


def iso(d):
    return '-'.join(reversed(d.split('/')))


def main():
    a = sys.argv[1:] + [None, None]
    s = get(OHCHR, a[0]).decode('utf-8', 'replace')
    out = []
    for row in re.findall(r'<tr[^>]*>(.*?)</tr>', s, re.S):
        c = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', x))).strip()
             for x in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
        if len(c) >= 7 and c[0] == 'Sudan' and ', Art' not in c[4] and re.match(r'\d\d \w{3} \d{4}', c[6] or ''):
            m = re.match(r'(\d\d \w{3} \d{4})(?: \((\w)\))?', c[6])
            out.append({'instrument': c[3], 'abbreviation': c[4], 'signature': c[5],
                        'ratification': m.group(1), 'mode': {'a': 'accession', 'd': 'succession'}.get(m.group(2), 'ratification'),
                        'source': OHCHR})
    pdf = Path(a[1]) if a[1] else ROOT / 'au-achpr-list.pdf'
    if not a[1]:
        pdf.write_bytes(get(AU, None))
    raw = subprocess.run(['pdftotext', '-raw', str(pdf), '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    m = re.search(r'^\d+ Sudan (\d\d/\d\d/\d{4}) (\d\d/\d\d/\d{4}) (\d\d/\d\d/\d{4})\r?$', raw, re.M)
    out.append({'instrument': "African Charter on Human and Peoples' Rights", 'abbreviation': 'ACHPR',
                'signature': iso(m.group(1)), 'ratification': iso(m.group(2)), 'deposited': iso(m.group(3)),
                'mode': 'ratification', 'source': AU})
    DIR.mkdir(parents=True, exist_ok=True)
    f = DIR / 'notes.json'
    d = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {'status': [], 'notes': []}
    d['ratified_instruments'] = out
    d['notes'] = [n for n in d['notes'] if n.get('provision') != 'Art. 42(2)'] + [{
        'provision': 'Art. 42(2)', 'note': 'Article 42(2) incorporates the ratified international and regional '
        'human rights instruments without naming them; the instruments with a recorded ratification or accession '
        'are listed under ratified_instruments (OHCHR treaty body database; African Union list for the African Charter).',
        'source': OHCHR}]
    f.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    for o in out:
        print(o['abbreviation'], o['ratification'], o['mode'])


if __name__ == '__main__':
    main()

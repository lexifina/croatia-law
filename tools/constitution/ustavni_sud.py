"""Add the Constitutional Act on the Constitutional Court (Ustavni zakon o Ustavnom sudu Republike Hrvatske) to ustav/.

Run from the repository root, with standard-library Python 3.10 or later:

    python -X utf8 tools/constitution/ustavni_sud.py --src DIR             # fetch, check, write the files
    python -X utf8 tools/constitution/ustavni_sud.py --src DIR --commit    # ... and commit them on HEAD

Why: Article 127 of the Constitution leaves the Constitutional Court's organisation to a constitutional act. The act
is NN 99/1999, amended by NN 29/2002; its consolidated text (pročišćeni tekst) was published in NN 49/2002 and has
not been amended since. The repository held neither.

What it does, for each text in ACTS (as ustav/<year>/<number>/, the layout of ustav/2002/2532/):

1. Fetches the official HTML from Narodne novine (narodne-novine.nn.hr) into DIR (unless already there).
2. Takes the document body (`<div class="doc">`), one paragraph per line with a blank line between, tags removed,
   soft hyphens dropped, and writes tekst.md, record.json (as the repository's other records) and README.md.
3. Checks that tekst.md holds exactly the body's letters and digits, and counts its articles (Članak).
4. --commit: one commit per text, oldest first, authored by the act at an address that cannot exist, dated noon in
   Zagreb on its in-force day (the amending act: the day it was proclaimed, its last article: "stupa na snagu danom
   proglašenja"; the consolidated text: the day it was published, its content in force since the amending act);
   committer Lexifina, dated now, never earlier than HEAD's committer date.

The original act, NN 99/1999, is not added separately: its text in force is the consolidated text.
"""
import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMMITTER = ('Lexifina', 'croatia-law@lexifina.com')
ACTS = [
    {'issue': 'NN 29/2002', 'number': '629', 'year': 2002, 'issue_id': '29',
     'title': 'Ustavni zakon o izmjenama i dopunama Ustavnog zakona o Ustavnom sudu Republike Hrvatske',
     'html': 'https://narodne-novine.nn.hr/clanci/sluzbeni/full/2002_03_29_629.html',
     'published': None, 'in_force': '2002-03-15', 'kind_label': 'as-enacted',
     'in_force_basis': 'danom proglašenja (Klasa: 711-01/01-01/03, Zagreb, 15. ožujka 2002.); Ovaj Ustavni zakon stupa na snagu danom proglašenja.',
     'completeness': 'official HTML text as enacted; later changes not consolidated'},
    {'issue': 'NN 49/2002', 'number': '967', 'year': 2002, 'issue_id': '49',
     'title': 'Ustavni zakon o Ustavnom sudu Republike Hrvatske (pročišćeni tekst)',
     'html': 'https://narodne-novine.nn.hr/clanci/sluzbeni/full/2002_05_49_967.html',
     'published': '2002-05-03', 'in_force': '2002-05-03', 'kind_label': 'consolidated',
     'in_force_basis': 'pročišćeni tekst (NN 99/1999, 29/2002), objavljen 3. svibnja 2002.; sadržaj na snazi od 15. ožujka 2002.',
     'completeness': 'official consolidated text (pročišćeni tekst) as published; no later amendments'},
]


def paragraphs(t: str) -> list:
    i = t.index('<div class="doc">')
    body = t[i:]
    body = body[:body.index('</body>')] if '</body>' in body else body
    body = re.sub(r'<(script|style)\b.*?</\1>', '', body, flags=re.S)
    out = []
    for blk in re.split(r'<br\s*/?>|</?(?:p|h\d|div|tr|li)\b[^>]*>', body):
        s = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', blk)).replace('\xad', '').replace('\xa0', ' ')).strip()
        if s:
            out.append(s)
    return out


def keep(s: str) -> str:
    return re.sub(r'[\W_]', '', s)


def git(*a, env=None):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True, env=env).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, type=Path)
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    a.src.mkdir(parents=True, exist_ok=True)
    for act in ACTS:
        f = a.src / act['html'].rsplit('/', 1)[1]
        if not f.exists():
            req = urllib.request.Request(act['html'], headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=120) as r:
                f.write_bytes(r.read())
        raw = f.read_bytes()
        t = raw.decode('utf-8')
        paras = paragraphs(t)
        text = '\n\n'.join(paras) + '\n'
        body = t[t.index('<div class="doc">'):]
        want = keep(html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<(script|style)\b.*?</\1>', '', body, flags=re.S))).replace('\xad', ''))
        arts = len(re.findall(r'(?m)^Članak \d+', text))
        print(f'{act["issue"]}: tekst.md equals the body: {keep(text) == want}; {len(paras)} paragraphs, {arts} articles')
        if keep(text) != want:
            sys.exit(1)
        path = f'ustav/{act["year"]}/{act["number"]}'
        eli = f'https://narodne-novine.nn.hr/eli/sluzbeni/{act["year"]}/{act["issue_id"]}/{act["number"]}'
        rec = {'issue': act['issue'], 'number': act['number'], 'title': act['title'], 'kind': 'ustav', 'subkind': '-',
               'status': 'cjeloviti akt' if act['kind_label'] == 'as-enacted' else 'pročišćeni tekst',
               'issuer': 'Hrvatski sabor', 'url': eli, 'year': act['year'], 'issue_id': act['issue_id'], 'path': path,
               'in_force': act['in_force'], 'in_force_basis': act['in_force_basis'], 'published': act['published'],
               'publication_basis': act['issue'], 'enacted': '2002-03-15' if act['number'] == '629' else None,
               'source_sha256': hashlib.sha256(raw).hexdigest(), 'source_html': act['html'],
               'kind_label': act['kind_label'], 'first_law': None, 'completeness': act['completeness']}
        out = ROOT / path
        out.mkdir(parents=True, exist_ok=True)
        (out / 'tekst.md').write_text(text, encoding='utf-8', newline='\n')
        (out / 'record.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        (out / 'README.md').write_text(
            f'# {act["title"]}\n\n'
            + ('Official consolidated text (pročišćeni tekst) of NN 99/1999 and NN 29/2002, as published.\n\n'
               if act['kind_label'] == 'consolidated' else 'Official text as enacted; later changes are not consolidated.\n\n')
            + f'Source: <{eli}> (Narodne novine d.d.).\n\n'
            + (f'Published: {act["published"]}. ' if act['published'] else '') + f'In force: {act["in_force"]}.\n\n'
            'Named by Article 127 of the Constitution (the Constitutional Court is organised by constitutional act).\n\n'
            '[Official text](tekst.md); see tools/constitution/ustavni_sud.py.\n', encoding='utf-8', newline='\n')
        if a.commit:
            floor = int(git('log', '-1', '--format=%ct', 'HEAD').strip())
            now = max(int(dt.datetime.now(dt.timezone.utc).timestamp()), floor)
            env = dict(os.environ, GIT_AUTHOR_NAME=act['title'],
                       GIT_AUTHOR_EMAIL=f'ustav-{act["year"]}-{act["number"]}@narodne-novine.invalid',
                       GIT_AUTHOR_DATE=f'{act["in_force"]}T12:00:00+01:00' if act['in_force'] < '2002-03-31' else f'{act["in_force"]}T12:00:00+02:00',
                       GIT_COMMITTER_NAME=COMMITTER[0], GIT_COMMITTER_EMAIL=COMMITTER[1], GIT_COMMITTER_DATE=f'{now} +0000')
            files = [f'{path}/tekst.md', f'{path}/record.json', f'{path}/README.md']
            git('add', '--sparse', *files, 'tools/constitution/ustavni_sud.py')
            msg = (f'{act["title"]}\n\nNamed by Article 127 of the Constitution.\n\n'
                   f'In-force: {act["in_force"]}\nIn-force-basis: {act["in_force_basis"]}\nKind: {act["kind_label"]}\n'
                   f'Source: {eli}\nSource-SHA256: {rec["source_sha256"]}\n'
                   + (f'Published: {act["published"]}\n' if act['published'] else '') + 'Files: ' + ', '.join(files) + '\n')
            git('-c', f'user.name={COMMITTER[0]}', '-c', f'user.email={COMMITTER[1]}', 'commit', '-q', '-m', msg, env=env)
            print(git('log', '-1', '--format=%H').strip())


if __name__ == '__main__':
    main()

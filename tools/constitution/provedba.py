"""Add the Constitutional Acts on the Implementation of the Constitution (Ustavni zakon za provedbu Ustava) to ustav/.

Run from the repository root, with standard-library Python 3.10 or later:

    python -X utf8 tools/constitution/provedba.py --src DIR             # fetch, check, write the files
    python -X utf8 tools/constitution/provedba.py --src DIR --commit    # ... and commit them on HEAD

Why: each major revision of the Constitution came with its own constitutional act for its implementation (the
Constitution's transitional and final provisions): NN 56/1990 with the 1990 Constitution, NN 28/2001 and NN 121/2010.
The repository held none of them (ustav/1990/530/ is a 1990 act on the Amendments to the Constitution of the
Socialist Republic of Croatia).

What it does, for each act in ACTS (as ustav/<year>/<number>/, the layout of ustav/2002/2532/), the same steps as
tools/constitution/ustavni_sud.py: fetch the official HTML from Narodne novine, write tekst.md (the document body, one
paragraph per line), record.json and README.md, check that tekst.md holds exactly the body's letters and digits, and
with --commit make one commit per act, oldest first, dated noon in Zagreb on its in-force day (each act's last
article: in force on its proclamation; 1990: proclaimed with the Constitution, 22 December 1990).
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
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
COMMITTER = ('Lexifina', 'croatia-law@lexifina.com')
ACTS = [
    {'issue': 'NN 56/1990', 'number': '1094', 'year': 1990, 'issue_id': '56',
     'title': 'Ustavni zakon za provedbu Ustava Republike Hrvatske (1990)',
     'html': 'https://narodne-novine.nn.hr/clanci/sluzbeni/full/1990_12_56_1094.html',
     'published': '1990-12-22', 'in_force': '1990-12-22', 'kind_label': 'as-enacted',
     'in_force_basis': 'istovremeno s proglašenjem Ustava (22. prosinca 1990.); Ovaj zakon stupa na snagu kad ga, istovremeno s proglašenjem Ustava, proglasi Vijeće udruženog rada, Vijeće općina i Društveno-političko vijeće Sabora Republike Hrvatske.',
     'completeness': 'official HTML text as enacted; later changes not consolidated'},
    {'issue': 'NN 28/2001', 'number': '488', 'year': 2001, 'issue_id': '28',
     'title': 'Ustavni zakon za provedbu Ustava Republike Hrvatske (2001)',
     'html': 'https://narodne-novine.nn.hr/clanci/sluzbeni/full/2001_04_28_488.html',
     'published': None, 'in_force': '2001-03-28', 'kind_label': 'as-enacted',
     'in_force_basis': 'danom proglašenja (Klasa: 012-02/01-01/02, Zagreb, 28. ožujka 2001.); Ovaj Ustavni zakon stupa na snagu danom proglašenja.',
     'completeness': 'official HTML text as enacted; later changes not consolidated'},
    {'issue': 'NN 121/2010', 'number': '3143', 'year': 2010, 'issue_id': '121',
     'title': 'Ustavni zakon za provedbu Ustava Republike Hrvatske (2010)',
     'html': 'https://narodne-novine.nn.hr/clanci/sluzbeni/full/2010_10_121_3143.html',
     'published': None, 'in_force': '2010-10-22', 'kind_label': 'as-enacted',
     'in_force_basis': 'danom proglašenja (Klasa: 012-02/10-01/02, Zagreb, 22. listopada 2010.); Ovaj Ustavni zakon stupa na snagu danom proglašenja.',
     'completeness': 'official HTML text as enacted; later changes not consolidated'},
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
               'publication_basis': act['issue'], 'enacted': act['in_force'],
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
            'A constitutional act for the implementation of the Constitution (its transitional provisions).\n\n'
            '[Official text](tekst.md); see tools/constitution/provedba.py.\n', encoding='utf-8', newline='\n')
        if a.commit:
            floor = int(git('log', '-1', '--format=%ct', 'HEAD').strip())
            now = max(int(dt.datetime.now(dt.timezone.utc).timestamp()), floor)
            env = dict(os.environ, GIT_AUTHOR_NAME=act['title'],
                       GIT_AUTHOR_EMAIL=f'ustav-{act["year"]}-{act["number"]}@narodne-novine.invalid',
                       GIT_AUTHOR_DATE=dt.datetime.fromisoformat(act['in_force'] + 'T12:00:00').replace(tzinfo=ZoneInfo('Europe/Zagreb')).isoformat(),
                       GIT_COMMITTER_NAME=COMMITTER[0], GIT_COMMITTER_EMAIL=COMMITTER[1], GIT_COMMITTER_DATE=f'{now} +0000')
            files = [f'{path}/tekst.md', f'{path}/record.json', f'{path}/README.md']
            git('add', '--sparse', *files, 'tools/constitution/provedba.py')
            msg = (f'{act["title"]}\n\nA constitutional act for the implementation of the Constitution.\n\n'
                   f'In-force: {act["in_force"]}\nIn-force-basis: {act["in_force_basis"]}\nKind: {act["kind_label"]}\n'
                   f'Source: {eli}\nSource-SHA256: {rec["source_sha256"]}\n'
                   + (f'Published: {act["published"]}\n' if act['published'] else '') + 'Files: ' + ', '.join(files) + '\n')
            git('-c', f'user.name={COMMITTER[0]}', '-c', f'user.email={COMMITTER[1]}', 'commit', '-q', '-m', msg, env=env)
            print(git('log', '-1', '--format=%H').strip())


if __name__ == '__main__':
    main()

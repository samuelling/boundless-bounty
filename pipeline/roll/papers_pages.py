"""Placeholder pages from the lab's own papers: short runs of prose from each PDF, oldest paper first.
usage: python3 -I papers_pages.py papers.tsv PDF_DIR out.txt"""
import sys, re, subprocess, unicodedata, random
tsv, pdfdir, out = sys.argv[1:4]
rows = [l.rstrip('\n').split('\t') for l in open(tsv, encoding='utf8')]
BAD = re.compile(r'@|doi|https?:|www\.|©|copyright|received|accepted|publish|figure|fig\.|table|universit|department|licen[sc]e|creative commons|correspond|grant|funded|acknowledg|supplement|et al$|journal|downloaded|author|editor|reprint|conflict of interest|open access|vol\.|pp\.|press|springer|elsevier|wiley|nature|arvo', re.I)
def sentences(path):
    try: t = subprocess.run(['pdftotext', '-q', '-enc', 'UTF-8', path, '-'], capture_output=True, timeout=120).stdout.decode('utf8', 'ignore')
    except Exception: return []
    t = unicodedata.normalize('NFKC', t).replace('\x0c', '\n')
    cut = max(t.rfind('\nReferences'), t.rfind('\nREFERENCES'), t.rfind('\nLiterature Cited'), t.rfind('\nReference List'))
    if cut > len(t) * 0.45: t = t[:cut]
    t = re.sub(r'-\n(?=[a-z])', '', t)
    paras = [re.sub(r'\s+', ' ', p).strip() for p in re.split(r'\n\s*\n', t)]
    keep = []
    for p in paras:
        if len(p.split()) < 25: continue                                   # headings, captions' stubs, axis labels
        p = re.sub(r'\s*\([^()]*\b(19|20)\d\d[a-z]?\b[^()]*\)', '', p)      # (Author, 2010) citations
        p = re.sub(r'\s*\[[\d,\s–-]+\]', '', p)
        p = re.sub(r"(?<=[a-z])\d{1,3}(?:[,–-]\d{1,3})*(?=[\s.,;:])", "", p)   # superscript reference numbers stuck to a word
        for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])', p):
            w = s.split(); body = s.replace(' ', '')
            if not (9 <= len(w) <= 38) or not s[0].isupper() or s[-1] not in '.?!': continue
            if sum(c.isalpha() for c in body) < 0.86 * len(body) or sum(c.isdigit() for c in body) > 0.03 * len(body): continue
            if any(ord(c) > 0x2100 for c in s) or BAD.search(s) or re.search(r'\b[A-Z]{2,}\b.*\b[A-Z]{2,}\b.*\b[A-Z]{2,}\b', s): continue
            if max(len(x) for x in w) > 22: continue
            keep.append((len(keep), s))
    return [s for _, s in keep]
pages, report = [], []
rows = rows[::-1]                                                          # oldest first: day 1 is 2004
got = [(r, sentences(f'{pdfdir}/p{len(rows) - i:02d}.pdf')) for i, r in enumerate(rows)]
got = [(r, s) for r, s in got if len(s) >= 24]
quota = [365 // len(got) + (1 if i >= len(got) - 365 % len(got) else 0) for i in range(len(got))]
rng = random.Random(7)
for (r, sents), q in zip(got, quota):
    year, auth, title = r[0], r[1], r[2]
    starts = [int((len(sents) - 5) * (k + rng.uniform(0.15, 0.85)) / q) for k in range(q)]
    for k, st in enumerate(starts):
        run, n = [], 0
        for s in sents[st:]:
            if run and n + len(s.split()) > 78: break
            run.append(s); n += len(s.split())
            if n >= 48: break
        pages.append((title + '\n\n' if k == 0 else '') + ' '.join(run) + f'\n\n— {auth}, {year}')
    report.append(f'{year} {auth}: {len(sents)} sentences, {q} pages')
open(out, 'w', encoding='utf8').write('\n---\n'.join(pages) + '\n')
print(len(pages), 'pages from', len(got), 'papers;', sum(len(p.split()) for p in pages), 'words'); print('\n'.join(report[:4] + report[-3:]))
skipped = [r[1] + ' ' + r[0] for r in rows if r not in [g[0] for g in got]]; print('skipped:', skipped)

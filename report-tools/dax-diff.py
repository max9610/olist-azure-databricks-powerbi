# Genera docs/01-dax-quality.md comparando las medidas de dos carpetas TMDL.
import re, sys, glob
def load(path):
    s = open(path, encoding='utf-8-sig').read().replace('\r', '')
    out = {}
    for b in re.split(r'\n\t(?=///|measure )', s):
        m = re.search(r"measure ('[^']+'|\S+) =", b)
        if not m: continue
        body = b[m.end():]
        body = re.split(r'\n\t\t(?:formatString|formatStringDefinition|displayFolder|lineageTag|isHidden|annotation)\b|\n\tcolumn |\n\n\t(?=annotation|column|partition)', body)[0]
        lines = [l[3:] if l.startswith('\t\t\t') else l.strip() for l in body.split('\n')]
        out[m.group(1).strip("'")] = '\n'.join(lines).strip().strip('`').strip()
    return out
old, new = load(sys.argv[1]), load(sys.argv[2])
norm = lambda x: re.sub(r'\s+', '', x)
mod = [k for k in old if k in new and norm(old[k]) != norm(new[k])]
add = [k for k in new if k not in old]
gone = [k for k in old if k not in new]
md = ['# Activity 2.06 — DAX antes y después', '', f'Modificadas: {len(mod)} · Nuevas: {len(add)} · Eliminadas: {len(gone)}', '', '## Modificadas']
for k in mod: md += ['', f'### {k}', 'Antes:', '```dax', old[k], '```', 'Después:', '```dax', new[k], '```']
md += ['', '## Nuevas']
for k in add: md += ['', f'### {k}', '```dax', new[k], '```']
open('docs/01-dax-quality.md', 'w', encoding='utf-8').write('\n'.join(md) + '\n')
sys.stdout.reconfigure(encoding='utf-8')
print(len(mod), mod); print(len(add), 'nuevas'); print('eliminadas', gone)

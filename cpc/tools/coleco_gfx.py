"""Lecture des graphismes ColecoVision (RLE BIOS) depuis les sources C du jeu."""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / 'BombnBlast RC1.1d'


def read_array(fn, name):
    t = (SRC / fn).read_text(encoding='latin-1')
    m = re.search(r'const\s+(?:byte|char|unsigned char)\s+%s\s*\[\]\s*=\s*\{(.*?)\};' % name, t, re.S)
    body = re.sub(r'//[^\n]*|/\*.*?\*/', '', m.group(1), flags=re.S)
    return [int(x, 0) for x in re.findall(r'0x[0-9A-Fa-f]+|\d+', body)]


def unrle(d):
    o, i = [], 0
    while i < len(d):
        b = d[i]
        i += 1
        if b == 0xFF:
            break
        if b & 0x80:
            o += [d[i]] * ((b & 0x7F) + 1)
            i += 1
        else:
            o += d[i:i + b + 1]
            i += b + 1
    return o


# nom du jeu de caracteres -> (fichier, motifs, couleurs, ecrans)
SETS = {
    'title': ('Title.c', 'PATTERNRLE_TITLE', 'COLORRLE_TITLE', ['NAMERLE_TITLE']),
    'set1': ('charset1.c', 'PATTERNRLE1', 'COLORRLE1', ['NAMERLE1']),
    'set2': ('charset2.c', 'PATTERNRLE2', 'COLORRLE2', ['NAMERLE2']),
    'set3': ('charset3.c', 'PATTERNRLE3', 'COLORRLE3', ['NAMERLE3']),
    'set4': ('charset4.c', 'PATTERNRLE4', 'COLORRLE4', ['NAMERLE4_1', 'NAMERLE4_2']),
}


def load(name):
    """-> (motifs[2048], couleurs[2048], [ecrans de 768])"""
    fn, p, c, ns = SETS[name]
    pat = unrle(read_array(fn, p))
    col = unrle(read_array(fn, c))
    pat += [0] * (2048 - len(pat))
    col += [0] * (2048 - len(col))
    scr = [(unrle(read_array(fn, n)) + [0] * 768)[:768] for n in ns]
    return pat, col, scr

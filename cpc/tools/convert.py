"""Convertit les donnees ColecoVision du jeu pour l'Amstrad CPC.

Ecrit dans build/ :
  bank4.bin  : jeux de tuiles titre, 1, 2, 3 (4 x 4 Ko)
  bank5.bin  : jeux de tuiles 4a, 4b (2 x 4 Ko) puis 6 decors de 768 octets
  bank6.bin  : flux sonores, lus sous interruption
  data.bin   : blocs, table des sons, musique, pieces et niveaux (charge en #9000)
  assets.h   : adresses, palettes
  apercu_*.png : controle visuel

Une case 8x8 Coleco devient une case de 4x8 pixels mode 0 (2 octets x 8 lignes) :
avec un ecran de 64 octets de large, la geometrie 256x192 est conservee.
"""
import math
import re
import sys
from pathlib import Path

from PIL import Image

from coleco_gfx import SRC, load

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent / 'build'

# ------------------------------------------------------------ couleurs
# encre firmware 0-26 -> octet Gate Array
HW = [0x54, 0x44, 0x55, 0x5C, 0x58, 0x5D, 0x4C, 0x45, 0x4D, 0x56, 0x46, 0x57, 0x5E, 0x40,
      0x5F, 0x4E, 0x47, 0x4F, 0x52, 0x42, 0x53, 0x5A, 0x59, 0x5B, 0x4A, 0x43, 0x4B]
RGB = [tuple((0, 128, 255)[c] for c in ((n // 3) % 3, n // 9, n % 3)) for n in range(27)]

# couleur TMS9918 0-15 -> encre CPC
TMS = [0, 0, 18, 22, 2, 14, 3, 20, 6, 16, 24, 25, 9, 8, 13, 26]

# pens communs a tous les jeux (les dessins des blocs s'en servent)
#        noir blanc bleu past bleu_f rouge_vif rouge_f jaune gris rose
FIXED = [0, 26, 2, 14, 1, 6, 3, 24, 13, 16]


def dist(a, b):
    ra, ga, ba = RGB[a]
    rb, gb, bb = RGB[b]
    return 3 * (ra - rb) ** 2 + 4 * (ga - gb) ** 2 + 2 * (ba - bb) ** 2


def mix(a, b):
    """Encre CPC la plus proche de la moyenne de deux encres."""
    if a == b:
        return a
    m = [(x + y) / 2 for x, y in zip(RGB[a], RGB[b])]
    cand = range(27)
    return min(cand, key=lambda n: (3 * (RGB[n][0] - m[0]) ** 2 + 4 * (RGB[n][1] - m[1]) ** 2
                                    + 2 * (RGB[n][2] - m[2]) ** 2, dist(n, a) + dist(n, b)))


# ------------------------------------------------------------ police 3x7
FONT = {
    'A': '.#. #.# #.# ### #.# #.# #.#', 'B': '##. #.# #.# ##. #.# #.# ##.',
    'C': '.## #.. #.. #.. #.. #.. .##', 'D': '##. #.# #.# #.# #.# #.# ##.',
    'E': '### #.. #.. ##. #.. #.. ###', 'F': '### #.. #.. ##. #.. #.. #..',
    'G': '.## #.. #.. #.# #.# #.# .##', 'H': '#.# #.# #.# ### #.# #.# #.#',
    'I': '### .#. .#. .#. .#. .#. ###', 'J': '..# ..# ..# ..# ..# #.# .#.',
    'K': '#.# #.# ##. #.. ##. #.# #.#', 'L': '#.. #.. #.. #.. #.. #.. ###',
    'M': '#.# ### ### #.# #.# #.# #.#', 'N': '##. #.# #.# #.# #.# #.# #.#',
    'O': '.#. #.# #.# #.# #.# #.# .#.', 'P': '##. #.# #.# ##. #.. #.. #..',
    'Q': '.#. #.# #.# #.# #.# ##. .##', 'R': '##. #.# #.# ##. ##. #.# #.#',
    'S': '.## #.. #.. .#. ..# ..# ##.', 'T': '### .#. .#. .#. .#. .#. .#.',
    'U': '#.# #.# #.# #.# #.# #.# ###', 'V': '#.# #.# #.# #.# #.# .#. .#.',
    'W': '#.# #.# #.# #.# ### ### #.#', 'X': '#.# #.# .#. .#. .#. #.# #.#',
    'Y': '#.# #.# #.# .#. .#. .#. .#.', 'Z': '### ..# ..# .#. #.. #.. ###',
    '0': '.#. #.# #.# #.# #.# #.# .#.', '1': '.#. ##. .#. .#. .#. .#. ###',
    '2': '##. ..# ..# .#. #.. #.. ###', '3': '##. ..# ..# .#. ..# ..# ##.',
    '4': '#.# #.# #.# ### ..# ..# ..#', '5': '### #.. ##. ..# ..# #.# .#.',
    '6': '.## #.. #.. ##. #.# #.# .#.', '7': '### ..# ..# .#. .#. .#. .#.',
    '8': '.#. #.# #.# .#. #.# #.# .#.', '9': '.#. #.# #.# .## ..# ..# ##.',
    ':': '... .#. .#. ... .#. .#. ...', ' ': '... ... ... ... ... ... ...',
    '.': '... ... ... ... ... .#. .#.', "'": '.#. .#. ... ... ... ... ...',
}
FONT = {k: v.split() for k, v in FONT.items()}


def glyph(ch, fg_rows, bg_rows):
    """Case 4x8 (encres CPC) d'un caractere, couleurs par ligne."""
    out = []
    for y in range(8):
        row = FONT[ch][y] if y < 7 else '...'
        out.append([fg_rows[y] if x < 3 and row[x] == '#' else bg_rows[y] for x in range(4)])
    return out


# ------------------------------------------------------------ blocs du jeu
# lettres -> encre
INK = {'.': 0, 'W': 26, 'B': 2, 'P': 14, 'D': 1, 'R': 6, 'r': 3, 'Y': 24, 'G': 13, 'K': 16}


def art(rows):
    return [[INK[c] for c in r] for r in rows.split()]


BRICK = art('PPP. PBD. PBD. PBD. PBD. PBD. DDD. ....')
BOMB = art('..Y. .GG. .RR. RWRR RWRR RRRr .rr. ....')
BRICK_FLASH = art('WWW. WYY. WYY. WYY. WYY. WYY. YYY. ....')
BOMB_FLASH = art('..W. .WW. .YY. YWYY YWYY YYYY .YY. ....')


def megabomb(flash):
    """Grosse bombe 8x16 pixels mode 0 (2x2 cases). Les pixels sont deux fois plus larges que hauts."""
    img = [[0] * 8 for _ in range(16)]
    body, shade, light = (24, 16, 26) if flash else (6, 3, 26)
    for y in range(16):
        for x in range(8):
            dx, dy = (x + 0.5) * 2 - 8, y + 0.5 - 9.5
            d = math.hypot(dx, dy)
            if d <= 6.6:
                c = body
                if d > 4.6 and (dx + dy) > 2:
                    c = shade
                if math.hypot(dx + 3, dy + 2.5) < 2.2:
                    c = light
                img[y][x] = c
    for x, y, c in ((3, 1, 13), (4, 1, 13), (3, 2, 13), (4, 2, 13), (5, 0, 24), (6, 1, 26), (5, 1, 16)):
        img[y][x] = c
    return img


def special_tiles():
    t = {1: BRICK, 2: BOMB, 97: BRICK_FLASH, 98: BOMB_FLASH}
    for flash, codes in ((False, (14, 22, 15, 23)), (True, (110, 118, 111, 119))):
        m = megabomb(flash)
        for k, code in enumerate(codes):        # HG HD BG BD
            ox, oy = 4 * (k & 1), 8 * (k >> 1)
            t[code] = [row[ox:ox + 4] for row in m[oy:oy + 8]]
    return t


# ------------------------------------------------------------ tuiles
def coleco_tile(pat, col, n):
    """Case 8x8 Coleco -> 4x8 encres CPC (deux pixels voisins melanges)."""
    out = []
    for y in range(8):
        p, c = pat[n * 8 + y], col[n * 8 + y]
        px = [TMS[(c >> 4) if p & (128 >> x) else (c & 15)] for x in range(8)]
        out.append([mix(px[2 * x], px[2 * x + 1]) for x in range(4)])
    return out


# couleurs du texte par decor : octets "couleur" Coleco, une par ligne
TEXT = {
    'yellow': [0xa1, 0xb1, 0xe1, 0xf1, 0xe1, 0xb1, 0xa1, 0xa1],
    'bleuclair': [0x07] * 8,
    'bleufonce': [0xa4, 0xb4, 0xe4, 0xf4, 0xe4, 0xb4, 0xa4, 0xa4],
    'bleumoyen': [0xa5, 0xb5, 0xe5, 0xf5, 0xe5, 0xb5, 0xa5, 0xa5],
}
# degrades du texte, encres CPC
GRAD = {
    'yellow': [15, 24, 25, 26, 25, 24, 15, 15],
}


def text_tiles(kind):
    bytes_ = TEXT[kind]
    if kind == 'bleuclair':             # motif noir sur ciel : bits a 1 = transparent
        fg, bg = [0] * 8, [TMS[7]] * 8
    else:
        fg, bg = GRAD['yellow'], [TMS[b & 15] for b in bytes_]
    chars = '0123456789:.' + 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    t = {ord(c): glyph(c, fg, bg) for c in chars}
    t[32] = [[bg[y]] * 4 for y in range(8)]
    return t


def fire_tile(pat, col, n):
    """La trame jaune sur noir d'origine vire a l'olive en mode 0 : en faire des flammes."""
    out = []
    for y in range(8):
        p, c = pat[n * 8 + y], col[n * 8 + y]
        px = [(c >> 4) if p & (128 >> x) else (c & 15) for x in range(8)]
        row = []
        for x in range(4):
            lit = sum(v > 1 for v in px[2 * x:2 * x + 2])
            row.append(0 if not lit else (24 if (x + y) & 1 else 15) if lit == 2 else (15 if (x + y) & 1 else 6))
        out.append(row)
    return out


def cursor_tile():
    return art('Y... YY.. YYY. YYYY YYY. YY.. Y... ....')


# ------------------------------------------------------------ codage
def mode0(a, b):
    return ((a & 1) << 7 | (a >> 1 & 1) << 3 | (a >> 2 & 1) << 5 | (a >> 3 & 1) << 1
            | (b & 1) << 6 | (b >> 1 & 1) << 2 | (b >> 2 & 1) << 4 | (b >> 3 & 1))


def palette_for(tiles, used, extra_inks):
    """Choisit 16 encres : les communes, les imposees, puis celles qui reduisent le plus l'erreur."""
    count = {}
    for n in range(256):
        w = 1 + 8 * used.count(n)
        for row in tiles[n]:
            for c in row:
                count[c] = count.get(c, 0) + w
    pal = list(FIXED)
    for c in extra_inks:
        if c not in pal and len(pal) < 16:
            pal.append(c)
    while len(pal) < 16:
        def err(c):
            return sum(k * min(dist(i, p) for p in pal + [c]) for i, k in count.items())
        rest = [c for c in range(27) if c not in pal]
        pal.append(min(rest, key=err))
    return pal


def encode_tiles(tiles, pal):
    pen = {c: min(range(16), key=lambda k: dist(c, pal[k])) for c in range(27)}
    out = bytearray()
    for n in range(256):
        for row in tiles[n]:
            out.append(mode0(pen[row[0]], pen[row[1]]))
            out.append(mode0(pen[row[2]], pen[row[3]]))
    return bytes(out)


def preview(tiles, pal, screen, path):
    img = Image.new('RGB', (128, 192))
    pen = {c: min(range(16), key=lambda k: dist(c, pal[k])) for c in range(27)}
    for i, n in enumerate(screen):
        for y in range(8):
            for x in range(4):
                img.putpixel(((i % 32) * 4 + x, (i // 32) * 8 + y), RGB[pal[pen[tiles[n][y][x]]]])
    img.resize((512, 384), Image.NEAREST).save(path)


# ------------------------------------------------------------ ecran titre
def title_bitmap():
    """Compose l'ecran titre 128x192 (mode 0) a partir du texte d'origine."""
    _, _, scr = load('title')
    names = scr[0]
    bmp = [[0] * 128 for _ in range(192)]
    code = {i: chr(64 + i) for i in range(1, 27)}
    code.update({27 + i: str(i) for i in range(10) if i != 1})
    code.update({28: ' ', 46: '.', 30: '.'})

    def put(x, y, g):
        for j, row in enumerate(g):
            for i, c in enumerate(row):
                bmp[y + j][x + i] = c

    colors = {5: [15, 24, 25, 26, 26, 25, 24, 15], 10: [26] * 8, 16: [20] * 8, 18: [26] * 8,
              20: [13] * 8, 21: [13] * 8, 22: [13] * 8}
    for r, fg in colors.items():
        for x in range(32):
            ch = code.get(names[r * 32 + x], ' ')
            if ch != ' ':
                put(x * 4, r * 8, glyph(ch, fg, [0] * 8))

    # logo : police agrandie (x2 en largeur, x3 en hauteur), degrade rouge et ombre
    logo = "BOMB'N BLAST"
    grad = [25, 24, 24, 15, 15, 6, 6]
    x0, y0 = (128 - len(logo) * 8) // 2, 91
    for pass_, (ox, oy) in enumerate(((1, 2), (0, 0))):
        for k, ch in enumerate(logo):
            for gy, row in enumerate(FONT[ch]):
                for gx, bit in enumerate(row):
                    if bit != '#':
                        continue
                    for yy in range(3):
                        for xx in range(2):
                            px = x0 + k * 8 + gx * 2 + xx + ox
                            py = y0 + gy * 3 + yy + oy
                            if 0 <= px < 128:
                                bmp[py][px] = 3 if pass_ == 0 else grad[gy]
    # deux bombes pour encadrer le titre
    m = megabomb(False)
    for bx in (10, 110):
        put(bx, 30, m)
    return bmp


def title_tiles():
    """Decoupe le titre en cases uniques -> (256 tuiles, decor de 768 numeros)."""
    bmp = title_bitmap()
    uniq, names = [], []
    blank = [[0] * 4 for _ in range(8)]
    uniq.append(blank)
    for cy in range(24):
        for cx in range(32):
            t = [bmp[cy * 8 + y][cx * 4:cx * 4 + 4] for y in range(8)]
            if t not in uniq:
                uniq.append(t)
            names.append(uniq.index(t))
    if len(uniq) > 256:
        sys.exit('ecran titre : %d tuiles differentes (256 au plus)' % len(uniq))
    uniq += [blank] * (256 - len(uniq))
    return uniq, names


# ------------------------------------------------------------ son
AY_CLOCK_RATIO = 1000000 * 32 / (16 * 3579545)      # periode SN -> periode AY
AY_VOL = [15, 14, 13, 13, 12, 11, 11, 10, 9, 9, 8, 7, 6, 5, 4, 0]


def music_source():
    t = (SRC / 'music.s').read_text(encoding='latin-1')
    blocks, cur = {}, None
    music = []
    for line in t.splitlines():
        line = line.split(';')[0].strip()
        if not line:
            continue
        m = re.match(r'(\w+):(.*)', line)
        if m:
            cur, line = m.group(1), m.group(2).strip()
            blocks[cur] = []
            if not line:
                continue
        m = re.match(r'\.(db|dw)\s+(.*)', line)
        if not m or cur is None:
            continue
        vals = [v.strip() for v in m.group(2).split(',') if v.strip()]
        if cur == '_music':
            music.append((m.group(1), vals))
        elif cur != '_snd_table':
            blocks[cur] += [int(v, 0) for v in vals]
    table = re.findall(r'\.dw\s+#(\w+),0x702b(?:\+(\d+))?', t)
    return blocks, table, music


def simulate(d):
    """Deroule un son au format BIOS ColecoVision, image par image.

    -> (canal SN, [(periode, attenuation) par image], boucle)
    Pour le canal 0 (bruit), "periode" est l'octet de controle du bruit.
    """
    ch = d[0] >> 6
    i, frames = 0, []
    while True:
        h = d[i]
        i += 1
        if h & 0x10:                                    # fin ou repetition
            return ch, frames, bool(h & 0x08)
        if h & 0x20:                                    # silence
            frames += [(0, 15)] * (h & 0x1F)
            continue
        typ = h & 3
        if ch == 0:
            att, ctrl = d[i] >> 4, d[i] & 15
            length = d[i + 1]
            i += 2
            if typ >= 2:
                step, cnt = d[i] >> 4, d[i] & 15
                first, ln = d[i + 1] >> 4, d[i + 1] & 15
                i += 2
                timer = first or 16
                left = cnt or 16
            for _ in range(length or 256):
                frames.append((ctrl, att))
                if typ >= 2:
                    timer -= 1
                    if timer == 0 and left > 1:
                        left -= 1
                        att = (att + step) & 15
                        timer = ln or 16
            continue
        freq = d[i] | (d[i + 1] & 3) << 8
        att = d[i + 1] >> 4
        length = d[i + 2]
        i += 3
        fsweep = vsweep = None
        if typ & 1:                                     # balayage de frequence
            first, ln = d[i] >> 4, d[i] & 15
            delta = d[i + 1] - 256 if d[i + 1] > 127 else d[i + 1]
            fsweep = [first or 16, ln or 16, delta, length or 256]
            i += 2
        if typ & 2:                                     # balayage de volume
            step, cnt = d[i] >> 4, d[i] & 15
            first, ln = d[i + 1] >> 4, d[i + 1] & 15
            vsweep = [first or 16, ln or 16, step, cnt or 16]
            i += 2
        total = None if fsweep else (length or 256)
        while True:
            frames.append((freq, att))
            if vsweep:
                vsweep[0] -= 1
                if vsweep[0] == 0 and vsweep[3] > 1:
                    vsweep[3] -= 1
                    att = (att + vsweep[2]) & 15
                    vsweep[0] = vsweep[1]
            if fsweep:
                fsweep[0] -= 1
                if fsweep[0] == 0:
                    fsweep[3] -= 1
                    if fsweep[3] == 0:
                        break
                    freq = (freq + fsweep[2]) & 0x3FF
                    fsweep[0] = fsweep[1]
            else:
                total -= 1
                if total == 0:
                    break


# Explosion redessinee pour l'AY. L'original enchaine 0,1 s de bruit blanc et
# 0,4 s de bruit "periodique" : sur CPC, ce dernier devient une note pure.
# Ici : bruit blanc de bout en bout, de plus en plus grave (controle 4, 5, 6 =
# periode 9, 18, 31 dans sys.c), puis qui s'eteint. (controle, attenuation SN)
EXPLOSION = ([(4, 0)] * 4 + [(5, 0)] * 6 + [(6, 0)] * 14
             + [(6, att) for att in range(1, 14) for _ in range(3)])


def records(ch, frames):
    """Images -> enregistrements (duree, b0, b1, b2), suites identiques regroupees."""
    out = []
    for f, att in frames:
        if ch == 0:
            rec = (AY_VOL[att], f, 0)
        elif ch == 3:                   # hauteur de la basse (bruit periodique = f/15)
            p = min(4095, max(1, round(f * 15 * AY_CLOCK_RATIO)))
            rec = (p & 255, p >> 8, 0)
        else:
            p = min(4095, max(1, round(f * AY_CLOCK_RATIO)))
            rec = (p & 255, p >> 8, AY_VOL[att])
        if out and out[-1][1:] == list(rec) and out[-1][0] < 255:
            out[-1][0] += 1
        else:
            out.append([1, *rec])
    return out


def sound_data(base):
    """-> octets (table des sons, musique, enregistrements) places a l'adresse base."""
    blocks, table, music = music_source()
    sounds = []
    for name, off in table:
        # un son sans marque de fin continue dans le bloc suivant (cas de ch2_B2)
        order = list(blocks)
        flat = [b for n in order[order.index(name):] for b in blocks[n]]
        ch, frames, loop = simulate(flat)
        if name == 'fx_explosion_ch0':
            frames = EXPLOSION
        stream = bytearray()
        for r in records(ch, frames):
            stream += bytes(r)
        stream += bytes([0, 1 if loop else 0])
        # zone BIOS : 10 octets chacune a partir de 0x702b (0, 1, 2, 4, 5)
        area = 0 if not off else int(off) // 10
        assert area < 6, 'sys.c reserve 6 zones (SLOTS)'
        sounds.append((area, ch, bytes(stream)))
    # musique : (duree en 1/60 s, 3 sons), duree 0 = fin (on reboucle)
    seq = bytearray()
    it = iter(music)
    for kind, vals in it:
        if kind != 'dw' or vals[0].startswith('_'):
            break
        _, s = next(it)
        ids = [int(v, 0) & 0x3F for v in s]
        seq += bytes([int(vals[0], 0) & 255, int(vals[0], 0) >> 8, *ids])
    seq += bytes([0, 0])
    out = bytearray()
    pos = 0x4000                        # les flux sont lus dans la banque 6
    tab = bytearray()
    for area, ch, stream in sounds:
        tab += bytes([area, ch, (pos + len(out)) & 255, (pos + len(out)) >> 8])
        out += stream
    return bytes(tab), bytes(seq), bytes(out)


# ------------------------------------------------------------ blocs en mouvement
def sprite_data(pal):
    """Brique et bombe : 16 octets (colonne paire) puis 24 octets (colonne impaire)."""
    pen = {c: min(range(16), key=lambda k: dist(c, pal[k])) for c in range(27)}
    out = bytearray()
    for tile in (BRICK, BOMB):
        even, odd = bytearray(), bytearray()
        for row in tile:
            p = [pen[c] for c in row]
            even += bytes([mode0(p[0], p[1]), mode0(p[2], p[3])])
            # colonne impaire : [decor|p0] [p1 p2] [p3|decor]
            odd += bytes([mode0(0, p[0]), mode0(p[1], p[2]), mode0(p[3], 0)])
        out += even + odd
    return bytes(out)


# ------------------------------------------------------------ pieces et niveaux
def c_numbers(body):
    return [int(x) for x in re.findall(r'\d+', body)]


def strip_comments(t):
    return re.sub(r'//[^\n]*|/\*.*?\*/', '', t, flags=re.S)


def piece_data():
    """22 pieces x 4 rotations x 25 octets."""
    t = strip_comments((SRC / 'pieceData.c').read_text(encoding='latin-1'))
    body = t[t.index('={') if '={' in t else t.index('= {') if '= {' in t else t.index('{'):]
    rows = [c_numbers(r) for r in re.findall(r'\{([0-9,\s]*)\}', body)]
    assert len(rows) <= 22 * 4 and all(len(r) <= 25 for r in rows)
    out = bytearray()
    for r in rows + [[]] * (22 * 4 - len(rows)):
        out += bytes(r + [0] * (25 - len(r)))
    return bytes(out)


def level_data(base):
    """25 pointeurs puis les niveaux (paires nombre, valeur, fin 99,99)."""
    t = strip_comments((SRC / 'Level_Contest.c').read_text(encoding='latin-1'))
    found = {int(n): c_numbers(b) for n, b in
             re.findall(r'level(\d+)_contest\s*\[\s*\]\s*=\s*\{([^}]*)\}', t)}
    assert sorted(found) == list(range(1, 26))
    ptrs, body = bytearray(), bytearray()
    for n in range(1, 26):
        a = base + 50 + len(body)
        ptrs += bytes([a & 255, a >> 8])
        body += bytes(found[n])
    return bytes(ptrs + body)


# ------------------------------------------------------------ assemblage
def main():
    BUILD.mkdir(exist_ok=True)
    special = special_tiles()
    sets, maps, pals = [], [], []

    t, names = title_tiles()
    pal = palette_for(t, names, [25, 15, 20])
    sets.append(('titre', t, pal, names))

    plan = [('set1', 'set1', 0, 'yellow', [15, 25]), ('set2', 'set2', 0, 'bleuclair', [20]),
            ('set3', 'set3', 0, 'bleufonce', [15, 25]), ('set4a', 'set4', 0, 'bleufonce', [15, 25]),
            ('set4b', 'set4', 1, 'bleumoyen', [15, 25])]
    screens = {}
    for label, src, k, kind, inks in plan:
        pat, col, scr = load(src)
        tiles = [coleco_tile(pat, col, n) for n in range(256)]
        for n, v in special.items():
            tiles[n] = v
        # comme sur ColecoVision, l'espace prend aussi la couleur de fond du texte
        for n, v in text_tiles(kind).items():
            tiles[n] = v
        for n in (91, 93, 100, 107, 109):       # souffle de l'explosion
            tiles[n] = fire_tile(pat, col, n)
        if label == 'set1':
            tiles[3] = cursor_tile()
        screens[label] = scr[k]
        pals.append(None)
        pal = palette_for(tiles, scr[k], [15] + inks)
        sets.append((label, tiles, pal, scr[k]))

    bank4, bank5, maps = bytearray(), bytearray(), bytearray()
    for i, (label, tiles, pal, screen) in enumerate(sets):
        data = encode_tiles(tiles, pal)
        (bank4 if i < 4 else bank5).extend(data)
        maps += bytes(screen)
        preview(tiles, pal, screen, BUILD / ('apercu_%s.png' % label))
    bank5 += maps
    (BUILD / 'bank4.bin').write_bytes(bank4)
    (BUILD / 'bank5.bin').write_bytes(bank5)

    # data.bin, charge en #9000
    base = 0x9000
    spr = sprite_data(sets[1][2])           # les pens des blocs sont communs a tous les jeux
    for s in sets[2:]:
        assert sprite_data(s[2]) == spr, 'les blocs doivent etre identiques dans tous les decors'
    sbase = base + len(spr)
    tab, seq, streams = sound_data(sbase)
    pieces = piece_data()
    paddr = sbase + len(tab) + len(seq)
    laddr = paddr + len(pieces)
    data = spr + tab + seq + pieces + level_data(laddr)
    (BUILD / 'data.bin').write_bytes(data)
    (BUILD / 'bank6.bin').write_bytes(streams)

    h = ['/* genere par tools/convert.py */',
         '#define SPRITES_ADDR 0x%04X' % base,
         '#define SOUNDTAB_ADDR 0x%04X' % sbase,
         '#define MUSICSEQ_ADDR 0x%04X' % (sbase + len(tab)),
         '#define PIECES_ADDR 0x%04X' % paddr,
         '#define LEVELS_ADDR 0x%04X' % laddr,
         'static const unsigned char palettes[6][16] = {']
    for label, _, pal, _ in sets:
        h.append('  {%s}, /* %s : encres %s */' % (','.join('0x%02X' % HW[c] for c in pal), label,
                                                   ' '.join(map(str, pal))))
    h.append('};')
    (BUILD / 'assets.h').write_text('\n'.join(h) + '\n', encoding='ascii')
    print('banques 4, 5, 6 : %d, %d, %d ; data %d octets'
          % (len(bank4), len(bank5), len(streams), len(data)))


if __name__ == '__main__':
    main()

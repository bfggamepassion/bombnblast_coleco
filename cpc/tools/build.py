"""Construit build/bombnblast.dsk (Amstrad CPC 6128).

  python tools/build.py               disquette du jeu
  python tools/build.py --autotest    le jeu joue seul (essais), bombnblast_test.dsk

Outils : SDCC 3.0 fourni dans le depot (../SDCC) et RASM, pris dans le kit CPC
(variable KIT, par defaut C:/Coding/kit-amstrad-cpc) ou dans la variable RASM.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, BUILD = ROOT / 'src', ROOT / 'build'
SDCC = ROOT.parent / 'SDCC' / 'bin'
KIT = Path(os.environ.get('KIT', 'C:/Coding/kit-amstrad-cpc'))
RASM = os.environ.get('RASM') or str(KIT / 'tools' / 'rasm' / 'rasm.exe')

CODE_BASE = 0x0200
CODE_LIMIT = 0x4000             # l'ecran B commence la
DATA_RAM = 0xB280               # variables
DATA_RAM_LIMIT = 0xBE00         # au-dessus : la pile


def run(args, cwd=BUILD):
    env = dict(os.environ, PATH=str(SDCC) + os.pathsep + os.environ['PATH'])
    r = subprocess.run([str(a) for a in args], cwd=cwd, env=env, capture_output=True, text=True,
                       errors='replace', timeout=300)
    out = re.sub(r'\x1b\[[0-9;]*m', '', r.stdout + r.stderr).strip()
    if out:
        print(out)
    if r.returncode:
        sys.exit('echec : ' + ' '.join(map(str, args)))
    return out


def ihx_to_bin(path):
    mem = {}
    for line in path.read_text().split():
        d = bytes.fromhex(line[1:])
        n, addr, kind = d[0], d[1] << 8 | d[2], d[3]
        if kind == 0:
            for i in range(n):
                mem[addr + i] = d[4 + i]
    lo, hi = min(mem), max(mem) + 1
    return lo, hi, bytes(mem.get(a, 0) for a in range(lo, hi))


def areas(mapfile):
    found = {}
    for m in re.finditer(r'^(_\w+)\s+([0-9A-F]{4,8})\s+([0-9A-F]{4,8}) =', mapfile.read_text(), re.M):
        found[m[1]] = (int(m[2], 16), int(m[3], 16))
    return found


def main():
    BUILD.mkdir(exist_ok=True)
    run([sys.executable, ROOT / 'tools' / 'convert.py'])

    autotest = '--autotest' in sys.argv
    defs = ['-DAUTOTEST'] if autotest else []
    defs += [a for a in sys.argv[1:] if a.startswith('-D')]
    rels = []
    for s in ('crt0', 'video'):
        run([SDCC / 'sdasz80.exe', '-plosgff', s + '.rel', SRC / (s + '.s')])
        rels.append(s + '.rel')
    for c in (SRC / 'game.c', SRC / 'sys.c'):
        shutil.copy(c, BUILD / c.name)      # SDCC 3.0 n'aime pas les espaces dans les chemins
        shutil.copy(SRC / 'coleco.h', BUILD / 'coleco.h')
        shutil.copy(SRC / 'cpc.h', BUILD / 'cpc.h')
        run([SDCC / 'sdcc.exe', '-mz80', '-c', '--std-c99', '--opt-code-speed', '-I.', *defs, c.name])
        rels.append(c.stem + '.rel')

    run([SDCC / 'sdcc.exe', '-mz80', '--no-std-crt0', '--code-loc', '0x0240',
         '--data-loc', hex(DATA_RAM), '-o', 'game.ihx', *rels])
    lo, hi, code = ihx_to_bin(BUILD / 'game.ihx')
    a = areas(BUILD / 'game.map')
    data_end = sum(a['_DATA'])
    print('code %04X-%04X (%d octets libres), variables %04X-%04X'
          % (lo, hi, CODE_LIMIT - hi, a['_DATA'][0], data_end))
    if lo != CODE_BASE or hi > CODE_LIMIT:
        sys.exit('le programme ne tient pas entre %04X et %04X' % (CODE_BASE, CODE_LIMIT))
    if data_end > DATA_RAM_LIMIT:
        sys.exit('trop de variables')
    data = (BUILD / 'data.bin').read_bytes()
    if 0x9000 + len(data) > DATA_RAM:
        sys.exit('data.bin deborde sur les variables')
    (BUILD / 'code.bin').write_bytes(code)

    loader = (SRC / 'loader.asm').read_text(encoding='utf-8')
    asm = ['DATA_SIZE equ %d' % len(data), loader,
           "        save 'DISC.BIN',#8000,fin-#8000,DSK,'bombnblast.dsk'"]
    for name, addr, file in (('BANK4', 0x4000, 'bank4.bin'), ('BANK5', 0x4000, 'bank5.bin'),
                             ('BANK6', 0x4000, 'bank6.bin'),
                             ('DATA', 0x4000, 'data.bin'), ('CODE', CODE_BASE, 'code.bin')):
        # chaque fichier dans son propre espace memoire RASM, avec son adresse de chargement
        asm += ['        bank', '        org #%04X' % addr, 'deb_%s' % name,
                "        incbin '%s'" % file, 'fin_%s' % name,
                "        save '%s.BIN',deb_%s,fin_%s-deb_%s,DSK,'bombnblast.dsk'" % (name, name, name, name)]
    (BUILD / 'disque.asm').write_text('\n'.join(asm) + '\n', encoding='utf-8')
    dsk = BUILD / 'bombnblast.dsk'
    if dsk.exists():
        dsk.unlink()
    run([RASM, 'disque.asm', '-eo', '-o', 'loader'])
    if not dsk.exists():
        sys.exit('pas de DSK')
    if autotest:
        dsk = dsk.replace(BUILD / 'bombnblast_test.dsk')
    print('OK :', dsk)


if __name__ == '__main__':
    main()

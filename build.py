"""Construit le catalogue de jeux de la RG556 : site/data.js et site/covers/.

Usage : python build.py "D:\\Informatique\\Anbernic 556\\SD RETROGAME"
La source est une copie de la carte SD (ou la carte elle-même si elle a une lettre de lecteur).
Genres : catver.ini (arcade) et listes libretro (consoles) dans sources/, puis genres-manuels.csv,
qui a toujours le dernier mot (une ligne par jeu : dossier;jeu;genre;sur).
"""
import csv, json, os, re, sys, zipfile, zlib, unicodedata
from pathlib import Path
from PIL import Image

ICI = Path(__file__).resolve().parent
SITE = ICI / 'site'
SOURCES = ICI / 'sources'

CONSOLES = {  # dossier -> (nom affiché, famille, liste libretro)
    'megadrive': ('Mega Drive', 'console', 'Sega - Mega Drive - Genesis'),
    'mastersystem': ('Master System', 'console', 'Sega - Master System - Mark III'),
    'msx2+': ('MSX2+', 'console', ['Microsoft - MSX2', 'Microsoft - MSX 2', 'Microsoft - MSX']),
    'msx1': ('MSX', 'console', 'Microsoft - MSX'),
    'msx2': ('MSX2', 'console', ['Microsoft - MSX2', 'Microsoft - MSX 2']),
    'pcengine': ('PC Engine', 'console', 'NEC - PC Engine - TurboGrafx 16'),
    'wswanc': ('WonderSwan Color', 'console', 'Bandai - WonderSwan Color'),
    'wswan': ('WonderSwan', 'console', None),
    'psp': ('PSP', 'console', 'Sony - PlayStation Portable'),
    'psx': ('PlayStation', 'console', None),
    'ps2': ('PlayStation 2', 'console', None),
    'psv': ('PS Vita', 'console', None),
    'ss': ('Saturn', 'console', None),
    'saturn': ('Saturn', 'console', None),
    'dreamcast': ('Dreamcast', 'console', None),
    'pico8': ('PICO-8', 'console', None),
    'openbor': ('OpenBOR', 'console', None),
    'easyrpg': ('EasyRPG', 'console', None),
    'varcade': ('Arcade', 'arcade', None),
    'fbneo': ('Arcade FinalBurn Neo', 'arcade', None),
    'mame': ('Arcade MAME', 'arcade', None),
    'cps1': ('Capcom CPS-1', 'arcade', None),
    'cps2': ('Capcom CPS-2', 'arcade', None),
    'cps3': ('Capcom CPS-3', 'arcade', None),
    'naomi': ('Naomi', 'arcade', None),
    'atomiswave': ('Atomiswave', 'arcade', None),
}
GENRES = ['Action / Plateforme', 'Combat', "Beat'em up", "Shoot'em up", 'Tir', 'Course', 'Sport',
          'RPG', 'Aventure', 'Réflexion / Puzzle', 'Stratégie', 'Autre']

SKIP_DIR = re.compile(r'^(images?|videos?|media|bios|mame2003-plus|mame2003|mame2010|mame|fbneo|finalburn neo|'
                      r'bluemsx|dc|hi|nvram|cfg|saves?|states?|manuals?)$', re.I)
SKIP_FILE = re.compile(r'^(gamelist\.xml|_info\.txt|psp2updat\.pup|psvupdat\.pup)$|\.(xml|txt|png|jpe?g|gif|mp4|nfo|'
                       r'db|ini|cfg|dat|srm|sav|state\d*|pdf|md|bak|log|json|keep|nomedia|pup|sta|sram|cmos|nv|eep|rtc)$', re.I)
SIDECAR = re.compile(r'\.(bin|img|sub|ccd)$', re.I)
BIOS = {'neogeo', 'pgm', 'naomi', 'awbios', 'qsound', 'decocass', 'skns', 'stvbios', 'cpzn1', 'cpzn2', 'nmk004'}


def norm(s):
    """Titre réduit pour comparer : sans numéro de rangement, sans (pays), sans accents ni ponctuation."""
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'^\s*[a-z]?\d{2,3}\s+', '', s)          # « 131 Home Alone », « A07 tekken 5 »
    s = re.sub(r'[\(\[].*?[\)\]]', ' ', s)
    s = s.replace('&', ' and ')
    s = re.sub(r'\b(the|a|an)\b', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s)


def genre_fr(g):
    g = (g or '').lower().replace('* mature *', '').strip()
    if not g or g.startswith(('uncategorized', 'misc', 'bios', 'n/a')):
        return None  # genre inconnu : classement manuel
    rules = [
        (r"beat.{0,2}em|brawler|fighter / scrolling|fighter scrolling|hack and slash", "Beat'em up"),
        (r'fight|versus|wrestl|boxing', 'Combat'),
        (r"shoot.{0,2}em|shmup|shooter / (flying|space|scrolling)|horizontal|vertical", "Shoot'em up"),
        (r'light.?gun|shooter|gun|run and gun|run & gun|first.person|fps', 'Tir'),
        (r'sport|soccer|football|golf|tennis|baseball|basket|hockey|bowling|skat|ski|olymp', 'Sport'),
        (r'rac|driving|kart', 'Course'),
        (r'role|rpg', 'RPG'),
        (r'adventure|visual novel|point', 'Aventure'),
        (r'puzzle|maze|quiz|board|card|casino|mahjong|tabletop|ball & paddle|breakout|trivia|pinball', 'Réflexion / Puzzle'),
        (r'strateg|tactic|war ?game', 'Stratégie'),
        (r'platform|action|climbing|jump', 'Action / Plateforme'),
    ]
    for pat, fr in rules:
        if re.search(pat, g):
            return fr
    return 'Autre'


def lire_catver():
    out = {}
    p = SOURCES / 'catver-mame2003.ini'
    if not p.exists():
        return out
    section = ''
    for line in p.read_text(encoding='latin-1').splitlines():
        if line.startswith('['):
            section = line.strip('[] ').lower()
        elif section == 'category' and '=' in line:
            k, v = line.split('=', 1)
            out[k.strip().lower()] = v.strip()
    return out


def lire_libretro(nom):
    """Liste libretro -> ({crc: genre}, {titre réduit: genre})"""
    crc, titres = {}, {}
    for n in ([nom] if isinstance(nom, str) else nom or []):
        p = SOURCES / f'genre - {n}.dat'
        if not p.exists():
            continue
        t = p.read_text(encoding='utf-8', errors='replace')
        for bloc in re.findall(r'game \((.*?)\n\)', t, re.S):
            g = re.search(r'genre "(.*?)"', bloc)
            if not g:
                continue
            c = re.search(r'crc ([0-9A-Fa-f]{8})', bloc)
            m = re.search(r'comment "(.*?)"', bloc)
            if c:
                crc.setdefault(c.group(1).upper(), g.group(1))
            if m:
                titres.setdefault(norm(m.group(1)), g.group(1))
    return crc, titres


def crc_fichier(p):
    try:
        if p.stat().st_size > 64 * 2**20:
            return None
        if p.suffix.lower() == '.zip':
            with zipfile.ZipFile(p) as z:
                infos = [i for i in z.infolist() if not i.is_dir()]
                return f'{infos[0].CRC:08X}' if len(infos) == 1 else None
        return f'{zlib.crc32(p.read_bytes()) & 0xFFFFFFFF:08X}'
    except Exception:
        return None


def jeux_du_dossier(d, prefixe=''):
    """(nom affiché, chemin, est_dossier) pour chaque jeu, avec les mêmes règles que liste-jeux.ps1."""
    items = sorted(d.iterdir(), key=lambda x: x.name.lower())
    noms = [i.name for i in items if i.is_file()]
    a_cue = any(re.search(r'\.(cue|m3u|gdi|chd)$', n, re.I) for n in noms)
    for it in items:
        if it.is_dir():
            if SKIP_DIR.match(it.name):
                continue
            if it.name.lower() == 'games':
                yield from jeux_du_dossier(it)
                continue
            yield it.name, it, True
            continue
        n = it.name
        if re.search(r'\.p8(\.png)?$', n, re.I):
            yield re.sub(r'\.p8(\.png)?$', '', n, flags=re.I), it, False
            continue
        if SKIP_FILE.search(n) or (a_cue and SIDECAR.search(n)):
            continue
        yield it.stem, it, False


def images_du_systeme(d):
    imgs = {}
    for sous in ('images', 'image'):
        for f in (d / sous).glob('*') if (d / sous).is_dir() else []:
            if f.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp'):
                imgs[f.stem.lower()] = f
    return imgs


def choisir_images(nom, fichier, imgs):
    base = nom.lower()
    alt = re.sub(r'^(\d+)\.', r'\1 ', base)  # « 001.Violent Soldier » -> image « 001 Violent Soldier-image »
    cover = next((imgs[k] for b in dict.fromkeys((base, alt)) for k in (b, b + '-image', b + '-thumb', b + '.000')
                  if k in imgs), None)
    if fichier.suffix.lower() == '.png' and fichier.name.lower().endswith('.p8.png'):
        cover = fichier
    shot = next((imgs[k] for k in sorted(imgs) if k.startswith(base + '-') and re.match(r'.*-\d{6}-\d{6}$', k)), None) \
        or imgs.get(base + '.001')
    return cover, shot


def vignette(src, dest, largeur):
    if dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im = im.convert('RGB')
        if im.width > largeur:
            im = im.resize((largeur, round(im.height * largeur / im.width)), Image.LANCZOS)
        im.save(dest, 'JPEG', quality=80, optimize=True)


def lire_noms(d, famille, arcade):
    """Vrais titres : gamelist.xml du dossier, puis (arcade) la liste MAME 2003. Clé = nom du fichier sans extension."""
    noms = {}
    p = d / 'gamelist.xml'
    if p.exists():
        t = p.read_text(encoding='utf-8', errors='replace')
        for chemin, nom in re.findall(r'<path>\s*\./(.*?)\s*</path>\s*<name>(.*?)</name>', t, re.S):
            cle = Path(chemin.replace('&amp;', '&')).stem.lower()
            nom = nom.replace('&amp;', '&').replace('&apos;', "'").replace('&quot;', '"').strip()
            if nom and nom.lower() != cle:
                noms[cle] = nom
    if famille == 'arcade':
        for k, v in arcade.items():
            noms.setdefault(k, re.sub(r'\s*\([^)]*\)\s*$', '', v))
    return noms


def lire_manuels():
    p = ICI / 'genres-manuels.csv'
    out = {}
    if p.exists():
        with p.open(encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f, delimiter=';'):
                if r.get('genre'):
                    out[(r['dossier'], r['jeu'])] = (r['genre'].strip(), (r.get('sur') or 'oui').strip().lower() != 'non')
    return out


def main(source):
    source = Path(source)
    catver = lire_catver()
    manuels = lire_manuels()
    pa = SOURCES / 'noms-arcade.tsv'
    arcade = dict(l.split('\t', 1) for l in pa.read_text(encoding='utf-8').splitlines() if '\t' in l) if pa.exists() else {}
    jeux, sans_genre = [], []
    for d in sorted(source.iterdir(), key=lambda x: x.name.lower()):
        if not d.is_dir() or d.name not in CONSOLES:
            continue
        nom_sys, famille, liste = CONSOLES[d.name]
        crcs, titres = lire_libretro(liste) if liste else ({}, {})
        imgs = images_du_systeme(d)
        titres_vrais = lire_noms(d, famille, arcade)
        for nom, chemin, est_dossier in jeux_du_dossier(d):
            if famille == 'arcade' and nom.lower() in BIOS:
                continue
            genre, sur, src = None, True, ''
            if (d.name, nom) in manuels:
                genre, sur = manuels[(d.name, nom)]; src = 'manuel'
            elif famille == 'arcade' and nom.lower() in catver:
                genre, src = genre_fr(catver[nom.lower()]), 'catver'
            elif liste:
                c = None if est_dossier else crc_fichier(chemin)
                g = crcs.get(c) if c else None
                g = g or titres.get(norm(nom))
                if g:
                    genre, src = genre_fr(g), 'libretro'
            if not genre:
                sans_genre.append((d.name, nom))
                genre, sur = 'Autre', False
            cover, shot = (None, None) if est_dossier else choisir_images(nom, chemin, imgs)
            if est_dossier:
                cover, shot = choisir_images(nom, Path(nom), imgs)
            # Identifiant stable (console + fichier) : une jaquette déjà réduite n'est jamais attribuée à un autre jeu.
            jid = __import__('hashlib').sha1(f'{d.name}/{chemin.name}'.encode()).hexdigest()[:10]
            vrai = titres_vrais.get(nom.lower()) if famille == 'arcade' else None
            e = {'id': jid, 'n': re.sub(r'\s+', ' ', vrai or nom).strip(), 's': d.name, 'g': genre,
                 'f': chemin.name + ('/' if est_dossier else '')}
            if not sur:
                e['v'] = 1  # genre à vérifier
            web = SOURCES / 'jaquettes-web' / f'{jid}.png'   # jaquette trouvée en ligne (jaquettes.py)
            if not cover and web.exists():
                cover = web
            if cover:
                vignette(cover, SITE / 'covers' / f'{jid}.jpg', 240); e['c'] = 1
            if shot:
                vignette(shot, SITE / 'shots' / f'{jid}.jpg', 480); e['k'] = 1
            jeux.append(e)
    systemes = {k: v[0] for k, v in CONSOLES.items()}
    data = {'genres': GENRES, 'systemes': systemes, 'jeux': jeux}
    (SITE / 'data.js').write_text('window.CATALOGUE = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n', encoding='utf-8')
    with (ICI / 'sans-genre.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';'); w.writerow(['dossier', 'jeu', 'genre', 'sur'])
        for s, n in sans_genre:
            w.writerow([s, n, '', ''])
    from collections import Counter
    print(f'{len(jeux)} jeux, {sum(1 for j in jeux if "c" in j)} jaquettes, {len(sans_genre)} sans genre de référence')
    for (s, src), n in sorted(Counter((j['s'], 'v' in j) for j in jeux).items()):
        pass
    print(Counter(j['g'] for j in jeux).most_common())


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else r'D:\Informatique\Anbernic 556\SD RETROGAME')

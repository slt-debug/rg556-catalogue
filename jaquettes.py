"""Cherche une jaquette en ligne (libretro-thumbnails) pour chaque jeu qui n'en a pas sur la carte SD.

Étape 1 : python jaquettes.py proposer  -> jaquettes-web.csv (une proposition par jeu, colonne « ok » vide)
Étape 2 : relire / valider (ok = oui ou non), puis : python jaquettes.py telecharger
          -> sources/jaquettes-web/<id>.png, utilisées par build.py quand la carte n'a pas d'image.
"""
import csv, difflib, json, re, sys, urllib.parse, urllib.request
from pathlib import Path

ICI = Path(__file__).parent
LISTES = ICI / 'sources' / 'boxarts'
CACHE = ICI / 'sources' / 'jaquettes-web'
CSV = ICI / 'jaquettes-web.csv'
ARCADE = ('MAME', 'FBNeo_-_Arcade_Games')
DEPOTS = {
    'megadrive': ['Sega_-_Mega_Drive_-_Genesis'], 'mastersystem': ['Sega_-_Master_System_-_Mark_III'],
    'msx2+': ['Microsoft_-_MSX2', 'Microsoft_-_MSX'], 'pcengine': ['NEC_-_PC_Engine_-_TurboGrafx_16'],
    'wswanc': ['Bandai_-_WonderSwan_Color'], 'psp': ['Sony_-_PlayStation_Portable'],
    'psv': ['Sony_-_PlayStation_Vita'], 'ps2': ['Sony_-_PlayStation_2'], 'psx': ['Sony_-_PlayStation'],
    'ss': ['Sega_-_Saturn'], 'dreamcast': ['Sega_-_Dreamcast'], 'naomi': ['Sega_-_Naomi'], 'atomiswave': ['Atomiswave'],
    'varcade': ARCADE, 'cps1': ARCADE, 'cps2': ARCADE, 'cps3': ARCADE, 'fbneo': ARCADE, 'mame': ARCADE,
}
REGIONS = ['(USA', '(World', '(Europe', '(France', '(Japan']


def cle(t):
    t = t.lower().replace('&', ' and ')
    t = re.sub(r'\[.*?\]|\(.*?\)', ' ', t)
    t = re.sub(r'^\s*\d{1,4}\s*[.\-_ ]\s*', '', t)           # « 001.Violent Soldier », « 448 Street Racer »
    t = re.sub(r'^(.*?),\s*the\b', r'the \1', t)               # « Addams Family, The »
    t = re.sub(r'\b(the|a)\b', ' ', t)
    t = re.sub(r'\s1\s*$', '', t)                              # « Earthworm Jim 1 » = « Earthworm Jim »
    t = re.sub(r'\b(ii)\b', '2', t); t = re.sub(r'\b(iii)\b', '3', t); t = re.sub(r'\b(iv)\b', '4', t)
    return re.sub(r'[^a-z0-9]+', '', t)


def rang(nom):
    """Plus petit = meilleur : région préférée, pas de prototype ni de démo."""
    r = next((i for i, x in enumerate(REGIONS) if x in nom), len(REGIONS))
    return (bool(re.search(r'\((Beta|Proto|Demo|Sample|Pirate|Unl|Hack)', nom)), r, len(nom))


def catalogue():
    t = (ICI / 'site' / 'data.js').read_text(encoding='utf-8')
    return json.loads(t[t.index('{'):t.rindex('}') + 1])['jeux']


def index(depot):
    noms = [l[:-4] for l in (LISTES / f'{depot}.txt').read_text(encoding='utf-8').splitlines() if l.endswith('.png')]
    par_cle = {}
    for n in noms:
        par_cle.setdefault(cle(n), []).append(n)
    return {k: sorted(v, key=rang)[0] for k, v in par_cle.items()}, set(noms)


def proposer():
    arcade = {}
    pa = ICI / 'sources' / 'noms-arcade.tsv'
    for l in pa.read_text(encoding='utf-8').splitlines():
        k, _, v = l.partition('\t'); arcade[k] = v
    idx = {}
    lignes = []
    for j in catalogue():
        if 'c' in j or j['s'] not in DEPOTS:
            continue
        court = re.sub(r'\.zip$', '', j['f'], flags=re.I).lower()
        trouve = None
        for depot in DEPOTS[j['s']]:
            if depot not in idx:
                idx[depot] = index(depot)
            par_cle, tous = idx[depot]
            exact = arcade.get(court, '').replace('&', '_').replace('/', '_').replace(':', '_')
            if exact in tous:                                   # arcade : titre MAME complet identique
                trouve = (depot, exact, 'exact'); break
            k = cle(j['n'])
            if k in par_cle:
                trouve = (depot, par_cle[k], 'titre'); break
            proche = difflib.get_close_matches(k, par_cle.keys(), n=1, cutoff=0.9) if len(k) > 5 else []
            if proche and re.findall(r'\d+', proche[0]) != re.findall(r'\d+', k):
                proche = []                                     # « Jurassic Park 2 » n'est pas « Jurassic Park »
            if proche and not trouve:
                trouve = (depot, par_cle[proche[0]], 'proche')
        if trouve:
            lignes.append([j['id'], j['s'], j['n'], trouve[0], trouve[1], trouve[2], ''])
    with CSV.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(['id', 'console', 'jeu', 'depot', 'jaquette', 'correspondance', 'ok'])
        w.writerows(lignes)
    from collections import Counter
    sans = sum(1 for j in catalogue() if 'c' not in j)
    print(f'{sans} jeux sans jaquette, {len(lignes)} propositions', Counter(l[5] for l in lignes))


def url(depot, nom):
    return (f'https://raw.githubusercontent.com/libretro-thumbnails/{depot}/master/Named_Boxarts/'
            + urllib.parse.quote(nom + '.png'))


def telecharger(tout=False):
    """Télécharge les jaquettes validées (ok = oui), ou toutes sauf ok = non avec --tout."""
    from concurrent.futures import ThreadPoolExecutor
    CACHE.mkdir(parents=True, exist_ok=True)
    a_faire = [l for l in csv.DictReader(CSV.open(encoding='utf-8-sig'), delimiter=';')
               if l['ok'].strip().lower() != 'non' and (tout or l['ok'].strip().lower() == 'oui')
               and not (CACHE / f"{l['id']}.png").exists()]

    def un(l):
        try:
            nom = l['jaquette']
            for _ in range(3):                      # certains fichiers du dépôt sont des liens vers une autre jaquette
                data = urllib.request.urlopen(url(l['depot'], nom)).read()
                if data[:4] == b'\x89PNG':
                    (CACHE / f"{l['id']}.png").write_bytes(data); return True
                nom = data.decode('utf-8').strip().rsplit('/', 1)[-1].removesuffix('.png')
            print('lien sans fin', l['jeu']); return False
        except Exception as e:
            print('échec', l['jeu'], e); return False
    with ThreadPoolExecutor(8) as ex:
        print(sum(ex.map(un, a_faire)), 'jaquettes téléchargées')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    {'proposer': proposer, 'telecharger': lambda: telecharger('--tout' in sys.argv)}[sys.argv[1]]()

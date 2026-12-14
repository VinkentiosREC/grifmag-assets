"""Étape 4 : propose la sélection fournis/ du lot 1 (NOX / LONE WOLF / ULTIME), SANS RIEN COPIER.
Lit outils/rapports/inventaire.csv. Une seule copie par sha256, de préférence dans un dossier rangé.
Sorties (outils/rapports/) :
  selection-lot1.csv   : source, destination, sha256, taille, motif
  selection-ambigus.csv: cas à trancher (mêmes noms/tailles différentes, « (1) » différents, racine non classée, ZIP non couverts)
"""
import csv, os, re, unicodedata, collections

RAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rapports")
MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".glb", ".gltf", ".mp3"}

# Dossiers rangés -> destination
RANGES = [
    ("noxatthedoorasset\\glb-charlotte\\", "3d/glb-charlotte/"),
    ("noxatthedoorasset\\commissariat\\", "fournis/nox-lonewolf/commissariat/"),
    ("noxatthedoorasset\\neuronexus\\", "fournis/nox-lonewolf/neuronexus/"),
    ("noxatthedoorasset\\test-habillage\\", "fournis/nox-lonewolf/test-habillage/"),
    ("noxatthedoorasset\\", "fournis/nox-lonewolf/natd/"),
    ("lonetriadasset\\", "fournis/nox-lonewolf/lone-triad/"),
    ("AssetsLoneZero\\", "fournis/nox-lonewolf/neon-gp/"),
]
# Racine de Downloads : mots-clés (sur nom normalisé) -> destination. Pas de dossier racine/.
HORS_LOT = re.compile(r"nyx|\bunt\b|2526|hydr|greg|chad|neige|iron|jungle|\bmp\b|ferrum", re.I)
RACINE_IMG = [
    (r"^natd", "fournis/nox-lonewolf/natd/"),
    (r"^1?lwa|lone-?wolf|loup", "fournis/nox-lonewolf/lone-wolf/"),
    (r"ascension", "fournis/nox-lonewolf/ascension/"),
    (r"griffe", "fournis/nox-lonewolf/griffes/"),
    (r"nox|maya|charlotte|delaunay", "fournis/nox-lonewolf/persos/"),
]
VOIX = re.compile(r"^(nox|maya|narrateur|croupier|kai7|tino|delaunay)", re.I)


def norm(name):
    base, ext = os.path.splitext(name)
    s = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return (s or "sans-nom") + ext.lower()


rows = list(csv.DictReader(open(os.path.join(RAP, "inventaire.csv"), encoding="utf-8")))
by_hash = collections.defaultdict(list)
for r in rows:
    by_hash[r["sha256"]].append(r)


def dest_for(r):
    p, ext = r["chemin"], r["extension"]
    for pre, d in RANGES:
        if p.startswith(pre):
            return d, "dossier rangé", 0
    if "\\" in p or ext not in MEDIA:
        return None, None, None
    n = norm(p)
    if HORS_LOT.search(n):
        return None, "hors lot", None
    if ext == ".mp3":
        return ("fournis/voix/", "voix racine", 1) if VOIX.match(n) else (None, "mp3 racine non classé", None)
    for pat, d in RACINE_IMG:
        if re.search(pat, n):
            return d, "racine mot-clé", 1
    return None, "racine non classée", None


cands = {}      # sha -> (prio, row, dest, motif)
ambig = []
for r in rows:
    d, motif, prio = dest_for(r)
    if d is None:
        if motif in ("racine non classée", "mp3 racine non classé"):
            # ambigu seulement si l'empreinte n'existe pas déjà dans un dossier rangé
            if not any(dest_for(x)[2] == 0 for x in by_hash[r["sha256"]]):
                ambig.append((motif, r["chemin"], r["taille"], ""))
        continue
    cur = cands.get(r["sha256"])
    if cur is None or (prio, len(r["chemin"])) < (cur[0], len(cur[1]["chemin"])):
        cands[r["sha256"]] = (prio, r, d, motif)

# Destinations + collisions de noms
sel, used = [], collections.Counter()
for sha, (prio, r, d, motif) in sorted(cands.items(), key=lambda x: x[1][1]["chemin"]):
    nm = norm(os.path.basename(r["chemin"]))
    dst = d + nm
    if used[dst]:
        b, e = os.path.splitext(nm)
        dst = f"{d}{b}-{sha[:8]}{e}"
        ambig.append(("nom normalisé en collision (renommé avec empreinte)", r["chemin"], r["taille"], dst))
    used[d + nm] += 1
    sel.append((r["chemin"], dst, sha, r["taille"], motif))

# Mêmes noms (sans « (n) ») mais empreintes différentes, dans la sélection
grp = collections.defaultdict(set)
for src, dst, sha, t, m in sel:
    key = re.sub(r"\s*\(\d+\)", "", os.path.basename(src)).lower()
    grp[key].add((src, t))
for k, v in grp.items():
    if len(v) > 1:
        for src, t in sorted(v):
            tag = "« (n) » autre prise" if re.search(r"\(\d+\)", src) else "même nom, contenu différent"
            ambig.append((tag, src, t, ""))

# ZIP non couverts à 100 % : entrées manquantes
mf = os.path.join(RAP, "verif_zip-manquants.csv")
if os.path.exists(mf):
    for r in csv.DictReader(open(mf, encoding="utf-8")):
        ambig.append(("entrée de ZIP absente décompressée", f"{r['zip']}::{r['entree']}", r["taille"], ""))

big = [s for s in sel if int(s[3]) > 50 * 1024 * 1024]
with open(os.path.join(RAP, "selection-lot1.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["source", "destination", "sha256", "taille", "motif"]); w.writerows(sel)
with open(os.path.join(RAP, "selection-ambigus.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["cas", "source", "taille", "note"]); w.writerows(ambig)

print(f"sélection: {len(sel)} fichiers, {sum(int(s[3]) for s in sel)/1e6:.1f} Mo")
for d, c in sorted(collections.Counter(s[1].rsplit('/', 1)[0] for s in sel).items()):
    print(f"  {c:4d}  {d}/")
print(f"fichiers > 50 Mo: {len(big)}")
print("ambigus:", dict(collections.Counter(a[0] for a in ambig)))

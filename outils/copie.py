"""Étape 5 : copie la sélection du lot 1 dans le dépôt (Téléchargements en LECTURE seule).
- Copie chaque ligne de outils/rapports/selection-lot1.csv, vérifie le sha256 après copie.
- Extrait les entrées de ZIP absentes décompressées (verif_zip-manquants.csv) vers lone-wolf/, sans modifier le ZIP.
- Écrit outils/rapports/copie-lot1.csv (source d'origine -> destination, sha256) pour le manifeste,
  et outils/rapports/a-classer-plus-tard.csv (racine non classée + mp3 non classés).
Ne remplace jamais un fichier existant dans le dépôt.
"""
import csv, hashlib, os, re, shutil, unicodedata, zipfile

SRC = r"C:\Users\vince\Downloads"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAP = os.path.join(REPO, "outils", "rapports")
ZIP_DEST = "fournis/nox-lonewolf/lone-wolf/"


def norm(name):
    base, ext = os.path.splitext(name)
    s = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return (s or "sans-nom") + ext.lower()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


log, erreurs, deja = [], [], 0

def place(dst_rel, writer, src_label, sha_attendu):
    global deja
    dst = os.path.join(REPO, dst_rel)
    if os.path.exists(dst):
        if sha256_file(dst) == sha_attendu:
            deja += 1
            log.append((src_label, dst_rel, sha_attendu, os.path.getsize(dst)))
        else:
            erreurs.append((src_label, dst_rel, "destination existe avec un contenu différent"))
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    writer(dst)
    h = sha256_file(dst)
    if sha_attendu and h != sha_attendu:
        erreurs.append((src_label, dst_rel, "empreinte différente après copie"))
    log.append((src_label, dst_rel, h, os.path.getsize(dst)))


# 1. Sélection
for r in csv.DictReader(open(os.path.join(RAP, "selection-lot1.csv"), encoding="utf-8")):
    src = os.path.join(SRC, r["source"])
    place(r["destination"], lambda d, s=src: shutil.copy2(s, d), r["source"], r["sha256"])

# 2. Entrées de ZIP manquantes (lecture du ZIP uniquement)
mf = os.path.join(RAP, "verif_zip-manquants.csv")
for r in csv.DictReader(open(mf, encoding="utf-8")):
    zp = os.path.join(SRC, r["zip"])
    with zipfile.ZipFile(zp) as zf:
        data = zf.read(r["entree"])
    sha = hashlib.sha256(data).hexdigest()
    def w(d, data=data):
        with open(d, "wb") as f:
            f.write(data)
    place(ZIP_DEST + norm(os.path.basename(r["entree"])), w, f"{r['zip']}::{r['entree']}", sha)

with open(os.path.join(RAP, "copie-lot1.csv"), "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f); wr.writerow(["source_origine", "destination", "sha256", "taille"]); wr.writerows(log)

# 3. À classer plus tard
n_ac = 0
with open(os.path.join(RAP, "a-classer-plus-tard.csv"), "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f); wr.writerow(["cas", "source", "taille"])
    for r in csv.DictReader(open(os.path.join(RAP, "selection-ambigus.csv"), encoding="utf-8")):
        if r["cas"] in ("racine non classée", "mp3 racine non classé"):
            wr.writerow([r["cas"], r["source"], r["taille"]]); n_ac += 1

if erreurs:
    with open(os.path.join(RAP, "copie-lot1-erreurs.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(erreurs)
print(f"placés: {len(log)} fichiers ({deja} déjà présents), {sum(x[3] for x in log)/1e6:.1f} Mo")
print(f"erreurs: {len(erreurs)}")
print(f"à classer plus tard: {n_ac}")

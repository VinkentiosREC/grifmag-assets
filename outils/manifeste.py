"""Étape 7 : catalogue/manifeste.json pour tous les assets du dépôt (fournis/, generes/, 3d/).
Par fichier : chemin, sha256, taille, source d'origine, univers, jeux.
- Source d'origine : outils/rapports/copie-lot1.csv et conversion-audio.csv ; à défaut, reprise du manifeste existant
  (les rapports étant ignorés par git, le manifeste conserve la correspondance).
- Univers / jeux : outils/univers.json.
"""
import csv, hashlib, json, os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAP = os.path.join(REPO, "outils", "rapports")
OUT = os.path.join(REPO, "catalogue", "manifeste.json")
RACINES = ("fournis", "generes", "3d")
DL = "Downloads\\"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


regles = json.load(open(os.path.join(REPO, "outils", "univers.json"), encoding="utf-8"))
ancien = {}
if os.path.exists(OUT):
    ancien = {e["chemin"]: e for e in json.load(open(OUT, encoding="utf-8"))["fichiers"]}

sources = {}
p = os.path.join(RAP, "copie-lot1.csv")
if os.path.exists(p):
    for r in csv.DictReader(open(p, encoding="utf-8")):
        sources[r["destination"]] = DL + r["source_origine"]
p = os.path.join(RAP, "conversion-audio.csv")
if os.path.exists(p):
    for r in csv.DictReader(open(p, encoding="utf-8")):
        for ext in ("flac", "mp3"):
            sources[f"fournis/musiques/{ext}/{r['nom']}.{ext}"] = f"{DL}{r['wav_origine']} (converti {ext})"

fichiers, sans_source, sans_univers = [], 0, 0
for racine in RACINES:
    for root, _, files in os.walk(os.path.join(REPO, racine)):
        for n in sorted(files):
            full = os.path.join(root, n)
            rel = os.path.relpath(full, REPO).replace("\\", "/")
            univers, jeux = None, []
            for pre, v in sorted(regles["dossiers"].items(), key=lambda x: -len(x[0])):
                if rel.startswith(pre):
                    univers, jeux = v["univers"], v["jeux"]; break
            univers = regles["fichiers"].get(os.path.splitext(n)[0], univers)
            src = sources.get(rel) or ancien.get(rel, {}).get("source_origine")
            sans_source += src is None; sans_univers += univers is None
            fichiers.append({"chemin": rel, "sha256": sha256(full), "taille": os.path.getsize(full),
                             "source_origine": src, "univers": univers or "a-preciser", "jeux": jeux})

fichiers.sort(key=lambda e: e["chemin"])
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump({"version": 1, "nombre": len(fichiers), "taille_totale": sum(e["taille"] for e in fichiers),
               "fichiers": fichiers}, f, ensure_ascii=False, indent=1)
print(f"manifeste: {len(fichiers)} fichiers, {sum(e['taille'] for e in fichiers)/1e6:.1f} Mo")
print(f"sans source d'origine: {sans_source} ; sans règle d'univers: {sans_univers}")
c = {}
for e in fichiers: c[e["univers"]] = c.get(e["univers"], 0) + 1
print("univers:", c)

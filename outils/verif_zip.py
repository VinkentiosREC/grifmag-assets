"""Pour chaque ZIP lié au lot 1, vérifie que chaque entrée existe déjà décompressée (même sha256)
dans Téléchargements, d'après outils/rapports/inventaire.csv. Lecture seule, rien n'est extrait.
Sortie: outils/rapports/verif_zip.csv (une ligne par ZIP) + verif_zip-manquants.csv
"""
import csv, hashlib, os, re, sys, zipfile, collections

SRC = r"C:\Users\vince\Downloads"
RAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rapports")
PAT = re.compile(r"^(lonetriadasset|AssetsLoneZero|natd_lot-.*|lw_lot-.*)\.zip$", re.I)

hashes = collections.defaultdict(list)
zips = []
with open(os.path.join(RAP, "inventaire.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["extension"] == ".zip" and PAT.match(os.path.basename(r["chemin"])):
            zips.append(r["chemin"])
        hashes[r["sha256"]].append(r["chemin"])

res, miss = [], []
for z in sorted(zips):
    zp = os.path.join(SRC, z)
    total = ok = 0
    try:
        with zipfile.ZipFile(zp) as zf:
            for i in zf.infolist():
                if i.is_dir(): continue
                total += 1
                h = hashlib.sha256()
                with zf.open(i) as fh:
                    while b := fh.read(1 << 20): h.update(b)
                # existe décompressé = même empreinte ailleurs que dans ce zip lui-même
                if hashes.get(h.hexdigest()): ok += 1
                else: miss.append((z, i.filename, i.file_size))
    except Exception as e:
        miss.append((z, f"ERREUR ZIP: {e}", 0)); total = total or 1
    res.append((z, total, ok, "couvert à 100 %" if ok == total else f"{total-ok} manquant(s)"))

with open(os.path.join(RAP, "verif_zip.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["zip", "entrees", "couvertes", "statut"]); w.writerows(res)
with open(os.path.join(RAP, "verif_zip-manquants.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["zip", "entree", "taille"]); w.writerows(miss)
print(f"ZIP lot 1 trouvés: {len(res)}")
print(f"couverts à 100 %: {sum(1 for r in res if r[1]==r[2])}")
print(f"avec manquants: {sum(1 for r in res if r[1]!=r[2])} ({len(miss)} entrées)")
for r in res:
    if r[1] != r[2]: print(" ", r)

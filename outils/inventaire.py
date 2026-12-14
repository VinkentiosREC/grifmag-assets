"""Inventaire récursif de Téléchargements lecture seule -> CSV (chemin, taille, sha256, extension, date).
Usage: python outils/inventaire.py [dossier_source] [csv_sortie]
"""
import csv, hashlib, os, sys, datetime, collections

SRC = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\vince\Downloads"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "rapports", "inventaire.csv")
SKIP = {"_a_supprimer"}

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()

os.makedirs(os.path.dirname(OUT), exist_ok=True)
n = total = 0
by_hash = collections.defaultdict(list)
big = []
errors = []
with open(OUT, "w", newline="", encoding="utf-8") as fo:
    w = csv.writer(fo)
    w.writerow(["chemin", "taille", "sha256", "extension", "date"])
    for root, dirs, files in os.walk(SRC):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for name in files:
            p = os.path.join(root, name)
            try:
                st = os.stat(p)
                h = sha256(p)
            except OSError as e:
                errors.append((p, str(e))); continue
            rel = os.path.relpath(p, SRC)
            w.writerow([rel, st.st_size, h, os.path.splitext(name)[1].lower(),
                        datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")])
            n += 1; total += st.st_size
            by_hash[h].append(rel)
            if st.st_size > 50 * 1024 * 1024:
                big.append((rel, st.st_size))
groups = {h: v for h, v in by_hash.items() if len(v) > 1}
print(f"fichiers: {n}")
print(f"poids total: {total/1e9:.2f} Go")
print(f"groupes de doublons exacts: {len(groups)} ({sum(len(v)-1 for v in groups.values())} copies en trop)")
print(f"fichiers > 50 Mo: {len(big)}")
print(f"erreurs de lecture: {len(errors)}")
if errors:
    with open(OUT.replace(".csv", "-erreurs.csv"), "w", newline="", encoding="utf-8") as fe:
        csv.writer(fe).writerows(errors)

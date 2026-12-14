"""Étape 9 : liste (et, avec --appliquer, DÉPLACE) vers Downloads\\_a_supprimer\\ en gardant la sous-arborescence :
  - les doublons exacts (sha256) du périmètre lot 1, en conservant la copie choisie dans selection-lot1.csv ;
  - les ZIP du lot 1 couverts à 100 % par des fichiers qui RESTENT en place.
Jamais d'effacement. Périmètre : dossiers noxatthedoorasset, lonetriadasset, AssetsLoneZero et fichiers de la racine
dont le contenu est dans le lot 1 (hors mots-clés hors lot). Sans --appliquer : rapport seulement.
Sorties : outils/rapports/a_supprimer-liste.csv, a_supprimer-exclus.csv, a_supprimer-deplaces.csv
"""
import csv, hashlib, os, re, shutil, sys, zipfile, collections

SRC = r"C:\Users\vince\Downloads"
DEST = os.path.join(SRC, "_a_supprimer")
RAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rapports")
APPLIQUER = "--appliquer" in sys.argv
DOSSIERS_LOT1 = ("noxatthedoorasset\\", "lonetriadasset\\", "AssetsLoneZero\\")
HORS_LOT = re.compile(r"nyx|\bunt\b|2526|hydr|greg|chad|neige|iron|jungle|\bmp\b|ferrum", re.I)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


inv = list(csv.DictReader(open(os.path.join(RAP, "inventaire.csv"), encoding="utf-8")))
by_hash = collections.defaultdict(list)
for r in inv:
    by_hash[r["sha256"]].append(r)
gardes = {r["source"] for r in csv.DictReader(open(os.path.join(RAP, "selection-lot1.csv"), encoding="utf-8"))}
sha_lot1 = {r["sha256"] for r in csv.DictReader(open(os.path.join(RAP, "selection-lot1.csv"), encoding="utf-8"))}

liste, exclus = [], []
for sha, grp in by_hash.items():
    if len(grp) < 2 or sha not in sha_lot1:
        continue
    garde = [r for r in grp if r["chemin"] in gardes]
    if not garde:
        continue
    for r in grp:
        p = r["chemin"]
        if p in gardes:
            continue
        racine = "\\" not in p
        if p.startswith(DOSSIERS_LOT1) or (racine and not HORS_LOT.search(p)):
            liste.append(("doublon", p, r["taille"], sha, garde[0]["chemin"]))
        else:
            exclus.append(("doublon hors périmètre lot 1 (laissé)", p, r["taille"], garde[0]["chemin"]))

# ZIP : couverts à 100 % par des fichiers qui restent
deplaces = {x[1] for x in liste}
restants = collections.defaultdict(int)
for r in inv:
    if r["chemin"] not in deplaces:
        restants[r["sha256"]] += 1
for r in csv.DictReader(open(os.path.join(RAP, "verif_zip.csv"), encoding="utf-8")):
    z = r["zip"]
    if r["entrees"] != r["couvertes"]:
        exclus.append(("ZIP non couvert à 100 % (laissé)", z, "", "")); continue
    ok = True
    with zipfile.ZipFile(os.path.join(SRC, z)) as zf:
        for i in zf.infolist():
            if i.is_dir(): continue
            h = hashlib.sha256(zf.read(i)).hexdigest()
            if not restants.get(h):
                ok = False; break
    zr = next(x for x in inv if x["chemin"] == z)
    if ok:
        liste.append(("zip couvert 100 %", z, zr["taille"], zr["sha256"], ""))
    else:
        exclus.append(("ZIP plus couvert après déplacement des doublons (laissé)", z, zr["taille"], ""))

with open(os.path.join(RAP, "a_supprimer-liste.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["type", "chemin", "taille", "sha256", "copie_gardee"]); w.writerows(liste)
with open(os.path.join(RAP, "a_supprimer-exclus.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["cas", "chemin", "taille", "note"]); w.writerows(exclus)

c = collections.Counter(x[0] for x in liste)
t = collections.Counter()
for x in liste: t[x[0]] += int(x[2])
for k in c: print(f"{k}: {c[k]} fichiers, {t[k]/1e6:.1f} Mo")
print(f"TOTAL à déplacer: {len(liste)} fichiers, {sum(t.values())/1e6:.1f} Mo libérés")
print("exclus:", dict(collections.Counter(x[0] for x in exclus)))

if APPLIQUER:
    log, err = [], []
    for typ, p, taille, sha, _ in liste:
        s, d = os.path.join(SRC, p), os.path.join(DEST, p)
        if not os.path.exists(s) or sha256_file(s) != sha or os.path.exists(d):
            err.append((p, "absent, modifié ou déjà présent dans _a_supprimer")); continue
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.move(s, d)
        log.append((typ, p, d))
    with open(os.path.join(RAP, "a_supprimer-deplaces.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["type", "origine", "destination"]); w.writerows(log)
    print(f"DÉPLACÉS: {len(log)} ; refusés: {len(err)}", err[:5])

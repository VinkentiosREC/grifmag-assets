"""Étape 6 : WAV Suno (racine de Téléchargements, lecture seule) -> FLAC + MP3 192 kbps dans fournis/musiques/.
Contrôle des durées avec ffprobe (métadonnées), signale tout FLAC > 50 Mo. Les WAV restent sur place.
Sortie : outils/rapports/conversion-audio.csv
"""
import csv, os, re, subprocess, unicodedata

SRC = r"C:\Users\vince\Downloads"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAP = os.path.join(REPO, "outils", "rapports")
FLAC = os.path.join(REPO, "fournis", "musiques", "flac")
MP3 = os.path.join(REPO, "fournis", "musiques", "mp3")
TOL = 0.2  # secondes (le MP3 ajoute un léger remplissage)
LIMITE = 50 * 1024 * 1024


def norm(base):
    base = re.sub(r"^\[downloadsuno\.com\]", "", base, flags=re.I)
    s = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def duree(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", p], capture_output=True, text=True)
    return float(out.stdout.strip())


os.makedirs(FLAC, exist_ok=True); os.makedirs(MP3, exist_ok=True)
wavs = sorted(f for f in os.listdir(SRC) if f.lower().endswith(".wav") and f.lower().startswith("[downloadsuno"))
res, alertes = [], []
for w in wavs:
    src = os.path.join(SRC, w)
    nom = norm(os.path.splitext(w)[0])
    fl, mp = os.path.join(FLAC, nom + ".flac"), os.path.join(MP3, nom + ".mp3")
    for dst, args in ((fl, ["-c:a", "flac", "-compression_level", "8"]),
                      (mp, ["-c:a", "libmp3lame", "-b:a", "192k"])):
        if not os.path.exists(dst):
            subprocess.run(["ffmpeg", "-v", "error", "-n", "-i", src, *args, dst], check=True)
    dw, df, dm = duree(src), duree(fl), duree(mp)
    tf, tm = os.path.getsize(fl), os.path.getsize(mp)
    ok = abs(df - dw) <= TOL and abs(dm - dw) <= TOL
    if not ok: alertes.append(f"durée: {nom} wav={dw:.2f} flac={df:.2f} mp3={dm:.2f}")
    if tf > LIMITE: alertes.append(f"FLAC > 50 Mo: {nom} ({tf/1e6:.1f} Mo)")
    res.append((w, nom, f"{dw:.2f}", f"{df:.2f}", f"{dm:.2f}", tf, tm, "ok" if ok else "ECART"))

with open(os.path.join(RAP, "conversion-audio.csv"), "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f)
    wr.writerow(["wav_origine", "nom", "duree_wav", "duree_flac", "duree_mp3", "taille_flac", "taille_mp3", "controle"])
    wr.writerows(res)
print(f"WAV traités: {len(res)}")
print(f"FLAC: {sum(r[5] for r in res)/1e6:.1f} Mo, max {max(r[5] for r in res)/1e6:.1f} Mo")
print(f"MP3: {sum(r[6] for r in res)/1e6:.1f} Mo")
print(f"durées conformes: {sum(r[7]=='ok' for r in res)}/{len(res)}")
print("alertes:", alertes or "aucune")

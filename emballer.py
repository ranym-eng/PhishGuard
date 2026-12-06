"""Crée le ZIP de rendu sans environnement virtuel ni fichiers temporaires."""

import hashlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

BASE = Path(__file__).resolve().parent
EXCLUS = {".venv", ".work", ".cache", "__pycache__", ".git"}


def emballer():
    archive = BASE.parent / "rendu_phishguard_mejri_tasnym.zip"
    requis = ["output/pdf/rapport_phishguard.pdf", "model/phishguard.joblib", "app.py",
              "features.py", "entrainer.py", "phishguard_analyse.ipynb", "templates/index.html",
              "static/script.js", "static/style.css", "requirements.txt", "LIRE_MOI.txt",
              "verification/bilan_verification.json"]
    for nom in requis:
        if not (BASE / nom).is_file():
            raise FileNotFoundError(nom)
    with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=6) as z:
        for fichier in sorted(BASE.rglob("*")):
            relatif = fichier.relative_to(BASE)
            if fichier.is_file() and not any(p in EXCLUS for p in relatif.parts):
                z.write(fichier, "phishguard/" + relatif.as_posix())
    with ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError("Le contrôle d'intégrité de l'archive a échoué.")
        for nom in requis:
            assert "phishguard/" + nom in z.namelist()
        print(f"Archive vérifiée : {len(z.namelist())} fichiers")
    print(archive)
    print(f"Taille : {archive.stat().st_size / 1024**2:.1f} Mo")
    print("SHA-256 :", hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == "__main__":
    emballer()

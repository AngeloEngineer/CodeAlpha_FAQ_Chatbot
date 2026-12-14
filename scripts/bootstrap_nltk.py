"""Télécharge les ressources NLTK nécessaires puis vérifie qu'elles fonctionnent.

Usage (depuis la racine du projet, venv activé) :
    python scripts/bootstrap_nltk.py            # télécharge ce qui manque
    python scripts/bootstrap_nltk.py --force    # retélécharge tout (ressource corrompue)

Les ressources sont stockées HORS du projet (par défaut dans ~/nltk_data) :
elles ne sont donc pas versionnées dans Git. Un seul téléchargement suffit.
"""

import argparse
import sys

try:
    import nltk
except ImportError:
    print("ECHEC : NLTK n'est pas installé.")
    print("Activez le venv puis lancez : pip install -r requirements.txt")
    sys.exit(1)

# (nom du paquet à télécharger, chemin de vérification dans nltk_data)
RESOURCES = [
    ("punkt_tab", "tokenizers/punkt_tab"),                                   # tokenisation
    ("stopwords", "corpora/stopwords"),                                      # mots vides
    ("wordnet", "corpora/wordnet"),                                          # lemmatisation
    ("averaged_perceptron_tagger_eng", "taggers/averaged_perceptron_tagger_eng"),  # POS tagging
]


def is_available(path: str) -> bool:
    try:
        nltk.data.find(path)
        return True
    except LookupError:
        return False


def ensure_resource(package: str, path: str, force: bool = False) -> tuple[bool, str]:
    """Retourne (disponible ?, explication). Ne cache jamais la raison d'un échec."""
    if not force and is_available(path):
        return True, "déjà présent"
    print(f"  -> téléchargement de '{package}'...")
    returned = nltk.download(package, quiet=False, force=force)
    if is_available(path):
        return True, "téléchargé"
    if not returned:
        return False, "le téléchargement a échoué (voir les messages ci-dessus)"
    return False, f"téléchargé, mais introuvable ensuite par nltk.data.find('{path}')"


def functional_check() -> bool:
    """Vérifie que les outils fonctionnent réellement, pas seulement qu'ils sont présents."""
    from nltk.corpus import stopwords
    from nltk.stem import WordNetLemmatizer
    from nltk.tokenize import word_tokenize

    tokens = word_tokenize("Where can I renew my passport?")
    tagged = nltk.pos_tag(tokens)
    lemma = WordNetLemmatizer().lemmatize("documents", pos="n")
    n_stop = len(stopwords.words("english"))
    return len(tokens) == 7 and len(tagged) == 7 and lemma == "document" and n_stop > 100


def main() -> int:
    parser = argparse.ArgumentParser(description="Prépare les ressources NLTK.")
    parser.add_argument("--force", action="store_true", help="retélécharge toutes les ressources")
    args = parser.parse_args()

    print(f"NLTK version : {nltk.__version__}")
    all_ok = True
    for package, path in RESOURCES:
        ok, explanation = ensure_resource(package, path, force=args.force)
        print(f"[{'OK' if ok else 'ECHEC'}] {package} : {explanation}")
        all_ok = all_ok and ok

    if all_ok:
        try:
            ok = functional_check()
        except Exception as exc:  # on veut un message clair, pas une trace brute
            print(f"[ECHEC] test fonctionnel : {type(exc).__name__}: {exc}")
            ok = False
        print(f"[{'OK' if ok else 'ECHEC'}] test fonctionnel (tokenisation, POS, lemmatisation, stop words)")
        all_ok = all_ok and ok
    else:
        print("\nDossiers de données consultés par NLTK :")
        for folder in nltk.data.path:
            print(f"  {folder}")

    print("\nRésultat :", "tout est prêt." if all_ok else "un ou plusieurs éléments ont échoué.")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
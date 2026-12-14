"""Configuration centrale du projet : chemins et constantes partagées.

Principe : aucune valeur « magique » ne doit être dispersée dans le code.
Les seuils de décision du chatbot seront ajoutés ici en phase 5-6,
une fois calibrés sur des données de test (et non choisis au hasard).
"""

from pathlib import Path

# Racine du dépôt = deux niveaux au-dessus de ce fichier (src/faq_chatbot/config.py)
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"                  # données téléchargées (jamais versionnées)
MANIFEST_PATH = RAW_DIR / "MANIFEST.json"   # preuve de provenance (versionnée)
REPORTS_DIR = PROJECT_ROOT / "reports"      # rapports générés (jamais versionnés)
CACHE_DIR = PROJECT_ROOT / ".cache" / "embeddings"

# Langue du chatbot : NLTK utilise ce nom pour charger les stop words
LANGUAGE = "english"

# Valeurs calibrées sur la moitié "dev" de COUGH.
FUSION_WEIGHT_TFIDF = 0.2
REJECT_THRESHOLD = 0.60
CONFIDENT_THRESHOLD = 0.70
MAX_ANSWER_CHARS = 1500
N_ALTERNATIVES = 3
MAX_SAVED_CONVERSATIONS = 5

EXAMPLE_QUESTIONS = (
	"How does the coronavirus spread?",
	"Can I get unemployment benefits?",
	"What is the capital of France?",
)

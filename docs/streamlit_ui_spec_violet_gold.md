# Specification Technique : Interface Streamlit Neo-Brutaliste (Palette `#9000FF` & `#FFD900`)

> **Document de référence à fournir à un assistant IA (Claude) pour reproduire exactement l'architecture visuelle, les composants et la rigueur d'interface du Projet 1 sur le Projet 2 (tout domaine confondu), avec la nouvelle charte graphique Violet / Jaune / Lavande / Crème.**

---

## 1. Principes directeurs (Non négociables)

1. **Esthétique Neo-Brutaliste Technique** : surfaces blanches (`#FFFFFF`) nettes, bordures franches noires (`2px solid #111827`), ombres portées dures sans flou (`box-shadow: 4px 4px 0px #111827`), rayons de bordure à `0px` (angles droits) sur les cartes, boutons, onglets et champs de saisie.
2. **Zéro émoji dans toute l'interface** : aucun émoji Unicode (`🚀`, `🌍`, `✅`, `⚠️`, etc.) dans les titres, boutons, onglets, messages d'erreur ou sélecteurs.
   - Remplacer les icônes par des **SVG géométriques line-art** (`stroke-width: 1.8`, `fill="none"`, `stroke="currentColor"`) logés dans des boîtes carrées encadrées (`34x34px`).
   - Remplacer les marqueurs visuels par des **badges d'index monospace** (`[01]`, `[02]`, `[OUT · 01]`, `[SYS]`) et des **pastilles de statut rectangulaires encadrées**.
3. **Persistance & Réactivité Streamlit** :
   - Toute donnée affichée après une action utilisateur doit être stockée dans `st.session_state`.
   - Toute mutation d'un widget déjà déclaré (ex. bouton d'inversion ou de réinitialisation) doit passer par un callback `on_click=...` avant le re-rendu.
   - L'interface doit rester 100 % utilisable sur mobile à **375 px** de large sans défilement horizontal.

---

## 2. Nouvelle Palette Chromatique & Règles de Contraste (WCAG AA)

| Rôle CSS | Variable | Code Hex | Contraste & Règle d'association obligatoire |
| :--- | :--- | :--- | :--- |
| **Fond principal (Canvas)** | `--bg-canvas` | `#E6DDED` | Lavande doux. Texte principal toujours en `#111827` (ou `#9000FF` pour les eyebrows). |
| **Surface des cartes** | `--bg-surface` | `#FFFFFF` | Blanc pur. Texte en `#111827`, métadonnées en `#475569`. |
| **Surface secondaire / Highlight** | `--bg-cream` | `#EBE8B9` | Crème/jaune doux pour zones de lecture secondaires, pastilles douces ou encarts d'aide. **Toujours associer à du texte `#111827`** (jamais de texte blanc dessus). |
| **Accent primaire (Brand)** | `--accent-violet` | `#9000FF` | Violet électrique pour onglet actif, badge d'index `[01]`, bordure de boîte SVG, ombre et bordure des cartes actives. **Texte blanc `#FFFFFF` ou `#FFD900` dessus**. |
| **Accent secondaire (CTA / Alerte)** | `--accent-yellow` | `#FFD900` | Jaune vif pour boutons d'action principaux, pastilles d'attention ou surbrillance forte. **Toujours associer à du texte `#111827`** (jamais de texte blanc sur `#FFD900`). |
| **Encre & Bordures** | `--ink-black` | `#111827` | Noir profond pour titres, corps de texte, bordures `2px` et ombres décalées `4px 4px 0px`. |
| **Texte secondaire** | `--slate-muted` | `#475569` | Gris ardoise pour sous-titres, légendes et métriques. |

---

## 3. Configuration native Streamlit (`.streamlit/config.toml`)

Créer le fichier `.streamlit/config.toml` pour garantir l'application immédiate du thème clair sans flash visuel au démarrage :

```toml
[theme]
base = "light"
primaryColor = "#9000FF"
backgroundColor = "#E6DDED"
secondaryBackgroundColor = "#FFFFFF"
textColor = "#111827"
font = "sans serif"
```

---

## 4. Architecture modulaire UI recommandée

```text
projet/
├── app.py                  # Point d'entrée : page_config, session_state, st.tabs([01], [02], ...)
├── config.py               # Constantes, libellés, limites et chemins
├── ui/
│   ├── __init__.py
│   ├── theme.py            # Injection CSS complète + dictionnaire SVG_ICONS
│   └── components.py       # En-tête architectural, cartes bp-card, specs, résultats
└── .streamlit/
    └── config.toml         # Thème natif ci-dessus
```

---

## 5. Spécification CSS & Icônes SVG (`ui/theme.py`)

Utiliser `Inter` (graisses `400` à `800`) pour les titres et le corps de texte, et `JetBrains Mono` (`500`, `700`) pour les badges, boutons, onglets et étiquettes techniques.

```python
import streamlit as st

SVG_ICONS = {
    "terminal": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>'
    ),
    "layers": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/>'
        '<polyline points="2 12 12 17 22 12"/></svg>'
    ),
    "activity": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>'
    ),
    "shield": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>'
    ),
    "file_text": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/>'
        '<line x1="16" y1="17" x2="8" y2="17"/></svg>'
    ),
}


def obtenir_icone_svg(nom: str) -> str:
    return SVG_ICONS.get(nom, SVG_ICONS["terminal"])


def injecter_theme_css() -> None:
    css = """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

    :root {
        --bg-canvas: #E6DDED;
        --bg-surface: #FFFFFF;
        --bg-cream: #EBE8B9;
        --accent-violet: #9000FF;
        --accent-yellow: #FFD900;
        --ink-black: #111827;
        --slate-muted: #475569;
    }

    .stApp {
        background-color: var(--bg-canvas) !important;
        color: var(--ink-black) !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    }

    h1, h2, h3, .bp-heading {
        font-family: 'Inter', sans-serif !important;
        font-weight: 800 !important;
        color: var(--ink-black) !important;
        letter-spacing: -0.02em !important;
    }

    /* En-tête de section : badge [01] + eyebrow monospace */
    .section-eyebrow {
        display: flex;
        align-items: center;
        gap: 0.65rem;
        margin-bottom: 0.35rem;
    }

    .module-index-badge {
        background-color: var(--accent-violet);
        color: #FFFFFF;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.78rem;
        font-weight: 700;
        padding: 3px 8px;
        border: 1.5px solid var(--ink-black);
        display: inline-block;
    }

    .module-eyebrow-text {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.78rem;
        font-weight: 700;
        color: var(--accent-violet);
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }

    /* Cartes Neo-Brutalistes */
    .bp-card {
        background-color: var(--bg-surface);
        border: 2px solid var(--ink-black);
        box-shadow: 4px 4px 0px var(--ink-black);
        padding: 1.15rem 1.25rem;
        margin: 0.85rem 0;
        color: var(--ink-black);
    }

    .bp-card-active {
        background-color: var(--bg-surface);
        border: 2.5px solid var(--accent-violet);
        box-shadow: 4px 4px 0px var(--accent-violet);
        padding: 1.15rem 1.25rem;
        margin: 0.85rem 0;
        color: var(--ink-black);
    }

    .bp-card-cream {
        background-color: var(--bg-cream);
        border: 2px solid var(--ink-black);
        box-shadow: 4px 4px 0px var(--ink-black);
        padding: 1rem 1.2rem;
        margin: 0.85rem 0;
        color: var(--ink-black);
    }

    .bp-card-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 0.75rem;
        gap: 0.5rem;
        flex-wrap: wrap;
    }

    .bp-index-text {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.8rem;
        font-weight: 700;
        color: var(--accent-violet);
    }

    /* Pastilles de statut */
    .bp-pill-violet {
        background-color: var(--accent-violet);
        color: #FFFFFF;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.68rem;
        font-weight: 700;
        padding: 2px 8px;
        border: 1.5px solid var(--ink-black);
        text-transform: uppercase;
    }

    .bp-pill-yellow {
        background-color: var(--accent-yellow);
        color: var(--ink-black);
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.68rem;
        font-weight: 700;
        padding: 2px 8px;
        border: 1.5px solid var(--ink-black);
        text-transform: uppercase;
    }

    .bp-pill-cream {
        background-color: var(--bg-cream);
        color: var(--ink-black);
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.68rem;
        font-weight: 700;
        padding: 2px 8px;
        border: 1.5px solid var(--ink-black);
        text-transform: uppercase;
    }

    /* Boîte carrée encadrant l'icône SVG */
    .bp-icon-box {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 34px;
        height: 34px;
        border: 1.5px solid var(--accent-violet);
        color: var(--accent-violet);
        background-color: #F8F5FC;
        margin-bottom: 0.55rem;
    }

    /* Lignes de spécifications / métriques dans les cartes */
    .bp-spec-row {
        border-top: 1px dashed #CBD5E1;
        padding: 0.55rem 0;
        display: flex;
        flex-direction: column;
        gap: 0.15rem;
    }

    .bp-spec-label {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.72rem;
        font-weight: 700;
        color: var(--accent-violet);
        text-transform: uppercase;
    }

    .bp-spec-value {
        font-size: 0.95rem;
        color: var(--ink-black);
    }

    /* Barre de statut / Agent compagnon */
    .status-bar-container {
        display: flex;
        align-items: center;
        gap: 1rem;
        background-color: var(--bg-surface);
        border: 2px solid var(--ink-black);
        box-shadow: 4px 4px 0px var(--ink-black);
        padding: 0.75rem 1rem;
        margin-bottom: 1.1rem;
    }

    .avatar-sprite {
        width: 64px;
        height: 64px;
        image-rendering: pixelated;
        image-rendering: crisp-edges;
        flex-shrink: 0;
        border: 1.5px solid var(--ink-black);
        background-color: var(--bg-canvas);
        padding: 3px;
    }

    /* Champs de formulaire & Boutons Neo-Brutalistes */
    .stTextArea textarea, .stTextInput input, .stSelectbox > div > div, .stNumberInput input {
        background-color: #FFFFFF !important;
        color: var(--ink-black) !important;
        border: 1.8px solid var(--ink-black) !important;
        border-radius: 0px !important;
        font-family: 'Inter', sans-serif !important;
    }

    .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
        min-height: 42px;
        border-radius: 0px !important;
        border: 2px solid var(--ink-black) !important;
        box-shadow: 3px 3px 0px var(--ink-black) !important;
        font-family: 'JetBrains Mono', monospace !important;
        font-size: 0.82rem !important;
        font-weight: 700 !important;
        transition: all 0.1s ease;
    }

    /* Bouton primaire (type="primary") : fond jaune vif #FFD900 + texte noir #111827 */
    .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
        background-color: var(--accent-yellow) !important;
        color: var(--ink-black) !important;
    }

    .stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
        transform: translate(-1px, -1px);
        box-shadow: 4px 4px 0px var(--ink-black) !important;
    }

    /* Onglets (st.tabs) */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
        border-bottom: 2px solid var(--ink-black);
        padding-bottom: 0.4rem;
    }

    .stTabs [data-baseweb="tab"] {
        background-color: #FFFFFF;
        border: 2px solid var(--ink-black);
        box-shadow: 2px 2px 0px var(--ink-black);
        padding: 0.4rem 0.9rem;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        font-size: 0.8rem;
        color: var(--ink-black);
    }

    .stTabs [aria-selected="true"] {
        background-color: var(--accent-violet) !important;
        color: #FFFFFF !important;
    }

    /* Responsive mobile (375px) */
    @media (max-width: 600px) {
        .block-container {
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
            padding-top: 1rem !important;
        }
        .avatar-sprite {
            width: 52px;
            height: 52px;
        }
    }
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)
```

---

## 6. Gabarits de composants réutilisables (`ui/components.py`)

Toujours échapper les chaînes dynamiques avec `html.escape(...)` avant de les injecter dans `st.markdown(..., unsafe_allow_html=True)`.

### A. En-tête architectural
```python
def afficher_entete(index: str, eyebrow: str, titre: str, sous_titre: str) -> None:
    st.markdown(
        f"""
        <div style="margin-bottom: 1rem;">
            <div class="section-eyebrow">
                <span class="module-index-badge">[{html.escape(index)}]</span>
                <span class="module-eyebrow-text">{html.escape(eyebrow)}</span>
            </div>
            <div style="font-size: 2rem; font-weight: 800; letter-spacing: -0.03em; color: #111827; line-height: 1.15;">
                {html.escape(titre)}
            </div>
            <div style="font-size: 0.92rem; color: #475569; margin-top: 0.3rem;">
                {html.escape(sous_titre)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
```

### B. Carte de résultat active (`bp-card-active`)
- En-tête flexible (`bp-card-header`) avec index monospace à gauche (`[OUT · 01] ...`) et pastille de statut à droite (`bp-pill-violet`, `bp-pill-yellow` ou `bp-pill-cream`).
- Boîte SVG (`bp-icon-box`) contenant `obtenir_icone_svg("...")`.
- Titre en `font-weight: 700; color: #111827;` et corps ou lignes structurées `.bp-spec-row`.
- Encart secondaire d'avertissement ou de lecture apaisée : utiliser `.bp-card-cream` (`#EBE8B9`).

### C. Barre de statut système (`status-bar-container`)
- Permet d'afficher en permanence l'état courant du pipeline (ex. `READY · STANDBY`, `PROCESSING`, `DELIVERED`, `ERROR`) avec un badge `[SYS]` (`module-index-badge`), une pastille colorée (`bp-pill-yellow` / `bp-pill-violet`) et un message clair sans aucune exception brute Python visible par l'utilisateur.

---

## 7. Règles d'assemblage dans `app.py`

1. Appeler `st.set_page_config(page_title=..., layout="centered")` puis immédiatement `injecter_theme_css()`.
2. Initialiser toutes les clés dans `st.session_state` via un dictionnaire `defaults`.
3. Structurer l'application en onglets numérotés : `st.tabs(["[01] MODULE_A", "[02] MODULE_B", "[03] MODULE_C"])`.
4. Pour tout export utilisateur (rapports, historiques, fiches), privilégier des formats lisibles par tous (`.docx`, `.pdf`, `.csv`) plutôt que du `.json` brut.
5. Utiliser `st.form(..., clear_on_submit=False)` pour permettre la soumission au clavier (`Ctrl+Entrée`) sur le formulaire principal.

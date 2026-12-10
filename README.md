# 🔍 AI Code Reviewer

![Python](https://img.shields.io/badge/Python-3.10-blue)
![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-green)
![Streamlit](https://img.shields.io/badge/Interface-Streamlit-red)
![Tests](https://img.shields.io/badge/Tests-297%20%C3%A9ussis-brightgreen)

**Projet universitaire N°18 — Intelligence artificielle agentique**

Agent orchestrateur de revue de code et de détection de régressions architecturales. Le système compare deux versions d'un projet Python afin d'identifier les nouvelles anomalies, de produire des recommandations et de faciliter la revue humaine.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture multi-agent](#architecture-multi-agent)
- [Installation](#installation)
- [Utilisation](#utilisation)
- [Tests et validation](#tests-et-validation)
- [Évaluation expérimentale](#évaluation-expérimentale)
- [Organisation du dépôt](#organisation-du-dépôt)
- [Limites](#limites)

## Fonctionnalités

- Comparaison de dossiers locaux ou de Pull Requests GitHub publiques.
- Détection de dépendances circulaires et de violations des règles architecturales.
- Analyse différentielle de la complexité, de l'imbrication et des diagnostics Ruff.
- Analyse de sécurité par AST, Bandit et Semgrep, avec normalisation et déduplication.
- Rapport Markdown structuré par gravité, catégorie, localisation et confiance.
- Vérification ciblée des observations incertaines et arrêt de la boucle en l'absence de progrès.
- Synthèse locale par défaut ; synthèse hybride avec LLM facultative.
- Visualisation des dépendances avant/après et export du rapport.
- Optimisations de sécurité : traitement par lots, cache et exécution concurrente.

## Architecture multi-agent

| Agent | Responsabilité | Outils principaux |
|---|---|---|
| Analyste-Dépendances | Graphe des imports, cycles, règles architecturales | AST, NetworkX |
| Détecteur-Dette-Technique | Complexité, profondeur d'imbrication, qualité | AST, Ruff |
| Reviewer-Sécurité | Détection des nouveaux patterns de sécurité | AST, Bandit, Semgrep |
| Synthétiseur | Agrégation, priorisation, rapport et demandes de vérification | Règles locales, LLM facultatif |

### Workflow avec feedback

```mermaid
flowchart TD
    A["Préparation des versions"] --> B["Dépendances"]
    A --> C["Dette technique"]
    A --> D["Sécurité"]
    B --> E["Synthèse provisoire"]
    C --> E
    D --> E
    E --> F{"Vérification nécessaire ?"}
    F -->|Oui| G["Vérification ciblée"]
    G --> H{"Progrès et poursuite possibles ?"}
    H -->|Oui| E
    H -->|Non| I["Synthèse finale"]
    F -->|Non| I
    I --> J["Rapport et décision de revue humaine"]
```

Schéma conceptuel du mode feedback. Le code source du graphe est situé dans `src/orchestration/`.

### Modes d'orchestration

| Mode | Fonctionnement |
|---|---|
| sequential | Agents exécutés successivement |
| parallel | Agents d'analyse exécutés en parallèle |
| conditional | Routage selon les demandes de vérification |
| verification | Vérification ciblée suivie d'une synthèse finale |
| feedback | Boucle de vérification avec conditions d'arrêt |

### Optimisations de sécurité

| Mode CLI | Traitement |
|---|---|
| individual | Analyse fichier par fichier |
| batch | Analyse groupée |
| cache | Batch avec cache |
| concurrent | Batch avec concurrence des outils |
| combined | Batch, cache et concurrence |

## Installation

Prérequis : Python 3.10 (environnement de référence), Git et PowerShell pour les commandes ci-dessous. Graphviz est facultatif pour les exports SVG de workflows et nécessite l'exécutable `dot` disponible sur le PATH.

```powershell
git clone https://github.com/abdmoussaoui/ai-code-reviewer.git
cd ai-code-reviewer
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

Si l'activation est bloquée, utiliser directement `.\.venv\Scripts\python.exe` à la place de `python` dans les commandes.

La synthèse locale ne nécessite aucune clé API. Pour activer la synthèse Cloud, copier `.env.example` vers `.env` et renseigner les variables prévues par ce modèle. Ne jamais publier de clé réelle.

## Utilisation

### 1. Interface Streamlit

```powershell
python -m streamlit run app.py
```

Ouvrir http://localhost:8501 (ou l'adresse affichée par Streamlit).

- Choisir **Local folders** ou **GitHub Pull Request**.
- Pour les dossiers locaux, indiquer les chemins avant et après.
- Pour GitHub, fournir l'URL d'une Pull Request publique.
- Choisir le mode **feedback** et l'optimisation **batch** pour reproduire les scénarios de référence.
- Laisser le LLM désactivé pour une synthèse locale.
- Cliquer sur **Start Review**.

![Vue globale de l'expérience combinée](evaluation/results/EXP-04/Overview.png)

L'application contient cinq onglets : Overview, Findings, Architecture, Verification et Report.

![Comparaison architecturale](evaluation/results/EXP-04/Architecture.png)

### 2. Interface en ligne de commande

```powershell
python -m src.cli --base examples/before --head examples/after
```

Exécution avec options explicites :

```powershell
python -m src.cli --base examples/before --head examples/after --mode feedback --security-mode combined
python -m src.cli --help
```

Le LLM peut être activé explicitement avec `--use-llm` si la configuration est disponible. Le mode CLI par défaut est `feedback`, avec optimisation `batch`.

La CLI retourne 0 si le rapport est généré sans erreur d'analyse, 1 en cas d'échec ou de rapport incomplet, et 130 en cas d'interruption. Le code 0 ne signifie pas que le code analysé ne contient aucune anomalie.

Le fichier `main.py` est une démonstration historique de la préparation des données, pas le point d'entrée du workflow complet.

### 3. Visualisation des workflows

```powershell
python -m src.visualize_workflow --mode all
python -m src.visualize_workflow --mode all --svg
```

Les exports Mermaid, Markdown et DOT sont générés dans `reports/graphs/`. L'option SVG nécessite Graphviz.

## Tests et validation

```powershell
python -m pytest tests/ -q
python -m tests.demo_global_validation
python -m tests.demo_optimization_benchmark --runs 3 --seed 42
```

Validation du 10 décembre 2026 dans des environnements virtuels isolés Windows (Python 3.10.0) et Ubuntu (Python 3.12.3) : **308 tests réussis sans exclusion**, **7/7 scénarios de validation globale réussis**, **`pip check` réussi** et **évaluation expérimentale réussie**, avec les résultats expérimentaux d'origine préservés. Le démarrage Streamlit et le rendu SVG Graphviz ont également été vérifiés. La validation globale couvre les cinq modes d'orchestration, une modification saine et l'absence de modification. Ces vérifications locales ne constituent pas une validation du service Community Cloud lui-même.

Sous Windows, si Semgrep échoue avec `ca_certs_iter_on_anchors: CertOpenSystemStore returned NULL`, vérifier les permissions de l'environnement d'exécution avant de modifier les dépendances. Un bac à sable peut refuser l'ouverture du magasin de certificats Windows ROOT (erreur Windows 5 : accès refusé), même pour une analyse utilisant uniquement les règles locales. Exécuter les commandes de validation dans un terminal disposant de l'accès normal au magasin de certificats, ou autoriser explicitement ces commandes dans l'outil qui les lance. Conserver la vérification TLS et les règles de sécurité actives ; ne pas remplacer les certificats et ne pas désactiver Semgrep pour contourner cette erreur.

Sur le scénario de référence, le traitement par lots a réduit les appels externes à Bandit et Semgrep de 12 à 4. Les expériences d'optimisation ont contrôlé l'équivalence des observations. Les temps dépendent de la configuration matérielle, des outils et de l'état du cache.

## Évaluation expérimentale

Le projet [SmartShop](https://github.com/abdmoussaoui/smartshop), application Flask/SQLite de démonstration, sert de banc d'essai. Les scénarios introduisent des changements contrôlés à partir de la baseline `v1.0.0-baseline`.

| Expérience | Scénario | Cibles | Détectées | Supplémentaires | Total |
|---|---|---:|---:|---:|---:|
| EXP-01 | Architecture | 1 | 1 | 0 | 1 |
| EXP-02 | Dette technique | 3 | 3 | 0 | 3 |
| EXP-03 | Sécurité | 5 | 5 | 2 | 7 |
| EXP-04 | Régressions combinées | 9 | 9 | 2 | 11 |
| EXP-05 | Modification saine | 0 | 0 | 0 | 0 |
| **Total** | | **18** | **18** | **4** | **22** |

- Précision par rapport aux cibles : **81,82 %** (18/22).
- Rappel sur les cibles : **100 %** (18/18).
- F1-score : **90 %**.
- Cibles manquées : **0**.

Les quatre observations supplémentaires sont des diagnostics Bandit B403 et B607 répétés dans EXP-03 et EXP-04. Elles ne sont pas automatiquement des faux positifs : elles sont hors des cibles prédéfinies. Ces métriques concernent uniquement les scénarios contrôlés, et non l'ensemble des vulnérabilités possibles.

![Comparaison des détections](evaluation/analysis/detection_comparison.svg)

![Métriques expérimentales](evaluation/analysis/evaluation_metrics.svg)

Pour recalculer les métriques et générer les graphiques à partir des données archivées :

```powershell
python -m evaluation.analyze_results
```

Consulter [l'analyse expérimentale](evaluation/experimental_analysis.md), [les données CSV](evaluation/experimental_results.csv) et [les preuves de chaque scénario](evaluation/results/).

Pour EXP-03 et EXP-04, les exemples de sécurité sont isolés et ne doivent pas être déployés. Les observations sont des patterns statiques, pas des preuves d'exploitabilité.

## Organisation du dépôt

```text
ai-code-reviewer/
├── app.py                 # Interface Streamlit
├── main.py                # Préparation des données (démonstration)
├── requirements.txt       # Dépendances
├── .env.example           # Modèle de configuration
├── src/
│   ├── agents/            # Quatre agents
│   ├── orchestration/     # LangGraph, nœuds et routage
│   ├── tools/             # Analyse, synthèse, vérification
│   ├── state.py           # État partagé
│   ├── models.py          # Modèles des observations
│   ├── cli.py             # Interface CLI
│   └── visualize_workflow.py
├── rules/                 # Politiques et règles
├── examples/              # Versions de référence
├── tests/                 # Tests et démos
├── evaluation/            # Résultats et analyse expérimentale
├── docs/                  # Contrats techniques
└── README.md
```

## Limites

- L'analyse se concentre sur les fichiers Python et sur les régressions entre deux versions.
- Les règles architecturales doivent correspondre au projet analysé.
- Les outils statiques ne prouvent ni l'absence de vulnérabilités ni l'exploitabilité des patterns signalés.
- La vérification ciblée ne couvre pas toutes les règles ; les observations non résolues peuvent nécessiter une revue humaine.
- L'intégration GitHub couvre les dépôts publics. Pour une PR fermée, la comparaison actuelle des commits peut différer du diff historique.
- La synthèse Cloud est facultative ; ne l'activer que pour des données pouvant être transmises au fournisseur.
- L'évaluation sur SmartShop est contrôlée et de taille limitée ; ses résultats ne sont pas une mesure universelle de précision ou de rappel.

## Documentation technique

- [Contrats du système](docs/contracts.md)
- [Analyse expérimentale](evaluation/experimental_analysis.md)
- [Dépôt SmartShop](https://github.com/abdmoussaoui/smartshop)

Projet réalisé en binôme dans le cadre du module Intelligence artificielle agentique.


### Export des rapports

Dans l'onglet **Report**, téléchargez le rapport au format Markdown
ou PDF A4, généré en mémoire avec ReportLab.

Le rapport PDF contient :

- Les résultats de l'analyse multi-agents.
- La configuration de la revue.
- Les anomalies détectées et leurs niveaux de gravité.
- Les résultats des vérifications agentiques.
- La synthèse finale, locale ou enrichie par un LLM.

Les graphes d'architecture sont intégrés lorsque l'exécutable
Graphviz est disponible. Dans le cas contraire, leur indisponibilité
est signalée dans le rapport.

Le téléchargement ne déclenche pas une nouvelle analyse.

Les motifs courants de secrets sont masqués dans le PDF.
Il reste néanmoins recommandé de vérifier le rapport avant
de le partager.

L'export PDF nécessite une police Unicode compatible,
telle qu'Arial sous Windows ou DejaVu Sans.

## Déploiement sur Streamlit Community Cloud

1. Publier les changements dans votre dépôt GitHub, puis créer une application sur [Streamlit Community Cloud](https://share.streamlit.io/). Sélectionner le dépôt, la branche et **`app.py`** comme fichier principal.
2. Dans **Advanced settings**, choisir Python **3.10** si cette version est proposée ; elle correspond à l'environnement Windows de référence. Community Cloud ne garantit que les versions de Python recevant encore des correctifs de sécurité : si 3.10 n'est plus proposée, choisir une version disponible et valider à nouveau l'application et les tests avant utilisation. La version Python se choisit à la création ; pour changer celle d'une application existante, il faut la redéployer.
3. `requirements.txt` installe les dépendances Python directes ; `packages.txt` installe Graphviz (`dot`) et les polices DejaVu (`fonts-dejavu-core` et `fonts-dejavu-extra`, nécessaires notamment aux variantes italiques des PDF). Le rendu dépend des paquets Linux et des ressources disponibles sur Community Cloud.
4. Facultatif : dans **Advanced settings → Secrets**, ajouter une clé TOML à la racine :

   ```toml
   GROQ_API_KEY = "votre-cle"
   ```

   Ne jamais publier la vraie clé ni `.streamlit/secrets.toml`. Streamlit expose les secrets placés à la racine comme variables d'environnement. Sans clé et avec le LLM désactivé, la synthèse reste en mode `LOCAL_ONLY`. Si le LLM est activé sans clé ou si le service échoue, le mécanisme de repli existant s'applique.
5. Cliquer sur **Deploy**, puis contrôler les journaux et essayer une PR GitHub publique, l'analyse de sécurité et les exports Markdown/PDF. Les dossiers locaux saisis dans l'interface sont ceux du serveur Linux, pas ceux du navigateur ; les PR publiques exigent un accès réseau à GitHub et restent soumises à ses limites. L'utilisation du LLM transmet les données de synthèse au fournisseur Groq.

Documentation : [dépendances système](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies), [déploiement et version Python](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [gestion des secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).

# Contrats communs du projet

## 1. Entrées communes

Chaque agent reçoit un ReviewState contenant :

- review_id : identifiant de la revue.
- base_path : chemin de l'ancienne version.
- head_path : chemin de la nouvelle version.
- changed_files : fichiers modifiés.
- diff : différences entre les versions.
- architecture_rules : règles architecturales.

## 2. Format des observations

Les agents d'analyse utilisent le modèle CodeIssue
défini dans src/models.py.

Chaque observation contient :

- agent
- category
- severity
- file
- line
- title
- evidence
- recommendation
- rule_id
- confidence

## 3. Interfaces des agents

| Agent | Fonction | Champ de sortie |
|---|---|---|
| Analyste-Dépendances | dependency_agent | dependency_issues |
| Détecteur-Dette-Technique | technical_debt_agent | quality_issues |
| Reviewer-Sécurité | security_agent | security_issues |
| Synthétiseur | synthesis_agent | final_report |

## 4. Règles de développement

- Chaque agent possède ses propres outils.
- Chaque agent retourne uniquement ses mises à jour de l'état.
- Ne pas modifier directement l'état reçu.
- Ne pas exécuter le code analysé.
- Ne pas modifier les contrats sans accord du binôme.
- Tester chaque composant avant son intégration.
- Ne jamais publier de clés API sur GitHub.

## 5. Gestion des erreurs

Toute erreur d'analyse doit être signalée explicitement.
Une analyse échouée ne signifie pas une absence de problèmes.

## 6. Collaboration

- main : version stable.
- develop : branche d'intégration commune.
- feature/* : branches de développement.
- Intégration via Pull Requests après validation des tests.
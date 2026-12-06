# VEILLE-AUTONOME-24-24

Système de veille automatisée multi-domaines, indépendant de KAMOU VISION.

## Objectif

Collecter régulièrement des annonces et actualités liées à l'emploi international, aux visas et à l'immigration, aux voyages et à la mobilité, aux formations et études, aux financements et aux programmes publics. Les résultats sont regroupés en français, dédoublonnés et conservés dans le dépôt.

## Fonctionnement

- GitHub Actions lance une collecte planifiée toutes les 30 minutes (aux minutes 17 et 47 de chaque heure, UTC).
- Les recherches utilisent des flux RSS Google Actualités ciblant les sujets configurés.
- Chaque résultat conserve son titre, sa date, son lien, son éditeur et la catégorie de veille.
- Les éléments sont classés prudemment « À CONFIRMER ». Le système ne prétend pas vérifier automatiquement l'éligibilité, l'existence d'un visa ou la fiabilité d'une offre.
- Les résultats et le dernier rapport sont conservés dans `data/` et `reports/`.

## Limites importantes

- GitHub Actions est un ordonnanceur de tâches, pas un serveur permanent. Les déclenchements planifiés peuvent être retardés ou ignorés en période de forte charge.
- Dans un dépôt public, GitHub peut désactiver les planifications après 60 jours sans activité du dépôt. Le workflow écrit un état à chaque passage pour maintenir une activité normale, mais cela ne garantit pas l'absence de panne.
- Les pages et offres originales doivent toujours être ouvertes et vérifiées avant toute candidature ou paiement.
- La lecture de Gmail n'est pas activée dans cette première version. Elle nécessite une connexion OAuth sécurisée distincte.
- Les alertes e-mail sortantes sont facultatives et nécessitent de configurer des secrets GitHub. Ne jamais publier de mot de passe ou de clé dans le dépôt.

## Installation

Aucune installation sur téléphone n'est nécessaire. Le dépôt public contient le programme et le workflow.

Pour tester manuellement : ouvrir l'onglet **Actions**, sélectionner **Veille automatisée**, puis **Run workflow**.

## Structure

- `config/agents.json` : domaines et requêtes de veille.
- `src/veille.py` : collecte RSS, dédoublonnage et rapport.
- `data/opportunities.json` : historique des résultats.
- `reports/latest.md` : dernier rapport.
- `.github/workflows/veille.yml` : planification GitHub Actions.

## Statuts

- **À CONFIRMER** : piste détectée, contrôle humain nécessaire.
- **EXPIRÉ** : uniquement si une date limite explicite et interprétable est trouvée dans le contenu.
- **NON ADAPTÉ** : non attribué automatiquement dans cette version pour éviter les conclusions hâtives.

Aucune candidature, aucun e-mail externe et aucun paiement ne sont effectués automatiquement.

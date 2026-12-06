# VEILLE-AUTONOME-24-24

Système de veille automatisée multi-domaines, indépendant de KAMOU VISION.

## Objectif

Collecter régulièrement des annonces et actualités liées à l'emploi international, aux visas et à l'immigration, aux voyages et à la mobilité, aux formations et études, aux financements et aux programmes publics. Les résultats sont regroupés en français, dédoublonnés et conservés dans le dépôt.

## Fonctionnement

- GitHub Actions lance une collecte planifiée toutes les 30 minutes (aux minutes 17 et 47 de chaque heure, UTC).
- Les huit domaines sont recherchés via Google Actualités RSS.
- Des flux institutionnels vérifiés complètent la veille : EURES (emploi et mobilité européens), l’Autorité européenne du travail (appels et financements) et IRCC (immigration et permis de travail au Canada) Home Office (annonces migratoires du Royaume-Uni) Service Public (actualités administratives françaises) et Ministero dell'Interno (immigration italienne). Le parseur accepte RSS et Atom ; les mots-clés incluent aussi les termes italiens du Decreto Flussi.
- Chaque piste indique si elle vient d’un flux institutionnel ou d’un agrégateur de presse ; une source institutionnelle ne signifie pas que l’offre est ouverte aux candidats du Sénégal.
- Le rapport et `reports/status.json` indiquent désormais l’état de chaque source : `OK`, `OK_SANS_RESULTAT` ou `ERREUR`, avec le nombre de résultats.
- Chaque résultat conserve son titre, sa date, son lien, son éditeur et la catégorie de veille.
- Les éléments sont classés prudemment « À CONFIRMER ». Le système ne prétend pas vérifier automatiquement l'éligibilité, l'existence d'un visa ou la fiabilité d'une offre.
- Les résultats et le dernier rapport sont conservés dans `data/` et `reports/`.

## Limites importantes

- GitHub Actions est un ordonnanceur de tâches, pas un serveur permanent. Les déclenchements planifiés peuvent être retardés ou ignorés en période de forte charge.
- Dans un dépôt public, GitHub peut désactiver les planifications après 60 jours sans activité du dépôt. Le workflow écrit un état à chaque passage pour maintenir une activité normale, mais cela ne garantit pas l'absence de panne.
- Les pages et offres originales doivent toujours être ouvertes et vérifiées avant toute candidature ou paiement.
- La couverture officielle reste partielle (Union européenne, Canada, Royaume-Uni, France et Italie) ; les autres régions et pays continuent d’être couverts par les recherches d’actualités. L’éligibilité des candidats résidant au Sénégal n’est pas déterminée automatiquement. L’éligibilité des candidats résidant au Sénégal n’est pas déterminée automatiquement.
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

## Activer les alertes e-mail (facultatif)

Les alertes sortantes sont désactivées tant que les secrets ne sont pas configurés. Pour les activer sans exposer de mot de passe dans le code :

1. Ouvrir **Settings** du dépôt.
2. Aller dans **Secrets and variables** → **Actions**.
3. Ajouter les secrets `SMTP_USER` (adresse Gmail d'envoi), `SMTP_PASSWORD` (mot de passe d'application Google) et `ALERT_EMAIL_TO` (adresse qui reçoit les alertes).
4. Dans **Actions**, lancer **Veille automatisée** avec **Run workflow**.

Ne jamais envoyer ces valeurs dans une conversation ni les écrire dans un fichier du dépôt. Le programme envoie uniquement un rapport lorsqu'il détecte de nouveaux résultats.

## Gmail entrant

La surveillance des messages reçus n'est pas encore installée. Elle exige une autorisation OAuth dédiée et des permissions de lecture de la boîte. Aucun accès Gmail n'est effectué par le programme actuel.

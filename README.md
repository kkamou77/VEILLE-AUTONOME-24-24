# VEILLE-AUTONOME-24-24

Système de veille automatisée multi-domaines, indépendant de KAMOU VISION.

## Objectif

Collecter régulièrement des annonces et actualités liées à l'emploi international, aux visas et à l'immigration, aux voyages et à la mobilité, aux formations et études, aux financements et aux programmes publics. Les résultats sont regroupés en français, dédoublonnés et conservés dans le dépôt.

## Fonctionnement

- GitHub Actions lance une collecte planifiée toutes les 30 minutes (aux minutes 17 et 47 de chaque heure, UTC).
- Les huit domaines sont recherchés via Google Actualités RSS en français (Sénégal) et avec des requêtes complémentaires en anglais (États-Unis), italien (Italie), espagnol (Espagne), portugais (Portugal) et allemand (Allemagne). Les résultats sont dédoublonnés entre langues. Les appels Google Actualités sont espacés et les réponses temporaires 429/5xx font l'objet de nouvelles tentatives.
- Des flux institutionnels vérifiés complètent la veille : JobTech / Arbetsförmedlingen (offres d'emploi suédoises via le flux JobStream incrémental, licence CC0 et accès public), EURES (emploi et mobilité européens), l’Autorité européenne du travail (appels et financements), IRCC (immigration et permis de travail au Canada), Home Office (annonces migratoires du Royaume-Uni) et Service Public (actualités administratives françaises).
- Le parseur accepte RSS et Atom. Les mots-clés de recherche incluent les termes italiens du Decreto Flussi, mais le flux du ministère italien n'est pas activé : son adresse actuelle ne renvoie pas un XML exploitable.
- Chaque piste indique si elle vient d’un flux institutionnel ou d’un agrégateur de presse ; une source institutionnelle ne signifie pas que l’offre est ouverte aux candidats du Sénégal.
- Le rapport et `reports/status.json` indiquent désormais l’état de chaque source : `OK`, `OK_SANS_RESULTAT` ou `ERREUR`, avec le nombre de résultats.
- Chaque résultat conserve son titre, sa date, son lien, son éditeur et la catégorie de veille.
- Les éléments sont classés prudemment « À CONFIRMER ». Le système ne prétend pas vérifier automatiquement l'éligibilité, l'existence d'un visa ou la fiabilité d'une offre.
- Les résultats et le dernier rapport sont conservés dans `data/` et `reports/`.

## Portails officiels d'offres et de mobilité

Le rapport présente aussi des portails officiels à consulter directement, distincts des flux collectés automatiquement :

- **Canada — Job Bank, candidats étrangers** : https://www.jobbank.gc.ca/trouverunemploi/candidats-etrangers?wbdisable=true. Utiliser le filtre « Canadiens et candidats internationaux ». Les conditions du portail interdisent les robots et le scraping ; le projet n'extrait donc pas les annonces automatiquement.
- **Europe — EURES, recherche d'emploi** : https://europa.eu/eures/portal/jv-se/home?lang=en&pageCode=find_a_job. La base est mise à jour quotidiennement, mais l'extraction des offres par API est réservée aux partenaires EURES ; le projet ne scrape pas ce portail. Les permis nationaux restent nécessaires pour les candidats non-UE.
- **France — France Travail** : https://candidat.francetravail.fr/offres/recherche. L'API des offres est à accès restreint et sa distribution publique est actuellement suspendue ; le portail reste consultable manuellement.
- **Italie — Decreto Flussi 2027** : https://www.interno.gov.it/it/notizie/decreto-flussi-2027-dal-23-ottobre-precompilazione-domande. Les demandes de nulla osta sont déposées par l'employeur ou un représentant habilité via le portail ALI ; le candidat doit d'abord obtenir un employeur.
- **Royaume-Uni — Find a job** : https://www.gov.uk/find-a-job. Vérifier séparément si l'employeur peut parrainer un visa et si l'annonce accepte les candidats hors du Royaume-Uni.

Ces accès sont signalés comme **consultation manuelle** dans le rapport et dans reports/status.json. Ils ne sont pas comptés comme des sources de collecte automatique et ne génèrent pas de fausses offres.
## Limites importantes

- GitHub Actions est un ordonnanceur de tâches, pas un serveur permanent. Les déclenchements planifiés peuvent être retardés ou ignorés en période de forte charge.
- Dans un dépôt public, GitHub peut désactiver les planifications après 60 jours sans activité du dépôt. Le workflow écrit un état à chaque passage pour maintenir une activité normale, mais cela ne garantit pas l'absence de panne.
- Les pages et offres originales doivent toujours être ouvertes et vérifiées avant toute candidature ou paiement.
- La couverture officielle reste partielle (Suède, Union européenne, Canada, Royaume-Uni et France) ; les autres régions et pays continuent d’être couverts par les recherches d’actualités. L’éligibilité des candidats résidant au Sénégal n’est pas déterminée automatiquement.
- La lecture de Gmail n'est pas activée dans cette première version. Elle nécessite une connexion OAuth sécurisée distincte.
- Les alertes e-mail sortantes nécessitent les secrets GitHub `SMTP_USER`, `SMTP_PASSWORD` et `ALERT_EMAIL_TO`. Leur état réel est inscrit dans `reports/status.json` et le rapport. Elles sont envoyées uniquement lorsqu'une nouvelle piste est détectée. Ne jamais publier de mot de passe ou de clé dans le dépôt.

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

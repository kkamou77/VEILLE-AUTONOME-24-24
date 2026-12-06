# Installation sur Android avec Termux

## Prérequis Android
1. Installer Termux depuis F-Droid (ne pas mélanger les versions provenant de sources différentes).
2. Installer et ouvrir une fois Termux:Boot depuis la même source.
3. Dans Android, régler Termux et Termux:Boot sur **Batterie > Sans restriction** si cette option existe.
4. Garder le téléphone chargé et connecté à Internet. Le moteur ne fonctionne pas lorsque le téléphone est éteint.

## Installation
Dans Termux, exécuter :

```bash
pkg update -y
pkg install -y curl
curl -fsSL https://raw.githubusercontent.com/kkamou77/VEILLE-AUTONOME-24-24/main/termux/install.sh -o install-veille.sh
bash install-veille.sh
```

Le script installe Python et Git, récupère le dépôt, installe les dépendances, démarre le moteur et prépare son démarrage avec Termux:Boot.

## Vérification
```bash
cat ~/VEILLE-AUTONOME-24-24/reports/worker_status.json
tail -n 80 ~/veille-autonome-logs/engine.log
```

L'état attendu est `RUNNING`. Après le premier cycle, `last_cycle_finished_at` doit contenir une date. `next_cycle_at` indique la prochaine collecte.

## Arrêt et redémarrage manuels
```bash
pkill -f 'src/veille.py --loop' || true
cd ~/VEILLE-AUTONOME-24-24
nohup python src/veille.py --loop --interval 1800 >> ~/veille-autonome-logs/engine.log 2>&1 &
```

Le moteur conserve ses données dans le dossier `data/` et ses rapports dans `reports/` sur le téléphone. Le démarrage automatique au redémarrage Android dépend de Termux:Boot et des restrictions du fabricant.

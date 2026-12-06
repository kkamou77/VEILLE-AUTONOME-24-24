#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

REPO_URL="https://github.com/kkamou77/VEILLE-AUTONOME-24-24.git"
APP_DIR="$HOME/VEILLE-AUTONOME-24-24"
BOOT_DIR="$HOME/.termux/boot"

echo "[1/5] Installation des outils Android..."
pkg update -y
pkg install -y git python termux-tools

echo "[2/5] Récupération du moteur..."
if [ -d "$APP_DIR/.git" ]; then
  git -C "$APP_DIR" pull --ff-only origin main
else
  git clone "$REPO_URL" "$APP_DIR"
fi

echo "[3/5] Installation des dépendances Python..."
python -m pip install --upgrade pip
python -m pip install -r "$APP_DIR/requirements.txt"

echo "[4/5] Préparation du démarrage automatique..."
mkdir -p "$BOOT_DIR"
cat > "$BOOT_DIR/veille-autonome" <<'BOOT'
#!/data/data/com.termux/files/usr/bin/bash
termux-wake-lock
APP_DIR="$HOME/VEILLE-AUTONOME-24-24"
mkdir -p "$HOME/veille-autonome-logs"
cd "$APP_DIR" || exit 1
git pull --ff-only origin main >> "$HOME/veille-autonome-logs/update.log" 2>&1 || true
python -m pip install -r requirements.txt >> "$HOME/veille-autonome-logs/install.log" 2>&1
exec python src/veille.py --loop --interval 1800 >> "$HOME/veille-autonome-logs/engine.log" 2>&1
BOOT
chmod +x "$BOOT_DIR/veille-autonome"

echo "[5/5] Premier démarrage..."
termux-wake-lock
cd "$APP_DIR"
mkdir -p "$HOME/veille-autonome-logs"
nohup python src/veille.py --loop --interval 1800 >> "$HOME/veille-autonome-logs/engine.log" 2>&1 &
echo "$!" > "$HOME/veille-autonome-logs/engine.pid"

echo
echo "Installation terminée."
echo "Moteur lancé : une collecte toutes les 30 minutes."
echo "Pour voir le journal : tail -f ~/veille-autonome-logs/engine.log"
echo "Pour voir l'état : cat $APP_DIR/reports/worker_status.json"
echo "Installe aussi l'application Termux:Boot, ouvre-la une fois, puis autorise Termux à fonctionner sans restriction de batterie."

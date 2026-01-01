#!/usr/bin/env bash
# -------------------------------------------------
# setup_repo.sh – Inicializa y sube el repo a GitHub
# -------------------------------------------------
set -euo pipefail
IFS=$'\n\t'

# ------------------- CONFIG --------------------
MAIN_BRANCH="${MAIN_BRANCH:-main}"
REMOTE_URL=""
GIT_IGNORE_FILE=".gitignore"
DOCKER_IGNORE_FILE=".dockerignore"
ENV_EXAMPLE_FILE=".env.example"
README_FILE="README.md"
# -------------------------------------------------

log()   { echo -e "\e[32m[INFO]\e[0m $*"; }
warn()  { echo -e "\e[33m[WARN]\e[0m $*"; }
error() { echo -e "\e[31m[ERROR]\e[0m $*" >&2; exit 1; }

command -v git >/dev/null 2>&1 || error "Git no está instalado. Instálalo y vuelve a ejecutar."
command -v openssl >/dev/null 2>&1 || warn "OpenSSL no está instalado; la generación automática de secret-key fallará."

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

if [[ $# -eq 0 ]]; then
  error "❌ Debes pasar la URL del remote de GitHub como primer argumento.\nEjemplo: ./setup_repo.sh git@github.com:usuario/gamer-support.git"
fi
REMOTE_URL="$1"
REMOTE_URL="${REMOTE_URL%/}"
if [[ "$REMOTE_URL" == https://github.com/* && "$REMOTE_URL" != *.git ]]; then
  REMOTE_URL="${REMOTE_URL}.git"
fi

cat > "$GIT_IGNORE_FILE" <<'EOF'
# -----------------------------------------------------------------
# Python / Flask / SQLite
# -----------------------------------------------------------------
__pycache__/
*.py[cod]
*$py.class
venv/
.venv/
env/
ENV/
*.sqlite3
*.db

# -----------------------------------------------------------------
# Entorno y secretos
# -----------------------------------------------------------------
.env
.env.*
.envrc
.envrc.*

# -----------------------------------------------------------------
# IDE / editor
# -----------------------------------------------------------------
.idea/
.vscode/
*.sublime-project
*.sublime-workspace

# -----------------------------------------------------------------
# Sistema operativo / logs
# -----------------------------------------------------------------
.DS_Store
Thumbs.db
*.log
logs/

# -----------------------------------------------------------------
# Otros artefactos temporales / builds
# -----------------------------------------------------------------
build/
dist/
*.egg-info/
.eggs/
*.tar
*.gz
*.zip
EOF
log "✅  .gitignore creado/actualizado."

cat > "$DOCKER_IGNORE_FILE" <<'EOF'
__pycache__
*.pyc
*.pyo
venv/
.venv/
env/
*.sqlite3
*.log
*.tar
*.gz
*.zip
.DS_Store
Thumbs.db

.git
.gitignore

.idea/
.vscode/
EOF
log "✅  .dockerignore creado/actualizado."

cat > "$ENV_EXAMPLE_FILE" <<'EOF'
# -----------------------------------------------------------------
# Archivo de ejemplo para variables de entorno.
# Copia este archivo a .env y rellena los valores reales.
# NO subas .env al repositorio (está en .gitignore).
# -----------------------------------------------------------------
FLASK_SECRET_KEY=tu_clave_secreta_de_32+_caracteres
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_BASE_URL=
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
EOF
log "✅  $ENV_EXAMPLE_FILE creado."

if [[ ! -f "$README_FILE" ]]; then
  cat > "$README_FILE" <<'EOF'
# 🎮 Gamer Support

Aplicación en Flask para registro de hardware, diagnóstico y chat.

## Variables de entorno

Copia `.env.example` a `.env` y rellena los valores.

## Ejecutar en local

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

flask run

# o con gunicorn:
gunicorn --bind 0.0.0.0:8000 app:app
```

## Despliegue

Este repo se puede desplegar como un servicio web (Flask) en Render o Fly.io.

- Render: crea un Web Service desde GitHub y usa `gunicorn --bind 0.0.0.0:8000 app:app` como Start Command.
- Fly.io: despliega un contenedor o un servicio Python y usa el mismo comando de arranque.

## Subir a GitHub

1) Abrir una terminal (Git Bash, PowerShell, etc.).
2) Ir al directorio raíz del proyecto (donde está este repo).
3) Reemplazar `<TU-URL-DE-REPOSITORIO>` por la URL del repo en GitHub (HTTPS o SSH) y ejecutar:

```bash
./setup_repo.sh <TU-URL-DE-REPOSITORIO>
```

Luego abre:
- http://127.0.0.1:5000/
EOF
  log "✅  $README_FILE creado."
else
  log "ℹ️  $README_FILE ya existe. No se modifica."
fi

if [[ -z "${FLASK_SECRET_KEY:-}" ]]; then
  if command -v openssl >/dev/null 2>&1; then
    export FLASK_SECRET_KEY="$(openssl rand -hex 32)"
    log "✅  FLASK_SECRET_KEY generado en memoria (no se guarda en archivos)."
  else
    warn "No se pudo generar FLASK_SECRET_KEY (openssl no disponible)."
  fi
fi

if [[ ! -d ".git" ]]; then
  git init
  log "✅ Repositorio git inicializado."
else
  log "ℹ️ Ya había un repositorio git."
fi

if ! git config user.name >/dev/null 2>&1; then
  if [[ -t 0 ]]; then
    read -r -p "Introduce tu nombre para los commits: " GIT_NAME
    git config user.name "$GIT_NAME"
  else
    warn "Git user.name no está configurado. Configúralo con: git config user.name \"Tu Nombre\""
  fi
fi

if ! git config user.email >/dev/null 2>&1; then
  if [[ -t 0 ]]; then
    read -r -p "Introduce tu email para los commits: " GIT_EMAIL
    git config user.email "$GIT_EMAIL"
  else
    warn "Git user.email no está configurado. Configúralo con: git config user.email \"tu@email.com\""
  fi
fi

if git ls-files --error-unmatch "__pycache__" >/dev/null 2>&1; then
  git rm -r --cached "__pycache__" >/dev/null 2>&1 || true
fi

tracked_sqlite_files="$(git ls-files '*.sqlite3' '*.db' 2>/dev/null || true)"
if [[ -n "$tracked_sqlite_files" ]]; then
  while IFS= read -r file; do
    [[ -n "$file" ]] || continue
    git rm --cached "$file" >/dev/null 2>&1 || true
  done <<< "$tracked_sqlite_files"
fi

git add -A

if git diff --cached --quiet; then
  log "ℹ️ No hay cambios pendientes de commit."
else
  COMMIT_MSG="🚀 Initial commit – $(date '+%Y-%m-%d %H:%M:%S')"
  git commit -m "$COMMIT_MSG"
  log "✅ Commit creado."
fi

if ! git rev-parse --verify "$MAIN_BRANCH" >/dev/null 2>&1; then
  git branch -M "$MAIN_BRANCH"
  log "🌿 Rama $MAIN_BRANCH creada."
fi

if git remote | grep -q '^origin$'; then
  git remote set-url origin "$REMOTE_URL"
  log "🔗 Remote 'origin' actualizado a $REMOTE_URL"
else
  git remote add origin "$REMOTE_URL"
  log "🔗 Remote 'origin' creado con $REMOTE_URL"
fi

log "🚀  Haciendo push a origin/$MAIN_BRANCH..."
git push -u origin "$MAIN_BRANCH"
log "🚀 Repo subido a $REMOTE_URL (rama $MAIN_BRANCH)."

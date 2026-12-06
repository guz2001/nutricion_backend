#!/bin/bash
# Guarda TODOS los cambios en un commit y los sube a GitHub.
#
# Uso:
#   ./push.sh                         -> te pide la descripción
#   ./push.sh "descripción del cambio"
#
# Los archivos del .gitignore (.env, venv/, *.swp...) nunca se incluyen.

set -e                    # si un paso falla, el script se detiene
cd "$(dirname "$0")"      # funciona aunque lo llames desde otra carpeta

rama=$(git branch --show-current)

# 1. ¿Hay algo que guardar?
if [ -z "$(git status --porcelain)" ]; then
    echo "No hay cambios. Nada que subir."
    exit 0
fi

# 2. Descripción del commit
mensaje="$*"
if [ -z "$mensaje" ]; then
    read -r -p "Descripción del commit: " mensaje
fi
if [ -z "$mensaje" ]; then
    echo "Cancelado: la descripción no puede estar vacía."
    exit 1
fi

# 3. Commit
git add -A
echo
echo "Rama: $rama"
echo "Archivos:"
git status --short
echo
git commit -q -m "$mensaje"
echo "Commit creado: $(git log --oneline -1)"

# 4. Push (la primera vez en una rama nueva crea la rama en GitHub)
if git rev-parse --abbrev-ref '@{upstream}' >/dev/null 2>&1; then
    git push
else
    git push -u origin "$rama"
fi
echo
echo "Listo: cambios subidos a GitHub en la rama '$rama'."

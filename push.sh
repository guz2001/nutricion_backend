echo "script para subir cambios de git hub"
echo "ingrese el nombre del commit"

commit = $(read)
git commit -m $commit 
echo "Guardando cambios"
git add .
echo "Guardando cambios"
git push 

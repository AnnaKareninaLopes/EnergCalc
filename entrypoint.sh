#!/bin/sh
# Roda toda vez que o contêiner "web" inicia.

# set -e: se algum comando falhar, o script para aqui
# (melhor não subir o servidor do que subir com o banco sem as tabelas).
set -e

echo "Aplicando as migrações..."
python manage.py migrate --noinput

echo "Juntando os arquivos estáticos em staticfiles/..."
python manage.py collectstatic --noinput

echo "Iniciando o gunicorn..."
# exec: o gunicorn toma o lugar do script; assim ele recebe direto o aviso
# de "parar" do Docker e encerra sem cortar requisições no meio.
#   --bind 0.0.0.0:8000  atende na porta 8000 (o nginx repassa para cá)
#   --workers 3          3 cópias do Django atendendo ao mesmo tempo
#   --timeout 120        até 2 min por requisição (o cálculo do PuLP pode demorar)
exec gunicorn EnergCalc.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 3 \
    --timeout 120

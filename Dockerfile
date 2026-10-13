# Imagem base: um Linux pequeno (Debian "slim") que já vem com o Python 3.14,
# a mesma versão do .venv no Windows.
FROM python:3.14-slim

# PYTHONDONTWRITEBYTECODE: não gera os arquivos .pyc (não servem no contêiner).
# PYTHONUNBUFFERED: os print/logs aparecem na hora no "docker compose logs".
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Pasta do projeto dentro do contêiner (os próximos comandos rodam nela).
WORKDIR /app

# Primeiro só o requirements.txt, e depois o pip install.
# Assim, se o requirements não mudar, o Docker reaproveita esta etapa (cache)
# e não reinstala todas as bibliotecas a cada mudança no código.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Agora o resto do projeto (o que não estiver no .dockerignore).
COPY . .

# O entrypoint.sh é escrito no Windows, que termina as linhas com \r\n.
# O Linux não entende o \r e o script falharia; o sed remove esse \r.
# O chmod +x deixa o script executável.
RUN sed -i 's/\r$//' entrypoint.sh && chmod +x entrypoint.sh

# Porta em que o gunicorn vai atender dentro do contêiner (só documentação;
# quem liga as portas de verdade é o docker-compose.yml).
EXPOSE 8000

# Comando que roda toda vez que o contêiner inicia.
ENTRYPOINT ["./entrypoint.sh"]

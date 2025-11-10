# Étape 1 : image légère avec Python
FROM python:3.12-slim

# Créer un utilisateur non-root
RUN useradd --create-home etluser
WORKDIR /home/etluser
USER etluser

# Copier le script et le CSV
COPY etl.py .
COPY logs.csv .

# Installer psycopg2 pour PostgreSQL
RUN pip install --no-cache-dir psycopg2-binary

# Commande par défaut
CMD ["python", "etl.py"]

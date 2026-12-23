FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

# WeasyPrint (CV/letter PDF export) needs Pango and fonts.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

COPY requirements-dev.txt requirements.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY . .

# Static files are collected at build time and served by WhiteNoise. Dummy values: no DB is touched.
RUN DJANGO_SECRET_KEY=collectstatic-only DATABASE_URL=postgres://u:p@localhost/x python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["sh", "scripts/start.sh"]

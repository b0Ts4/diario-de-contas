FROM python:3.12-slim

WORKDIR /app

# Dependencies for psycopg2
RUN apt-get update \
  && apt-get install -y --no-install-recommends libpq-dev build-essential \
  && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN pip install --upgrade pip \
  && pip install --no-cache-dir -r requirements.txt

COPY . /app

EXPOSE 4000

CMD ["python", "main.py"]

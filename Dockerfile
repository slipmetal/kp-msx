FROM python:3.12-slim

# docker gives the app a pipe for stdout, so its own prints would sit in the
# buffer instead of showing up in fly logs
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "10000"]
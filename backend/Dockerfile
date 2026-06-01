FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml ./
RUN python -m pip install --no-cache-dir -e .

COPY . .

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

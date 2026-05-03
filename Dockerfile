FROM python:3.12-slim

# uv — устанавливаем официальным способом
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Сначала копируем только файлы зависимостей — Docker кэширует этот слой
# и не переустанавливает пакеты при каждом изменении кода
COPY pyproject.toml uv.lock* ./

# --system: устанавливаем в системный Python (внутри Docker venv не нужен)
# --frozen: используем точные версии из lockfile
RUN uv sync --frozen --no-dev
# Теперь копируем код
COPY . .

EXPOSE 8000

# Запускаем через uv run — он сам найдёт uvicorn в .venv
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
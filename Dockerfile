FROM python:3.12-slim

WORKDIR /app

# Копируем файлы зависимостей
COPY requirements.txt .

# Устанавливаем зависимости
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код бота
COPY bot.py .

# Создаем директорию для данных
RUN mkdir -p /app/data

# Запускаем бота
CMD ["python", "bot.py"]


FROM python:3.11-slim

# install ffmpeg
RUN apt-get update && apt-get install -y ffmpeg gcc libpq-dev && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY ./backend /app/backend
COPY ./backend/requirements.txt /app/backend/requirements.txt

RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Create outputs directory
RUN mkdir -p /app/outputs

EXPOSE 8000
CMD ["uvicorn", "backend.main_story:app", "--host", "0.0.0.0", "--port", "8000"]

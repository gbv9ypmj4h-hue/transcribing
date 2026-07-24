FROM python:3.10-slim

# Install system dependencies (ffmpeg, libsndfile)
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsndfile1 \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all project files
COPY . .

# Expose default port
EXPOSE 5000

# Run backend API server
CMD ["python", "server.py"]

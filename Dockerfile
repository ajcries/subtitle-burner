# Use a lightweight Python base image
FROM python:3.9-slim

# Install system dependencies (FFmpeg)
RUN apt-get update && \
    apt-get install -y ffmpeg && \
    apt-get clean

# Set working directory
WORKDIR /app

# Copy project files
COPY . .

# Install Python libraries
RUN pip install -r requirements.txt

# Run the app using Gunicorn (Production server)
CMD ["gunicorn", "-b", "0.0.0.0:10000", "app:app"]
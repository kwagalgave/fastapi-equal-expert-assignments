# ---------------------------------------------------------------
# Dockerfile: packages the GitHub Gists API into a container.
#
# Build:  docker build -t gists-api .
# Run:    docker run -p 8080:8080 gists-api
# Try:    curl http://localhost:8080/octocat
# ---------------------------------------------------------------

# Start from a small official image that already has Python installed.
FROM python:3.12-slim

# Python settings for containers:
#  - don't write .pyc files (not needed in a container)
#  - print logs immediately instead of buffering them
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# All following commands run inside /app in the container.
WORKDIR /app

# Copy ONLY the requirements first and install them.
# Docker caches this step, so rebuilding after a code change is fast.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy our application code.
COPY app/ ./app/

# Security best practice: don't run as the "root" (admin) user.
RUN useradd --create-home appuser
USER appuser

# Document that the app listens on port 8080.
EXPOSE 8080

# The command that starts the web server when the container runs.
# 0.0.0.0 = accept connections from outside the container.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]

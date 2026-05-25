# Use the official Microsoft Playwright image as the base.
# This prevents painful system-level dependency issues when launching headless browsers.
FROM mcr.microsoft.com/playwright/python:v1.60.0-jammy

# Set the working directory
WORKDIR /app

# Copy the dependency management files first to cache the pip install step
COPY pyproject.toml .
COPY README.md .

# Install the application and its dependencies
RUN pip install --no-cache-dir .

# Copy the rest of the application code
COPY . .

# Set the entrypoint so the container acts like the native CLI
ENTRYPOINT ["python", "main.py"]

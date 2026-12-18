# Headless container for the SteamDB free-packages activator.
# Works on any Docker host: Northflank (free Sandbox), Render, Koyeb,
# Fly.io, your own VPS, ...
FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive

# Google Chrome stable (.deb pulls its own library dependencies)
RUN apt-get update \
    && apt-get install -y --no-install-recommends wget gnupg ca-certificates fonts-liberation \
    && wget -q -O /tmp/chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb \
    && apt-get install -y /tmp/chrome.deb \
    && rm -rf /var/lib/apt/lists/* /tmp/chrome.deb

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY steam_free_bot.py .

# Headless by default (tiny free containers); profile in /tmp is ephemeral.
ENV HEADLESS=true

# Loops until done by default. For cron-style hosts (Render cron jobs) use:
#   command: ["python", "steam_free_bot.py", "--headless", "--max-cycles", "1"]
CMD ["python", "steam_free_bot.py", "--headless"]
# Mehrstufig: die Bau-Stufe darf ins Netz und bringt Werkzeug mit, das Endabbild nicht.
# Wer im laufenden Container Code nachladen kann, hat gewonnen — also bleiben pip, git
# und Compiler draußen. Ein venv bringt sein eigenes pip mit; das wird eigens entfernt.
#
# Per DIGEST gepinnt, nicht per Tag: `python:3.15-slim` zeigt heute hierhin und morgen
# woanders — zwei Bauläufe desselben Commits ergäben verschiedene Abbilder. Anheben:
#   docker pull python:3.15-slim   (Digest steht in der Ausgabe, bzw. Dependabot, s. dependabot.yml)
FROM python:3.15-slim@sha256:614f36057c9e5cc2d5e0f537d9e6986170e27bc010d05aefe969ab3e11da9f5f AS build

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Installiert wird genau, was requirements.txt festschreibt: jede Abhängigkeit mit
# Version UND Prüfsumme, die Auth-Bibliothek eingeschlossen. `--require-hashes` macht
# jede Abweichung — ersetzte Datei, fehlender Eintrag, ungeprüfte Unterabhängigkeit —
# zum Bau-Abbruch. Derselbe Build ergibt morgen dasselbe. Seit alles von PyPI kommt,
# braucht die Bau-Stufe auch kein git mehr.
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt

# Das venv trägt ein eigenes pip — im Endabbild hätte es nichts verloren.
RUN pip uninstall -y pip setuptools wheel 2>/dev/null || true \
 && find /opt/venv -name "pip*" -maxdepth 3 -exec rm -rf {} + 2>/dev/null || true


FROM python:3.15-slim@sha256:614f36057c9e5cc2d5e0f537d9e6986170e27bc010d05aefe969ab3e11da9f5f AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Das System-pip des Basisabbilds fliegt ebenfalls raus. Pfade per Muster statt fester
# Python-Reihe (siehe TinySesam-Fund #74): nach einem Versionssprung griff `pip3.12` nicht mehr.
RUN find / -maxdepth 6 -name "pip" -path "*/site-packages/*" -prune -exec rm -rf {} + 2>/dev/null || true; \
    rm -f /usr/local/bin/pip /usr/local/bin/pip3 /usr/local/bin/pip3.*

# Debian security fixes that landed after the base digest (grype, kit 0.72.0 image audit, 2026-11-27: libc, zlib, krb5
# with a fix in 13.8 while the pinned digest was 13.7). The digest bump fixes today; the upgrade keeps it between bumps.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

COPY --from=build /opt/venv /opt/venv

WORKDIR /app
# links.default.json, icons_seed und bg_seed sind nur die Erstbefüllung; die aktive
# Fassung liegt unter /data (Volume) und wird vom Bearbeiten-Modus geschrieben.
# All modules of the app (main, the widget contract, markdown renderer, …) and the widgets.
COPY *.py links.default.json ./
COPY widgets ./widgets
COPY icons_seed ./icons_seed
COPY bg_seed ./bg_seed
COPY templates ./templates
COPY static ./static

VOLUME ["/data"]
USER 1000:1000
EXPOSE 8000

# /healthz ist unauthentifiziert und antwortet über HTTP von innen — ein Check, der
# einen Redirect zurückbekäme, prüfte nichts.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3).status == 200 else 1)"

# Kein --proxy-headers: die echte Client-IP ermittelt TinySesam selbst aus X-Forwarded-For,
# aber nur wenn der direkte Peer in trusted_proxies steht (sonst wäre die IP fälschbar).
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

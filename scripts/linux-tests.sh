#!/usr/bin/env bash
set -eu
cd /mnt/d/Urban-Heat-Resilience-AI
python3 -m venv --copies work/linux-venv
work/linux-venv/bin/pip install --cache-dir work/linux-pip-cache -r backend/requirements.txt pytest-asyncio
work/linux-venv/bin/pip freeze > docs/evidence/stabilization-dependencies.txt
work/linux-venv/bin/python -X faulthandler -m pytest -v --junitxml=docs/evidence/stabilization-linux.xml > docs/evidence/stabilization-linux.txt 2>&1

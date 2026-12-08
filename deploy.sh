#!/bin/sh

# Copies the app to the local web server directory. The data directory is
# not copied, so the deployed index is kept (indexer.py rebuilds it).

function_run_rsync() {
  rsync --verbose \
        --delete \
        --update \
        --exclude=/.venv \
        --exclude=/.idea \
        --exclude=/.claude \
        --exclude=/.git \
        --exclude=/.gitignore \
        --exclude=__pycache__ \
        --exclude=/deploy.sh \
        --exclude=/serve-dev.sh \
        --exclude=/install.txt \
        --exclude=/spec \
        --exclude=/data \
        --recursive \
        "${1}/" "${2}"
}

TARGET_DIR=/var/www/html/locate

function_run_rsync . "$TARGET_DIR"

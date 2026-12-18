#!/bin/bash
set -Eeuo pipefail

WEBROOT="/var/www/certbot"
CERT="/etc/letsencrypt/live/16.59.194.13/fullchain.pem"
KEY="/etc/letsencrypt/live/16.59.194.13/privkey.pem"
TARGET="/etc/nginx/conf.d/https.conf"
TEMPLATE="/var/app/current/deploy/nginx/https.conf"

install -d -m 0755 "$WEBROOT"

if [[ ! -f "$TEMPLATE" ]]; then
    echo "HTTPS template not found: $TEMPLATE" >&2
    exit 1
fi

backup="$(mktemp)"
had_previous=0
if [[ -e "$TARGET" ]]; then
    cp -p "$TARGET" "$backup"
    had_previous=1
fi

restore_previous() {
    if (( had_previous )); then
        cp -p "$backup" "$TARGET"
    else
        rm -f "$TARGET"
    fi
    rm -f "$backup"
}

if [[ -f "$CERT" && -f "$KEY" ]]; then
    install -m 0644 "$TEMPLATE" "$TARGET"
else
    rm -f "$TARGET"
    echo "Certificate or private key missing; keeping HTTP only."
fi

if ! nginx -t; then
    restore_previous
    nginx -t || true
    echo "Nginx validation failed; restored previous HTTPS configuration." >&2
    exit 1
fi

rm -f "$backup"
systemctl reload nginx

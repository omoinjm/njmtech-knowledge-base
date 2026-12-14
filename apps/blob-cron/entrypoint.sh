#!/bin/sh
set -eu

if [ "$#" -gt 0 ]; then
  if [ "${1#-}" != "$1" ]; then
    set -- python3 main.py "$@"
  fi
  exec "$@"
fi

exec python3 main.py

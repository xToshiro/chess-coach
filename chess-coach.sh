#!/bin/sh
cd "$(dirname "$0")" || exit 1
for py in python3 python3.14 python3.13 python3.12 python3.11 python3.10 python3.9 python; do
    if "$py" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
        exec "$py" iniciar.py "$@"
    fi
done
echo "O Chess Coach precisa do Python 3.9 ou mais novo."
echo "Instale pelo seu sistema ou em https://www.python.org/downloads/ e rode de novo."
echo "Chess Coach needs Python 3.9 or newer. Install it from your system or from that page and run again."
exit 1

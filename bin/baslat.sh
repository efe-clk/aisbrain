#!/bin/sh
# Köprü konteynerinin girişi: gerekirse AvenoxBeyin'i kurar, sonra MCP sunucusunu açar.
set -e
mkdir -p "${AISBRAIN_DURUM:-/durum}/home"
python3 -m kopru.kur
exec python3 -m kopru.sunucu

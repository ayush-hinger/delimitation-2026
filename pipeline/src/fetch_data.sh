#!/usr/bin/env bash
# Downloads the open inputs used by prepare_units.py into $1 (default /tmp/dl).
set -euo pipefail
D=${1:-/tmp/dl}; mkdir -p "$D"; cd "$D"
sparse() { git clone -q --depth 1 --filter=blob:none --no-checkout "https://github.com/$1.git" "$2"; (cd "$2" && git checkout HEAD -- "${@:3}"); }
sparse datta07/INDIAN-SHAPEFILES INDIAN-SHAPEFILES STATES/HARYANA
# Census PCA town/village/ward workbooks (catalog IDs 6260-6280 on censusindia.gov.in/nada) are
# committed under data/census_pca_tv/. The host censusindia.gov.in must be reachable to refetch.

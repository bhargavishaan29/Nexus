#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

if "$HOME/nexus-env/bin/python" -c 'import streamlit' 2>/dev/null; then
    PYTHON="$HOME/nexus-env/bin/python"
else
    PYTHON="$HOME/nexus-dashboard-env/bin/python"
fi

GATEWAY=$(ip -4 route show default | awk 'NR==1 {print $3}')

VM_IP=$(ip -4 route get "$GATEWAY" | \
    awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}')

echo "NEXUS Dashboard: http://$VM_IP:8502"

exec "$PYTHON" -m streamlit run copilot_dashboard.py \
    --server.address "$VM_IP" \
    --server.port 8502 \
    --server.headless true \
    --browser.gatherUsageStats false \
    --theme.base dark \
    --theme.primaryColor "#2DD4BF"

#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLUGIN_DEST="${HOME}/.gemini/config/plugins/omni-skills"

echo "Installing omni-skills Python package..."
python3 -m pip install --user -e "${REPO_ROOT}"

echo "Building local skills index..."
python3 -m omni_skills.cli index

echo "Installing Antigravity plugin to ${PLUGIN_DEST}..."
mkdir -p "${PLUGIN_DEST}"
cp -f "${REPO_ROOT}/plugin.json" "${PLUGIN_DEST}/"
cp -f "${REPO_ROOT}/mcp_config.json" "${PLUGIN_DEST}/"
cp -rf "${REPO_ROOT}/assets" "${PLUGIN_DEST}/"
cp -rf "${REPO_ROOT}/skills" "${PLUGIN_DEST}/"
cp -rf "${REPO_ROOT}/rules" "${PLUGIN_DEST}/"

echo "Done! Omni-Skills is installed and indexed."

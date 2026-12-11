$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PluginDest = Join-Path $env:USERPROFILE ".gemini\config\plugins\omni-skills"

Write-Host "Installing omni-skills Python package (editable)..."
python -m pip install --user -e $RepoRoot

Write-Host "Building local skills index..."
python -m omni_skills.cli index

Write-Host "Installing Antigravity plugin to $PluginDest..."
New-Item -ItemType Directory -Force -Path $PluginDest | Out-Null
Copy-Item -Force (Join-Path $RepoRoot "plugin.json") $PluginDest
Copy-Item -Force (Join-Path $RepoRoot "mcp_config.json") $PluginDest
Copy-Item -Recurse -Force (Join-Path $RepoRoot "assets") $PluginDest
Copy-Item -Recurse -Force (Join-Path $RepoRoot "skills") $PluginDest
Copy-Item -Recurse -Force (Join-Path $RepoRoot "rules") $PluginDest

Write-Host "Done! Omni-Skills is installed and indexed."

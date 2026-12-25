#!/bin/bash
# Gives one well-defined job to an NVIDIA-hosted model through the Codex command line (owner's free key, added by the network proxy).
# Tools/nv/run.sh <job> <folder> <read-only|workspace-write> <minutes>    prompt: $NV/<job>.txt, answer: $NV/<job>.out
NV=${NV:-/tmp/p992-nv}; mkdir -p "$NV/home"; cat > "$NV/home/config.toml" <<'C'
web_search = "disabled"
model = "nvidia/nemotron-3.5-super-vl-120b-a12b"
model_provider = "nvidia"
[model_providers.nvidia]
name = "NVIDIA"
base_url = "https://integrate.api.nvidia.com/v1"
wire_api = "responses"
env_key = "NVIDIA_API_KEY"
C
cd "$2" || exit 1
CODEX_HOME=$NV/home NVIDIA_API_KEY=proxy-injected timeout "$4m" codex exec --sandbox "$3" --output-last-message "$NV/$1.out" - < "$NV/$1.txt" > "$NV/$1.log" 2>&1
echo "$1 exit $? tokens $(grep -A1 'tokens used' "$NV/$1.log" | tail -1)"

#!/usr/bin/env bash
# Regenerate svga_pb2.py from svga.proto.
# Requires: pip install grpcio-tools
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m grpc_tools.protoc \
    -I svga_studio/core/proto \
    --python_out=svga_studio/core/proto \
    svga_studio/core/proto/svga.proto
echo "Generated svga_studio/core/proto/svga_pb2.py"

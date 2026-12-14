#!/bin/sh
# Use the installed FFmpeg, with an H.264-only fallback for this Mac's broken Homebrew linkage.
set -eu

engine_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
if [ "${1:-}" = audio ]; then
    shift
    exec python3 -B "$engine_dir/audio.py" "$@"
fi
ffmpeg_tool=${VIDEO_ENGINE_FFMPEG:-ffmpeg}
if status=$("$ffmpeg_tool" -version 2>&1); then
    exec python3 -B "$engine_dir/edit.py" "$@"
fi

case "$status" in
    *'Library not loaded: /opt/homebrew/opt/x265/lib/libx265.216.dylib'*)
        if [ "$ffmpeg_tool" != ffmpeg ] || [ "$(command -v ffmpeg)" != /opt/homebrew/bin/ffmpeg ]; then
            exec python3 -B "$engine_dir/edit.py" "$@"
        fi
        ;;
    *) exec python3 -B "$engine_dir/edit.py" "$@" ;;
esac

scratch=$(mktemp -d "${TMPDIR:-/tmp}/video-engine.XXXXXX")
shim="$scratch/libx265.216.dylib"
trap 'rm -f "$shim"; rmdir "$scratch"' EXIT

# The engine decodes HEVC with FFmpeg's native decoder and encodes only libx264.
# The missing optional encoder API declines every HEVC encoding request.
clang -x c -dynamiclib -Wl,-compatibility_version,216.0.0 -Wl,-current_version,216.0.0 \
    -Wl,-install_name,/opt/homebrew/opt/x265/lib/libx265.216.dylib -o "$shim" - <<'EOF'
const void *x265_api_get_216(int bit_depth) {
    (void)bit_depth;
    return 0;
}
EOF
DYLD_LIBRARY_PATH="$scratch${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}" python3 -B "$engine_dir/edit.py" "$@"

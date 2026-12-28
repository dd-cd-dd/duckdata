#!/usr/bin/env bash
# Build the notebook kernel's duckdb: duckdb-python 2.0.1 for Pyodide 314.0.8 with httpfs and
# ducklake linked in, so `import duckdb` in a notebook attaches the lake itself. Nobody publishes
# one: Pyodide ships duckdb 1.5.1, extensions.duckdb.org has no httpfs or ducklake for its platform
# (wasm_eh_pyodide), and 1.5.1 refuses the catalog 2.0.1 writes. The wheel lands in
# dist/duckdb-pyodide/, where apps/jupyterlite/jupyter_lite_config.json's PyodideLockAddon finds it.
# Everything else (toolchain, clones, build tree: about 3 GB) goes under DUCKDB_PYODIDE_WORK,
# default .cache/duckdb-pyodide. A cold run takes about 5 minutes on 16 cores; a rerun reuses the
# toolchain and the build tree. The DuckDB version must be the one the lake is written with.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
work=${DUCKDB_PYODIDE_WORK:-$repo/.cache/duckdb-pyodide}
mkdir -p "$work"
cd "$work"

# A tag can be moved; the commit it must name cannot. Extensions are pinned by duckdb-python's
# duckdb submodule (8d78114e: httpfs f71cfdb, ducklake 08089b16).
clone() { # url tag commit dir, then any extra git clone flags
  local url=$1 tag=$2 commit=$3 dir=$4
  [[ -d $dir ]] || git clone --quiet --depth 1 --branch "$tag" "${@:5}" "$url" "$dir"
  [[ $(git -C "$dir" rev-parse HEAD) == "$commit" ]] ||
    { echo "$dir: $tag is not $commit" >&2; exit 1; }
}

# pyodide-build brings the cross-compiling Python 3.14 and, with install-emscripten, the emsdk the
# Pyodide release was built with (Emscripten 5.0.3).
[[ -d venv ]] || uv venv --quiet --python 3.14 venv
# shellcheck disable=SC1091
source venv/bin/activate
uv pip install --quiet pyodide-build==0.39.4 wheel==0.48.0 cmake==4.5.1 ninja==1.13.2
export PYODIDE_XBUILDENV_PATH=$work/xbuildenv
[[ -d xbuildenv/314.0.8 ]] || pyodide xbuildenv install 314.0.8
[[ -d xbuildenv/314.0.8/emsdk ]] || pyodide xbuildenv install-emscripten
# shellcheck disable=SC1091
source xbuildenv/314.0.8/emsdk/emsdk_env.sh >/dev/null 2>&1

# ducklake does find_package(roaring CONFIG REQUIRED), which its own CI gets from vcpkg.
clone https://github.com/RoaringBitmap/CRoaring.git v4.3.1 \
  50416d31339a8dde0d6fd62ef57823541bdca225 CRoaring
[[ -d roaring-em ]] || {
  emcmake cmake -S CRoaring -B CRoaring/build-em -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DENABLE_ROARING_TESTS=OFF -DROARING_DISABLE_NATIVE=ON -DBUILD_SHARED_LIBS=OFF \
    "-DCMAKE_C_FLAGS=-fwasm-exceptions -fPIC" "-DCMAKE_CXX_FLAGS=-fwasm-exceptions -fPIC" \
    "-DCMAKE_INSTALL_PREFIX=$work/roaring-em" >/dev/null
  cmake --build CRoaring/build-em --target install >/dev/null
}

clone https://github.com/duckdb/duckdb-python.git v2.0.1 \
  de8eed775826e6c515af3656a6a88e00559a903b duckdb-python \
  --recurse-submodules --shallow-submodules
# The compiler flags below reach clang through pyodide-build's wrapper, which ninja does not track,
# so any change to this script or to the source changes starts from pristine sources and a fresh
# build tree; an unchanged rerun reuses both.
inputs=$(cat "$here/build.sh" "$here/http_client_xhr.inc" | sha256sum)
[[ $(cat duckdb-python/build/inputs 2>/dev/null) == "$inputs" ]] || {
  git -C duckdb-python checkout --quiet -- pyproject.toml
  git -C duckdb-python/external/duckdb checkout --quiet -- src/main/http/http_client_httplib.cpp
  rm -rf duckdb-python/build
}
# The two source changes, both idempotent. Under Emscripten httpfs has no HTTP client of its own
# (no curl, no OpenSSL) and wraps whatever the host registered as "WasmHTTPUtils"; DuckDB's
# built-in httplib client cannot open sockets there, so http_client_xhr.inc takes its place:
# synchronous XMLHttpRequest, which a dedicated Web Worker allows without cross-origin isolation.
httplib=duckdb-python/external/duckdb/src/main/http/http_client_httplib.cpp
grep -q ddb_xhr_send "$httplib" || {
  { echo '#ifdef __EMSCRIPTEN__'; cat "$here/http_client_xhr.inc"; echo '#else'; cat "$httplib"
    echo '#endif'; } >"$httplib.new"
  mv "$httplib.new" "$httplib"
}
# Fetching a timestamptz into Python needs zoneinfo's data, which Pyodide ships as the tzdata wheel.
grep -q '^dependencies = \["tzdata"\]$' duckdb-python/pyproject.toml ||
  sed -i 's/^requires-python = .*/&\ndependencies = ["tzdata"]/' duckdb-python/pyproject.toml

# --exports=pyinit, not whole_archive: icu's extension links libduckdb_zstd.a, which is also inside
# libduckdb_static.a, and whole_archive then fails on 20 duplicate duckdb_zstd symbols.
rm -rf dist
(
  cd duckdb-python
  export DUCKDB_CUSTOM_PLATFORM=wasm_eh_pyodide OVERRIDE_GIT_DESCRIBE=v2.0.1
  # pyodide-build's compiler wrapper appends its own flags, ending in -Oz, after CMake's -O3, then
  # these: they alone set the optimisation level, and for C++ only CXXFLAGS comes last. Hidden
  # visibility keeps the module from importing its own inline and template functions (wasm-ld
  # -shared imports every weak default-visibility definition, and Pyodide's loader binds each such
  # import to a JavaScript stub). Together they take compute from 8.4x duckdb-wasm's time to 1.0x.
  export CFLAGS="-fwasm-exceptions -O3 -fvisibility=hidden"
  export CXXFLAGS="-O3 -fvisibility=hidden -fvisibility-inlines-hidden"
  export LDFLAGS=-fwasm-exceptions
  export CMAKE_ARGS=-DDUCKDB_EXPLICIT_PLATFORM=wasm_eh_pyodide
  pyodide build --exports=pyinit --outdir "$work/dist" \
    -C 'cmake.define.BUILD_EXTENSIONS=core_functions;json;parquet;icu;httpfs;ducklake' \
    -C "cmake.define.roaring_DIR=$work/roaring-em/lib/cmake/roaring" -C wheel.py-api=
)
echo "$inputs" >duckdb-python/build/inputs

# pyodide-build names the wheel for the Pyodide ABI (pyemscripten_2026_0_wasm32), as Pyodide's own
# wheels are, but pyodide-lock 0.2.1 (the newest, and what the site build uses) only accepts the
# Emscripten version tag: retagged, the lock step takes it and Pyodide loads it.
rm -rf "$repo/dist/duckdb-pyodide"
mkdir -p "$repo/dist/duckdb-pyodide"
wheel tags --remove --platform-tag emscripten_5_0_3_wasm32 dist/duckdb-2.0.1-*.whl >/dev/null
mv dist/duckdb-2.0.1-cp314-cp314-emscripten_5_0_3_wasm32.whl "$repo/dist/duckdb-pyodide/"
# What the wheel was built from: `just deploy notebook` builds again when it is not this.
echo "$inputs" >"$repo/dist/duckdb-pyodide/inputs"
ls -l "$repo/dist/duckdb-pyodide"

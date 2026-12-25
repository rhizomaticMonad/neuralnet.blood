#!/usr/bin/env bash
# ==============================================================================
# Run `neuralnet.blood` natively on Google Colab (Linux x86_64) in 1 command!
#
# Installs the official SHA-256 verified Blood v0.0.21 toolchain + std-store
# into $HOME/.local/blood, verifies all unit/gradcheck tests, and runs the
# 2026 6-Way Fair SOTA Championship natively in Blood!
# ==============================================================================
set -euo pipefail

BLOOD_VER="0.0.21"
BLOOD_DIR="$HOME/.local/blood"

if [ ! -x "$BLOOD_DIR/blood" ]; then
  echo "[1/3] Installing verified Blood v${BLOOD_VER} (Linux x86_64)..."
  mkdir -p "$HOME/.local"
  tmp="$(mktemp -d "$HOME/.local/blood.XXXXXX")"
  trap 'rm -rf "$tmp"' EXIT

  archive="blood-${BLOOD_VER}-linux-x86_64.tar.gz"
  base="https://github.com/anomalyco/blood/releases/download/v${BLOOD_VER}"
  curl -fsSL "${base}/${archive}" -o "${tmp}/${archive}"
  curl -fsSL "${base}/SHA256SUMS.txt" -o "${tmp}/SHA256SUMS.txt"

  (
    cd "$tmp"
    grep "  ${archive}\$" SHA256SUMS.txt > archive.sha256
    sha256sum -c archive.sha256
  )

  mkdir -p "${tmp}/install"
  tar -xzf "${tmp}/${archive}" -C "${tmp}/install"
  mv "${tmp}/install" "$BLOOD_DIR"
else
  echo "[1/3] Blood already installed at ${BLOOD_DIR}/blood"
fi

export PATH="${BLOOD_DIR}:$PATH"
blood --version

echo "[2/3] Running all Blood unit tests, gradchecks, and lint..."
blood test --release
blood check
blood lint

STEPS="${1:-600}"
echo "[3/3] Running native Blood 2026 Championship (${STEPS} steps x batch=8)..."
blood run --release -- bench "${STEPS}"

#!/usr/bin/env bash
set -euo pipefail

# Idempotent deployment script for Ubuntu/Debian VPS using Docker Compose + Caddy HTTPS.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

SUDO=""
if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
  if command -v sudo >/dev/null 2>&1; then
    SUDO="sudo"
  else
    echo "Error: run as root or install sudo." >&2
    exit 1
  fi
fi

install_docker_ubuntu_debian() {
  echo "Installing Docker Engine and Docker Compose plugin..."
  ${SUDO} apt-get update -y
  ${SUDO} apt-get install -y ca-certificates curl gnupg
  ${SUDO} install -m 0755 -d /etc/apt/keyrings

  . /etc/os-release
  local distro="${ID:-ubuntu}"
  if [[ "${distro}" != "ubuntu" && "${distro}" != "debian" ]]; then
    echo "Error: automatic install supports Ubuntu/Debian only (detected: ${distro})." >&2
    exit 1
  fi

  local keyring="/etc/apt/keyrings/docker.asc"
  if [[ ! -f "${keyring}" ]]; then
    curl -fsSL "https://download.docker.com/linux/${distro}/gpg" | ${SUDO} tee "${keyring}" >/dev/null
    ${SUDO} chmod a+r "${keyring}"
  fi

  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=${keyring}] https://download.docker.com/linux/${distro} ${VERSION_CODENAME} stable" | \
    ${SUDO} tee /etc/apt/sources.list.d/docker.list >/dev/null

  ${SUDO} apt-get update -y
  ${SUDO} apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  ${SUDO} systemctl enable --now docker
}

if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  install_docker_ubuntu_debian
fi

if [[ ! -f ".env" ]]; then
  cp .env.example .env
  echo "Created .env from .env.example."
  echo "Please edit .env and set APP_DOMAIN=your-domain.example, then re-run ./infra/deploy_vps.sh"
  exit 1
fi

set -a
# shellcheck disable=SC1091
source ".env"
set +a

if [[ -z "${APP_DOMAIN:-}" ]]; then
  echo "Error: APP_DOMAIN is empty in .env. Set APP_DOMAIN=your-domain.example." >&2
  exit 1
fi

if [[ "${APP_DOMAIN}" == "localhost" ]]; then
  echo "Warning: APP_DOMAIN=localhost — Caddy will issue a local self-signed certificate instead of Let's Encrypt."
fi

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  if git rev-parse --abbrev-ref --symbolic-full-name '@{u}' >/dev/null 2>&1; then
    echo "Pulling latest changes from git upstream..."
    git pull --ff-only
  else
    echo "Note: no git upstream branch configured; skipping git pull."
  fi
fi

echo "Building and starting production stack (Caddy HTTPS on ports 80/443)..."
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build --remove-orphans

echo ""
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
echo ""
echo "Deployment complete. Application URL: https://${APP_DOMAIN}"

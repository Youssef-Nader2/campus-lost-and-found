#!/bin/bash
# Proposed AL2023 EC2 user data. No passwords, tokens or application code.
set -euo pipefail
exec > >(tee -a /var/log/campus-phase03-bootstrap.log) 2>&1
echo 'Campus Phase 03 bootstrap starting'
dnf install -y docker
systemctl enable --now docker
systemctl is-active --quiet docker
docker --version
echo 'Campus Phase 03 bootstrap completed'

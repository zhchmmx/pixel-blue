#!/bin/bash
set -euo pipefail
podman run --rm --network=none --pull=never --entrypoint /bin/bash \
  -v "$PWD/tests:/tests:ro" "$1" -ec '
  systemctl --root=/ is-enabled pixel-blue-migrate.timer
  test -f /usr/lib/systemd/system/pixel-blue-migrate.service
  grep -q ghcr.io/zhoneworks/pixel-blue /etc/containers/policy.json
  grep -q ghcr.io/zhoneworks/pixel-blue /etc/containers/registries.d/pixel-blue.yaml
  sed "s|root = Path(__file__).*|root = Path(\x22/\x22)|;s|system_files/usr/|usr/|" /tests/test_bootc_migration.py >/tmp/test.py
  python3 /tmp/test.py
  bootc switch --help | grep -- --enforce-container-sigpolicy
'

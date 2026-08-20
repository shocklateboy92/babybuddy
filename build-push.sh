#!/bin/sh
# build-push.sh — build Baby Buddy from this checkout and push to the homelab
# registry. Run from the `homelab` branch. See Containerfile for bump steps.
#
#   ./build-push.sh            # build + push registry.apps.lasath.com/babybuddy:source-<sha>
#   REGISTRY=... ./build-push.sh
#
# The registry is LAN-only and unauthenticated, so no login is needed.
# Prints the pushed digest to pin in homelab-babybuddy.container.
#
# --cgroup-manager=cgroupfs: rootless podman on a box without cgroup
# delegation can't create a systemd scope for the build container
# ("requires interactive authentication"); cgroupfs sidesteps that.

set -eu

cd "$(dirname "$0")"

REGISTRY=${REGISTRY:-registry.apps.lasath.com}
SHA=$(git rev-parse --short=7 HEAD)
IMAGE="$REGISTRY/babybuddy:source-$SHA"

# Guard against the Containerfile's explicit COPY list drifting behind the
# branch: every runtime file this branch changes must be copied into the image,
# or the build silently ships half a feature (e.g. a template tag's new data
# with the old template still rendering it). Tests and docs are not runtime.
BASE=${BASE:-master}
missing=$(git diff --name-only "$BASE...HEAD" \
    | grep -E '\.(py|html)$' \
    | grep -vE '(^|/)tests?/|(^|/)tests_|^docs/' \
    | while read -r f; do grep -qF "$f" Containerfile || echo "  $f"; done)
if [ -n "$missing" ]; then
    echo "error: changed runtime files missing from Containerfile COPY list:" >&2
    echo "$missing" >&2
    exit 1
fi

echo ">>> building $IMAGE (from $(git rev-parse HEAD))"
podman build --cgroup-manager=cgroupfs --tag "$IMAGE" --file Containerfile .

echo ">>> pushing $IMAGE"
podman push "$IMAGE"

echo
echo ">>> pushed. Pin this in homelab-babybuddy.container:"
# The registry's stored manifest digest is authoritative — podman's local
# RepoDigests can differ if the registry re-stores the manifest. Read it
# back from the registry (docker-content-digest header).
digest=$(curl -fsSI \
    -H "Accept: application/vnd.oci.image.manifest.v1+json" \
    -H "Accept: application/vnd.docker.distribution.manifest.v2+json" \
    "https://$REGISTRY/v2/babybuddy/manifests/source-$SHA" \
    | tr -d '\r' | awk -F': ' 'tolower($1)=="docker-content-digest"{print $2}')
echo "$IMAGE@$digest"

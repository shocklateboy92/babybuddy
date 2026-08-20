# Containerfile — homelab build of Baby Buddy.
#
# Overlays this checkout's patched files onto the LinuxServer.io image rather
# than building from source, so s6 init, PUID/PGID and the /config layout (and
# therefore /srv/babybuddy persistence and the backup/restore hooks) stay
# exactly as upstream ships them.
#
# Only runtime files are copied; tests and docs are deliberately omitted.
#
# Bumping the base image:
#   1. Check the new tag's copies of the files below are unmodified by LSIO:
#        podman create <image>; podman cp <cid>:/app/www/public/<file> ...
#        diff against the matching upstream tag.
#   2. Rebase the `homelab` branch onto that upstream tag.
#   3. Update the FROM pin here, then ./build-push.sh.
FROM lscr.io/linuxserver/babybuddy:v2.10.0-ls246@sha256:6ec73b5319300e48fc9389e04f1a71b5f746821f71e1935eec6356a9ddd6e335

COPY babybuddy/backends.py \
     /app/www/public/babybuddy/backends.py
COPY babybuddy/middleware.py \
     /app/www/public/babybuddy/middleware.py
COPY babybuddy/settings/base.py \
     /app/www/public/babybuddy/settings/base.py
COPY dashboard/templatetags/cards.py \
     /app/www/public/dashboard/templatetags/cards.py
COPY dashboard/templates/cards/feeding_amounts_day.html \
     /app/www/public/dashboard/templates/cards/feeding_amounts_day.html
COPY dashboard/templates/dashboard/child.html \
     /app/www/public/dashboard/templates/dashboard/child.html

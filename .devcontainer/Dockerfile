FROM mcr.microsoft.com/devcontainers/python:1-3.12-bookworm@sha256:7876580dc67fd460fd962f004cbeb480027e9bbc0657096f1087db11f9eaff39

# The Docker feature refreshes all apt sources. This Python project doesn't
# use the bundled Yarn repository, whose stale key breaks that refresh.
RUN set -eu; for source in /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources; do \
    if [ -f "$source" ] && grep -q 'dl.yarnpkg.com' "$source"; then \
        mv "$source" "$source.disabled"; \
    fi; \
    done

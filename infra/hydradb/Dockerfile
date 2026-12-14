# Build context is the repository root. HydraDB for Fly: the stock image plus an entrypoint that fixes volume ownership and writes the token file.
FROM ghcr.io/hydra-db/hydradb:0.5.0
COPY --chmod=0755 infra/hydradb/entrypoint.sh /usr/local/bin/corroborate-entrypoint
# Starts as root only to chown the volume; the entrypoint drops to uid 10001 before exec.
USER root
ENTRYPOINT ["/usr/local/bin/corroborate-entrypoint"]

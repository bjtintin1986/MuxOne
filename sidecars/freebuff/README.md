# Freebuff sidecar

This sidecar exposes the currently logged-in Freebuff Desktop account as an
OpenAI-compatible endpoint on `http://127.0.0.1:18081/v1`.

## One-time setup

1. Keep Freebuff Desktop installed and logged in.
2. From this folder run:
   `node setup-freebuff-token.mjs`
   The helper decrypts the current Freebuff session token with Windows DPAPI
   and writes `freebuff-token.txt` locally. The token never leaves this folder.
3. Start the sidecar:
   `start-freebuff-sidecar.cmd`

MuxOne also starts this sidecar automatically on startup when
`freebuff-token.txt` exists.

The sidecar exposes the six open zero-Freebucks Freebuff catalog models:
`beam-1.0`, `flint-1.1`, `nemotron-3.5-lightning`, `glyph-cluster`,
`solar-mini-4.5`, and `solar-pro-4`. The model handles are resolved live from
the Freebuff catalog at startup.

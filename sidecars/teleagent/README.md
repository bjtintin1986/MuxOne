# TeleAgent sidecar

`teleagent-shim.exe` exposes the locally logged-in TeleAgent desktop account
on `http://127.0.0.1:8788/v1`.

Run `setup-teleagent-sidecar.ps1` once (the start script does this
automatically) to create the local token key, then launch
`start-teleagent-sidecar.cmd`. MuxOne starts the sidecar automatically when
the key file is present.

The binary is built from the MIT-licensed
[liao96312/teleagent-proxy](https://github.com/liao96312/teleagent-proxy)
implementation; see `LICENSE` in this folder.

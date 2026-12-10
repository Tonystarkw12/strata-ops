# strata-ops

Local operations helpers for [Strata](https://github.com/Niko1221/Strata) with Qwen4-35B-A3B:

- lazy loading with idle unload (`smart` / `hold`);
- a pre-load GPU guard that keeps Strata asleep when all four GPUs are heavily occupied;
- a Magpie provider and ordered fallback setup (`qwen4:35b` → `step-5`);
- systemd user-service templates.

The repository contains scripts and examples only. It does **not** contain API keys, model weights, or a working machine-specific run configuration.

## Requirements

- Linux with Bash, Python 3, `curl`, `jq`, `nvidia-smi`, and systemd user services;
- an installed Strata 0.2.28 checkout or Terminal with the Qwen4 model and `strata-q4-lite` engine;
- [Magpie](https://usemagpie.ai) for the routing integration;
- four NVIDIA GPUs for the default guard threshold (configurable).

## GPU guard

`bin/strata-gpu-guard` is a `before_load` hook. It exits non-zero when at least four GPUs are at least 90% VRAM-full. With Strata's `before_load_strict=true`, a lazy-load request then receives HTTP 503 and the model remains asleep, allowing Magpie to fall back.

```bash
STRATA_GPU_GUARD_MIN_PERCENT=90 STRATA_GPU_GUARD_MIN_GPUS=4 \
  ./bin/strata-gpu-guard
```

Set `STRATA_GPU_GUARD_QUERY` to another `nvidia-smi`-compatible executable if needed. Tests use fake CSV output and never touch GPUs:

```bash
python3 -I tests/test_gpu_guard.py
```

## Generate a private run configuration

Place the official model files under:

```text
<data-dir>/models/qwen4-35b-a3b/
  Qwen4-35B-A3B-Compact.strata
  Qwen4-35B-A3B-PLE-Q4.gguf
  Qwen4-35B-A3B-MTP.strata
```

Prepare the tokenizer through Strata's Qwen4 setup first. Then run:

```bash
STRATA_API_KEY="$(strata key)" \
  ./scripts/configure-strata.py \
    --strata-dir "$HOME/Strata" \
    --data-dir /path/to/Strata-data \
    --guard "$PWD/bin/strata-gpu-guard" \
    --idle-seconds 1800
```

The generator validates required files, writes a mode-0600 configuration, adds the `qwen4:35b` alias, and enables MTP. It reads MTP key names from the installed Strata Control. If no key exists, it generates one; store it in `STRATA_API_KEY` or Strata's private environment file.

## CLI and systemd

Install the CLI and guard:

```bash
install -m 755 bin/strata "$HOME/.local/bin/strata"
install -m 755 bin/strata-gpu-guard "$HOME/.local/bin/strata-gpu-guard"
./scripts/install-systemd.sh
systemctl --user daemon-reload
systemctl --user enable --now strata.service
```

Use:

```bash
strata status
strata smart 1800   # first request loads; unload after 30 idle minutes
strata hold         # keep loaded
strata unload       # unload now
strata load         # load now (still subject to the GPU guard)
strata logs 80
strata key          # read the key; do not paste it into tickets or logs
```

The service listens on `0.0.0.0:8090`; supply the key in the WebUI under **About → Settings → API key**, or as `Authorization: Bearer ...` for API calls. Keep it on a trusted network or put it behind an authenticated reverse proxy.

## Magpie integration

With Strata running and a key available:

```bash
STRATA_API_KEY="$(strata key)" ./scripts/setup-magpie.sh
```

The script:

1. adds or updates provider `strata` at `http://127.0.0.1:8090/v1`;
2. exposes only `strata/qwen4:35b`;
3. sets the advertised context to 32768;
4. puts Strata first in `group/never-stuck`, followed by the existing members in their current order.

Keep `stepthesis/step-5` as the second member for fallback. Routing should remain `order` with `stays=session`. A 503 from the guard causes immediate fallback; Magpie may rest the Strata provider briefly before retrying it.

## Verification

1. Run `python3 -I tests/test_gpu_guard.py`.
2. Stop Strata's model with `strata unload`; confirm `loaded=false` in `/health`.
3. Send a chat request through `strata/qwen4:35b`; confirm it wakes and answers.
4. Simulate full GPUs with the test fixture approach, restart Strata, and confirm a direct request returns 503 while `/health` remains `loaded=false`.
5. Send a request to `group/never-stuck`; inspect Magpie's route and confirm `stepthesis/step-5` answers.
6. Restore the real guard, restart Strata, and confirm idle requests route to `strata/qwen4:35b` again.

## Safety notes

- Never commit `.strata-cli.env`, `.strata-systemd.env`, generated `strata-*.json`, or logs.
- Never weaken signature or SHA-256 verification when downloading engines or model files.
- The guard is a VRAM-occupancy check, not a process-name check. Tune the threshold if your training workload uses less VRAM but still needs exclusive GPU access.

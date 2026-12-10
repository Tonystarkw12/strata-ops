#!/usr/bin/env python3 -I
"""Create or update a private Strata Qwen4 run configuration."""
import argparse
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile


def write_private(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".strata-config-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as handle:
            json.dump(data, handle, indent=1)
            handle.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strata-dir", type=Path, default=Path.home() / "Strata")
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--gpu", type=int, default=0)
    parser.add_argument("--idle-seconds", type=int, default=1800)
    parser.add_argument("--model-alias", default="qwen4:35b")
    parser.add_argument("--guard", type=Path, default=None)
    parser.add_argument("--api-key-env", default="STRATA_API_KEY")
    args = parser.parse_args()

    strata_dir = args.strata_dir.expanduser().resolve()
    data_dir = (args.data_dir or strata_dir.parent / "Strata-data").expanduser().resolve()
    guard = (args.guard or Path(__file__).resolve().parents[1] / "bin" / "strata-gpu-guard").expanduser().resolve()
    models = data_dir / "models" / "qwen4-35b-a3b"
    tokenizer = data_dir / "packs" / "qwen4-35b-a3b-compact" / "tokenizer"
    required = [
        models / "Qwen4-35B-A3B-Compact.strata",
        models / "Qwen4-35B-A3B-PLE-Q4.gguf",
        models / "Qwen4-35B-A3B-MTP.strata",
        tokenizer / "vocab.json",
        tokenizer / "merges.txt",
        tokenizer / "tokenizer.json",
        guard,
        strata_dir / "terminal" / ".venv" / "bin" / "python",
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        parser.error("missing required files:\n  " + "\n  ".join(missing))

    key = os.environ.get(args.api_key_env, "").strip()
    if not key:
        env_file = strata_dir / ".strata-cli.env"
        if env_file.is_file():
            for line in env_file.read_text().splitlines():
                if line.startswith("API_KEY="):
                    key = line.split("=", 1)[1].strip()
                    break
    if not key:
        key = secrets.token_hex(16)

    config_path = strata_dir / "strata-qwen4-35b-a3b-compact.json"
    cfg = json.loads(config_path.read_text()) if config_path.is_file() else {}
    cfg.update({
        "exe": "component:strata-q4-lite/strata-q4-lite",
        "args": [
            "--model", str(models / "Qwen4-35B-A3B-Compact.strata"),
            "--ple-gguf", str(models / "Qwen4-35B-A3B-PLE-Q4.gguf"),
            "--max-ctx", "32768",
        ],
        "cwd": str(strata_dir / "terminal"),
        "tokenizer": str(tokenizer),
        "model_name": "qwen4-35b-a3b-compact",
        "arch": "qwen4exp_q4_lite",
        "log": str(strata_dir / "strata-qwen4-35b-a3b-compact.log"),
        "lib_dirs": [],
        "port": args.port,
        "host": "0.0.0.0",
        "api_key": key,
        "gpu": args.gpu,
        "gpus_asked": True,
        "aliases": [args.model_alias],
        "lazy_load": True,
        "idle_unload_s": args.idle_seconds,
        "open_browser": False,
        "before_load": str(guard),
        "before_load_strict": True,
        "before_load_ignore_failure": False,
        "before_load_timeout_s": 15,
    })
    # These key names belong to Strata's Qwen4 dialect; load them from the
    # installed Control rather than duplicating private spellings in this repo.
    sys.path.insert(0, str(strata_dir / "terminal"))
    from strata_control import qwen4_family
    cfg[qwen4_family.MTP_CONFIG_KEY] = str(models / "Qwen4-35B-A3B-MTP.strata")
    cfg[qwen4_family.MTP_MODE_KEY] = "on"
    cfg["drafting"] = "auto"
    cfg["mtp"] = True
    write_private(config_path, cfg)
    print(f"Wrote {config_path}")
    print(f"Model alias: {args.model_alias}; idle unload: {args.idle_seconds}s")
    print("API key: " + ("from environment" if os.environ.get(args.api_key_env) else "existing key or newly generated"))


if __name__ == "__main__":
    main()

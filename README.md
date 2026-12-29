# Aster Forge

A private, local-first model customization workspace by CastelMei. This standalone development baseline is complementary to Aster AI and its mobile Forge feature. It runs as a small local web application on a desktop or GPU computer; the training worker uses the same job schema as the Aster mobile development preview.

## Quick start (no dependencies or GPU required)

Python 3.11+:

```sh
python -m forge.server
```

Open **http://127.0.0.1:8765**. Create a private AI, save its identity, add knowledge, teach examples and export a training job. The UI is responsive, but the loopback server runs on the computer on which you started it. It is not a publicly hosted service or an Android APK.

Optional encrypted workspace: install `requirements-vault.txt` and run `python -m forge.server --data .forge-data-encrypted --encrypted`. Enter a strong passphrase each time; do not forget it. See [Model Evolution](docs/evolution.md).

The local profile database is stored in `.forge-data/forge.sqlite`. To discover exported models, place your own .gguf, .safetensors, .litertlm or .task files in `models/` and refresh the model library. Forge reports file type, size and GGUF magic; it does not reconstruct a trainable checkpoint from a quantized file. Large file downloads can consume significant browser memory. Use direct filesystem copy for multi-gigabyte files.

## Features

- Named private AI profiles, model passport and license/source metadata.
- Local searchable knowledge; approved reusable skill templates.
- Teaching examples, deduplication across training/evaluation sets, JSONL import/export.
- Portable unencrypted private AI ZIP with manifest, datasets, knowledge and skills. Does not bundle licensed base weights, credentials, or trained adapters.
- Local OpenAI-compatible inference lab with retrieval context; use a running Ollama/llama.cpp-compatible endpoint. Profile selection does not automatically switch/download a model.
- QLoRA training job validation, export, baseline and adapted evaluation loss; authenticated GPU queue and status. No automatic GPU provisioning or training on HTTP receipt.
- Evaluation report inspection and candidate adapter generation on the GPU computer.

## Real GPU training

Read [GPU training and Aster interoperability](docs/training.md). The training backend is an experimental text causal-model trainer. Individual Gemma/Qwen checkpoints and quantization support must be validated on the target GPU. Never treat a model's validation loss as proof of overall quality.

## Model Evolution v0.2

Guided bounded hyperparameters, explicit worker approval, live progress, candidate adapter package, held-out side-by-side local comparison, immutable profile snapshots, explicit restore and optional encrypted profile records. GPU training and CPU merge remain hardware-dependent; see [Model Evolution](docs/evolution.md).

## Development checks

```sh
python -m pip install -r requirements-vault.txt
python -m unittest discover -s tests -v
python -m compileall -q forge
node --check web/app.js
```

The web server and queue are single-owner preview implementations, not a multi-tenant SaaS. No sensitive client data should be added before evaluating privacy/security needs. Source code is separated from model weights, datasets, credentials and local artifacts; keep these out of Git.

## Integration

Aster AI remains your mobile inference client; Aster Forge supplies profiles, datasets and compatible GPU job files. Import/export a profile JSON using the existing mobile Forge conventions; verify supported fields before transferring. Aster Studio, Synapse AI and instApped are optional downstream products, not dependencies. The standalone Forge lab uses local OpenAI-compatible inference; Synapse v0.2's /v1/chat endpoint is not directly compatible. Aster Studio's website builder stays in the Aster AI project. No hosting or model-training service is connected automatically.

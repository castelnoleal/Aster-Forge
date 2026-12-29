# Model Evolution v0.2

## Guided training
In GPU Training, select bounded maximum steps, sequence length, LoRA rank and learning rate. Export and validate the job, or confirm submission to your worker. Existing v0.1 jobs without settings retain defaults. These are not VRAM fit guarantees. Only run text causal checkpoints supported by the installed Transformers/PEFT stack. Review the model license and training/evaluation dataset rights. Run the worker on your own GPU and approve the job explicitly as before. The trainer emits actual phase, global step, training loss when logged, and allocated/reserved CUDA bytes; the monitor polls the authenticated worker. These are process memory metrics, not total device utilization. No charge or GPU rental is triggered by submission.

The worker fingerprints the approved JSON and stores a candidate ZIP only after successful training. It contains adapter configuration, safetensors weights, tokenizer files, evaluation report and a SHA-256 file manifest. The manifest detects corruption but is not a digital signature; verify worker identity. No training dataset or original model weights are bundled. Download the report and ZIP using the authenticated worker controls. Multi-gigabyte browser downloads may require substantial RAM; copy files directly on the GPU computer instead.

## Comparison and versions
Model Lab compares up to five held-out prompts against two already-running, loopback OpenAI-compatible endpoints. Both use the same retrieval context. Review response text, exact match and observed latency. Exact match is deliberately narrow; it is not a universal intelligence score. Export the results for your own review. A training report compares baseline and adapted validation loss, not task correctness. No automatic promotion occurs.

Evolution & Versions creates immutable snapshots of the saved profile and optional matching evaluation report summary. Explicit restore replaces profile identity, settings, documents, examples and skills, retaining job history. Current configuration is snapshotted first. A restore does **not** switch an inference server, load adapter weights, or redeploy a website. A profile edit clears the active snapshot marker. Users can inspect history and restore again. Report metadata matching is not cryptographic proof that a report came from a particular GPU; keep the source artifact and verify it independently.

## Encrypted vault
Install `requirements-vault.txt`, then start:

```sh
python -m pip install -r requirements-vault.txt
python -m forge.server --data .forge-data-encrypted --encrypted
```

Enter a strong passphrase on the local terminal. The key is derived using scrypt with a random salt; Fernet authenticates/encrypts profile and revision payloads. A wrong passphrase or opening without encryption is rejected. No key is stored in SQLite. Record IDs and the active version pointer are not encrypted. The server unlocks records in memory for the local session. This does not encrypt downloaded model files, GPU job directories, browser memory or exported JSON/ZIP files. Keep them on encrypted storage and control access. There is no password recovery. Existing plaintext databases cannot be converted in place: export approved profiles, start a fresh encrypted workspace, import, securely manage old exports and plaintext storage. Prior revision history is not imported through the profile exporter.

## Merge and conversion
After reviewing a candidate ZIP, extract it safely to a new directory. Validate metadata:
```sh
python -m forge.merge extracted-candidate --output outputs/merged --validate-only
```
When rights, CPU memory and disk capacity are approved:
```sh
python -m forge.merge extracted-candidate --output outputs/merged --approved
```
This downloads pinned safe base weights if absent, merges the LoRA adapter in float32 on CPU, and saves a candidate safetensors checkpoint plus provenance. Large models can require many tens of GB of RAM; use appropriate hardware and verify the exact checkpoint. Convert/quantize to GGUF separately using a trusted llama.cpp release with support for that architecture; test inference in Aster before distribution. No GPU run, merge, conversion or live model benchmark is part of the automated tests.

## White-label readiness
Profile export remains a portable private AI package with identity, source metadata and datasets. It is not an automatically hosted, branded application. Aster/app builders may consume that profile through an explicit import; custom app branding, signed distribution and secure tenant hosting remain future work.

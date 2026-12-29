# GPU worker and model lifecycle

1. Export your downloaded inference model through Aster or use the model folder in Forge to inspect its metadata. Verify the original publisher, license and exact trainable repository/revision. GGUF isn't a substitute for the original training checkpoint.
2. Create owned or licensed teaching examples. Reserve distinct evaluation prompts. Avoid customer secrets and personal records. Export the job from Forge and inspect the JSON.
3. On a user-owned CUDA computer, create a virtual environment and install `forge/requirements.txt` with a PyTorch build compatible with that GPU. The server itself has no ML dependencies. Install only on a trusted machine. Runtime compatibility must be tested separately.
4. Validate the job without training:
   `python -m forge.train forge-job.json --output outputs/run-001 --validate-only`
5. After explicit approval of costs, rights and model compatibility, train:
   `python -m forge.train forge-job.json --output outputs/run-001 --approved --max-steps 50`
   The trainer downloads the pinned checkpoint (unless cached), uses 4-bit QLoRA, masks user tokens, computes baseline/adapter held-out loss, and saves adapter and tokenizer files plus evaluation.json. The source license may require specific attribution, notices or other conditions.
6. Review held-out quality, regressions, latency, privacy and safety before promoting a candidate. This version does not automatically promote or serve the adapter. Import evaluation.json in the lab to inspect loss. Export the trained adapter folder from the GPU host using a trusted file transfer.
7. To use the derivative in Aster mobile, merge against the matching checkpoint with PEFT, convert and quantize using a llama.cpp version supporting its architecture, then import the resulting GGUF through Aster. No conversion is automatically attempted or guaranteed by this baseline.

## Remote queue

Run on the GPU host:

```sh
# Set FORGE_WORKER_TOKEN securely in your shell; use at least 32 random characters.
python -m forge.worker --directory private-jobs
```

The worker binds to 127.0.0.1:8877. For remote access, put it behind your own authenticated HTTPS reverse proxy with body/time limits and access restrictions. Do not expose plain HTTP remotely. In Forge configure the root worker URL and token, test, then explicitly approve queue submission. The worker stores a job ID and returns its status. It does not launch GPU jobs from remote requests.

On the GPU host, review the saved job, then run:

```sh
python -m forge.worker --directory private-jobs --run JOB_ID --approved
```

Read the training log and candidate adapter/report in the job output directory. Queued/running/failed/candidate_ready status is queryable. The Evolution version exposes progress, report and candidate adapter ZIP retrieval. No distributed queue, cancellation or resume yet.

## Commercial considerations

The customer owns their profile data, not automatically the original model copyright. Verify exact model licensing and dataset rights, record source/revision/attribution, provide required notices, and obtain explicit permission before sharing or training on private data. Optional passphrase protection encrypts profile and revision payloads in a new local store; job metadata, model files and exported ZIPs are not separately encrypted. Local service validates Host/Origin and CSRF and binds to loopback. Production commercialization needs encryption, authentication, tenancy, signed artifacts, backups, quota controls, model evaluation gates and security review. No API keys are persisted in Forge profiles.

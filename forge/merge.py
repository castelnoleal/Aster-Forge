"""Explicit text-model adapter merge on a trusted high-memory host.
No GPU/cloud provisioning. GGUF conversion is a separate runtime-specific operation.
"""
import argparse
import json
import pathlib
import re
from .evolution import report_summary

def inspect_candidate(directory):
    directory=pathlib.Path(directory).resolve()
    report=json.loads((directory/"evaluation.json").read_text())
    checkpoint=report.get("checkpoint",""); revision=report.get("revision","")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*",checkpoint) or not re.fullmatch("[a-fA-F0-9]{40}",revision):
        raise ValueError("Invalid or unpinned checkpoint")
    report_summary(report,checkpoint,revision)
    adapter=directory/"adapter"
    configuration=json.loads((adapter/"adapter_config.json").read_text())
    if configuration.get("base_model_name_or_path")!=checkpoint or configuration.get("peft_type")!="LORA":
        raise ValueError("Adapter base mismatch or unsupported adapter type")
    weights=adapter/"adapter_model.safetensors"
    if not weights.is_file() or weights.is_symlink(): raise ValueError("Safe adapter weights missing")
    if (adapter/"adapter_model.bin").exists(): raise ValueError("Refusing pickle adapter weights")
    return checkpoint,revision,adapter

def main():
    p=argparse.ArgumentParser()
    p.add_argument("candidate",type=pathlib.Path,help="Extracted candidate directory containing evaluation.json and adapter/")
    p.add_argument("--output",type=pathlib.Path,required=True)
    p.add_argument("--validate-only",action="store_true")
    p.add_argument("--approved",action="store_true",help="Confirm base model rights and download, disk and memory costs")
    args=p.parse_args()
    checkpoint,revision,adapter=inspect_candidate(args.candidate)
    if args.validate_only:
        print("Candidate metadata validated; no weights loaded.")
        return
    if not args.approved or args.output.exists():p.error("Explicit approval and a new output directory are required")
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import PeftModel
    base=AutoModelForCausalLM.from_pretrained(checkpoint,revision=revision,trust_remote_code=False,
        use_safetensors=True,torch_dtype=torch.float32,device_map={"":"cpu"})
    merged=PeftModel.from_pretrained(base,str(adapter),is_trainable=False).merge_and_unload(safe_merge=True)
    args.output.mkdir(parents=True)
    merged.save_pretrained(args.output,safe_serialization=True)
    AutoTokenizer.from_pretrained(checkpoint,revision=revision,trust_remote_code=False).save_pretrained(args.output)
    (args.output/"FORGE-PROVENANCE.json").write_text(json.dumps({"checkpoint":checkpoint,"revision":revision,
        "note":"Merged candidate, requires independent review and compatible quantization before release."},indent=2))
if __name__=="__main__":main()

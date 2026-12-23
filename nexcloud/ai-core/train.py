"""Train or resume NEX AI from random initialization using its fixed BPE tokenizer."""
import argparse, json, random
from pathlib import Path
import torch
from model import ModelConfig, NEXLanguageModel
from tokenizer import NEXTokenizer

def batch(data, size, width, device):
    starts = torch.randint(len(data)-width-1, (size,))
    x = torch.stack([data[i:i+width] for i in starts])
    y = torch.stack([data[i+1:i+width+1] for i in starts])
    return x.to(device), y.to(device)

@torch.no_grad()
def evaluate(model, train, valid, args, device):
    model.eval(); result = {}
    for name, data in (("train", train), ("validation", valid)):
        losses = []
        for _ in range(8):
            x, y = batch(data, args.batch_size, model.config.block_size, device)
            _, loss = model(x, y); losses.append(float(loss))
        result[name] = sum(losses)/len(losses)
    model.train(); return result

def main():
    p = argparse.ArgumentParser(description="Train or continue the original NEX AI model")
    p.add_argument("--data", required=True, help="UTF-8 text corpus")
    p.add_argument("--tokenizer", required=True, help="Fixed BPE tokenizer JSON")
    p.add_argument("--out", default="checkpoints/nex-ai-0.2.pt")
    p.add_argument("--resume", action="store_true", help="Continue from --out if it exists")
    p.add_argument("--steps", type=int, default=500, help="Additional optimizer steps")
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--eval-interval", type=int, default=100)
    p.add_argument("--save-interval", type=int, default=100, help="Save resumable checkpoints every N optimizer steps")
    p.add_argument("--seed", type=int, default=24)
    p.add_argument("--device", choices=("auto","cpu","cuda","mps"), default="auto")
    a = p.parse_args()
    if min(a.steps, a.batch_size, a.eval_interval, a.save_interval) < 1: p.error("training counts must be positive")
    random.seed(a.seed); torch.manual_seed(a.seed)
    device = a.device
    if device == "auto": device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    if device == "cuda" and not torch.cuda.is_available(): p.error("CUDA is unavailable")
    if device == "mps" and not torch.backends.mps.is_available(): p.error("MPS is unavailable")
    tokenizer = NEXTokenizer.load(a.tokenizer)
    raw = Path(a.data).read_text(encoding="utf-8")
    ids = torch.tensor(tokenizer.encode(raw), dtype=torch.long)
    split = int(len(ids)*0.9); train, valid = ids[:split], ids[split:]
    config = ModelConfig(vocab_size=tokenizer.vocab_size)
    if min(len(train),len(valid)) <= config.block_size+1: p.error("Corpus too small for separate train and validation windows.")
    out = Path(a.out)
    model = NEXLanguageModel(config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4)
    completed = 0
    if a.resume and out.exists():
        # Only load checkpoints created locally by this NEX AI training code.
        checkpoint = torch.load(out, map_location=device, weights_only=False)
        if checkpoint.get("config") != config.to_dict():
            p.error("Checkpoint architecture does not match the current tokenizer/model config.")
        if checkpoint.get("tokenizer") != {"format":"nex-bpe-v1","merges":tokenizer.merges}:
            p.error("Checkpoint tokenizer differs. Keep the tokenizer fixed when resuming.")
        model.load_state_dict(checkpoint["model"])
        if "optimizer" in checkpoint: optimizer.load_state_dict(checkpoint["optimizer"])
        completed = int(checkpoint.get("step",0))
    elif a.resume:
        p.error("--resume requested but checkpoint does not exist.")
    def save_checkpoint(step):
        out.parent.mkdir(parents=True, exist_ok=True)
        temp = out.with_suffix(out.suffix + ".tmp")
        torch.save({"model":model.state_dict(),"optimizer":optimizer.state_dict(),
                    "config":config.to_dict(),"step":step,
                    "tokenizer":{"format":"nex-bpe-v1","merges":tokenizer.merges},
                    "trained_from_scratch":True}, temp)
        temp.replace(out)
        print("Saved checkpoint:", out, "step:", step)

    print(json.dumps({"model":"NEX AI 0.2","weights":"continued" if completed else "random initialization",
                      "previous_steps":completed,"additional_steps":a.steps,
                      "parameters":sum(x.numel() for x in model.parameters()),
                      "vocab_size":tokenizer.vocab_size,"device":device}, ensure_ascii=False))
    for local_step in range(1,a.steps+1):
        x,y = batch(train,a.batch_size,config.block_size,device)
        _,loss = model(x,y); optimizer.zero_grad(set_to_none=True); loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.0); optimizer.step()
        if local_step == 1 or local_step % a.eval_interval == 0 or local_step == a.steps:
            metrics = evaluate(model,train,valid,a,device)
            print(json.dumps({"step":completed+local_step,**metrics}))
            if not all(torch.isfinite(torch.tensor(v)) for v in metrics.values()):
                raise RuntimeError("Non-finite loss")
        if local_step % a.save_interval == 0 or local_step == a.steps:
            save_checkpoint(completed + local_step)

if __name__ == "__main__": main()

"""Train NEX AI from random initialization using its trained BPE tokenizer."""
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
    p = argparse.ArgumentParser(description="Train the original NEX AI model")
    p.add_argument("--data", required=True, help="UTF-8 text corpus")
    p.add_argument("--tokenizer", required=True, help="BPE tokenizer JSON from train_tokenizer.py")
    p.add_argument("--out", default="checkpoints/nex-ai-0.2.pt")
    p.add_argument("--steps", type=int, default=500)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--eval-interval", type=int, default=100)
    p.add_argument("--seed", type=int, default=24)
    p.add_argument("--device", choices=("auto","cpu","cuda","mps"), default="auto")
    a = p.parse_args()
    if min(a.steps, a.batch_size, a.eval_interval) < 1: p.error("training counts must be positive")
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
    model = NEXLanguageModel(config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4)
    print(json.dumps({"model":"NEX AI 0.2","weights":"random initialization","parameters":sum(x.numel() for x in model.parameters()),"vocab_size":tokenizer.vocab_size,"device":device}, ensure_ascii=False))
    for step in range(1,a.steps+1):
        x,y = batch(train,a.batch_size,config.block_size,device)
        _,loss = model(x,y); optimizer.zero_grad(set_to_none=True); loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.0); optimizer.step()
        if step == 1 or step % a.eval_interval == 0 or step == a.steps:
            metrics = evaluate(model,train,valid,a,device); print(json.dumps({"step":step,**metrics}))
            if not all(torch.isfinite(torch.tensor(v)) for v in metrics.values()): raise RuntimeError("Non-finite loss")
    out = Path(a.out); out.parent.mkdir(parents=True,exist_ok=True)
    torch.save({"model":model.state_dict(),"config":config.to_dict(),"step":a.steps,
                "tokenizer":{"format":"nex-bpe-v1","merges":tokenizer.merges},
                "trained_from_scratch":True},out)
    print("Saved checkpoint:",out)

if __name__ == "__main__": main()

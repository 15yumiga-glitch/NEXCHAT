import json
import tempfile
from pathlib import Path
import torch
from model import ModelConfig, NEXLanguageModel
from tokenizer import NEXTokenizer
from train_tokenizer import train
from self_training import load_approved_corpus

def main():
    torch.manual_seed(24)
    corpus = ("NEX AI는 한국어와 영어를 학습하는 독립 모델입니다. " * 30) + ("Transformer learns token patterns. " * 30)
    tok = train(corpus, 320)
    ids = tok.encode("NEX AI 테스트입니다. Hello!")
    assert tok.decode(ids) == "NEX AI 테스트입니다. Hello!"
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "approved"
        root.mkdir()
        (root / "intro.txt").write_text(corpus, encoding="utf-8")
        (root / "manifest.json").write_text(json.dumps({"files":[{
            "path":"intro.txt","approved":True,"license":"test-only permission",
            "source":"synthetic smoke-test text"}]}), encoding="utf-8")
        approved, sources, fingerprint = load_approved_corpus(root)
        assert approved == corpus and len(sources) == 1 and len(fingerprint) == 64
        escaped = Path(folder) / "outside.txt"
        escaped.write_text("must not be loaded", encoding="utf-8")
        (root / "manifest.json").write_text(json.dumps({"files":[{
            "path":"../outside.txt","approved":True,"license":"test",
            "source":"test"}]}), encoding="utf-8")
        try:
            load_approved_corpus(root)
            raise AssertionError("dataset path traversal was accepted")
        except ValueError:
            pass
        path = root / "tokenizer.json"
        tok.save(path)
        loaded = NEXTokenizer.load(path)
        assert loaded.decode(loaded.encode("안녕하세요!")) == "안녕하세요!"
    c = ModelConfig(vocab_size=tok.vocab_size, block_size=32,n_embd=32,n_layer=2,n_head=4,dropout=0.0)
    m = NEXLanguageModel(c)
    x = torch.tensor([ids[:12]],dtype=torch.long)
    logits,loss = m(x,x)
    assert logits.shape == (1,x.shape[1],c.vocab_size)
    assert loss is not None and torch.isfinite(loss)
    generated = m.generate(x[:,:3],max_new_tokens=3,top_k=8)
    assert generated.shape[1] == 6
    print("NEX AI BPE tokenizer, model, and guarded self-training smoke tests passed.")

if __name__ == "__main__": main()

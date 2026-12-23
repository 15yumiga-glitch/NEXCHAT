"""Train a small byte-level BPE vocabulary from a permitted UTF-8 corpus."""
import argparse
from collections import Counter
from pathlib import Path
from tokenizer import NEXTokenizer

def train(text, target_vocab):
    if target_vocab < 259: raise ValueError("vocab-size must be at least 259")
    sequences = [list(text.encode("utf-8"))]
    merges = []
    for _ in range(target_vocab - 259):
        counts = Counter()
        for seq in sequences:
            counts.update(zip(seq, seq[1:]))
        if not counts: break
        pair, frequency = counts.most_common(1)[0]
        if frequency < 2: break
        merged_id = 259 + len(merges)
        for seq_index, seq in enumerate(sequences):
            out=[]; i=0
            while i < len(seq):
                if i+1 < len(seq) and (seq[i],seq[i+1]) == pair:
                    out.append(merged_id); i += 2
                else:
                    out.append(seq[i]); i += 1
            sequences[seq_index] = out
        merges.append(pair)
    return NEXTokenizer(merges)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",required=True)
    p.add_argument("--out",default="tokenizer.json")
    p.add_argument("--vocab-size",type=int,default=512)
    a=p.parse_args()
    text=Path(a.data).read_text(encoding="utf-8")
    if len(text.encode("utf-8")) < 300: p.error("Corpus is too small; provide a broader permitted text corpus.")
    # Learn merges only from the training portion; validation text is not used to fit the tokenizer.
    train_text=text[:max(1,int(len(text)*0.9))]
    tok=train(train_text,a.vocab_size)
    tok.save(a.out)
    print(f"Saved {a.out}: vocabulary={tok.vocab_size}, merges={len(tok.merges)}")

if __name__ == "__main__": main()

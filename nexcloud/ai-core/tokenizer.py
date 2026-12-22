"""Deterministic byte-level BPE tokenizer for NEX AI (no external tokenizer dependency)."""
import json
from pathlib import Path

BOS_ID, EOS_ID, PAD_ID = 256, 257, 258
BYTE_VOCAB_SIZE = 259

class NEXTokenizer:
    def __init__(self, merges):
        self.merges = [(int(a), int(b)) for a,b in merges]
        self.ranks = {pair:i for i,pair in enumerate(self.merges)}
        self.vocab_size = BYTE_VOCAB_SIZE + len(self.merges)
        self.pieces = [bytes([i]) for i in range(256)]
        self.pieces.extend([b"", b"", b""])
        for a,b in self.merges:
            if a >= len(self.pieces) or b >= len(self.pieces):
                raise ValueError("Tokenizer merge refers to an unknown token")
            self.pieces.append(self.pieces[a] + self.pieces[b])

    def encode(self, text, add_special_tokens=True):
        ids = list(text.encode("utf-8"))
        while len(ids) > 1:
            candidates = [(self.ranks[(ids[i],ids[i+1])], i) for i in range(len(ids)-1)
                          if (ids[i],ids[i+1]) in self.ranks]
            if not candidates: break
            _, i = min(candidates)
            pair = (ids[i], ids[i+1])
            ids[i:i+2] = [BYTE_VOCAB_SIZE + self.ranks[pair]]
        return ([BOS_ID] if add_special_tokens else []) + ids + ([EOS_ID] if add_special_tokens else [])

    def decode(self, ids, skip_special_tokens=True):
        data = bytearray()
        for token in ids:
            token = int(token)
            if token in (BOS_ID, EOS_ID, PAD_ID):
                if skip_special_tokens: continue
                continue
            if token < 0 or token >= self.vocab_size: raise ValueError("Token ID outside tokenizer vocabulary")
            data.extend(self.pieces[token])
        return data.decode("utf-8", errors="replace")

    def save(self, path):
        Path(path).write_text(json.dumps({"format":"nex-bpe-v1","merges":self.merges}, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path):
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if raw.get("format") != "nex-bpe-v1" or not isinstance(raw.get("merges"), list):
            raise ValueError("Unsupported NEX tokenizer file")
        return cls(raw["merges"])

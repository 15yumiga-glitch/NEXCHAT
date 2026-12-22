"""NEX AI 0.1: a tiny decoder-only Transformer with randomly initialized weights."""
from dataclasses import asdict, dataclass
import torch
from torch import nn
from torch.nn import functional as F

BOS_ID, EOS_ID, PAD_ID, VOCAB_SIZE = 256, 257, 258, 259

@dataclass
class ModelConfig:
    vocab_size: int = VOCAB_SIZE
    block_size: int = 128
    n_embd: int = 64
    n_layer: int = 2
    n_head: int = 4
    dropout: float = 0.1
    def to_dict(self): return asdict(self)

def encode_text(text):
    return [BOS_ID, *text.encode("utf-8"), EOS_ID]

def decode_tokens(tokens):
    return bytes(int(t) for t in tokens if 0 <= int(t) <= 255).decode("utf-8", errors="replace")

class Attention(nn.Module):
    def __init__(self, c):
        super().__init__()
        if c.n_embd % c.n_head: raise ValueError("n_embd must divide evenly by n_head")
        self.heads, self.dim = c.n_head, c.n_embd // c.n_head
        self.qkv = nn.Linear(c.n_embd, 3*c.n_embd, bias=False)
        self.proj = nn.Linear(c.n_embd, c.n_embd, bias=False)
        self.drop = nn.Dropout(c.dropout)
        self.register_buffer("mask", torch.tril(torch.ones(c.block_size, c.block_size, dtype=torch.bool)), persistent=False)
    def forward(self, x):
        b, t, c = x.shape
        q, k, v = self.qkv(x).split(c, dim=-1)
        shape = (b, t, self.heads, self.dim)
        q, k, v = (z.view(shape).transpose(1, 2) for z in (q, k, v))
        scores = (q @ k.transpose(-2, -1)) * (self.dim ** -0.5)
        scores = scores.masked_fill(~self.mask[:t, :t], torch.finfo(scores.dtype).min)
        weights = self.drop(F.softmax(scores, dim=-1))
        out = (weights @ v).transpose(1, 2).contiguous().view(b, t, c)
        return self.drop(self.proj(out))

class Block(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.n1, self.attn = nn.LayerNorm(c.n_embd), Attention(c)
        self.n2 = nn.LayerNorm(c.n_embd)
        self.ff = nn.Sequential(nn.Linear(c.n_embd, 4*c.n_embd), nn.GELU(), nn.Linear(4*c.n_embd, c.n_embd), nn.Dropout(c.dropout))
    def forward(self, x):
        x = x + self.attn(self.n1(x))
        return x + self.ff(self.n2(x))

class NEXLanguageModel(nn.Module):
    def __init__(self, config=None):
        super().__init__()
        self.config = config or ModelConfig()
        c = self.config
        self.tokens = nn.Embedding(c.vocab_size, c.n_embd)
        self.positions = nn.Embedding(c.block_size, c.n_embd)
        self.blocks = nn.Sequential(*(Block(c) for _ in range(c.n_layer)))
        self.norm = nn.LayerNorm(c.n_embd)
        self.head = nn.Linear(c.n_embd, c.vocab_size, bias=False)
        self.head.weight = self.tokens.weight
        self.apply(self._init)
    @staticmethod
    def _init(m):
        if isinstance(m, (nn.Linear, nn.Embedding)): nn.init.normal_(m.weight, mean=0.0, std=0.02)
        if isinstance(m, nn.Linear) and m.bias is not None: nn.init.zeros_(m.bias)
    def forward(self, ids, targets=None):
        b, t = ids.shape
        if t > self.config.block_size: raise ValueError("sequence exceeds block_size")
        pos = torch.arange(t, device=ids.device)
        x = self.tokens(ids) + self.positions(pos)
        logits = self.head(self.norm(self.blocks(x)))
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), targets.reshape(-1)) if targets is not None else None
        return logits, loss
    @torch.no_grad()
    def generate(self, ids, max_new_tokens=64, temperature=0.8, top_k=32):
        if temperature <= 0: raise ValueError("temperature must be positive")
        was_training = self.training
        self.eval()
        for _ in range(max_new_tokens):
            logits, _ = self(ids[:, -self.config.block_size:])
            logits = logits[:, -1, :] / temperature
            if top_k:
                cutoff = torch.topk(logits, min(top_k, logits.size(-1))).values[:, -1:]
                logits = logits.masked_fill(logits < cutoff, float("-inf"))
            nxt = torch.multinomial(F.softmax(logits, dim=-1), 1)
            ids = torch.cat((ids, nxt), dim=1)
            if (nxt == EOS_ID).all(): break
        self.train(was_training)
        return ids

import torch
from model import ModelConfig, NEXLanguageModel, decode_tokens, encode_text

def main():
    torch.manual_seed(24)
    c = ModelConfig(block_size=32,n_embd=32,n_layer=2,n_head=4,dropout=0.0)
    m = NEXLanguageModel(c)
    x = torch.tensor([encode_text("NEX AI 테스트")[:12]],dtype=torch.long)
    logits,loss = m(x,x)
    assert logits.shape == (1,x.shape[1],c.vocab_size)
    assert loss is not None and torch.isfinite(loss)
    generated = m.generate(x[:,:3],max_new_tokens=3,top_k=8)
    assert generated.shape[1] == 6
    assert decode_tokens(encode_text("안녕")) == "안녕"
    print("NEX AI model smoke test passed.")

if __name__ == "__main__": main()
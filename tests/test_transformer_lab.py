"""Small offline correctness checks; no pretrained weights or network needed."""

import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("transformers")
from transformers import BatchEncoding, BertConfig, BertModel

from triptime.transformer_lab import encode_texts, masked_mean_pool


def test_padding_cannot_contaminate_sentence_vector():
    hidden = torch.tensor([[[3., 0.], [1., 0.], [-1000., 1000.]]])
    result = masked_mean_pool(hidden, torch.tensor([[1, 1, 0]]))
    np.testing.assert_allclose(result.numpy(), [[1., 0.]], atol=1e-7, rtol=0)
    for invalid in (torch.tensor([[0, 0, 0]]), torch.tensor([[1, 2, 0]])):
        with pytest.raises(ValueError):
            masked_mean_pool(hidden, invalid)


class TinyTokenizer:
    def __call__(self, texts, **kwargs):
        ids = [[1] + [sum(map(ord, word)) % 90 + 4 for word in text.split()] + [2] for text in texts]
        width = max(map(len, ids))
        return BatchEncoding({"input_ids": torch.tensor([row + [0] * (width - len(row)) for row in ids]),
                              "attention_mask": torch.tensor([[1] * len(row) + [0] * (width - len(row)) for row in ids])})


def test_encoder_padding_invariance_without_downloads():
    torch.manual_seed(42)
    model = BertModel(BertConfig(vocab_size=100, hidden_size=16, num_hidden_layers=1,
                                num_attention_heads=2, intermediate_size=32))
    tokenizer = TinyTokenizer()
    batch, _ = encode_texts(model, tokenizer, ["trip duration", "a substantially longer input sequence"])
    single, _ = encode_texts(model, tokenizer, ["trip duration"])
    np.testing.assert_allclose(batch[0].numpy(), single[0].numpy(), atol=1e-6, rtol=0)
    np.testing.assert_allclose(batch.norm(dim=1).numpy(), 1, atol=1e-6, rtol=0)
    with pytest.raises(ValueError, match="256-token"):
        encode_texts(model, tokenizer, ["word " * 257])

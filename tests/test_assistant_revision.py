"""Source fidelity and retrieval diversity for the bounded revision."""

from types import SimpleNamespace

import pytest

pytest.importorskip("langgraph")
import numpy as np

from triptime.assistant_revision import LocalRetriever, MAX_CHARS, MAX_TOKENS, section_chunks


def tokenizer(text):
    return SimpleNamespace(input_ids=text.split())


def test_short_label_and_example_stay_together():
    source = '# API\n\n## Request\n\nSingle trip:\n\n```json\n{"pickup_zone":79,"dropoff_zone":170,"pickup_at":"2024-07-09T09:15:00"}\n```\n'
    chunks = list(section_chunks(source, tokenizer))
    assert any('Single trip:' in c['text'] and 'pickup_at' in c['text'] for c in chunks)
    assert all(source[c['source_start']:c['source_end']] == c['text'] for c in chunks)


def test_long_sections_are_bounded_and_cover_all_source_prose():
    paragraphs = [' '.join(f'word{i}_{j}' for j in range(120)) for i in range(5)]
    source = '## Long\n\n' + '\n\n'.join(paragraphs) + '\n\n## Next\n\nSeparate section.'
    chunks = list(section_chunks(source, tokenizer))
    assert len(chunks) < 30
    for c in chunks:
        assert source[c['source_start']:c['source_end']] == c['text']
        assert len(c['text']) <= MAX_CHARS
        assert len(tokenizer(c['section'] + '\n' + c['text']).input_ids) <= MAX_TOKENS
        assert '## Next' not in c['text']
    text = ' '.join(c['text'] for c in chunks)
    assert all(word in text for paragraph in paragraphs for word in paragraph.split())
    assert any(c['section'] == 'Next' and c['text'] == 'Separate section.' for c in chunks)


def test_selected_excerpts_do_not_duplicate_overlapping_source():
    chunks = [dict(id=str(i),source='docs/fixture.md',section='Request',text='request input fields',
                   source_start=start,source_end=end,source_sha256='fixture')
              for i,(start,end) in enumerate([(0,100),(50,150),(200,300),(400,500)])]
    retriever = LocalRetriever(chunks=chunks,vectors=np.array([[1.],[.99],[.8],[.7]]),encode=lambda _:np.array([[1.]]))
    docs = retriever.invoke('request input fields')
    assert [d.metadata['id'] for d in docs] == ['0','2','3']


def test_weak_match_produces_no_documentation():
    retriever = LocalRetriever(chunks=[dict(id='0',source='x',section='Training',text='training',
                                source_start=0,source_end=8)],vectors=np.array([[0.]]),encode=lambda _:np.array([[1.]]))
    assert retriever.invoke('unrelated question') == []


def test_filtered_supplement_does_not_suppress_supported_excerpt():
    chunks = [dict(id=str(i),source='x',section='Runtime',text=text,source_start=i*100,source_end=i*100+50)
              for i,text in enumerate(['runtime requires no secrets','runtime uses non-root UID'])]
    retriever = LocalRetriever(chunks=chunks,vectors=np.array([[1.],[.9]]),encode=lambda _:np.array([[1.]]))
    assert [d.metadata['id'] for d in retriever.invoke('runtime')] == ['1']
    retriever.chunks = chunks[:1]
    retriever.vectors = np.array([[1.]])
    assert retriever.invoke('runtime') == []

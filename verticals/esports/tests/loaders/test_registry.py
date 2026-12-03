from loaders.registry import load_sources


def test_sources_file_loads():
    sources = load_sources()
    assert [s.id for s in sources][0] == "counterstrike_1k"
    assert len(sources[0].tables) == 5
    assert len(sources[0].attribution) == 2

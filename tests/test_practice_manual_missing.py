"""Found in the fourth outside check (words against code): in a fresh copy the practice manuals are not downloaded, but
the local server still listed them as held. A pair with one of them then failed on the missing file and the page said
"The model did not answer". The local server now holds a practice manual only when its file is on this computer, so
such a pair gets "No manual for this one" and the models we hold, as the README says."""
from engine import cable, docs
from tools import dev_server, practice_ports


def test_a_missing_practice_file_is_not_held(monkeypatch, tmp_path):
    monkeypatch.setattr(docs, "RAW", tmp_path)  # a fresh copy: no practice file on disk
    for doc in practice_ports.PRACTICE_DOCS:
        monkeypatch.delitem(cable.COVERS, doc, raising=False)
        monkeypatch.delitem(docs.FILES, doc, raising=False)
    dev_server.register_present()
    assert not set(practice_ports.PRACTICE_DOCS) & set(cable.COVERS)


def test_a_practice_file_on_disk_is_held(monkeypatch, tmp_path):
    monkeypatch.setattr(docs, "RAW", tmp_path)
    doc, (path, side, maker, models) = next(iter(practice_ports.PRACTICE_DOCS.items()))
    (tmp_path / path).parent.mkdir(parents=True)
    (tmp_path / path).write_bytes(b"%PDF-1.4")
    monkeypatch.delitem(cable.COVERS, doc, raising=False)
    dev_server.register_present()
    assert cable.COVERS[doc] == (side, maker, models)

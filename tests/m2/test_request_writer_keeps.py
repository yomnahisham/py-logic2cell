"""request_writer rewrites requests/candidates/ for the chosen cells. It must not remove the request of a
cell that was delivered: cells/<name>/ is committed, and without its request the cell cannot be rebuilt."""

import json

from src.hd import request_writer


def test_requests_of_delivered_cells_stay(tmp_path, monkeypatch):
    monkeypatch.setattr(request_writer, "OUT", tmp_path)
    delivered = tmp_path / "dd2_gc1__f011f_1.json"          # cells/dd2_gc1__f011f_1/response.json exists
    stale = tmp_path / "dd2_gc1__never_built_1.json"
    delivered.write_text("{}")
    stale.write_text("{}")
    request_writer.main(["--final-set"])
    final = json.loads(request_writer.FINAL_SET.read_text())["cells"]
    assert delivered.exists() and not stale.exists()
    assert all((tmp_path / f"{name}.json").exists() for name in final)

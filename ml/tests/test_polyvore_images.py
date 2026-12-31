import io

import pytest
from PIL import Image

pa = pytest.importorskip("pyarrow")
import pyarrow.parquet as pq

from dresstune_ml.polyvore_images import unpack


def test_unpack_converts_skips_and_refuses_bad_names(tmp_path):
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(buf, "PNG")
    folder = tmp_path / "data" / "disjoint"
    folder.mkdir(parents=True)
    rows = [{"item_id": i, "image": {"bytes": buf.getvalue(), "path": "x"}} for i in ("123", "../evil")]
    pq.write_table(pa.Table.from_pylist(rows), folder / "train.parquet")
    assert unpack(tmp_path) == 1 and unpack(tmp_path) == 0
    assert Image.open(tmp_path / "images" / "123.jpg").format == "JPEG" and not (tmp_path / "evil.jpg").exists()

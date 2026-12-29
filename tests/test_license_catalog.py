import json
from pathlib import Path

from batchconv.api import create_app
from batchconv.settings import Settings

ROOT = Path(__file__).resolve().parents[1]


def test_all_notices_available_offline(tmp_path):
    app = create_app(Settings.for_android(tmp_path))
    try:
        with app.test_client() as client:
            catalog = client.get("/assets/licenses.json").get_json()
            items = [row for group in catalog.values() for row in group]
            files = {f for row in items for f in row["files"]}
            assert all(row["files"] and row["license"] and row["name"] for row in items)
            assert len({row["name"] for row in items}) == len(items)
            distribution = json.loads((ROOT / "docs/evidence/actions-8/components.cdx.json").read_text())
            packages = {c["name"] for c in distribution["components"] if c["type"] == "library"}
            assert packages <= {row.get("package") for row in items}
            upstream = ROOT / "LICENSES/upstream"
            assert files == {f.name for f in upstream.iterdir() if f.is_file()}
            for name in files:
                assert Path(name).name == name
                response = client.get("/license-text/" + name)
                assert response.status_code == 200 and response.mimetype == "text/plain"
                assert response.data == (upstream / name).read_bytes()
                assert response.data.decode().strip()
                response.close()
            for path in ("unknown.txt", "..%2FTHIRD_PARTY_NOTICES.txt", "..%5CREADME.txt", "main.py"):
                assert client.get("/license-text/" + path).status_code == 404
    finally:
        app.extensions["batchconv_manager"].close()

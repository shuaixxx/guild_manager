# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from services.save_service import SaveService


class DummyDataService:
    def __init__(self):
        self._is_loading = False
        self.loaded_data = None

    def to_dict(self):
        return {"members": {"demo": {"name": "demo"}}}

    def from_dict(self, data):
        self.loaded_data = data


class SaveServiceTests(unittest.TestCase):
    def make_service(self, saves_dir: Path) -> SaveService:
        service = SaveService(DummyDataService())
        service.saves_dir = saves_dir
        service.saves_dir.mkdir(parents=True, exist_ok=True)
        return service

    def test_save_writes_json_inside_save_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = self.make_service(Path(tmp))

            ok, path = service.save("manual")

            self.assertTrue(ok, path)
            save_path = Path(path)
            self.assertEqual(save_path.parent.resolve(), Path(tmp).resolve())
            self.assertEqual(save_path.suffix, ".json")
            data = json.loads(save_path.read_text(encoding="utf-8"))
            self.assertEqual(data["data"]["members"]["demo"]["name"], "demo")

    def test_save_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = self.make_service(Path(tmp))

            ok, message = service.save("../escape.json")

            self.assertFalse(ok)
            self.assertIn("存档路径", message)
            self.assertFalse((Path(tmp).parent / "escape.json").exists())

    def test_delete_rejects_path_outside_save_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = self.make_service(Path(tmp) / "saves")
            outside = Path(tmp) / "outside.json"
            outside.write_text("{}", encoding="utf-8")

            ok, message = service.delete_save(str(outside))

            self.assertFalse(ok)
            self.assertIn("存档路径", message)
            self.assertTrue(outside.exists())

    def test_load_restores_data_and_resets_loading_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = self.make_service(Path(tmp))
            ok, path = service.save("snapshot.json")
            self.assertTrue(ok, path)

            ok, message = service.load(path)

            self.assertTrue(ok, message)
            self.assertEqual(service.data_service.loaded_data["members"]["demo"]["name"], "demo")
            self.assertFalse(service.data_service._is_loading)


if __name__ == "__main__":
    unittest.main()


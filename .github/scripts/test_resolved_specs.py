"""Resolved specifications are one YAML file per dataset; stale or changed files are refused."""

from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import yaml

from resolved_specs import assert_engine, execution_project, process_study, resolved_model, snapshot_path, specification_packet
from study_dashboard.specifications import inspection_specification

RELEASE = "1.2.3"


class ResolvedSpecificationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.path = self.root / "study/spec/yamaa/adae.yaml"
        self.path.parent.mkdir(parents=True)
        self.path.write_text("domain: ADAE\nparent: ../../../spec/yamaa/base.yaml\n")
        self.parent = self.root / "spec/yamaa/base.yaml"
        self.parent.parent.mkdir(parents=True)
        self.parent.write_text("columns: []\n")
        self.project = self.path.parent / "project.yaml"
        self.project.write_text("adam: {specs: [adae.yaml]}\ncodelists: [codes.yaml]\n")
        (self.path.parent / "codes.yaml").write_text("codelists: {}\n")
        requirements = self.root / "study/program/adam/python/requirements.txt"
        requirements.parent.mkdir(parents=True)
        requirements.write_text(f"yamaa=={RELEASE}\n")
        self.output = self.root / "study/data/adam/adae.parquet"
        self.output.parent.mkdir(parents=True)
        self.output.write_bytes(b"validated output")
        self.model = {"domain": "ADAE", "output": {"path": "../../data/adam/adae.parquet"}, "columns": []}
        self.target = snapshot_path(self.root, self.path)
        # A fixture engine that composes self.model from the two layers.
        engine = SimpleNamespace(__version__=RELEASE, project=lambda _: SimpleNamespace(
            spec=lambda _: SimpleNamespace(resolve=self.resolve),
            check=lambda: SimpleNamespace(status="succeeded")))
        self.installed = SimpleNamespace(version=RELEASE, read_text=lambda _: None)
        for patcher in (patch.dict(sys.modules, yamaa=engine),
                        patch("importlib.metadata.distribution", side_effect=lambda _: self.installed)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def resolve(self):
        return {
            "format": "yamaa.resolved-specification", "artifact_version": 1, "replay": "inspection_only",
            "entry": str(self.path), "project": str(self.project),
            "entries": [{"entry": str(self.path), "layers": [str(self.parent), str(self.path)], "mapping_order": {},
                         "origins": {"/domain": {"declaring_source": str(self.path),
                                                 "source_kind": "authored", "generated": False}},
                         "resources": [{"role": "output_data", "spec_path": "output.path",
                                        "location": {"kind": "local", "path": str(self.output)}}],
                         "specification": self.model}],
        }

    def test_each_specification_is_saved_as_one_yaml_file_and_nothing_else(self):
        self.assertEqual(process_study(self.root, "study"), 1)
        directory = self.target.parent
        self.assertEqual({p.name for p in directory.iterdir()}, {"adae.yaml", "project.yaml"})
        model = resolved_model(self.root, self.path)
        self.assertEqual(model["output"]["path"], "../../../data/adam/adae.parquet")
        self.assertEqual((directory / model["output"]["path"]).resolve(), self.output)
        project = yaml.safe_load(execution_project(self.root, "study").read_text())
        self.assertEqual(project, {"adam": {"specs": ["adae.yaml"]}, "codelists": ["../codes.yaml"]})
        self.assertNotIn(str(self.root), self.target.read_text())

    def test_check_refuses_changed_layers_hand_edits_and_obsolete_files(self):
        process_study(self.root, "study")
        self.assertEqual(process_study(self.root, "study", check=True), 1)
        self.model["columns"] = [{"name": "CHANGED"}]
        with self.assertRaisesRegex(ValueError, "stale or missing.*resolved/adae.yaml"):
            process_study(self.root, "study", check=True)
        process_study(self.root, "study")
        self.target.write_text(self.target.read_text().replace("domain: ADAE", "domain: WRONG"))
        with self.assertRaisesRegex(ValueError, "stale or missing"):
            process_study(self.root, "study", check=True)
        process_study(self.root, "study")
        extra = self.target.with_suffix(".inspection.json")
        extra.write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "adae.inspection.json"):
            process_study(self.root, "study", check=True)
        process_study(self.root, "study")
        self.assertFalse(extra.exists())

    def test_a_missing_resolved_specification_names_the_command_that_writes_it(self):
        with self.assertRaisesRegex(ValueError, "run resolved_specs.py study"):
            resolved_model(self.root, self.path)

    def test_only_the_pinned_release_from_pypi_is_accepted(self):
        self.assertEqual(assert_engine(self.root, "study"), RELEASE)
        self.installed = SimpleNamespace(version="1.2.4", read_text=lambda _: None)
        with self.assertRaisesRegex(ValueError, "yamaa 1.2.4 is installed; requirements pin 1.2.3"):
            process_study(self.root, "study")
        self.installed = SimpleNamespace(version=RELEASE, read_text=lambda _: '{"url": "file:///yamaa"}')
        with self.assertRaisesRegex(ValueError, "not a source build"):
            process_study(self.root, "study")

    def test_a_change_after_validation_refuses_publication(self):
        process_study(self.root, "study")
        packet = specification_packet(self.root, self.path)
        self.assertEqual([s["path"] for s in packet["sources"]], ["study/spec/yamaa/adae.yaml", "spec/yamaa/base.yaml"])
        record = {"domain": "ADAE", "resolved_specification": packet}
        inventory = {p.relative_to(self.root).as_posix(): "hash" for p in self.root.rglob("*") if p.is_file()}
        # Publication has the evidence and the files, not yamaa.
        with patch.dict(sys.modules, yamaa=None):
            model = inspection_specification(self.root, self.path, record, inventory)[0]
            self.assertEqual(model, yaml.safe_load(self.target.read_text()))
            for source in (self.target, self.parent):
                original = source.read_text()
                with self.subTest(source=source.name):
                    source.write_text(original + "# changed after validation\n")
                    with self.assertRaisesRegex(ValueError, "changed"):
                        inspection_specification(self.root, self.path, record, inventory)
                    source.write_text(original)


if __name__ == "__main__":
    unittest.main()

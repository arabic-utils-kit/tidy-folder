import json
import os
import shutil
import tempfile
import unittest

import tidy_folder as m


class TidyTestCase(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)

    def touch(self, relpath, content="x"):
        path = os.path.join(self.root, relpath)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(content)
        return path


class TestCategoryFor(TidyTestCase):
    def test_known_extensions(self):
        self.assertEqual(m.category_for("photo.JPG"), "images")
        self.assertEqual(m.category_for("notes.pdf"), "documents")
        self.assertEqual(m.category_for("song.mp3"), "audio")
        self.assertEqual(m.category_for("clip.mkv"), "video")
        self.assertEqual(m.category_for("backup.zip"), "archives")
        self.assertEqual(m.category_for("app.py"), "code")

    def test_unknown_extension(self):
        self.assertEqual(m.category_for("mystery.xyz"), "other")
        self.assertEqual(m.category_for("noextension"), "other")


class TestPlanMoves(TidyTestCase):
    def test_plans_categories(self):
        self.touch("a.jpg")
        self.touch("b.pdf")
        moves = dict(m.plan_moves(self.root))
        self.assertEqual(moves["a.jpg"], os.path.join("images", "a.jpg"))
        self.assertEqual(moves["b.pdf"], os.path.join("documents", "b.pdf"))

    def test_ignores_hidden_and_manifest(self):
        self.touch(".hidden.jpg")
        self.touch(m.UNDO_FILE)
        self.assertEqual(m.plan_moves(self.root), [])

    def test_non_recursive_ignores_subfolders(self):
        self.touch("sub/deep.jpg")
        self.assertEqual(m.plan_moves(self.root), [])

    def test_already_sorted_file_left_alone(self):
        self.touch(os.path.join("images", "a.jpg"))
        self.assertEqual(m.plan_moves(self.root, recursive=True), [])

    def test_refuses_root_and_home(self):
        with self.assertRaises(m.PlanError):
            m.plan_moves(os.path.expanduser("~"))


class TestApplyAndUndo(TidyTestCase):
    def test_apply_moves_files_and_writes_manifest(self):
        self.touch("a.jpg")
        self.touch("b.txt")
        moves = m.plan_moves(self.root)
        manifest = m.apply_moves(self.root, moves)
        self.assertTrue(os.path.exists(os.path.join(self.root, "images", "a.jpg")))
        self.assertTrue(os.path.exists(os.path.join(self.root, "documents", "b.txt")))
        self.assertEqual(len(manifest), 2)
        self.assertTrue(os.path.exists(os.path.join(self.root, m.UNDO_FILE)))

    def test_name_collision_gets_deduped(self):
        self.touch("a.jpg", content="new")
        self.touch(os.path.join("images", "a.jpg"), content="old")
        moves = m.plan_moves(self.root)
        m.apply_moves(self.root, moves)
        images = sorted(os.listdir(os.path.join(self.root, "images")))
        self.assertEqual(images, ["a-2.jpg", "a.jpg"])

    def test_undo_restores_everything(self):
        self.touch("a.jpg")
        self.touch("b.txt")
        m.apply_moves(self.root, m.plan_moves(self.root))
        restored = m.undo(self.root)
        self.assertEqual(restored, 2)
        self.assertTrue(os.path.exists(os.path.join(self.root, "a.jpg")))
        self.assertTrue(os.path.exists(os.path.join(self.root, "b.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.root, m.UNDO_FILE)))

    def test_undo_without_manifest_errors(self):
        with self.assertRaises(m.PlanError):
            m.undo(self.root)


class TestDateMode(TidyTestCase):
    def test_plans_by_modification_month(self):
        self.touch("a.bin")
        moves = dict(m.plan_moves(self.root, mode="date"))
        dest = moves["a.bin"]
        folder = os.path.dirname(dest)
        self.assertRegex(folder, r"^\d{4}-\d{2}$")


class TestCli(TidyTestCase):
    def test_dry_run_then_apply_then_undo(self):
        self.touch("a.jpg")
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = m.main([self.root])
        self.assertEqual(rc, 0)
        self.assertIn("dry run", buf.getvalue())
        self.assertTrue(os.path.exists(os.path.join(self.root, "a.jpg")))
        with redirect_stdout(io.StringIO()):
            m.main([self.root, "--apply"])
        self.assertTrue(os.path.exists(os.path.join(self.root, "images", "a.jpg")))
        with redirect_stdout(io.StringIO()):
            m.main([self.root, "--undo"])
        self.assertTrue(os.path.exists(os.path.join(self.root, "a.jpg")))

    def test_not_a_directory(self):
        rc = m.main([os.path.join(self.root, "missing")])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()

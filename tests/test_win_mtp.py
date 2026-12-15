import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import o2n_card


class TestWinMtpCard(unittest.TestCase):
    def setUp(self):
        os.makedirs(os.path.join(ROOT, ".tmp"), exist_ok=True)

    def test_win_mtp_card_selects_switch_storage_among_multiple_devices(self):
        def fake_run(args, check=True):
            cmd = args[0]
            if cmd == "storages":
                return mock.Mock(returncode=0, stdout="dev1\ts1\tPhone\ndev2\ts2\tSwitch SD\n", stderr="")
            if cmd == "info":
                dev, sid, path = args[1], args[2], args[3]
                ok = (dev == "dev2" and sid == "s2" and path in ("/switch/ounce2nx", "/switch"))
                return mock.Mock(returncode=0 if ok else 2, stdout="dir 0\n" if ok else "", stderr="")
            return mock.Mock(returncode=0, stdout="", stderr="")

        with mock.patch.object(o2n_card, "mtp_run", side_effect=fake_run):
            card = o2n_card.win_mtp_card(os.path.join(ROOT, ".tmp"))
        self.assertEqual((card.device_id, card.storage_id), ("dev2", "s2"))

    def test_win_mtp_card_no_devices_raises_clear_error(self):
        with mock.patch.object(
            o2n_card, "mtp_run", return_value=mock.Mock(returncode=0, stdout="", stderr="")
        ):
            with self.assertRaises(o2n_card.CardError) as ctx:
                o2n_card.win_mtp_card(os.path.join(ROOT, ".tmp"))
        self.assertIn("no console found over USB", str(ctx.exception))

    def test_win_mtp_card_put_dash_filename_and_split_part(self):
        tmp = tempfile.mkdtemp(dir=os.path.join(ROOT, ".tmp"))
        try:
            src = os.path.join(tmp, "sample.bin")
            with open(src, "wb") as f:
                f.write(b"0123456789abcdef")
            calls = []

            def fake_run(args, check=True):
                calls.append(args)
                if args[0] == "info":
                    is_part = args[3].endswith(".part")
                    return mock.Mock(
                        returncode=0 if is_part else 2,
                        stdout="file 8\n" if is_part else "",
                        stderr="",
                    )
                return mock.Mock(returncode=0, stdout="", stderr="")

            card = o2n_card.WinMtpCard("dev2", "s2", "Switch SD", tmp)
            with mock.patch.object(o2n_card, "mtp_run", side_effect=fake_run):
                card.put(
                    src,
                    "/switch/ounce2nx/games/test/-1234.bin",
                    full=False,
                    base=4,
                    size=8,
                    quiet=True,
                )
            self.assertTrue(any(c[0] == "put" and c[4].endswith("/-1234.bin.part") for c in calls))
            self.assertTrue(any(c[0] == "rename" and c[4] == "-1234.bin" for c in calls))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_win_mtp_card_mkdirs_and_unicode_path(self):
        calls = []

        def fake_run(args, check=True):
            calls.append(args)
            return mock.Mock(returncode=0, stdout="", stderr="")

        card = o2n_card.WinMtpCard("dev2", "s2", "Switch SD", os.path.join(ROOT, ".tmp"))
        with mock.patch.object(o2n_card, "mtp_run", side_effect=fake_run):
            card.mkdirs("/switch/ounce2nx/games/Pokémon/romfs")
        self.assertEqual(calls[0][:4], ["mkdir", "dev2", "s2", "/switch/ounce2nx/games/Pokémon/romfs"])

    def test_win_mtp_card_is_dir_rmdir_and_remove_tree(self):
        # The Remove feature (upstream v0.1.3) walks folders with
        # is_dir/list/rmdir through Card.remove_tree.
        dirs = {
            "/switch/ounce2nx/games/test": ["a.bin", "empty"],
            "/switch/ounce2nx/games/test/empty": [],
        }
        files = {"/switch/ounce2nx/games/test/a.bin": 4}
        calls = []

        def fake_run(args, check=True):
            calls.append(args)
            cmd, path = args[0], args[3]
            if cmd == "info":
                if path in dirs:
                    return mock.Mock(returncode=0, stdout="dir 0\n", stderr="")
                if path in files:
                    return mock.Mock(returncode=0, stdout="file %d\n" % files[path], stderr="")
                return mock.Mock(returncode=2, stdout="", stderr="")
            if cmd == "list":
                body = "".join(n + "\n" for n in dirs.get(path, []))
                return mock.Mock(returncode=0, stdout=body, stderr="")
            if cmd == "rm":
                files.pop(path, None)
                parent, _, name = path.rpartition("/")
                if name in dirs.get(parent, []):
                    dirs[parent].remove(name)
                dirs.pop(path, None)
                return mock.Mock(returncode=0, stdout="", stderr="")
            return mock.Mock(returncode=0, stdout="", stderr="")

        card = o2n_card.WinMtpCard("dev2", "s2", "Switch SD", os.path.join(ROOT, ".tmp"))
        with mock.patch.object(o2n_card, "mtp_run", side_effect=fake_run):
            self.assertTrue(card.is_dir("/switch/ounce2nx/games/test"))
            self.assertFalse(card.is_dir("/switch/ounce2nx/games/test/a.bin"))
            self.assertFalse(card.is_dir("/switch/ounce2nx/nope"))
            self.assertFalse(card.rmdir("/switch/ounce2nx/games/test"))  # not empty
            card.remove_tree("/switch/ounce2nx/games/test")
        self.assertEqual(dirs, {})
        self.assertEqual(files, {})
        self.assertTrue(any(c[0] == "rm" and c[3] == "/switch/ounce2nx/games/test" for c in calls))


if __name__ == "__main__":
    unittest.main()

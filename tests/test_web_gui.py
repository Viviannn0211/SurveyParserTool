import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen

import gui
from GUI.web_gui import create_server, open_page


class LauncherTests(unittest.TestCase):
    def test_browser_confirmation(self):
        with create_server() as server, patch("webbrowser.open", return_value=True) as launch:
            server.page_ready.set()
            open_page(server)
            launch.assert_called_once_with(server.url, new=2)

    def test_browser_no_response(self):
        with create_server() as server, patch("webbrowser.open", return_value=True), \
                patch.object(server.page_ready, "wait"), patch.dict("os.environ", {}, clear=True), \
                patch("builtins.print") as output:
            open_page(server)
            self.assertIn(server.url, output.call_args.args[0])

    def test_browser_is_default(self):
        for args in (["gui.py"], ["gui.py", "--web"]):
            with patch("sys.argv", args), patch.object(gui, "run_web") as launch:
                gui.main()
                launch.assert_called_once_with(test_output=False)

    def test_test_output_flag(self):
        with patch("sys.argv", ["gui.py", "--test-output"]), patch.object(gui, "run_web") as launch:
            gui.main()
            launch.assert_called_once_with(test_output=True)


class WebTests(unittest.TestCase):
    def test_assets_and_upload(self):
        with create_server() as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = server.url.split("#")[0]
                for path, expected, removed in (
                    ("", b'Start Analysis-OpenPLSEngine', b'Start Analysis-PLS 4'),
                    ("gui.js", b'exportRows("openpls")', b'exportRows("pls")'),
                ):
                    with urlopen(url + path, timeout=3) as response:
                        asset = response.read()
                        self.assertIn(expected, asset)
                        self.assertNotIn(removed, asset)
                with tempfile.TemporaryDirectory() as tmp:
                    self.assertFalse(server.page_ready.is_set())
                    server.session.root = Path(tmp)
                    (Path(tmp) / "config.xml").write_text(
                        "<config><survey_check><id_field>id</id_field><group_field>group</group_field>"
                        "<constructs>Q</constructs></survey_check></config>"
                    )
                    req = Request(
                        url + "upload",
                        b"id,group,Q1,Q2\n001,A,2,3",
                        {"X-Session": server.session.token},
                    )
                    with urlopen(req, timeout=3) as response:
                        self.assertEqual(json.load(response)["rows"][0]["id"], "001")
                    self.assertTrue(server.page_ready.is_set())
            finally:
                server.shutdown()
                thread.join()

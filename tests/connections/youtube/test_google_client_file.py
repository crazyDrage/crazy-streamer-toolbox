import json
import unittest

from streamer_toolbox.connections.youtube.google_client_file import client_fields

DEFAULT = "http://localhost:17564"


def _file(kind: str, **client) -> bytes:
    return json.dumps({kind: {"client_id": "id.apps.googleusercontent.com", "client_secret": "GOCSPX-abc",
                              "project_id": "p", **client}}).encode()


class TestGoogleClientFile(unittest.TestCase):
    def test_a_desktop_app_gives_id_and_secret_and_keeps_the_address(self) -> None:
        fields = client_fields(_file("installed", redirect_uris=["http://localhost"]), DEFAULT)
        self.assertEqual({"client_id": "id.apps.googleusercontent.com", "client_secret": "GOCSPX-abc"}, fields)

    def test_a_web_client_that_lists_the_address_keeps_it(self) -> None:
        fields = client_fields(_file("web", redirect_uris=["http://localhost:17564/"]), DEFAULT)
        self.assertNotIn("redirect_url", fields)

    def test_a_web_client_with_another_address_on_this_pc_takes_that_one(self) -> None:
        fields = client_fields(_file("web", redirect_uris=["https://example.com/cb", "http://127.0.0.1:8099"]),
                               DEFAULT)
        self.assertEqual("http://127.0.0.1:8099", fields["redirect_url"])

    def test_a_web_client_without_an_address_on_this_pc_says_what_to_do(self) -> None:
        with self.assertRaisesRegex(ValueError, "Desktop app"):
            client_fields(_file("web", redirect_uris=["https://example.com/cb"]), DEFAULT)

    def test_a_file_from_windows_notepad_with_a_bom_is_read(self) -> None:
        self.assertIn("client_id", client_fields(b"\xef\xbb\xbf" + _file("installed"), DEFAULT))

    def test_other_files_are_refused_in_words(self) -> None:
        for data in (b"not json", b"[1, 2]", json.dumps({"installed": {"client_id": "x"}}).encode(),
                     json.dumps({"type": "service_account"}).encode()):
            with self.subTest(data=data), self.assertRaises(ValueError):
                client_fields(data, DEFAULT)

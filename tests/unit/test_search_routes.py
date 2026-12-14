"""Tests for the Add New page: it acquires songs and flags ones already held."""

import json
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask
from flask_babel import Babel

from pikaraoke.lib.singer_manager import SINGER_NAME_MAX_LENGTH
from pikaraoke.lib.youtube_dl import SearchResult
from pikaraoke.routes.search import search_bp
from pikaraoke.routes.search_api import search_api_bp
from tests.conftest import make_route_app

HELD = SearchResult("Held Song", "https://youtu.be/aaaaaaaaaaa", "aaaaaaaaaaa", "Chan", "3:21")
MISSING = SearchResult(
    "Missing Song", "https://youtu.be/zzzzzzzzzzz", "zzzzzzzzzzz", "Chan", "4:05"
)

# The rendered elements, not the bare class name -- that also appears in the page's CSS.
# The row carries the queue-or-not intent, so there is no global toggle to read.
QUEUE_BUTTON = 'class="button is-success search_result_items_download" data-queue="1"'
SAVE_BUTTON = 'class="button search_result_items_download" data-queue=""'


@pytest.fixture
def app():
    return make_route_app(
        search_bp,
        [
            ("/", "home.home"),
            ("/queue", "queue.queue"),
            ("/browse", "files.browse"),
            ("/info", "info.info"),
            ("/api/download", "search_api.download"),
            ("/api/preview", "search_api.preview"),
        ],
    )


def _rows(response):
    """The rendered result rows only.

    The page's script block builds the in-library markup client-side for songs
    that finish downloading, so a whole-body search matches text that is not on
    screen.
    """
    body = response.data.decode()
    start = body.index('<ul id="search-results"')
    return body[start : body.index("</ul>", start)]


def _search(client, results, library_matches):
    k = MagicMock()
    k.db.get_paths_by_youtube_ids.return_value = library_matches
    with (
        patch("pikaraoke.routes.search.get_karaoke_instance", return_value=k),
        patch("pikaraoke.routes.search.get_site_name", return_value="PiKaraoke"),
        patch("pikaraoke.routes.search.get_search_results", return_value=results),
    ):
        return client.get("/search?search_string=whatever"), k


class TestAcquisitionOnly:
    def test_page_renders_without_the_local_library_dropdown(self, client):
        response, _ = _search(client, [MISSING], {})
        body = response.data.decode()
        assert response.status_code == 200
        assert "selectize" not in body
        # The removed dropdown was the only element naming this field; the shared
        # queueing script in base.html posts it, so the bare name now matches that.
        assert 'id="song_to_add"' not in body
        assert "search_string_input" in body

    def test_autocomplete_endpoint_is_gone(self, client):
        assert client.get("/autocomplete?q=abba").status_code == 404


class TestLibraryMatches:
    def test_looked_up_once_for_the_whole_page(self, client):
        _, k = _search(client, [HELD, MISSING], {})
        k.db.get_paths_by_youtube_ids.assert_called_once_with(["aaaaaaaaaaa", "zzzzzzzzzzz"])

    def test_not_queried_when_there_are_no_results(self, client):
        with (
            patch("pikaraoke.routes.search.get_karaoke_instance") as get_k,
            patch("pikaraoke.routes.search.get_site_name", return_value="PiKaraoke"),
        ):
            client.get("/search")
            get_k.return_value.db.get_paths_by_youtube_ids.assert_not_called()

    def test_held_song_offers_a_queue_action_instead_of_a_download(self, client):
        response, _ = _search(client, [HELD], {"aaaaaaaaaaa": "/songs/Held Song.mp4"})
        rows = _rows(response)
        assert "In library" in rows
        assert "add-song-link" in rows
        assert QUEUE_BUTTON not in rows
        assert SAVE_BUTTON not in rows

    def test_missing_song_offers_both_queue_and_save(self, client):
        """The row carries the intent, so there is no global queue-once-downloaded toggle."""
        response, _ = _search(client, [MISSING], {})
        rows = _rows(response)
        assert "In library" not in rows
        assert QUEUE_BUTTON in rows
        assert SAVE_BUTTON in rows

    def test_no_global_queue_toggle_remains(self, client):
        """The removed checkboxes were #add-to-queue-direct and #add-to-queue-search."""
        response, _ = _search(client, [MISSING], {})
        assert "add-to-queue" not in response.data.decode()

    def test_a_mixed_page_renders_both(self, client):
        response, _ = _search(client, [HELD, MISSING], {"aaaaaaaaaaa": "/songs/Held Song.mp4"})
        rows = _rows(response)
        assert "In library" in rows
        assert "add-song-link" in rows
        assert QUEUE_BUTTON in rows
        assert SAVE_BUTTON in rows

    def test_every_result_field_reaches_the_row(self, client):
        """The download script reads value= and data-ytTitle, so a dropped field
        breaks downloading at click time on a page that still looks correct."""
        response, _ = _search(client, [MISSING], {})
        rows = _rows(response)
        assert 'data-ytTitle="Missing Song"' in rows
        assert 'value="https://youtu.be/zzzzzzzzzzz"' in rows
        assert "vi/zzzzzzzzzzz/mqdefault.jpg" in rows
        assert "4:05" in rows
        assert "Chan" in rows


class TestDownloadRequiresName:
    """A download must carry a name, the same invariant as the queue add: the
    song is attributed the moment it is requested."""

    @pytest.fixture
    def api_client(self):
        app = Flask(__name__)
        Babel(app)
        app.register_blueprint(search_api_bp)
        return app.test_client()

    def _download(self, client, body):
        return client.post("/api/download", data=json.dumps(body), content_type="application/json")

    @pytest.mark.parametrize("name", ["", "   ", "\t"])
    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_blank_name_refused(self, mock_get_instance, api_client, name):
        body = {
            "song_url": "https://youtu.be/dQw4w9WgXcQ",
            "song_title": "T",
            "song_added_by": name,
        }

        assert self._download(api_client, body).status_code == 422
        # Validation refuses before the view runs, so no download is queued.
        mock_get_instance.assert_not_called()

    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_absent_name_refused(self, mock_get_instance, api_client):
        body = {"song_url": "https://youtu.be/dQw4w9WgXcQ", "song_title": "T"}

        assert self._download(api_client, body).status_code == 422
        mock_get_instance.assert_not_called()

    @pytest.mark.parametrize(
        "bad_name",
        [
            '<img src=x onerror="console.log(document.domain)">',
            "Alice <script>",
            "Bob > Carol",
            "x" * (SINGER_NAME_MAX_LENGTH + 1),
        ],
    )
    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_angle_brackets_or_overlong_name_refused(self, mock_get_instance, api_client, bad_name):
        body = {
            "song_url": "https://youtu.be/dQw4w9WgXcQ",
            "song_title": "T",
            "song_added_by": bad_name,
        }

        assert self._download(api_client, body).status_code == 422
        mock_get_instance.assert_not_called()

    @pytest.mark.parametrize(
        "bad_url",
        [
            "--batch-file=/etc/hostname",
            "--config-locations=/etc/passwd",
            "http://127.0.0.1:8080/internal",
            "https://evil.com/watch?v=dQw4w9WgXcQ",
            "https://www.youtube.com/watch?v=short",
        ],
    )
    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_non_youtube_or_option_song_url_refused_on_download(
        self, mock_get_instance, api_client, bad_url
    ):
        body = {"song_url": bad_url, "song_title": "T", "song_added_by": "Tester"}

        assert self._download(api_client, body).status_code == 422
        mock_get_instance.assert_not_called()

    @pytest.mark.parametrize(
        "bad_url",
        [
            "--batch-file=/etc/hostname",
            "http://127.0.0.1:8080/internal",
            "https://evil.com/watch?v=dQw4w9WgXcQ",
        ],
    )
    @patch("pikaraoke.routes.search_api.get_stream_url")
    def test_non_youtube_or_option_url_refused_on_preview(
        self, mock_get_stream_url, api_client, bad_url
    ):
        assert api_client.get(f"/api/preview?url={bad_url}").status_code == 422
        mock_get_stream_url.assert_not_called()

    @pytest.mark.parametrize(
        "input_url",
        [
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ?si=abc",
            "https://www.youtube.com/v/dQw4w9WgXcQ",
            "dQw4w9WgXcQ",
        ],
    )
    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_valid_youtube_url_or_id_canonicalized_on_download(
        self, mock_get_instance, api_client, input_url
    ):
        body = {"song_url": input_url, "song_title": "T", "song_added_by": "Tester"}

        resp = self._download(api_client, body)
        assert resp.status_code == 200
        mock_get_instance.return_value.download_manager.queue_download.assert_called_once_with(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False, "Tester", "T"
        )


class TestSearchPagination:
    """Pagination on /search returns non-overlapping results across pages."""

    def test_next_page_returns_distinct_results_without_duplicates(self, client):
        k = MagicMock()
        k.db.get_paths_by_youtube_ids.return_value = {}
        k.preferences.get_or_default.side_effect = lambda key: (
            2 if key == "youtube_search_results" else None
        )

        batch_page_1 = [
            SearchResult(
                "Song 1", "https://youtube.com/watch?v=vid00000001", "vid00000001", "Ch1", "3:00"
            ),
            SearchResult(
                "Song 2", "https://youtube.com/watch?v=vid00000002", "vid00000002", "Ch2", "3:10"
            ),
            SearchResult(
                "Song 3", "https://youtube.com/watch?v=vid00000003", "vid00000003", "Ch3", "3:20"
            ),
        ]
        # Page 2 returns overlapping vid00000002 + new results vid00000004 & vid00000005
        batch_page_2 = [
            SearchResult(
                "Song 2", "https://youtube.com/watch?v=vid00000002", "vid00000002", "Ch2", "3:10"
            ),
            SearchResult(
                "Song 3", "https://youtube.com/watch?v=vid00000003", "vid00000003", "Ch3", "3:20"
            ),
            SearchResult(
                "Song 4", "https://youtube.com/watch?v=vid00000004", "vid00000004", "Ch4", "3:30"
            ),
            SearchResult(
                "Song 5", "https://youtube.com/watch?v=vid00000005", "vid00000005", "Ch5", "3:40"
            ),
        ]

        with (
            patch("pikaraoke.routes.search.get_karaoke_instance", return_value=k),
            patch("pikaraoke.routes.search.get_site_name", return_value="Meu Karaokê"),
            patch(
                "pikaraoke.routes.search.get_search_results",
                side_effect=[batch_page_1, batch_page_2],
            ),
        ):
            r1 = client.get("/search?search_string=evidencias")
            assert r1.status_code == 200
            html1 = r1.get_data(as_text=True)
            assert "vid00000001" in html1
            assert "vid00000002" in html1
            assert "vid00000003" not in html1
            assert "page=2" in html1

            r2 = client.get("/search?search_string=evidencias&page=2")
            assert r2.status_code == 200
            html2 = r2.get_data(as_text=True)
            # Zero overlap with page 1
            assert "vid00000001" not in html2
            assert "vid00000002" not in html2
            # Page 2 shows the next distinct results
            assert "vid00000003" in html2
            assert "vid00000004" in html2
            assert "page=1" in html2

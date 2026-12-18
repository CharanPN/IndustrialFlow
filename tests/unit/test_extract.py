import json
from unittest.mock import Mock

import pytest
import requests

from pipeline import config, extract


def test_csv(tmp_path):
    path = tmp_path / "source.csv"
    with pytest.raises(extract.ExtractionError, match="Cannot read"):
        extract.read_csv(path)
    path.write_bytes(config.FIXTURE.read_bytes())
    assert extract.read_csv(path)[0]["UDI"] == "1"
    path.write_text("UDI\n1\n")
    with pytest.raises(extract.ExtractionError, match="required CSV columns"):
        extract.read_csv(path)
    path.write_text("UDI,Type\n1,L,extra\n")
    with pytest.raises(extract.ExtractionError, match="more fields"):
        extract.read_csv(path)


@pytest.mark.parametrize("error", [requests.Timeout, requests.ConnectionError])
def test_request_errors(error, tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", Mock(side_effect=error))
    with pytest.raises(extract.ExtractionError, match="cursor 0"):
        extract.fetch_api("url", 0, tmp_path)


@pytest.mark.parametrize("status,body,message", [(503, b"", "503"), (200, b"bad", "invalid JSON"),
                                                 (200, b"[]", "readings list"),
                                                 (200, b'{"readings":[NaN]}', "invalid JSON")])
def test_bad_response(status, body, message, tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", Mock(return_value=Mock(status_code=status, content=body)))
    with pytest.raises(extract.ExtractionError, match=message):
        extract.fetch_api("url", 0, tmp_path)


def test_pages(tmp_path, monkeypatch):
    pages = [[{"reading_id": 3}], [{"reading_id": 7}], []]
    bodies = [json.dumps({"readings": page}).encode() for page in pages]
    get = Mock(side_effect=[Mock(status_code=200, content=b) for b in bodies])
    monkeypatch.setattr(requests, "get", get)
    assert extract.fetch_api("url", 2, tmp_path) == pages[0] + pages[1]
    assert [call.kwargs["params"]["after_id"] for call in get.call_args_list] == [2, 3, 7]
    assert all(call.kwargs["timeout"] > 0 for call in get.call_args_list)
    assert sorted(p.read_bytes() for p in tmp_path.iterdir()) == sorted(bodies)


@pytest.mark.parametrize("rows", [[{}], [None], [{"reading_id": True}], [{"reading_id": 2}],
                                  [{"reading_id": 4}, {"reading_id": 3}]])
def test_invalid_cursor(rows):
    with pytest.raises(extract.ExtractionError):
        extract.next_cursor(rows, 2)

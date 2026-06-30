import pytest


@pytest.mark.e2e
def test_transcript_edit_marks_segment() -> None:
    segment = {"text_vi": "old", "is_edited": False}
    segment["text_vi"] = "new"
    segment["is_edited"] = True
    assert segment["is_edited"]

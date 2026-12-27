"""Work of Mistral on the training data, without calling the API."""
import json
from collections import Counter

import pytest

from ml import clean_dataset, mistral, review
from ml.clean import Example
from ml.clean_corpora import Sentence


class Reader:
    """A client that always chooses the same reading."""

    def __init__(self, reading):
        self.reading, self.requests = reading, []

    def ask(self, system, user, temperature):
        self.requests.append(user)
        rows = [json.loads(line) for line in user.splitlines()]
        return "\n".join(json.dumps({"id": row["id"], "reading": self.reading}) for row in rows)


def ask(name="tatoeba:1:3"):
    return mistral.question(name, "この方です", 2, 3, ("かた", "ほう"), ("がた",))


def test_mistral_can_only_drop_examples():
    answers = ("かた", "ほう", "?", None)
    dropped = {review_: [clean_dataset.is_dropped("かた", answer, review_) for answer in answers]
               for review_ in clean_dataset.REVIEWS}
    assert list(dropped.values()) == [[False] * 4, [False, True, False, False], [False, True, True, False]]


def test_mistral_does_not_see_the_corpus_reading():
    reordered = mistral.question("tatoeba:1:3", "この方です", 2, 3, ("ほう", "かた"), ("がた",))
    assert reordered == ask()
    row = json.loads(mistral.request_text([ask()]))
    assert set(row) == {"id", "text", "options"} and row["text"] == "この【方】です"


def test_answers_are_saved_and_not_asked_again(tmp_path):
    client, path = Reader("かた"), tmp_path / "a.jsonl"
    quiet = lambda text: None  # noqa: E731
    assert mistral.choose_readings(client, [ask()], path, quiet) == {"tatoeba:1:3": "かた"}
    mistral.choose_readings(client, [ask()], path, quiet)
    assert len(client.requests) == 1


def test_answers_out_of_the_options_are_not_used():
    answer = '{"id": 1, "reading": "ぽう"}\n{"id": 2, "reading": "かた"}'
    assert mistral.valid_answers(answer, [ask()]) == {}
    assert mistral.valid_answers('{"id": 1, "reading": "ほう"}\n{"id": 1, "reading": "かた"}', [ask()]) == {}


def test_mistral_stops_at_the_spending_limit(tmp_path, monkeypatch):
    client = mistral.Mistral("clave", tmp_path / "gasto.json", limit=1.0)
    answer = {"usage": {"prompt_tokens": 2_000_000, "completion_tokens": 0}, "choices": [{"message": {"content": "x"}}]}
    monkeypatch.setattr(client, "_send", lambda body: answer)
    assert client.ask("", "", 0) == "x"
    with pytest.raises(mistral.Stop):
        client.ask("", "", 0)
    with pytest.raises(mistral.Stop):
        mistral.Mistral("clave", tmp_path / "gasto.json", limit=1.0).ask("", "", 0)


def test_exam_counts_accepted_and_detected_readings():
    answers = {"a": "x", "b": "y", "c": "z"}
    assert mistral.exam_result({"a": "x", "b": "x"}, {"c": "w", "d": "w"}, answers) == (0.5, 0.5)


@pytest.mark.mecab
def test_wikinews_candidates_never_come_from_the_current_model(monkeypatch):
    pytest.importorskip("fugashi")
    from furiganar import model

    monkeypatch.setattr(model.ReadingModel, "load", lambda *a, **k: pytest.fail("se ha leído el modelo de la app"))
    sentences = [Sentence("wikinews", "u", "この方が会場に来た。", [])]
    questions, points = review.wikinews_questions(sentences, {"方": ["ほう", "かた"]}, lambda chunk: ["がた"])
    assert [(q.start, set(q.options)) for q in questions] == [(2, {"ほう", "かた", "がた"})]
    assert [point.reading for point in points.values()] == [""]


def test_wikinews_doubts_are_dropped():
    point = Example("wikinews", "u", "この方です", 2, 3, "方", "", "ほう", ())
    assert [e.reading for e in review.answered({"a": point, "b": point, "c": point}, {"a": "かた", "b": "?"})] == ["かた"]


def test_doubts_leave_out_what_cannot_be_in_the_model(monkeypatch):
    def row(corpus, reading, place=0):
        return [corpus, "train", str(place), f"{corpus}{reading}{place}", "0", "1", "方", reading, "ほう", ""]

    counts = {"ndl": {"train": {"方": Counter({"かた": 5000, "ざま": 20})}}}
    rows = [row("ndl", "かた", 1), row("ndl", "かた", 99), row("ndl", "ざま"), row("tatoeba", "かた"), row("ita", "ほう")]
    readings, questions = review.doubts(rows, counts, {})
    assert [q.sentence for q in questions] == ["tatoebaかた0", "ndlかた1"] and len(readings) == 2
    monkeypatch.setattr(review, "MOST_DOUBTS", 1)
    assert [q.sentence for q in review.doubts(rows, counts, {})[1]] == ["tatoebaかた0"]

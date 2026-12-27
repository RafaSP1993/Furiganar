"""The work of Mistral on the training data: ``python -m ml.review exam | doubts | wikinews``.

Mistral only drops examples of the corpora with readings; it never changes their labels.
"""

import gzip
import json
import random
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path

from furiganar.readings import ReadingAnalyzer
from ml import clean_corpora as corpora
from ml import clean_dataset, clean_partition, mistral
from ml.clean import Cleaner, Example, Spelling, raw_counts
from ml.clean_corpora import Sentence
from ml.decisions import DecisionRecorder

DATA = corpora.DATA
SPENDING = DATA / "mistral_gasto.json"
EXAM, EXAM_RESULT = DATA / "mistral_examen.jsonl", DATA / "mistral_examen_resultado.json"
DOUBTS = DATA / "mistral_dudas.jsonl"
WIKINEWS_ANSWERS = DATA / "mistral_wikinews.jsonl"
AGREED, TAMPERED = 400, 100
PASS = 0.95
MOST_PER_WORD = 4
# Of the capped corpora: examples of each reading, and the times in train that make it usual.
CAP, USUAL = 50, 1000
# With the rest of the work it stays under the spending limit.
MOST_DOUBTS = 60_000
WIKINEWS_QUESTIONS = 10_000
WIKINEWS_PER_WORD = 60
LONGEST_SENTENCE = 120


def known_readings(counts: clean_dataset.PartCounts) -> dict[str, list[str]]:
    """Return ``{chunk: readings}`` of the training corpora, the most usual first."""
    total: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for corpus, parts in counts.items():
        minimum = clean_dataset.MINIMUM_CAPPED if corpus in clean_dataset.CAPPED else 1
        for chunk, readings in clean_dataset.merged(parts).items():
            total[chunk].update({reading: number for reading, number in readings.items() if number >= minimum})
    return {chunk: [reading for reading, _ in readings.most_common()] for chunk, readings in total.items()}


def agreed_examples(known: dict[str, list[str]]) -> list[Example]:
    """Return the ambiguous readings that Tanaka and Tatoeba give in the same way to the same sentence."""
    tanaka = {sentence.text: sentence for sentence in corpora.read_tanaka()}
    both = []
    for sentence in corpora.read_tatoeba():
        if sentence.text in tanaka:
            both.append((sentence, tanaka[sentence.text]))
    cleaner = Cleaner(Spelling(raw_counts(sentence for pair in both for sentence in pair)))
    out = []
    for first, second in both:
        others = {(example.start, example.reading) for example in cleaner.clean(second)}
        out += [example for example in cleaner.clean(first)
                if (example.start, example.reading) in others and len(known.get(example.chunk, ())) >= 2]
    return out


def exam(client: mistral.Client, known: dict[str, list[str]], path: Path = EXAM) -> tuple[float, float]:
    """Ask for readings that are known to be good, and for others changed on purpose."""
    examples = agreed_examples(known)
    random.Random(0).shuffle(examples)
    per_word: Counter[str] = Counter()
    agreed: dict[str, str] = {}
    tampered: dict[str, str] = {}
    questions = []
    for example in examples:
        if per_word[example.chunk] >= MOST_PER_WORD or len(agreed) + len(tampered) == AGREED + TAMPERED:
            continue
        per_word[example.chunk] += 1
        name = clean_dataset.name_of("examen", example.sentence, example.start)
        options = known[example.chunk]
        if len(tampered) < TAMPERED:
            wrong = random.Random(name).choice([reading for reading in options if reading != example.reading])
            tampered[name] = wrong
            needed = [wrong, example.reading]
        else:
            agreed[name] = example.reading
            needed = [example.reading]
        questions.append(mistral.question(name, example.sentence, example.start, example.end, needed, options))
    answers = mistral.choose_readings(client, questions, path)
    for item in questions:
        if item.name in agreed and answers.get(item.name) != agreed[item.name]:
            print(f"  {item.sentence[:item.start]}【{item.sentence[item.start:item.end]}】{item.sentence[item.end:]} · "
                  f"corpus {agreed[item.name]} · Mistral {answers.get(item.name)}")
    return mistral.exam_result(agreed, tampered, answers)


def passed() -> bool:
    if not EXAM_RESULT.exists():
        return False
    result = json.loads(EXAM_RESULT.read_text(encoding="utf-8"))
    return bool(result["aciertos"] >= PASS and result["detectadas"] >= PASS)


def doubts(rows: Iterable[list[str]], counts: clean_dataset.PartCounts, known: dict[str, list[str]]
           ) -> tuple[dict[str, str], list[mistral.Question]]:
    """Return the examples whose reading is not MeCab's, and the questions about them, the most useful first.

    The corpora without a cap go first. The capped ones give millions of examples: only the first of each reading, and
    of the readings that are usual enough to be in the model.
    """
    readings: dict[str, str] = {}
    ordered: list[tuple[int, int, mistral.Question]] = []
    in_train = {corpus: parts.get("train", {}) for corpus, parts in counts.items()}
    for corpus, _, place, sentence, start, end, chunk, reading, mecab, _ in rows:
        capped = corpus in clean_dataset.CAPPED
        usual = in_train.get(corpus, {}).get(chunk, Counter())[reading] >= USUAL
        if reading == mecab or corpus == "tanaka_pd" or capped and (int(place) >= CAP or not usual):
            continue
        name = clean_dataset.name_of(corpus, sentence, int(start))
        readings[name] = reading
        options = mistral.question(name, sentence, int(start), int(end), (reading, mecab), known.get(chunk, ()))
        ordered.append((int(capped), int(place), options))
    ordered.sort(key=lambda item: item[:2])
    return readings, [item for _, _, item in ordered][:MOST_DOUBTS]


def review_doubts(client: mistral.Client, known: dict[str, list[str]]) -> set[str]:
    """Ask, without the reading of the corpus, about the examples where it is not MeCab's. Return those to drop."""
    readings, questions = doubts(clean_dataset.read_rows(), clean_dataset.load_counts(), known)
    print(f"{len(readings)} lecturas dudosas; se preguntan {len(questions)}")
    return mistral.dropped(readings, mistral.choose_readings(client, questions, DOUBTS))


def wikinews_questions(sentences: Iterable[Sentence], known: dict[str, list[str]],
                       dictionary: Callable[[str], list[str]]) -> tuple[list[mistral.Question], dict[str, Example]]:
    """Return the questions about Wikinews and their points. The options come from the training corpora and MeCab."""
    recorder = DecisionRecorder()
    asked: Counter[str] = Counter()
    seen: set[str] = set()
    questions: list[mistral.Question] = []
    points: dict[str, Example] = {}
    for sentence in sentences:
        if len(questions) >= WIKINEWS_QUESTIONS:
            break
        if sentence.text in seen or len(sentence.text) > LONGEST_SENTENCE:
            continue
        seen.add(sentence.text)
        for point in recorder.analyze(sentence.text)[0]:
            readings = known.get(point.chunk, [])
            if len(readings) < 2 or asked[point.chunk] >= WIKINEWS_PER_WORD:
                continue
            asked[point.chunk] += 1
            name = clean_dataset.name_of("wikinews", sentence.text, point.start)
            others = readings + dictionary(point.chunk)
            questions.append(mistral.question(name, sentence.text, point.start, point.end, (point.mecab,), others))
            points[name] = Example("wikinews", sentence.unit, sentence.text, point.start, point.end, point.chunk, "",
                                   point.mecab, point.context)
    return questions, points


def answered(points: dict[str, Example], answers: dict[str, str]) -> list[Example]:
    """Give each point the reading that Mistral chose. The doubts are dropped."""
    return [example._replace(reading=answers[name]) for name, example in points.items()
            if answers.get(name, mistral.DOUBT) != mistral.DOUBT]


def label_wikinews(client: mistral.Client, known: dict[str, list[str]], path: Path) -> None:
    watch = clean_partition.watcher()
    sentences = [s for s in corpora.read_wikinews(path) if not watch.search(s.text)]
    # A fixed random order, so that the questions are not all from the oldest articles.
    sentences.sort(key=lambda sentence: clean_partition.digest(sentence.text))
    questions, points = wikinews_questions(sentences, known, ReadingAnalyzer().dictionary_readings)
    print(f"{len(sentences)} frases de Wikinews; {len(questions)} lecturas que preguntar")
    found = answered(points, mistral.choose_readings(client, questions, WIKINEWS_ANSWERS))
    with gzip.open(clean_dataset.EXTRA['wikinews'], "wt", encoding="utf-8", newline="\n") as file:
        file.write(clean_dataset.COLUMNS)
        file.writelines(clean_dataset.row("train", 0, example) for example in found)
    print(f"{len(found)} lecturas de Wikinews")


def main(command: str) -> None:
    client = mistral.Mistral.from_environment(SPENDING)
    known = known_readings(clean_dataset.load_counts())
    try:
        if command == "exam":
            good, wrong = exam(client, known)
            EXAM_RESULT.write_text(json.dumps({"aciertos": good, "detectadas": wrong}), encoding="utf-8")
            print(f"Aciertos: {good:.1%} · lecturas cambiadas detectadas: {wrong:.1%} · pasa: {passed()}")
        elif not passed():
            sys.exit("Mistral no ha pasado el examen previo: no revisa los corpus")
        elif command == "doubts":
            names = review_doubts(client, known)
            clean_dataset.DROPPED.write_text("".join(f"{name}\n" for name in sorted(names)), encoding="utf-8")
            print(f"{len(names)} ejemplos quitados: {dict(Counter(name.split(':')[0] for name in names))}")
        else:
            label_wikinews(client, known, corpora.WIKINEWS)
    finally:
        print(f"Gasto acumulado: {client.dollars:.2f} $")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("exam", "doubts", "wikinews"):
        sys.exit("Uso: python -m ml.review exam | doubts | wikinews")
    main(sys.argv[1])

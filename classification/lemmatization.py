import re
from collections import Counter
from functools import lru_cache

from django.core.exceptions import ImproperlyConfigured

from django.conf import settings

MAX_N = 3

# Tokens with these POS tags end the current run of words, so no n-gram can
# contain or span across them (punctuation, numerals, symbols).
BREAK_POS = {"PUNCT", "NUM", "SYM"}

# A valid lemma is made of letters only, optionally joined by a hyphen or an
# apostrophe (e.g. "ptk", "szülői", "kft", "e-mail"). [^\W\d_] = any Unicode
# letter, so á, é, ő, ű etc. are all included.
WORD_RE = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*")
DIGIT_RE = re.compile(r"\d")

@lru_cache(maxsize=None)
def load_model():
    try:
        import spacy
    except ImportError as e:
        raise ImproperlyConfigured("ERROR: spaCy is not installed. Run: pip install huspacy") from e
    try:
        nlp = spacy.load(settings.MODEL_NAME)
    except OSError as e:
        raise ImproperlyConfigured(f"ERROR: the {settings.MODEL_NAME} model is not installed.\n"
                           f'Run: python -c "import huspacy; huspacy.download(\'{settings.MODEL_NAME}\')"'
       ) from e

    # Named entity recognition is not needed; switching it off saves time.
    unneeded = [name for name in ("ner",) if name in nlp.pipe_names]
    if unneeded:
        nlp.select_pipes(disable=unneeded)

    # Make sure sentence boundaries are available; add a rule-based
    # sentencizer only if the model itself does not set them.
    probe = nlp("Ez az első mondat. Ez a második mondat.")
    if not probe.has_annotation("SENT_START"):
        nlp.add_pipe("sentencizer", first=True)

    from spacy.lang.hu.stop_words import STOP_WORDS
    return nlp, frozenset(w.lower() for w in STOP_WORDS)


def word_runs(doc):
    """Yield lists of consecutive word lemmas. A run never crosses a sentence
    boundary, punctuation, a number or a symbol."""
    for sent in doc.sents:
        run = []
        for tok in sent:
            if tok.is_space:
                continue
            lemma = clean_lemma(tok)
            if lemma is None:
                if run:
                    yield run
                run = []
            else:
                run.append(lemma)
        if run:
            yield run


def ngrams_of_runs(runs, stopwords, max_n=MAX_N):
    """Count 1...max_n-grams in the runs. N-grams starting or ending with a
    stopword are dropped; stopwords inside a 3-gram are kept."""
    counts = Counter()
    for run in runs:
        length = len(run)
        for n in range(1, max_n + 1):
            for i in range(length - n + 1):
                if run[i] in stopwords or run[i + n - 1] in stopwords:
                    continue
                counts[" ".join(run[i:i + n])] += 1
    return counts

def clean_lemma(tok):
    """Lowercased lemma of a word token, or None if the token breaks n-grams."""
    if tok.is_punct or tok.pos_ in BREAK_POS or DIGIT_RE.search(tok.text):
        return None
    lemma = (tok.lemma_ or tok.text).strip().lower()
    lemma = lemma.strip(".")  # abbreviations: "Ptk." -> "ptk"
    if not WORD_RE.fullmatch(lemma):
        return None
    return lemma

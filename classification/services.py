import json
from collections import Counter, defaultdict

import anthropic

from classification.lookups import create_ambiguous_keyword_dictionary, get_rules
from case.models import Case, Category
from classification.models import Classification, ClassificationMode
from classification.lemmatization import load_model, ngrams_of_runs, word_runs

from classification.prompt import build_prompt_and_schema
from config import settings
from evaluation.models import EvalClassification

# RULE-BASED
AMBIGUOUS = create_ambiguous_keyword_dictionary()
MIN_WINNING_SCORE = 1000
MIN_DIFF_RATIO = 2 # winner needs at least double the score than the second lace

# LLM
client = anthropic.Anthropic(
    api_key=settings.ANTHROPIC_API_KEY,
    # timeout
    max_retries=1,
)

def extract_ngrams(nlp,stopwords, text):
    text = " ".join(text.split())          # collapsing multiple spaces or tabs into one space
    doc = nlp(text)
    return ngrams_of_runs(word_runs(doc), stopwords)   # Counter: {"szülői felügyelet": 2, ...}

def pick_confident_category(points: Counter):
    """Return the top category if it wins clearly, otherwise return None"""
    ranked = points.most_common(2)
    if not ranked:
        return None, Case.FailureReason.LOW_SCORE

    winner, top_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0

    if top_score < MIN_WINNING_SCORE:
        print("top_score < MIN_WINNING_SCORE")
        return None, Case.FailureReason.LOW_SCORE
    if top_score < second_score * MIN_DIFF_RATIO:
        print("top_score < second_score * MIN_DIFF_RATIO")
        return None, Case.FailureReason.NO_CLEAR_WINNER
    return winner, None


def classify_rule(case, extra_phrases=(), allow_questions=True, is_test=False, **extra_fields):
    RULES = get_rules()
    nlp, stopwords = load_model()
    Model = EvalClassification if is_test else Classification

    ngrams = extract_ngrams(nlp, stopwords, case.description)
    ngrams.update(extra_phrases)

    points = Counter()
    rules_applied = []
    top_keywords = defaultdict(Counter)

    for ngram, count in ngrams.items():
        for category_id, (weight, rule_id) in RULES.get(ngram, {}).items():
            points[category_id] += weight * count
            top_keywords[category_id][ngram]+= weight * count
            rules_applied.append(rule_id)

    for key, value in points.items():
        cat = Category.objects.get(pk=key)
        print(f"{cat.name}: {value}")

    if allow_questions:
        unresolved = [
            kw for kw in ngrams
            if kw in AMBIGUOUS
               and not any(phrase in ngrams for phrase in AMBIGUOUS[kw])
        ]
        if unresolved:
            if not is_test:
                return Case.Status.MORE_INFORMATION_NEEDED, None, unresolved, None
            # During test, we create an EvalClassification object signaling that a follow-up question was needed and return it
            category_id = points.most_common(1)[0][0] if points else None
            classification = EvalClassification.objects.create(
                case=case,
                predicted_category=None,
                mode=ClassificationMode.RULE,
                points={str(cid): float(p) for cid, p in points.items()},
                top_keywords=[
                    {"keyword": kw, "count": ngrams[kw], "points": float(p)}
                    for kw, p in top_keywords[category_id].most_common(5)
                ],
                is_follow_up_asked=True,
                **extra_fields,
            )
            classification.rules_applied.set(rules_applied)
            return Case.Status.MORE_INFORMATION_NEEDED, classification, [], None


    category_id, failure_reason = pick_confident_category(points)

    if category_id is None:
        classification = Model.objects.create(
            case=case,
            predicted_category=None,
            mode=ClassificationMode.RULE,
            points={str(cid): float(p) for cid, p in points.items()},
            top_keywords=None,
            **extra_fields,
        )
        classification.rules_applied.set(rules_applied)
        return Case.Status.NOT_SUPPORTED, classification, [], failure_reason

    category = Category.objects.get(pk=category_id)

    classification = Model.objects.create(
        case=case,
        predicted_category=category,
        mode=ClassificationMode.RULE,
        points={str(cid): float(p) for cid, p in points.items()},
        top_keywords=[
            {"keyword": kw, "count": ngrams[kw], "points": float(p)}
            for kw, p in top_keywords[category_id].most_common(5)
        ],
        **extra_fields,
    )

    classification.rules_applied.set(rules_applied)

    return Case.Status.DONE, classification, [], failure_reason

def classify_llm(case, allow_questions=True, is_test=False, **extra_fields):
    Model = EvalClassification if is_test else Classification

    system_prompt, schema = build_prompt_and_schema()


    response = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=1024,
        system=system_prompt,
        messages=[
            {"role": "user",
             "content": f"<case_description>\n{case.description}\n</case_description>"},
        ],
        output_config={"format": {"type": "json_schema", "schema": schema}}
    )


    text = next(block.text for block in response.content if block.type == "text")
    contact = json.loads(text)

    if not allow_questions and contact["predicted_category"] == "több információ szükséges":
        contact["predicted_category"] = "nem támogatott"

    if contact["predicted_category"] == "több információ szükséges":
        follow_up_ids = contact["follow_up_questions"]
        classification = Model.objects.create(
            case=case,
            predicted_category=None,
            mode=ClassificationMode.LLM,
            reasoning=contact["reasoning"],
            **extra_fields
        )
        return Case.Status.MORE_INFORMATION_NEEDED, classification, follow_up_ids, None

    if contact["predicted_category"] == "nem támogatott":
        classification = Model.objects.create(
            case=case,
            predicted_category=None,
            mode=ClassificationMode.LLM,
            reasoning=contact["reasoning"],
            **extra_fields
        )
        return Case.Status.NOT_SUPPORTED, classification, [], Case.FailureReason.LLM_NOT_SUPPORTED

    category = Category.objects.get(name=contact["predicted_category"])


    classification = Model.objects.create(
        case=case,
        predicted_category=category,
        mode=ClassificationMode.LLM,
        reasoning = contact["reasoning"],
        **extra_fields
    )

    return Case.Status.DONE, classification, [], None


def process_case(case, **extra_fields):
    try:
        if case.mode == ClassificationMode.RULE:
            status, classification, unresolved, failure_reason = classify_rule(case, **extra_fields)
        else:
            status, classification, unresolved, failure_reason = classify_llm(case, **extra_fields)
    except (anthropic.APIConnectionError, anthropic.RateLimitError, anthropic.InternalServerError) as e:
        case.failure_reason = Case.FailureReason.TEMPORARY
        case.status = Case.Status.FAILED
        case.error = str(e)
        case.save(update_fields=["status", "error", "failure_reason"])
        return Case.Status.FAILED, None, []
    except Exception as e:
        case.failure_reason = Case.FailureReason.INTERNAL
        case.status = Case.Status.FAILED
        case.error = str(e)
        case.save(update_fields=["status", "error", "failure_reason"])
        return Case.Status.FAILED, None, []

    case.status = status
    case.failure_reason = failure_reason
    if classification is not None:
        case.predicted_category = classification.predicted_category
    case.save(update_fields=["status", "predicted_category", "failure_reason"])
    return status, classification, unresolved


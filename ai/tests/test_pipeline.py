from ai.rag.pipeline import run_answer
from ai.rag.programs import ProgramRef
from ai.rag.prompt import NOT_FOUND_TOKEN, build_prompt, detect_language, referenced_numbers,strip_markers
from ai.rag.retrieval import Hit


def make_hit(source: str = "s1", page: int = 1, score: float = 0.9) -> Hit:
    return Hit(source_id=source, title=f"Title {source}", page=page, url=f"https://example.org/{source}",
               date_checked="2026-12-15", content="Some official text about the rule. " * 20, score=score)


class Spy:
    """Records calls so tests can prove what was (not) called."""

    def __init__(self, result):
        self.result = result
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)
        return self.result


def never(*args):
    raise AssertionError("must not be called")


def known_program(_: int) -> ProgramRef:
    return ProgramRef(slug="prg-e01", scheme_slug="campus_france_eiffel")


def test_contract_shape_of_a_found_answer():
    result = run_answer("What is the age limit?", None, Spy([make_hit()]), Spy("The limit is 29 [1]."), never)
    assert set(result) == {"answer", "citations", "found"}
    assert result["found"] is True
    assert set(result["citations"][0]) == {"source", "page", "url", "snippet"}


def test_markers_removed_and_only_used_sources_are_cited():
    hits = [make_hit("a", 3), make_hit("b", 7)]
    result = run_answer("What is the age limit?", None, Spy(hits), Spy("Applicants must be 29 or younger [2]."), never)
    assert result["answer"] == "Applicants must be 29 or younger."
    assert [c["page"] for c in result["citations"]] == [7]
    assert result["citations"][0]["source"] == "Title b (checked 2026-12-15)"
    assert result["citations"][0]["url"] == "https://example.org/b"


def test_without_markers_all_retrieved_sources_are_cited_once_each():
    hits = [make_hit("a", 3), make_hit("a", 3), make_hit("b", 7)]
    result = run_answer("What is the age limit?", None, Spy(hits), Spy("The limit is 29."), never)
    assert result["found"] is True
    assert [(c["page"]) for c in result["citations"]] == [3, 7]

def test_strip_markers_removes_citation_numbers_and_asterisks():
    assert strip_markers("Only *some* schools [1] ask for it [2, 3].") == "Only some schools ask for it."

def test_empty_question_refuses_without_any_call():
    result = run_answer("   ", None, never, never, never)
    assert result["found"] is False and result["citations"] == []


def test_no_hit_above_threshold_refuses_and_llm_is_not_called():
    result = run_answer("What is the weather?", None, Spy([]), never, never)
    assert result["found"] is False and result["citations"] == []


def test_model_saying_not_found_gives_the_idk_state():
    result = run_answer("What is the age limit?", None, Spy([make_hit()]), Spy(f"`{NOT_FOUND_TOKEN}`"), never)
    assert result["found"] is False and result["citations"] == []


def test_refusal_is_in_the_language_of_the_question():
    fr = run_answer("Quel temps fera-t-il à Tunis demain ?", None, Spy([]), never, never)
    en = run_answer("What is the weather in Tunis?", None, Spy([]), never, never)
    assert fr["answer"].startswith("Je n'ai pas")
    assert en["answer"].startswith("I don't have")


def test_unknown_program_refuses_without_searching():
    result = run_answer("What is the age limit?", 999, never, never, Spy(None))
    assert result["found"] is False


def test_program_slugs_are_passed_to_the_retriever():
    retriever = Spy([make_hit()])
    run_answer("What is the age limit?", 12, retriever, Spy("29 [1]"), known_program)
    assert retriever.calls == [("What is the age limit?", "prg-e01", "campus_france_eiffel")]


def test_language_detection():
    assert detect_language("Combien de temps peut-on avoir vécu en Allemagne pour postuler à la bourse DAAD ?") == "fr"
    assert detect_language("Faut-il un superviseur pour candidater au doctorat ?") == "fr"
    assert detect_language("What English level is required for the Machine Learning master in Tübingen?") == "en"


def test_referenced_numbers_ignores_unknown_sources_and_handles_groups():
    assert referenced_numbers("A [2] and B [1, 3] and C [9] and D [2]", n_hits=3) == [2, 1, 3]


def test_prompt_contains_sources_question_and_refusal_rule():
    prompt = build_prompt("What is the age limit?", [make_hit("a", 3), make_hit("b", 7)])
    assert "[1] Title a (this text is from PAGE 3 of the document)" in prompt
    assert "[2] Title b (this text is from PAGE 7 of the document)" in prompt
    assert "What is the age limit?" in prompt
    assert NOT_FOUND_TOKEN in prompt
    assert "ONLY the numbered sources" in prompt

def test_prompt_forbids_hardening_conditions_and_adding_details():
    prompt = build_prompt("q", [make_hit()])
    assert "'some'" in prompt and "'if required'" in prompt
    assert "not written in the sources" in prompt

def test_prompt_asks_to_flag_differing_pages():
    prompt = build_prompt("q", [make_hit()])
    assert "different or incompatible conditions" in prompt
    assert "name the pages" in prompt
    assert "the stricter reading" in prompt

def test_prompt_never_asks_the_model_to_say_the_source_states():
    prompt = build_prompt("q", [make_hit()])
    assert "Never write 'the source states'" in prompt
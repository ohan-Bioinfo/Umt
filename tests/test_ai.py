from app import ai


def test_grounded_answer_cites_source(conn):
    r = ai.answer(conn, "What is the heterozygosity of the turtles?")
    assert r["mode"] == "extract" and r["citations"]
    assert "0.314" in r["answer"] and "0.323" in r["answer"]
    assert all(c["source"] for c in r["citations"])


def test_inbreeding_wild_vs_captive(conn):
    r = ai.answer(conn, "How inbred are wild versus captive turtles?")
    assert "3.9" in r["answer"] and "5.3" in r["answer"]


def test_unknown_question_is_refused_not_invented(conn):
    for q in ["What is the capital of France?", "How much does a sequencing run cost in ringgit?", "asdf qwer"]:
        r = ai.answer(conn, q)
        assert r["mode"] == "none" and r["citations"] == []
        assert "not in the hub data" in r["answer"]


def test_clinical_declined(conn):
    r = ai.answer(conn, "My turtle is sick, what treatment do you recommend?")
    assert r["mode"] == "declined" and r["citations"] == []


def test_llm_failure_falls_back(conn):
    def boom(ctx, q):
        raise TimeoutError()
    r = ai.answer(conn, "What sequencer was used?", llm=boom)
    assert r["mode"] == "extract" and "NovaSeq" in r["answer"]


def test_llm_answer_without_citation_is_rejected(conn):
    r = ai.answer(conn, "What sequencer was used?", llm=lambda c, q: "Probably a MinION.")
    assert r["mode"] == "extract"


def test_llm_with_citation_used(conn):
    r = ai.answer(conn, "What sequencer was used?", llm=lambda c, q: "NovaSeq X Plus [1].")
    assert r["mode"] == "llm"


def test_triage_suggests_and_lists_missing(conn):
    t = ai.triage(conn, dict(data_type="WGS", analysis="advise", summary="I want to study inbreeding in captive turtles", supervisor=""))
    assert t["suggested"][0]["key"] == "roh"
    joined = " ".join(t["missing"])
    assert "Number of samples" in joined and "Supervisor" in joined and "ethics" in joined


def test_triage_warns_on_datatype_mismatch(conn):
    t = ai.triage(conn, dict(data_type="WGS", analysis="microbiome", summary="gut bacteria of 10 turtles, data on the lab server, permit JPSM 2024", supervisor="Dr X"))
    assert any("16S" in w for w in t["warnings"])


def test_triage_flags_personal_and_clinical(conn):
    t = ai.triage(conn, dict(data_type="WGS", analysis="advise", summary="diagnose disease in patient records of 5 animals", supervisor="X"))
    assert len(t["flags"]) == 2


def test_proposal_check(conn):
    weak = ai.check_proposal(conn, dict(title="Turtles", aims="", methods="", data_needed="", timeline=""))
    assert weak["score"] < 30 and weak["level"] == "needs work" and len(weak["gaps"]) >= 4
    good = ai.check_proposal(conn, dict(
        title="Inbreeding in captive green turtles of Terengganu",
        aims="We will compare runs of homozygosity between wild nesting and captive green turtles to measure inbreeding and inform the captive breeding programme at the rehabilitation centre.",
        methods="Use the six existing whole genome sequences plus twelve new samples, call variants, detect runs of homozygosity and compare groups with a permutation test and report confidence intervals.",
        data_needed="Whole genome reads for eighteen adult females including the existing six ENA runs.",
        timeline="Months 1-3 sampling under the JPSM permit and ethics approval, months 4-8 sequencing and analysis, months 9-12 writing"))
    assert good["score"] >= 85 and good["suggested_analyses"][0]["key"] == "roh"
    assert good["related"]

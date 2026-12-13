from bench.graph.query import parse_question


def test_standard_template() -> None:
    q = parse_question(
        "Is the long-term rate of overall lymphocyst formation higher, lower, or the same "
        "when comparing retroperitoneal drainage to no drainage?"
    )
    assert q.outcome == "long-term rate of overall lymphocyst formation"
    assert (q.intervention, q.comparator) == ("retroperitoneal drainage", "no drainage")
    assert q.parsed


def test_population_is_split_off_the_comparator() -> None:
    q = parse_question(
        "Is the rate of clinician impression of cognitive change higher, lower, or the same when comparing "
        "cholinase inhibitors to placebo in patients with MS?"
    )
    assert (q.intervention, q.comparator, q.population) == (
        "cholinase inhibitors",
        "placebo",
        "patients with MS",
    )


def test_to_wins_over_with_inside_an_arm() -> None:
    q = parse_question(
        "Is the breast cancer detection rate in women with dense breasts higher, lower, or the same when comparing "
        "screening with a combination of mammography and ultrasonography to screening with mammography alone?"
    )
    assert (
        q.intervention
        == "screening with a combination of mammography and ultrasonography"
    )
    assert q.comparator == "screening with mammography alone"
    assert q.population == "women with dense breasts"


def test_variants_without_when_and_with_and_separator() -> None:
    q = parse_question(
        "Is pain relief at 48 hour higher, lower, or the same comparing paracetamol to placebo? "
    )
    assert (q.intervention, q.comparator) == ("paracetamol", "placebo")
    q2 = parse_question(
        "Is birth weight higher, lower, or the same when comparing caffeinated coffee and decaf coffee?"
    )
    assert (q2.outcome, q2.intervention, q2.comparator) == (
        "birth weight",
        "caffeinated coffee",
        "decaf coffee",
    )
    q3 = parse_question(
        "Is TSS lower, higher, or the same when comparing Alpha-lipoic acid with placebo?"
    )
    assert (q3.intervention, q3.comparator) == ("Alpha-lipoic acid", "placebo")


def test_unparseable_question_keeps_text_as_outcome() -> None:
    q = parse_question("What helps headaches?")
    assert not q.parsed and q.outcome == "What helps headaches?"

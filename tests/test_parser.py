from pathlib import Path
from gjf_editor.parser import GJFParser


def test_parse_single_section():
    parser = GJFParser()
    file_path = Path("tests/fixtures/single_section.gjf")
    sections = parser.parse_file(file_path)

    assert len(sections) == 1
    section = sections[0]
    assert section.section_number == 0
    assert not section.is_link_section
    assert section.keyword_section is not None
    keyword_section = section.keyword_section
    assert keyword_section.section_type == "opt"
    assert "opt" in keyword_section.keywords
    assert "freq" in keyword_section.keywords


def test_parse_multi_section():
    parser = GJFParser()
    file_path = Path("tests/fixtures/multi_section.gjf")
    sections = parser.parse_file(file_path)

    assert len(sections) == 3

    # First section (opt)
    assert sections[0].section_number == 0
    assert not sections[0].is_link_section
    assert sections[0].keyword_section is not None
    assert sections[0].keyword_section.section_type == "opt"

    # Second section (td)
    assert sections[1].section_number == 1
    assert sections[1].is_link_section
    assert sections[1].keyword_section is not None
    assert sections[1].keyword_section.section_type == "td"

    # Third section (opt + td)
    assert sections[2].section_number == 2
    assert sections[2].is_link_section
    assert sections[2].keyword_section is not None
    assert sections[2].keyword_section.section_type == "opt"
    assert "td" in sections[2].keyword_section.parameters


def test_parse_unknown_section():
    parser = GJFParser()
    file_path = Path("tests/fixtures/unknown_section.gjf")
    sections = parser.parse_file(file_path)

    assert len(sections) == 1
    assert sections[0].keyword_section is not None
    assert sections[0].keyword_section.section_type == "unknown"
    assert "opt" not in sections[0].keyword_section.keywords
    assert "td" not in sections[0].keyword_section.parameters


def test_extract_keywords():
    parser = GJFParser()
    file_path = Path("tests/fixtures/single_section.gjf")
    sections = parser.parse_file(file_path)

    assert sections[0].keyword_section is not None
    keyword_section = sections[0].keyword_section
    keywords = keyword_section.keywords

    # O parser separa keywords com parâmetros
    expected_keywords = ["opt", "freq", "b3lyp/6-31g(d)", "scrf", "empiricaldispersion"]
    for expected in expected_keywords:
        assert expected in keywords

    # Verificar parâmetros
    assert "scrf" in keyword_section.parameters
    assert keyword_section.parameters["scrf"] == "scrf=(smd,solvent=water)"
    assert "empiricaldispersion" in keyword_section.parameters
    assert keyword_section.parameters["empiricaldispersion"] == "gd3"


def test_parameters_extraction():
    parser = GJFParser()
    file_path = Path("tests/fixtures/multi_section.gjf")
    sections = parser.parse_file(file_path)

    # Second section has td parameters
    assert sections[1].keyword_section is not None
    td_section = sections[1].keyword_section
    assert td_section.section_type == "td"
    assert "td" in td_section.parameters
    assert td_section.parameters["td"] == "td=(nstates=50,root=1)"

    # Third section also has td parameters
    assert sections[2].keyword_section is not None
    opt_td_section = sections[2].keyword_section
    assert "td" in opt_td_section.parameters
    assert opt_td_section.parameters["td"] == "td=(nstates=20)"

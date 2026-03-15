from pathlib import Path
from gjf_editor.parser import GJFParser, HeaderFields, LinkGenerator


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


def test_parse_header_fields():
    """Testa extração de campos Link0 (%chk, %mem, etc)"""
    parser = GJFParser()
    file_path = Path("tests/fixtures/single_section.gjf")
    sections = parser.parse_file(file_path)

    assert len(sections) == 1
    section = sections[0]

    assert section.header is not None
    assert section.header.chk == "test.chk"
    assert section.header.mem == "8GB"
    assert section.header.nprocs == "4"


def test_parse_title_and_charge():
    """Testa extração de título e carga/multiplicidade"""
    parser = GJFParser()
    file_path = Path("tests/fixtures/single_section.gjf")
    sections = parser.parse_file(file_path)

    section = sections[0]

    assert section.title_line == "Test molecule"
    assert section.charge_multiplicity == "0 1"


def test_header_fields_to_lines():
    """Testa conversão de HeaderFields para linhas"""
    header = HeaderFields(
        chk="test.chk",
        oldchk="prev.chk",
        mem="16GB",
        nprocs="8",
    )

    lines = header.to_lines()

    assert "%chk=test.chk" in lines
    assert "%oldchk=prev.chk" in lines
    assert "%mem=16GB" in lines
    assert "%nprocs=8" in lines


def test_keyword_section_multiple_lines():
    """Testa parsing de múltiplas linhas de keywords"""
    parser = GJFParser()

    lines = [
        "%chk=test.chk",
        "%mem=8GB",
        "",
        "#p b3lyp/6-31g(d)",
        " opt freq",
        "",
        "Test",
        "",
        "0 1",
    ]

    section = parser._create_section(0, 0, len(lines), lines)

    assert section.keyword_section is not None
    assert "b3lyp/6-31g(d)" in section.keyword_section.keywords
    assert "opt" in section.keyword_section.keywords
    assert "freq" in section.keyword_section.keywords


def test_link_generator_workflows():
    """Testa geração de workflows"""
    generator = LinkGenerator()

    workflows = generator.get_available_workflows()

    assert len(workflows) == 8
    assert ("opt_freq", "Otimização + Frequência (termoquímica)") in workflows


def test_link_generator_checkpoint_name():
    """Testa geração de nomes de checkpoint"""
    generator = LinkGenerator()

    assert generator.generate_checkpoint_name("test", "OPT") == "test_OPT.chk"
    assert generator.generate_checkpoint_name("test.chk", "FREQ") == "test_FREQ.chk"


def test_link_generator_section():
    """Testa geração de seção Link"""
    generator = LinkGenerator()

    header = HeaderFields(mem="16GB", nprocs="8")

    lines = generator.generate_link_section(
        link_number=1,
        previous_chk="test_OPT.chk",
        next_chk="test_FREQ.chk",
        header=header,
        keywords="freq",
        title_line="Test molecule",
        charge_multiplicity="0 1",
    )

    assert lines[0] == "--Link1--"
    assert lines[1] == "%oldchk=test_OPT.chk"
    assert lines[2] == "%chk=test_FREQ.chk"
    assert lines[3] == "%mem=16GB"
    assert lines[4] == "%nprocs=8"
    assert "#p freq" in lines[6]
    assert "Test molecule" in lines
    assert "0 1" in lines


def test_link_generator_full_workflow():
    """Testa geração de workflow completo"""
    generator = LinkGenerator()

    header = HeaderFields(mem="16GB", nprocs="8")
    molecule = ["Test molecule", "0 1", "C 0 0 0"]

    sections = generator.generate_full_workflow(
        base_name="test",
        workflow_id="opt_freq",
        header=header,
        molecule_section=molecule,
        base_keywords="b3lyp/6-31g(d) scrf=(smd,solvent=water)",
    )

    assert len(sections) == 2

    first_section = sections[0]
    assert first_section[0] == "%chk=test_OPT.chk"
    assert any("#p opt" in line for line in first_section)

    second_section = sections[1]
    assert second_section[0] == "--Link1--"
    assert any("%oldchk=test_OPT.chk" in line for line in second_section)
    assert any("%chk=test_FREQ.chk" in line for line in second_section)
    assert any("freq" in line for line in second_section)

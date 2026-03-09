from pathlib import Path
from gjf_editor.parser import GJFParser, GJFSection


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


def test_parse_mixed_sections():
    parser = GJFParser()
    file_path = Path("tests/fixtures/mixed_sections.gjf")
    sections = parser.parse_file(file_path)

    assert len(sections) == 3

    # First section (opt)
    assert sections[0].section_number == 0
    assert not sections[0].is_link_section
    assert sections[0].keyword_section is not None
    assert sections[0].keyword_section.section_type == "opt"

    # Second section (freq - no opt/td, should be "unknown")
    assert sections[1].section_number == 1
    assert sections[1].is_link_section
    assert sections[1].keyword_section is not None
    assert sections[1].keyword_section.section_type == "unknown"
    assert "freq" in sections[1].keyword_section.keywords
    assert "opt" not in sections[1].keyword_section.keywords
    assert "td" not in sections[1].keyword_section.parameters

    # Third section (td)
    assert sections[2].section_number == 2
    assert sections[2].is_link_section
    assert sections[2].keyword_section is not None
    assert sections[2].keyword_section.section_type == "td"


def test_create_link_section():
    parser = GJFParser()

    # Testar criação sem template
    new_section = parser.create_link_section(link_number=1)
    assert new_section.is_link_section
    assert new_section.keyword_section is not None
    assert new_section.keyword_section.section_type == "opt"
    assert "opt" in new_section.keyword_section.keywords
    assert "freq" in new_section.keyword_section.keywords
    assert "b3lyp/6-31g(d)" in new_section.keyword_section.keywords

    # Verificar estrutura
    assert any("--Link1--" in line for line in new_section.lines)
    assert any("#p" in line for line in new_section.lines)

    # Testar com keywords customizadas
    custom_section = parser.create_link_section(
        link_number=2, keywords=["td=(nstates=50)", "b3lyp/6-31g(d)"]
    )
    assert custom_section.keyword_section is not None
    assert custom_section.keyword_section.section_type == "td"
    assert "td" in custom_section.keyword_section.parameters


def test_add_link_section_to_list():
    parser = GJFParser()

    # Criar seções mockadas
    mock_section1 = GJFSection(
        section_number=0,
        start_line=0,
        end_line=10,
        keyword_section=None,
        lines=["linha1", "linha2"],
        is_link_section=False,
    )

    mock_section2 = GJFSection(
        section_number=1,
        start_line=10,
        end_line=20,
        keyword_section=None,
        lines=["linha3", "linha4"],
        is_link_section=True,
    )

    sections = [mock_section1, mock_section2]

    # Criar nova seção
    new_section = parser.create_link_section(link_number=3)

    # Adicionar à lista
    new_sections = parser.add_link_section_to_list(sections, new_section)

    assert len(new_sections) == 3
    assert new_sections[2].is_link_section
    # Verificar que section_numbers foram atualizados
    assert new_sections[0].section_number == 0
    assert new_sections[1].section_number == 1
    assert new_sections[2].section_number == 2


def test_create_link_section_with_template():
    parser = GJFParser()

    # Carregar uma seção real como template
    file_path = Path("tests/fixtures/single_section.gjf")
    template_sections = parser.parse_file(file_path)
    assert len(template_sections) == 1
    template_section = template_sections[0]

    # Criar nova seção com template
    new_section = parser.create_link_section(
        link_number=1,
        template_section=template_section,
        keywords=["opt", "freq", "b3lyp/6-31g(d)"],
    )

    assert new_section.is_link_section
    assert new_section.keyword_section is not None
    assert new_section.keyword_section.section_type == "opt"

    # Verificar que configurações foram copiadas
    assert any("%chk=test.chk" in line for line in new_section.lines)
    assert any("%mem=8GB" in line for line in new_section.lines)
    assert any("%nprocshared=4" in line for line in new_section.lines)

    # Verificar estrutura
    assert any("--Link1--" in line for line in new_section.lines)
    assert any("#p" in line for line in new_section.lines)

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class HeaderFields:
    """Campos Link0 de um arquivo Gaussian"""

    chk: Optional[str] = None
    oldchk: Optional[str] = None
    mem: Optional[str] = None
    nprocs: Optional[str] = None
    rwf: Optional[str] = None
    save: bool = False
    extra_lines: Optional[List[str]] = None

    def __post_init__(self) -> None:
        if self.extra_lines is None:
            self.extra_lines = []

    def to_lines(self) -> List[str]:
        """Converte campos para formato de linhas GJF"""
        lines = []
        if self.chk:
            lines.append(f"%chk={self.chk}")
        if self.oldchk:
            lines.append(f"%oldchk={self.oldchk}")
        if self.mem:
            lines.append(f"%mem={self.mem}")
        if self.nprocs:
            lines.append(f"%nprocs={self.nprocs}")
        if self.rwf:
            lines.append(f"%rwf={self.rwf}")
        if self.save:
            lines.append("%save")
        if self.extra_lines:
            lines.extend(self.extra_lines)
        return lines


@dataclass
class KeywordSection:
    """Representa uma seção de keywords em um arquivo .gjf"""

    line_number: int
    original_lines: List[str]  # Todas as linhas de keywords (suporte a quebra)
    combined_line: str  # Linha única combinada (para parsing)
    section_type: str  # 'opt', 'td', 'unknown'
    keywords: List[str]
    parameters: Dict[str, str]  # Parâmetros como td=(nstates=50,root=1)


@dataclass
class GJFSection:
    """Representa uma seção completa de cálculo em um arquivo .gjf"""

    section_number: int
    start_line: int
    end_line: int
    header: HeaderFields
    keyword_section: Optional[KeywordSection]
    title_line: Optional[str]
    charge_multiplicity: Optional[str]
    lines: List[str]
    is_link_section: bool


class GJFParser:
    """Parser para arquivos de entrada Gaussian (.gjf)"""

    def __init__(self) -> None:
        self.link_pattern = re.compile(r"^--Link(\d+)--$")
        self.keyword_line_pattern = re.compile(r"^#p\s+(.+)$")
        self.opt_pattern = re.compile(r"\bopt\b")
        self.td_pattern = re.compile(r"\btd=\([^)]+\)")

    def parse_file(self, file_path: Path) -> List[GJFSection]:
        """Parseia um arquivo .gjf e retorna suas seções"""
        with open(file_path, "r") as f:
            lines = f.readlines()

        sections = []
        current_section_start = 0
        section_number = 0

        for i, line in enumerate(lines):
            # Verifica se é início de nova seção (--LinkX--)
            if self.link_pattern.match(line.strip()):
                # Finaliza seção atual
                if current_section_start < i:
                    section = self._create_section(
                        section_number, current_section_start, i, lines
                    )
                    sections.append(section)
                    section_number += 1

                # Inicia nova seção (a partir da próxima linha)
                current_section_start = i + 1

        # Adiciona última seção (se houver)
        if current_section_start < len(lines):
            section = self._create_section(
                section_number, current_section_start, len(lines), lines
            )
            sections.append(section)

        # Se não encontrou seções Link, trata o arquivo inteiro como uma seção
        if not sections:
            section = self._create_section(0, 0, len(lines), lines)
            sections.append(section)

        return sections

    def _create_section(
        self, section_num: int, start: int, end: int, lines: List[str]
    ) -> GJFSection:
        """Cria um objeto GJFSection a partir do intervalo de linhas"""
        section_lines = lines[start:end]

        header = self._parse_header(section_lines)
        keyword_section = self._find_keyword_section(section_lines, start)
        title_line = self._find_title_line(section_lines)
        charge_multiplicity = self._find_charge_multiplicity(section_lines)

        return GJFSection(
            section_number=section_num,
            start_line=start,
            end_line=end,
            header=header,
            keyword_section=keyword_section,
            title_line=title_line,
            charge_multiplicity=charge_multiplicity,
            lines=section_lines,
            is_link_section=(section_num > 0),
        )

    def _parse_header(self, lines: List[str]) -> HeaderFields:
        """Extrai campos Link0 (%chk, %mem, etc) das primeiras linhas"""
        header = HeaderFields()
        extra_lines = []

        for line in lines:
            stripped = line.strip()
            if not stripped:
                break

            if not stripped.startswith("%"):
                break

            if stripped.startswith("%chk="):
                header.chk = stripped[5:].strip()
            elif stripped.startswith("%oldchk="):
                header.oldchk = stripped[8:].strip()
            elif stripped.startswith("%mem="):
                header.mem = stripped[5:].strip()
            elif stripped.startswith("%nprocs="):
                header.nprocs = stripped[8:].strip()
            elif stripped.startswith("%nprocshared="):
                header.nprocs = stripped[13:].strip()
            elif stripped.startswith("%rwf="):
                header.rwf = stripped[5:].strip()
            elif stripped.lower() == "%save" or stripped.lower() == "%nosave":
                header.save = stripped.lower() == "%save"
            else:
                extra_lines.append(stripped)

        header.extra_lines = extra_lines
        return header

    def _find_title_line(self, lines: List[str]) -> Optional[str]:
        """Encontra a linha de título (após linha de keywords)"""
        for line in lines:
            stripped = line.strip()
            if (
                stripped
                and not stripped.startswith("%")
                and not stripped.startswith("#")
            ):
                if not stripped[0].isdigit() and not stripped.startswith("0 "):
                    return stripped
        return None

    def _find_charge_multiplicity(self, lines: List[str]) -> Optional[str]:
        """Encontra linha de carga e multiplicidade (ex: 0 1)"""
        for line in lines:
            stripped = line.strip()
            if stripped and stripped[0].isdigit():
                parts = stripped.split()
                if len(parts) >= 2:
                    try:
                        int(parts[0])
                        int(parts[1])
                        return stripped
                    except ValueError:
                        pass
        return None

    def _find_keyword_section(
        self, lines: List[str], start_offset: int
    ) -> Optional[KeywordSection]:
        """Encontra a linha de keywords dentro de uma seção (suporta múltiplas linhas)"""
        keyword_lines: List[str] = []
        first_line_number = 0

        for i, line in enumerate(lines):
            stripped = line.strip()
            match = self.keyword_line_pattern.match(stripped)
            if match:
                if not keyword_lines:
                    first_line_number = start_offset + i + 1
                keyword_lines.append(stripped)
            elif keyword_lines and stripped.endswith("\\"):
                keyword_lines.append(stripped[:-1])
            elif keyword_lines:
                break
            elif (
                stripped
                and not stripped.startswith("%")
                and not stripped.startswith("#")
            ):
                break

        if not keyword_lines:
            return None

        combined_parts = []
        for kw_line in keyword_lines:
            if kw_line.startswith("#p "):
                combined_parts.append(kw_line[3:])
            elif kw_line.startswith("#p"):
                combined_parts.append(kw_line[2:].strip())
            elif kw_line.startswith("# "):
                combined_parts.append(kw_line[2:])
            elif kw_line.startswith("#"):
                combined_parts.append(kw_line[1:].strip())
            else:
                combined_parts.append(kw_line)

        combined_line = " ".join(combined_parts).strip()

        section_type = "unknown"
        if self.opt_pattern.search(combined_line):
            section_type = "opt"
        if self.td_pattern.search(combined_line):
            section_type = "td"

        keywords, parameters = self._parse_keywords(combined_line)

        return KeywordSection(
            line_number=first_line_number,
            original_lines=keyword_lines,
            combined_line=combined_line,
            section_type=section_type,
            keywords=keywords,
            parameters=parameters,
        )

    def _parse_keywords(self, keyword_line: str) -> Tuple[List[str], Dict[str, str]]:
        """Parseia uma linha de keywords em lista de keywords e parâmetros"""
        keywords = []
        parameters = {}

        # Divide por espaços, mas preserva parênteses
        tokens = []
        current_token = ""
        paren_depth = 0

        for char in keyword_line:
            if char == "(":
                paren_depth += 1
                current_token += char
            elif char == ")":
                paren_depth -= 1
                current_token += char
            elif char == " " and paren_depth == 0:
                if current_token:
                    tokens.append(current_token)
                    current_token = ""
            else:
                current_token += char

        if current_token:
            tokens.append(current_token)

        # Processa tokens
        for token in tokens:
            # Verifica se é parâmetro com = (ex: td=(nstates=50,root=1))
            if "=" in token and "(" in token and ")" in token:
                # Extrai nome do parâmetro (antes do =)
                param_name = token.split("=", 1)[0]
                parameters[param_name] = token
                keywords.append(param_name)
            elif "=" in token:
                # Parâmetro simples (ex: empiricaldispersion=gd3)
                param_name = token.split("=", 1)[0]
                param_value = token.split("=", 1)[1]
                parameters[param_name] = param_value
                keywords.append(param_name)
            else:
                # Keyword simples (ex: opt, freq)
                keywords.append(token)

        return keywords, parameters

    def parse_keyword_with_params(
        self, keyword_string: str
    ) -> Tuple[str, Dict[str, str]]:
        """
        Parseia uma string de keyword com parâmetros de forma mais robusta

        Args:
            keyword_string: String da keyword (ex: "scrf=(smd,solvent=water)")

        Returns:
            Tuple (nome_da_keyword, parâmetros)
        """
        if "=" not in keyword_string:
            return keyword_string, {}

        # Separa nome e parâmetros
        if "(" in keyword_string and ")" in keyword_string:
            # Formato: keyword=(param1=value1,param2=value2)
            name_end = keyword_string.find("=")
            name = keyword_string[:name_end]

            params_start = keyword_string.find("(") + 1
            params_end = keyword_string.find(")")
            params_str = keyword_string[params_start:params_end]

            params = {}
            # Processa parâmetros separados por vírgula
            param_parts = []
            current_part = ""
            in_quotes = False
            paren_depth = 0

            for char in params_str:
                if char == '"' or char == "'":
                    in_quotes = not in_quotes
                    current_part += char
                elif char == "(":
                    paren_depth += 1
                    current_part += char
                elif char == ")":
                    paren_depth -= 1
                    current_part += char
                elif char == "," and not in_quotes and paren_depth == 0:
                    param_parts.append(current_part.strip())
                    current_part = ""
                else:
                    current_part += char

            if current_part:
                param_parts.append(current_part.strip())

            # Processa cada parte do parâmetro
            for part in param_parts:
                if "=" in part:
                    key, value = part.split("=", 1)
                    params[key.strip()] = value.strip()
                else:
                    # Parâmetro sem valor (ex: "smd" em "scrf=(smd,solvent=water)")
                    params[part] = ""

            return name, params
        else:
            # Formato simples: keyword=value
            name, value = keyword_string.split("=", 1)
            return name, {"value": value}

    def update_keyword_section(
        self, section: GJFSection, new_keywords: List[str]
    ) -> List[str]:
        """Atualiza a linha de keywords em uma seção com novas keywords"""
        if not section.keyword_section:
            return section.lines.copy()

        # Reconstroi a linha de keywords
        keyword_line_parts = []

        for keyword in new_keywords:
            if keyword in section.keyword_section.parameters:
                # Adiciona parâmetro completo
                keyword_line_parts.append(section.keyword_section.parameters[keyword])
            else:
                # Adiciona keyword simples
                keyword_line_parts.append(keyword)

        new_keyword_line = f"#p {' '.join(keyword_line_parts)}"

        # Atualiza a linha na seção
        updated_lines = section.lines.copy()
        keyword_line_index = (
            section.keyword_section.line_number - section.start_line - 1
        )

        if 0 <= keyword_line_index < len(updated_lines):
            updated_lines[keyword_line_index] = new_keyword_line + "\n"

        return updated_lines

    def update_keyword_parameter(
        self, section: GJFSection, keyword_name: str, new_parameter_string: str
    ) -> List[str]:
        """
        Atualiza o parâmetro de uma keyword específica em uma seção

        Args:
            section: Seção a ser atualizada
            keyword_name: Nome da keyword
            new_parameter_string: Nova string de parâmetro (ex: "td=(nstates=30,root=2)")

        Returns:
            Lista de linhas atualizadas
        """
        if not section.keyword_section:
            return section.lines.copy()

        # Atualiza o parâmetro no dicionário
        section.keyword_section.parameters[keyword_name] = new_parameter_string

        # Reconstroi a linha de keywords
        keyword_line_parts = []
        for kw in section.keyword_section.keywords:
            if kw in section.keyword_section.parameters:
                keyword_line_parts.append(section.keyword_section.parameters[kw])
            else:
                keyword_line_parts.append(kw)

        new_keyword_line = f"#p {' '.join(keyword_line_parts)}"

        # Atualiza a linha na seção
        updated_lines = section.lines.copy()
        keyword_line_index = (
            section.keyword_section.line_number - section.start_line - 1
        )

        if 0 <= keyword_line_index < len(updated_lines):
            updated_lines[keyword_line_index] = new_keyword_line + "\n"

        return updated_lines

    def find_all_gjf_files(self, directory: Path) -> List[Path]:
        """Encontra todos os arquivos .gjf em um diretório"""
        return list(directory.glob("*.gjf"))


class LinkGenerator:
    """Gerador de seções Link para cálculos encadeados em Gaussian"""

    WORKFLOWS = {
        "opt_freq": [
            ("opt", "OPT"),
            ("freq", "FREQ"),
        ],
        "opt_td": [
            ("opt", "OPT"),
            ("td", "TD"),
        ],
        "opt_freq_td": [
            ("opt", "OPT"),
            ("freq", "FREQ"),
            ("td", "TD"),
        ],
        "opt_freq_nmr": [
            ("opt", "OPT"),
            ("freq", "FREQ"),
            ("nmr", "NMR"),
        ],
        "opt_polar": [
            ("opt", "OPT"),
            ("polar", "POLAR"),
        ],
        "opt_freq_polar": [
            ("opt", "OPT"),
            ("freq", "FREQ"),
            ("polar", "POLAR"),
        ],
        "opt_stable": [
            ("opt", "OPT"),
            ("stable", "STABLE"),
        ],
        "scan_freq": [
            ("scan", "SCAN"),
            ("freq", "FREQ"),
        ],
    }

    WORKFLOW_DESCRIPTIONS = {
        "opt_freq": "Otimização + Frequência (termoquímica)",
        "opt_td": "Otimização + TD-DFT (espectro eletrônico)",
        "opt_freq_td": "Otimização + Frequência + TD-DFT",
        "opt_freq_nmr": "Otimização + Frequência + NMR",
        "opt_polar": "Otimização + Polarizabilidade",
        "opt_freq_polar": "Otimização + Frequência + Polarizabilidade",
        "opt_stable": "Otimização + Teste de estabilidade",
        "scan_freq": "Scan + Frequência",
    }

    def __init__(self) -> None:
        self.current_workflow: Optional[List[Tuple[str, str]]] = None

    def get_available_workflows(self) -> List[Tuple[str, str]]:
        """Retorna lista de workflows disponíveis (id, descrição)"""
        return [
            (workflow_id, desc)
            for workflow_id, desc in self.WORKFLOW_DESCRIPTIONS.items()
        ]

    def get_workflow_steps(self, workflow_id: str) -> List[Tuple[str, str]]:
        """Retorna os passos de um workflow específico"""
        return self.WORKFLOWS.get(workflow_id, [])

    def generate_checkpoint_name(
        self, base_name: str, step_suffix: str, extension: str = ".chk"
    ) -> str:
        """Gera nome de checkpoint com sufixo"""
        if base_name.endswith(extension):
            base_name = base_name[: -len(extension)]
        return f"{base_name}_{step_suffix}{extension}"

    def generate_link_section(
        self,
        link_number: int,
        previous_chk: str,
        next_chk: str,
        header: HeaderFields,
        keywords: str,
        title_line: str,
        charge_multiplicity: str,
    ) -> List[str]:
        """Gera uma seção Link completa"""
        lines = []

        lines.append(f"--Link{link_number}--")
        lines.append(f"%oldchk={previous_chk}")
        lines.append(f"%chk={next_chk}")

        if header.mem:
            lines.append(f"%mem={header.mem}")
        if header.nprocs:
            lines.append(f"%nprocs={header.nprocs}")

        for extra in header.extra_lines:
            if extra and not extra.startswith("%"):
                lines.append(extra)
            elif extra:
                lines.append(extra)

        lines.append("")
        lines.append(f"#p {keywords}")
        lines.append("")
        lines.append(title_line)
        lines.append("")
        lines.append(charge_multiplicity)

        return lines

    def generate_full_workflow(
        self,
        base_name: str,
        workflow_id: str,
        header: HeaderFields,
        molecule_section: List[str],
        base_keywords: str,
    ) -> List[List[str]]:
        """Gera todas as seções para um workflow completo"""
        workflow = self.get_workflow_steps(workflow_id)
        if not workflow:
            return []

        all_sections = []

        step_0_keyword = self._build_keywords_for_step(workflow[0][0], base_keywords)
        chk_0 = self.generate_checkpoint_name(base_name, workflow[0][1])

        section_0 = self._build_section_0(
            header=header,
            chk=chk_0,
            keywords=step_0_keyword,
            molecule_section=molecule_section,
        )
        all_sections.append(section_0)

        for i in range(1, len(workflow)):
            prev_chk = self.generate_checkpoint_name(base_name, workflow[i - 1][1])
            curr_chk = self.generate_checkpoint_name(base_name, workflow[i][1])
            step_keyword = self._build_keywords_for_step(
                workflow[i][0], base_keywords, use_previous_geom=True
            )

            section = self.generate_link_section(
                link_number=i,
                previous_chk=prev_chk,
                next_chk=curr_chk,
                header=header,
                keywords=step_keyword,
                title_line=molecule_section[0] if molecule_section else "Molecule",
                charge_multiplicity=molecule_section[1]
                if len(molecule_section) > 1
                else "0 1",
            )
            all_sections.append(section)

        return all_sections

    def _build_section_0(
        self,
        header: HeaderFields,
        chk: str,
        keywords: str,
        molecule_section: List[str],
    ) -> List[str]:
        """Constrói a primeira seção (sem oldchk)"""
        lines = []
        lines.append(f"%chk={chk}")

        if header.mem:
            lines.append(f"%mem={header.mem}")
        if header.nprocs:
            lines.append(f"%nprocs={header.nprocs}")

        for extra in header.extra_lines:
            if extra:
                lines.append(extra)

        lines.append("")
        lines.append(f"#p {keywords}")
        lines.append("")

        for line in molecule_section:
            lines.append(line)

        return lines

    def _build_keywords_for_step(
        self, step_type: str, base_keywords: str, use_previous_geom: bool = False
    ) -> str:
        """Constrói keywords específicas para cada passo do workflow"""
        step_keywords: Dict[str, str] = {
            "opt": "opt",
            "freq": "freq",
            "td": "td=(nstates=50,root=1)",
            "nmr": "nmr",
            "polar": "polar",
            "stable": "stable",
            "scan": "scan",
        }

        keywords = step_keywords.get(step_type, step_type)

        if use_previous_geom:
            keywords = f"{keywords} guess=read geom=allcheck"

        return keywords

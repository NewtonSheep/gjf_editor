import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class KeywordSection:
    """Representa uma seção de keywords em um arquivo .gjf"""

    line_number: int
    original_line: str
    section_type: str  # 'opt', 'td', 'unknown'
    keywords: List[str]
    parameters: Dict[str, str]  # Parâmetros como td=(nstates=50,root=1)


@dataclass
class GJFSection:
    """Representa uma seção completa de cálculo em um arquivo .gjf"""

    section_number: int
    start_line: int
    end_line: int
    keyword_section: Optional[KeywordSection]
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
        keyword_section = self._find_keyword_section(section_lines, start)

        return GJFSection(
            section_number=section_num,
            start_line=start,
            end_line=end,
            keyword_section=keyword_section,
            lines=section_lines,
            is_link_section=(section_num > 0),  # Primeira seção não é Link
        )

    def _find_keyword_section(
        self, lines: List[str], start_offset: int
    ) -> Optional[KeywordSection]:
        """Encontra a linha de keywords dentro de uma seção"""
        for i, line in enumerate(lines):
            match = self.keyword_line_pattern.match(line.strip())
            if match:
                keyword_line = match.group(1)
                line_number = start_offset + i + 1  # +1 porque linhas começam em 1

                # Determina tipo de seção
                section_type = "unknown"
                if self.opt_pattern.search(keyword_line):
                    section_type = "opt"
                elif self.td_pattern.search(keyword_line):
                    section_type = "td"

                # Parseia keywords e parâmetros
                keywords, parameters = self._parse_keywords(keyword_line)

                return KeywordSection(
                    line_number=line_number,
                    original_line=line.strip(),
                    section_type=section_type,
                    keywords=keywords,
                    parameters=parameters,
                )

        return None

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

    def create_link_section(
        self,
        link_number: int,
        template_section: Optional[GJFSection] = None,
        keywords: Optional[List[str]] = None,
        use_oldchk: bool = False,
        custom_title: Optional[str] = None,
        custom_charge_mult: Optional[str] = None,
    ) -> GJFSection:
        """
        Cria uma nova seção Link com base em um template ou configuração padrão

        Args:
            link_number: Número do link (ex: 1 para --Link1--)
            template_section: Seção para copiar configurações (opcional)
            keywords: Lista de keywords para a nova seção (opcional)
            use_oldchk: Se True, adiciona linha %oldchk e remove coordenadas
            custom_title: Título personalizado (sobrescreve template)
            custom_charge_mult: Carga/multiplicidade personalizada (sobrescreve template)

        Returns:
            Nova seção Link
        """
        # Determinar conteúdo baseado no template ou padrões
        config_lines = []
        title_line = ""
        charge_mult_line = ""
        coord_lines = []

        if template_section and template_section.lines:
            # Copiar configurações da seção anterior
            in_body = False
            body_lines = []

            for line in template_section.lines:
                stripped = line.strip()

                if stripped.startswith("%"):
                    # Linhas de configuração
                    config_lines.append(line)
                elif stripped.startswith("#"):
                    # Linha de keywords - pular
                    in_body = True
                elif stripped.startswith("--Link"):
                    # Marcador de link - pular
                    continue
                elif in_body and stripped:
                    # Linhas do corpo (após keywords)
                    body_lines.append(line)

            # Processar corpo: título, carga/multiplicidade, coordenadas
            if body_lines:
                # Procurar linha de carga/multiplicidade (dois inteiros no início)
                charge_mult_index = -1
                for i, line in enumerate(body_lines):
                    parts = line.strip().split()
                    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
                        charge_mult_index = i
                        break

                if charge_mult_index >= 0:
                    # Título são todas as linhas antes da carga/multiplicidade
                    title_candidates = body_lines[:charge_mult_index]
                    title_lines = [line for line in title_candidates if line.strip()]
                    if title_lines:
                        title_line = title_lines[
                            0
                        ]  # Primeira linha não vazia como título

                    charge_mult_line = body_lines[charge_mult_index]
                    coord_lines = body_lines[charge_mult_index + 1 :]
                else:
                    # Não encontrou carga/multiplicidade, tratar tudo como título
                    title_lines = [line for line in body_lines if line.strip()]
                    if title_lines:
                        title_line = title_lines[0]
            else:
                # Sem corpo, usar padrões
                title_line = f"Nova seção - Link {link_number}\n"
                charge_mult_line = "0 1\n"
        else:
            # Configurações padrão
            config_lines = [
                "%chk=calculation.chk\n",
                "%mem=8GB\n",
                "%nprocshared=4\n",
                "\n",
            ]
            title_line = f"Nova seção - Link {link_number}\n"
            charge_mult_line = "0 1\n"
            coord_lines = []

        # Aplicar oldchk se solicitado
        if use_oldchk and template_section:
            old_chk_name = self._extract_checkpoint_name(config_lines)
            if old_chk_name:
                # Determinar tipo de seção para prefixo
                section_type = self._determine_section_type(keywords or [])
                prefix = self._get_checkpoint_prefix(section_type)

                # Gerar novo nome de checkpoint
                # Remove extensão .chk se presente
                if old_chk_name.endswith(".chk"):
                    base_name = old_chk_name[:-4]
                else:
                    base_name = old_chk_name

                new_chk_name = f"{prefix}{base_name}.chk"

                # Substituir linhas de configuração
                new_config_lines = []
                for line in config_lines:
                    stripped = line.strip()
                    if stripped.startswith("%chk="):
                        # Substituir por linhas oldchk e chk
                        new_config_lines.append(f'%oldchk="{old_chk_name}"\n')
                        new_config_lines.append(f'%chk="{new_chk_name}"\n')
                    else:
                        new_config_lines.append(line)

                # Se não encontrou linha %chk=, adicionar ambas
                if not any(line.strip().startswith("%chk=") for line in config_lines):
                    new_config_lines.insert(0, f'%oldchk="{old_chk_name}"\n')
                    new_config_lines.insert(1, f'%chk="{new_chk_name}"\n')

                config_lines = new_config_lines

                # Remover coordenadas quando usar oldchk
                coord_lines = []

        # Aplicar título personalizado se fornecido
        if custom_title is not None:
            title_line = f"{custom_title}\n"

        # Aplicar carga/multiplicidade personalizada se fornecida
        if custom_charge_mult is not None:
            charge_mult_line = f"{custom_charge_mult}\n"

        # Keywords padrão se não fornecidas
        if not keywords:
            keywords = ["opt", "freq", "b3lyp/6-31g(d)"]

        # Construir linha de keywords
        keyword_line = f"#p {' '.join(keywords)}\n"

        # Construir linhas da seção
        section_lines = []
        section_lines.append(f"--Link{link_number}--\n")
        section_lines.extend(config_lines)
        section_lines.append("\n")
        section_lines.append(keyword_line)
        section_lines.append("\n")
        if title_line:
            section_lines.append(title_line)
            section_lines.append("\n")
        if charge_mult_line:
            section_lines.append(charge_mult_line)
        section_lines.extend(coord_lines)

        # Criar objeto KeywordSection
        keyword_section = KeywordSection(
            line_number=len(section_lines) - len(coord_lines) - 4,  # Aproximado
            original_line=keyword_line.strip(),
            section_type=self._determine_section_type(keywords),
            keywords=keywords,
            parameters=self._extract_parameters_from_keywords(keywords),
        )

        # Criar GJFSection
        return GJFSection(
            section_number=link_number,  # Usar link_number como section_number
            start_line=0,  # Será ajustado quando inserido na lista completa
            end_line=len(section_lines),
            keyword_section=keyword_section,
            lines=section_lines,
            is_link_section=True,
        )

    def _determine_section_type(self, keywords: List[str]) -> str:
        """Determina o tipo de seção com base nas keywords"""
        for kw in keywords:
            if kw == "opt":
                return "opt"
            if kw.startswith("td="):
                return "td"
            if kw == "freq" or kw.startswith("freq="):
                return "freq"
            if kw == "pop" or kw.startswith("pop="):
                return "pop"
            if kw in [
                "cis",
                "mp2",
                "ccsd",
                "ccsd(t)",
                "hf",
                "b3lyp",
                "pbe0",
                "m06-2x",
                "wb97xd",
                "cam-b3lyp",
                "lc-wpbe",
                "tpssh",
                "pbe",
                "pm3",
                "am1",
                "pm6",
                "pm7",
                "rm1",
                "mndo",
                "scrf",
                "pcm",
                "smd",
                "nmr",
                "polar",
                "hyperpolar",
                "volume",
                "sp",
                "irc",
                "scan",
            ]:
                return "sp"
        return "unknown"

    def _get_checkpoint_prefix(self, section_type: str) -> str:
        """Retorna o prefixo para nome de checkpoint baseado no tipo de seção"""
        prefix_map = {
            "opt": "opt_",
            "td": "td_",
            "freq": "freq_",
            "pop": "pop_",
            "sp": "SP_",
            "unknown": "calc_",
        }
        return prefix_map.get(section_type, "calc_")

    def _extract_checkpoint_name(self, config_lines: List[str]) -> Optional[str]:
        """Extrai o nome do checkpoint de linhas de configuração"""
        for line in config_lines:
            stripped = line.strip()
            if stripped.startswith("%chk="):
                # Remove %chk= e qualquer newline
                return stripped[5:].strip()
        return None

    def _extract_parameters_from_keywords(self, keywords: List[str]) -> Dict[str, str]:
        """Extrai parâmetros das keywords"""
        parameters = {}
        for kw in keywords:
            if "=" in kw:
                if "(" in kw and ")" in kw:
                    # Formato param=(...)
                    param_name = kw.split("=", 1)[0]
                    parameters[param_name] = kw
                else:
                    # Formato param=value
                    param_name, param_value = kw.split("=", 1)
                    parameters[param_name] = param_value
        return parameters

    def add_link_section_to_list(
        self,
        sections: List[GJFSection],
        new_section: GJFSection,
        position: Optional[int] = None,
        renumber: bool = True,
    ) -> List[GJFSection]:
        """
        Adiciona uma nova seção Link à lista de seções

        Args:
            sections: Lista atual de seções
            new_section: Nova seção a ser adicionada
            position: Posição de inserção (None = final)
            renumber: Se True, renumerar links sequencialmente após inserção

        Returns:
            Nova lista de seções com números atualizados
        """
        if position is None:
            position = len(sections)

        # Inserir nova seção
        sections.insert(position, new_section)

        # Atualizar section_number de todas as seções
        for i, section in enumerate(sections):
            section.section_number = i

        # Renumerar links se solicitado
        if renumber:
            sections = self.renumber_link_sections(sections)

        return sections

    def _extract_link_number(self, section: GJFSection) -> Optional[int]:
        """
        Extrai o número do link de uma seção (se for uma seção Link)

        Args:
            section: Seção a analisar

        Returns:
            Número do link ou None se não for uma seção Link
        """
        if not section.is_link_section:
            return None

        for line in section.lines:
            match = self.link_pattern.match(line.strip())
            if match:
                return int(match.group(1))
        return None

    def _update_link_number(self, section: GJFSection, new_number: int) -> GJFSection:
        """
        Atualiza o número do link em uma seção Link

        Args:
            section: Seção Link a ser atualizada
            new_number: Novo número do link

        Returns:
            Seção atualizada (a mesma instância)
        """
        if not section.is_link_section:
            return section

        for i, line in enumerate(section.lines):
            if self.link_pattern.match(line.strip()):
                # Substituir marcador
                section.lines[i] = f"--Link{new_number}--\n"
                break
        return section

    def renumber_link_sections(self, sections: List[GJFSection]) -> List[GJFSection]:
        """
        Renumera todas as seções Link sequencialmente a partir de 1

        Args:
            sections: Lista de seções

        Returns:
            Lista de seções com links renumerados
        """
        # Identificar seções Link e extrair números atuais
        link_sections = []
        for i, section in enumerate(sections):
            if section.is_link_section:
                current_number = self._extract_link_number(section)
                link_sections.append((i, section, current_number))

        # Renumerar sequencialmente
        for new_number, (idx, section, _) in enumerate(link_sections, start=1):
            self._update_link_number(section, new_number)

        return sections

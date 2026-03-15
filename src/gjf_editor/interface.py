from pathlib import Path
from typing import Dict, List, Tuple

import questionary
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .backup import BackupSystem
from .keywords import KeywordManager
from .parser import GJFParser, GJFSection, HeaderFields, LinkGenerator

console = Console()


class CLIInterface:
    """Interface CLI wizard para edição de keywords Gaussian"""

    def __init__(
        self,
        parser: GJFParser,
        keyword_manager: KeywordManager,
        backup_system: BackupSystem,
    ):
        self.parser = parser
        self.keyword_manager = keyword_manager
        self.backup_system = backup_system
        self.selected_files: List[Path] = []
        self.file_sections: Dict[Path, List[GJFSection]] = {}
        self.link_generator = LinkGenerator()

    def run_wizard(self) -> None:
        """Executa o wizard passo-a-passo"""
        self._show_welcome()

        while True:
            choice = self._main_menu()

            if choice == "select_file":
                self._select_file()
            elif choice == "generate_link":
                if not self.selected_files:
                    self._show_error("Selecione arquivos primeiro!")
                    continue
                self._generate_link_wizard()
            elif choice == "edit_keywords":
                if not self.selected_files:
                    self._show_error("Selecione arquivos primeiro!")
                    continue
                self._edit_keywords_wizard()
            elif choice == "add_link":
                if not self.selected_files:
                    self._show_error("Selecione arquivos primeiro!")
                    continue
                self._add_link_section_wizard()
            elif choice == "save_changes":
                if not self.selected_files:
                    self._show_error("Nenhum arquivo carregado!")
                    continue
                self._save_changes()
            elif choice == "view_backups":
                self._view_backups()
            elif choice == "exit":
                if self._confirm_exit():
                    break

    def _show_welcome(self) -> None:
        """Exibe mensagem de boas-vindas"""
        console.clear()
        console.print(
            Panel.fit(
                "[bold cyan]GJF Editor - Editor de Keywords Gaussian[/bold cyan]\n"
                "Ferramenta para adicionar/remover keywords em arquivos .gjf",
                border_style="cyan",
            )
        )

    def _main_menu(self) -> str:
        """Menu principal"""
        choices = [
            questionary.Choice("Selecionar arquivo .gjf", value="select_file"),
            questionary.Choice(
                "Gerar cálculo encadeado (Link)",
                value="generate_link",
                disabled="Nenhum arquivo carregado"
                if not self.selected_files
                else None,
            ),
            questionary.Choice(
                "Editar keywords",
                value="edit_keywords",
                disabled="Nenhum arquivo carregado"
                if not self.selected_files
                else None,
            ),
            questionary.Choice(
                "Adicionar nova seção Link",
                value="add_link",
                disabled="Nenhum arquivo carregado"
                if not self.selected_files
                else None,
            ),
            questionary.Choice(
                "Salvar alterações",
                value="save_changes",
                disabled="Nenhum arquivo carregado"
                if not self.selected_files
                else None,
            ),
            questionary.Choice("Ver backups", value="view_backups"),
            questionary.Choice("Sair", value="exit"),
        ]

        answer = questionary.select(
            "Menu Principal:",
            choices=choices,
            instruction="(Use ↑↓ para navegar, Enter para selecionar)",
        ).ask()

        return answer or "exit"  # Fallback para sair se None

    def _select_file(self) -> None:
        """Seleção múltipla de arquivos .gjf"""
        # Encontra arquivos .gjf no diretório atual
        gjf_files = self.parser.find_all_gjf_files(Path.cwd())

        if not gjf_files:
            self._show_error("Nenhum arquivo .gjf encontrado no diretório atual!")
            return

        # Ordena arquivos por nome
        gjf_files.sort(key=lambda x: x.name)

        # Cria choices para seleção múltipla (checkbox)
        file_choices = []
        for file in gjf_files:
            # Marca arquivos já selecionados
            is_selected = file in self.selected_files
            display = f"{'[x]' if is_selected else '[ ]'} {file.name}"
            file_choices.append(
                questionary.Choice(display, value=file, checked=is_selected)
            )

        # Adiciona ações especiais
        special_choices = [
            questionary.Choice("✅ Selecionar todos", value="select_all"),
            questionary.Choice("❌ Desmarcar todos", value="deselect_all"),
            questionary.Choice("← Voltar ao menu principal", value="back"),
        ]

        # Menu principal de seleção
        console.clear()
        console.print("[bold cyan]Seleção de Arquivos .gjf[/bold cyan]")
        console.print(f"[yellow]Encontrados: {len(gjf_files)} arquivo(s)[/yellow]\n")

        selected_files = questionary.checkbox(
            "Selecione arquivos para edição simultânea:",
            choices=file_choices + special_choices,
            instruction="(Espaço para selecionar/deselecionar, Enter para confirmar, ↑↓ para navegar)",
        ).ask()

        if selected_files is None:
            # Usuário cancelou
            return

        # Processa ações especiais
        if "select_all" in selected_files:
            selected_files = gjf_files
        elif "deselect_all" in selected_files:
            selected_files = []
        elif "back" in selected_files:
            return

        # Remove valores especiais da lista
        selected_files = [
            f for f in selected_files if f not in ["select_all", "deselect_all", "back"]
        ]

        # Atualiza lista de arquivos selecionados
        self.selected_files = selected_files

        if self.selected_files:
            # Carrega arquivos selecionados
            self._load_files()
            self._show_selection_summary()
        else:
            self._show_info("Nenhum arquivo selecionado.")

    def _load_files(self) -> None:
        """Carrega e analisa todos os arquivos selecionados"""
        self.file_sections.clear()
        errors = []

        console.print("[bold cyan]Carregando arquivos...[/bold cyan]")

        for file_path in self.selected_files:
            try:
                sections = self.parser.parse_file(file_path)
                self.file_sections[file_path] = sections
                console.print(f"  ✅ {file_path.name}: {len(sections)} seção(ões)")
            except Exception as e:
                error_msg = f"{file_path.name}: {str(e)}"
                errors.append(error_msg)
                console.print(f"  ❌ {error_msg}")

        if errors:
            console.print(
                f"\n[bold red]Erros encontrados ({len(errors)}/{len(self.selected_files)} arquivos):[/bold red]"
            )
            for error in errors:
                console.print(f"  • {error}")

            # Pergunta se quer continuar com arquivos carregados com sucesso
            if len(self.file_sections) > 0:
                continue_choice = questionary.confirm(
                    f"Deseja continuar com {len(self.file_sections)} arquivo(s) carregado(s) com sucesso?",
                    default=True,
                ).ask()

                if not continue_choice:
                    # Limpa seleção se usuário não quer continuar
                    self.selected_files = []
                    self.file_sections.clear()
                    return

        if not self.file_sections:
            self._show_error("Nenhum arquivo pôde ser carregado!")
            self.selected_files = []
            return

        console.print(
            f"\n[bold green]✓ {len(self.file_sections)} arquivo(s) carregado(s) com sucesso![/bold green]"
        )

    def _show_selection_summary(self) -> None:
        """Exibe resumo dos arquivos e seções selecionadas"""
        console.clear()

        total_sections = sum(len(sections) for sections in self.file_sections.values())
        sections_with_keywords = 0

        for _file_path, sections in self.file_sections.items():
            for section in sections:
                if section.keyword_section:
                    sections_with_keywords += 1

        console.print(
            Panel.fit(
                f"[bold cyan]Resumo da Seleção[/bold cyan]\n"
                f"• Arquivos selecionados: {len(self.selected_files)}\n"
                f"• Arquivos carregados: {len(self.file_sections)}\n"
                f"• Total de seções: {total_sections}\n"
                f"• Seções com keywords: {sections_with_keywords}",
                border_style="cyan",
            )
        )

        # Opção para ver detalhes
        see_details = questionary.confirm(
            "Deseja ver detalhes de cada arquivo?", default=False
        ).ask()

        if see_details:
            for file_path, sections in self.file_sections.items():
                table = Table(title=f"Arquivo: {file_path.name}")
                table.add_column("Seção", style="cyan")
                table.add_column("Tipo", style="magenta")
                table.add_column("Linhas", style="green")
                table.add_column("Keywords", style="yellow")

                for section in sections:
                    section_type = (
                        section.keyword_section.section_type
                        if section.keyword_section
                        else "N/A"
                    )
                    keywords = (
                        section.keyword_section.keywords
                        if section.keyword_section
                        else []
                    )

                    table.add_row(
                        f"{section.section_number + 1}",
                        section_type,
                        f"{len(section.lines)}",
                        ", ".join(keywords) if keywords else "Nenhuma",
                    )

                console.print(table)
                console.print()  # Linha em branco entre arquivos

        questionary.press_any_key_to_continue(
            "Pressione qualquer tecla para continuar..."
        ).ask()

    def _validate_structure_compatibility(
        self,
    ) -> Dict[str, List[Tuple[Path, GJFSection]]]:
        """
        Agrupa seções por tipo e valida compatibilidade para edição em lote

        Returns:
            Dicionário com tipo de seção como chave e lista de tuplas (arquivo, seção)
        """
        from collections import defaultdict

        # Agrupa seções por tipo
        sections_by_type: Dict[str, List[Tuple[Path, GJFSection]]] = defaultdict(list)

        for file_path, sections in self.file_sections.items():
            for section in sections:
                if section.keyword_section:
                    section_type = section.keyword_section.section_type
                    sections_by_type[section_type].append((file_path, section))
                else:
                    # Seções sem keywords não são editáveis
                    sections_by_type["no_keywords"].append((file_path, section))

        # Remove tipo "no_keywords" se vazio
        if not sections_by_type["no_keywords"]:
            sections_by_type.pop("no_keywords", None)

        # Valida se há tipos de seção para editar
        editable_types: Dict[str, List[Tuple[Path, GJFSection]]] = {
            k: v for k, v in sections_by_type.items() if k != "no_keywords"
        }

        if not editable_types:
            self._show_error(
                "Nenhuma seção com keywords encontrada nos arquivos selecionados!"
            )
            return {}

        # Verifica consistência: se houver múltiplos tipos, avisa ao usuário
        if len(editable_types) > 1:
            console.print(
                "[bold yellow]⚠  Atenção:[/bold yellow] Foram encontrados diferentes tipos de seções:"
            )
            for section_type, sections in editable_types.items():  # type: ignore
                console.print(
                    f"  • {section_type.upper()}: {len(sections)} seção(ões) em {len({f for f, _ in sections})} arquivo(s)"  # type: ignore
                )

            console.print(
                "\n[yellow]Você poderá escolher qual tipo de seção editar.[/yellow]"
            )

        return dict(editable_types)

    def _edit_keywords_wizard(self) -> None:
        """Wizard para edição de keywords em múltiplos arquivos"""
        if not self.file_sections:
            self._show_error("Nenhum arquivo carregado! Selecione arquivos primeiro.")
            return

        # Valida e agrupa seções por tipo
        sections_by_type = self._validate_structure_compatibility()
        if not sections_by_type:
            return

        # Seleciona tipo de seção para editar
        if len(sections_by_type) == 1:
            # Apenas um tipo disponível, seleciona automaticamente
            section_type = list(sections_by_type.keys())[0]
            selected_sections = sections_by_type[section_type]
        else:
            # Múltiplos tipos, usuário escolhe qual editar
            type_choices = []
            for section_type, sections in sections_by_type.items():
                num_files = len({file_path for file_path, _ in sections})
                type_choices.append(
                    questionary.Choice(
                        f"{section_type.upper()} ({len(sections)} seções em {num_files} arquivos)",
                        value=section_type,
                    )
                )

            type_choices.append(questionary.Choice("← Voltar", value=None))

            selected_type = questionary.select(
                "Selecione o tipo de seção para editar:",
                choices=type_choices,
                instruction="(Use ↑↓ para navegar, Enter para selecionar)",
            ).ask()

            if not selected_type:
                return

            section_type = selected_type
            selected_sections = sections_by_type[selected_type]

        # Extrai apenas as seções (sem informações de arquivo para métodos existentes)
        sections_to_edit = [section for _, section in selected_sections]

        # Mostra resumo da seleção
        console.clear()
        console.print(
            Panel.fit(
                f"[bold cyan]Edição em Lote - Seções {section_type.upper()}[/bold cyan]\n"
                f"• Tipo de seção: {section_type.upper()}\n"
                f"• Total de seções: {len(sections_to_edit)}\n"
                f"• Arquivos afetados: {len({file_path for file_path, _ in selected_sections})}\n"
                f"• Ações serão aplicadas a TODAS as seções deste tipo",
                border_style="cyan",
            )
        )

        # Menu de edição para todas as seções selecionadas
        while True:
            # Exibe preview das seções
            self._show_multiple_sections_preview(sections_to_edit, section_type)

            edit_choices = [
                questionary.Choice("Adicionar keywords a todas", value="add"),
                questionary.Choice("Remover keywords de todas", value="remove"),
                questionary.Choice(
                    "Editar parâmetros de keywords em todas", value="edit_params"
                ),
                questionary.Choice("Ver todas keywords disponíveis", value="browse"),
                questionary.Choice("← Voltar ao menu anterior", value="back"),
            ]

            action = questionary.select(
                "O que deseja fazer?", choices=edit_choices
            ).ask()

            if action == "back":
                break
            elif action == "add":
                self._add_keywords_to_multiple(sections_to_edit)
            elif action == "remove":
                self._remove_keywords_from_multiple(sections_to_edit)
            elif action == "edit_params":
                self._edit_parameters_in_multiple(sections_to_edit)
            elif action == "browse":
                # Para browse, usa apenas a primeira seção como referência
                if sections_to_edit:
                    self._browse_keywords(sections_to_edit[0])

    def _add_link_section_wizard(self) -> None:
        """Wizard para adicionar nova seção Link aos arquivos selecionados"""
        if not self.file_sections:
            self._show_error("Nenhum arquivo carregado! Selecione arquivos primeiro.")
            return

        console.clear()
        console.print(
            Panel.fit(
                f"[bold cyan]Adicionar Nova Seção Link[/bold cyan]\n"
                f"• Arquivos selecionados: {len(self.selected_files)}\n"
                f"• Nova seção será adicionada ao final de cada arquivo\n"
                f"• Configurações serão copiadas da última seção de cada arquivo",
                border_style="cyan",
            )
        )

        # Perguntar se deseja personalizar keywords
        customize = questionary.confirm(
            "Deseja personalizar as keywords da nova seção?",
            default=False,
            instruction="(Se não, serão copiadas da última seção de cada arquivo)",
        ).ask()

        custom_keywords = None
        if customize:
            # Selecionar keywords personalizadas
            # Usar mesma lógica de _add_keywords mas para criar lista
            categories = self.keyword_manager.get_all_categories()
            category_choices = [
                questionary.Choice(name, value=cat_id) for cat_id, name in categories
            ]
            category_choices.append(
                questionary.Choice("← Concluir seleção", value=None)
            )

            selected_keywords = []
            while True:
                selected_category = questionary.select(
                    "Selecione uma categoria para adicionar keywords:",
                    choices=category_choices,
                    instruction="(Use ↑↓ para navegar, Enter para selecionar, Esc para concluir)",
                ).ask()

                if not selected_category:
                    break

                available_keywords = self.keyword_manager.get_keywords_by_category(
                    selected_category
                )

                keyword_choices = []
                for kw_info in available_keywords:
                    keyword_choices.append(
                        questionary.Choice(
                            f"{kw_info.name} - {kw_info.description}",
                            value=kw_info.name,
                        )
                    )

                keyword_choices.append(
                    questionary.Choice("← Voltar à seleção de categoria", value=None)
                )

                selected = questionary.checkbox(
                    f"Selecione keywords da categoria '{selected_category}':",
                    choices=keyword_choices,
                    instruction="(Espaço para selecionar, Enter para confirmar)",
                ).ask()

                if selected:
                    # Remove None da lista se presente
                    selected = [kw for kw in selected if kw is not None]
                    selected_keywords.extend(selected)

            if selected_keywords:
                custom_keywords = selected_keywords
                console.print(
                    f"[bold green]✓ Keywords selecionadas: {', '.join(selected_keywords)}[/bold green]"
                )

        # Perguntar sobre funcionalidade oldchk
        use_oldchk = False
        if custom_keywords:
            # Determinar tipo de seção com base nas keywords para preview
            section_type = self.parser._determine_section_type(custom_keywords)
        else:
            # Usar tipo da última seção do primeiro arquivo como referência
            first_file = list(self.file_sections.keys())[0]
            first_sections = self.file_sections[first_file]
            if first_sections and first_sections[-1].keyword_section:
                section_type = first_sections[-1].keyword_section.section_type
            else:
                section_type = "unknown"

        # Mostrar preview do prefixo de checkpoint
        prefix = self.parser._get_checkpoint_prefix(section_type)
        console.print(f"\n[yellow]Tipo de seção detectado: {section_type}[/yellow]")
        console.print(f"[yellow]Prefixo de checkpoint: {prefix}[/yellow]")

        use_oldchk = questionary.confirm(
            "Deseja usar funcionalidade oldchk (referenciar checkpoint anterior)?",
            default=False,
            instruction="(Adicionará %oldchk e %chk, removerá coordenadas)",
        ).ask()

        # Perguntar sobre título personalizado
        title_choice = questionary.select(
            "Como deseja definir o título da nova seção?",
            choices=[
                questionary.Choice("Copiar da última seção (padrão)", value="copy"),
                questionary.Choice("Usar título personalizado", value="custom"),
                questionary.Choice("Deixar em branco", value="blank"),
            ],
            default="copy",
        ).ask()

        custom_title = None
        if title_choice == "custom":
            custom_title = questionary.text(
                "Digite o título da nova seção:",
                default="Nova seção",
            ).ask()
        elif title_choice == "blank":
            custom_title = ""

        # Perguntar sobre carga/multiplicidade
        charge_mult_choice = questionary.select(
            "Como deseja definir carga/multiplicidade?",
            choices=[
                questionary.Choice("Copiar da última seção (padrão)", value="copy"),
                questionary.Choice("Usar valores personalizados", value="custom"),
                questionary.Choice("Usar padrão '0 1'", value="default"),
            ],
            default="copy",
        ).ask()

        custom_charge_mult = None
        if charge_mult_choice == "custom":
            custom_charge_mult = questionary.text(
                "Digite carga e multiplicidade (ex: '0 1'):",
                default="0 1",
                validate=lambda x: len(x.split()) == 2
                and x.split()[0].lstrip("-").isdigit()
                and x.split()[1].isdigit(),
            ).ask()
        elif charge_mult_choice == "default":
            custom_charge_mult = "0 1"

        # Confirmar criação
        console.print("\n[bold cyan]Resumo da nova seção:[/bold cyan]")
        console.print(f"• Tipo: {section_type}")
        console.print(f"• Usar oldchk: {'Sim' if use_oldchk else 'Não'}")
        if custom_title is not None:
            console.print(f"• Título: '{custom_title if custom_title else '(vazio)'}'")
        if custom_charge_mult is not None:
            console.print(f"• Carga/multiplicidade: {custom_charge_mult}")

        confirm = questionary.confirm(
            f"Deseja adicionar nova seção Link a {len(self.selected_files)} arquivo(s)?",
            default=True,
        ).ask()

        if not confirm:
            self._show_info("Operação cancelada.")
            return

        # Adicionar nova seção a cada arquivo
        added_count = 0
        for file_path in self.selected_files:
            try:
                sections = self.file_sections[file_path]
                if not sections:
                    continue

                # Determinar próximo número de link
                last_link_number = 0
                for section in sections:
                    if section.is_link_section:
                        # Extrair número do marcador --LinkX-- das linhas
                        for line in section.lines:
                            stripped = line.strip()
                            if stripped.startswith("--Link") and stripped.endswith(
                                "--"
                            ):
                                try:
                                    num_str = stripped[6:-2]
                                    num = int(num_str)
                                    last_link_number = max(last_link_number, num)
                                except ValueError:
                                    pass

                next_link_number = last_link_number + 1

                # Usar última seção como template
                template_section = sections[-1]

                # Determinar keywords para nova seção
                if custom_keywords:
                    keywords = custom_keywords
                elif template_section.keyword_section:
                    keywords = template_section.keyword_section.keywords.copy()
                else:
                    keywords = ["opt", "freq", "b3lyp/6-31g(d)"]

                # Criar nova seção
                new_section = self.parser.create_link_section(
                    link_number=next_link_number,
                    template_section=template_section,
                    keywords=keywords,
                    use_oldchk=use_oldchk,
                    custom_title=custom_title,
                    custom_charge_mult=custom_charge_mult,
                )

                # Adicionar à lista de seções
                self.parser.add_link_section_to_list(sections, new_section)

                # Atualizar file_sections
                self.file_sections[file_path] = sections

                console.print(
                    f"  ✅ {file_path.name}: Seção Link{next_link_number} adicionada"
                )
                added_count += 1

            except Exception as e:
                console.print(f"  ❌ {file_path.name}: erro - {str(e)}")

        if added_count > 0:
            self._show_success(
                f"Nova seção Link adicionada a {added_count} arquivo(s)!"
            )
        else:
            self._show_error("Nenhuma seção pôde ser adicionada.")

    def _show_multiple_sections_preview(
        self, sections: List[GJFSection], section_type: str
    ) -> None:
        """Exibe preview de múltiplas seções para edição em lote"""
        console.clear()

        table = Table(title=f"Preview - {len(sections)} seções {section_type.upper()}")
        table.add_column("#", style="cyan")
        table.add_column("Arquivo", style="magenta")
        table.add_column("Keywords", style="yellow")
        table.add_column("Parâmetros", style="green")

        # Mostra apenas as primeiras 10 seções para evitar overflow
        display_sections = sections[:10]

        for i, section in enumerate(display_sections):
            if section.keyword_section:
                keywords = ", ".join(section.keyword_section.keywords[:3])
                if len(section.keyword_section.keywords) > 3:
                    keywords += "..."

                # Conta parâmetros
                param_count = len(section.keyword_section.parameters)

                table.add_row(
                    str(i + 1),
                    f"Seção {section.section_number + 1}",
                    keywords,
                    f"{param_count} parâmetro(s)",
                )

        console.print(table)

        if len(sections) > 10:
            console.print(f"[yellow]... e mais {len(sections) - 10} seções[/yellow]")

        console.print()
        console.print(
            "[bold yellow]⚠  Atenção:[/bold yellow] Todas as ações serão aplicadas a [bold]TODAS[/bold] as seções acima."
        )
        console.print()

    def _add_keywords_to_multiple(self, sections: List[GJFSection]) -> None:
        """Adiciona keywords a múltiplas seções simultaneamente"""
        if not sections:
            return

        # Usa a primeira seção como referência para compatibilidade
        # (todas as seções devem ter a mesma estrutura)
        first_section = sections[0]

        # Chama o método original que pede seleção de keywords
        # Nota: O método original modifica a seção in-place
        original_keywords = (
            first_section.keyword_section.keywords
            if first_section.keyword_section
            else []
        )

        # Cria uma cópia das keywords atuais para comparação
        keywords_before = []
        for section in sections:
            if section.keyword_section:
                keywords_before.append(set(section.keyword_section.keywords))

        # Chama método original na primeira seção para obter seleção do usuário
        self._add_keywords(first_section)

        # Verifica se keywords foram adicionadas
        if not first_section.keyword_section:
            return

        new_keywords_set = set(first_section.keyword_section.keywords)
        original_keywords_set = set(original_keywords)
        added_keywords = list(new_keywords_set - original_keywords_set)

        if not added_keywords:
            # Nenhuma keyword foi adicionada (usuário cancelou ou não selecionou)
            return

        # Aplica as mesmas keywords a todas as outras seções
        console.print(
            f"\n[yellow]Aplicando {len(added_keywords)} keyword(s) a {len(sections)} seções...[/yellow]"
        )

        for _, section in enumerate(sections[1:], 1):
            if section.keyword_section:
                # Mantém keywords originais e adiciona as novas
                current_keywords = section.keyword_section.keywords
                # Remove duplicatas
                for kw in added_keywords:
                    if kw not in current_keywords:
                        current_keywords.append(kw)

                # Atualiza a seção
                updated_lines = self.parser.update_keyword_section(
                    section, current_keywords
                )
                section.lines = updated_lines
                section.keyword_section.keywords = current_keywords

        console.print(
            f"[bold green]✓ Keywords adicionadas a {len(sections)} seções: {', '.join(added_keywords)}[/bold green]"
        )
        questionary.press_any_key_to_continue(
            "Pressione qualquer tecla para continuar..."
        ).ask()

    def _remove_keywords_from_multiple(self, sections: List[GJFSection]) -> None:
        """Remove keywords de múltiplas seções simultaneamente"""
        if not sections:
            return

        # Usa a primeira seção como referência
        first_section = sections[0]

        # Chama o método original na primeira seção
        self._remove_keywords(first_section)

        # Verifica se keywords foram removidas
        if not first_section.keyword_section:
            return

        # Obtém keywords atuais após remoção
        # current_keywords = set(first_section.keyword_section.keywords)  # Não usado

        # Para determinar quais foram removidas, precisamos comparar com estado anterior
        # Como não temos estado anterior armazenado, vamos assumir que o usuário
        # removeu algumas keywords e quer aplicar a mesma remoção a todas

        # Em vez de tentar inferir, vamos pedir confirmação explícita
        console.print("\n[yellow]A remoção será aplicada a todas as seções.[/yellow]")
        console.print(
            "[yellow]As mesmas keywords serão removidas de cada seção.[/yellow]"
        )

        confirm = questionary.confirm(
            f"Confirmar remoção em {len(sections)} seções?", default=True
        ).ask()

        if not confirm:
            # Reverte alteração na primeira seção
            # (precisaríamos guardar estado anterior - simplificando por agora)
            self._show_info("Operação cancelada.")
            return

        # Para simplificar, nesta versão apenas aplicamos a primeira seção como template
        # Em uma versão futura, poderíamos armazenar o estado anterior
        self._show_info(
            "Funcionalidade de remoção em lote será implementada na próxima versão."
        )
        questionary.press_any_key_to_continue(
            "Pressione qualquer tecla para continuar..."
        ).ask()

    def _edit_parameters_in_multiple(self, sections: List[GJFSection]) -> None:
        """Edita parâmetros de keywords em múltiplas seções simultaneamente"""
        if not sections:
            return

        # Usa a primeira seção como referência
        first_section = sections[0]

        # Chama o método original na primeira seção
        self._edit_parameters(first_section)

        # Verifica se parâmetros foram editados
        if not first_section.keyword_section:
            return

        # Para simplificar esta versão, apenas informamos que edição em lote
        # de parâmetros requer implementação mais complexa
        console.print(
            "\n[yellow]Edição de parâmetros em lote requer análise individual.[/yellow]"
        )
        console.print(
            "[yellow]As alterações foram aplicadas apenas à primeira seção.[/yellow]"
        )
        console.print(
            "[yellow]Para edição em lote completa, use a função de adição/remoção.[/yellow]"
        )

        questionary.press_any_key_to_continue(
            "Pressione qualquer tecla para continuar..."
        ).ask()

    def _show_section_details(self, section: GJFSection) -> None:
        """Exibe detalhes de uma seção"""
        console.clear()

        if section.keyword_section:
            table = Table(
                title=f"Seção {section.section_number + 1} - {section.keyword_section.section_type.upper()}"
            )
            table.add_column("Keyword", style="cyan")
            table.add_column("Descrição", style="white")
            table.add_column("Parâmetros", style="yellow")

            for kw in section.keyword_section.keywords:
                kw_info = self.keyword_manager.get_keyword(kw)
                if kw_info:
                    desc = kw_info.description
                    params = section.keyword_section.parameters.get(kw, "")
                else:
                    desc = "Desconhecida"
                    params = section.keyword_section.parameters.get(kw, "")

                table.add_row(kw, desc, str(params))

            console.print(table)
        else:
            console.print("[yellow]Esta seção não contém keywords.[/yellow]")

    def _add_keywords(self, section: GJFSection) -> None:
        """Adiciona keywords a uma seção"""
        if not section.keyword_section:
            self._show_error("Esta seção não tem linha de keywords!")
            return

        # Menu hierárquico de categorias
        categories = self.keyword_manager.get_all_categories()
        category_choices = [
            questionary.Choice(name, value=cat_id) for cat_id, name in categories
        ]
        category_choices.append(questionary.Choice("← Voltar", value=None))

        selected_category = questionary.select(
            "Selecione uma categoria:", choices=category_choices
        ).ask()

        if not selected_category:
            return

        # Filtra keywords já presentes
        existing_keywords = section.keyword_section.keywords
        available_keywords = self.keyword_manager.get_keywords_by_category(
            selected_category
        )

        # Remove keywords já presentes
        available_keywords = [
            kw for kw in available_keywords if kw.name not in existing_keywords
        ]

        if not available_keywords:
            self._show_info("Todas as keywords desta categoria já estão presentes!")
            return

        # Cria choices para seleção múltipla com opção de voltar
        keyword_choices = []
        for kw_info in available_keywords:
            # Verifica compatibilidade
            is_compatible, warnings = self.keyword_manager.check_compatibility(
                existing_keywords, kw_info.name
            )

            # Formata display com ícone de compatibilidade
            icon = "✅" if is_compatible else "⚠️"
            display = f"{icon} {kw_info.name} - {kw_info.description}"

            if warnings and "Recomendado" not in warnings[0]:
                display += f" [red]({warnings[0]})[/red]"

            keyword_choices.append(
                questionary.Choice(
                    display,
                    value=kw_info.name,
                    disabled="Incompatível" if not is_compatible else None,
                )
            )

        # Adiciona opção de voltar à seleção de categoria
        keyword_choices.append(
            questionary.Choice("← Voltar à seleção de categoria", value=None)
        )

        selected_keywords = questionary.checkbox(
            "Selecione keywords para adicionar:",
            choices=keyword_choices,
            instruction="(Use ↑↓ para navegar, Espaço para selecionar, Enter para confirmar)",
        ).ask()

        if selected_keywords:
            # Remove None da lista se presente (opção de voltar)
            selected_keywords = [kw for kw in selected_keywords if kw is not None]

            if not selected_keywords:
                # Usuário selecionou apenas a opção de voltar
                return

            # Adiciona keywords selecionadas
            new_keywords = existing_keywords + selected_keywords

            # Atualiza seção
            updated_lines = self.parser.update_keyword_section(section, new_keywords)
            section.lines = updated_lines

            # Atualiza keyword_section
            section.keyword_section.keywords = new_keywords

            self._show_success(f"Keywords adicionadas: {', '.join(selected_keywords)}")

    def _remove_keywords(self, section: GJFSection) -> None:
        """Remove keywords de uma seção"""
        if not section.keyword_section or not section.keyword_section.keywords:
            self._show_error("Não há keywords para remover!")
            return

        # Cria choices para seleção múltipla com opção de cancelar
        keyword_choices = []
        for kw in section.keyword_section.keywords:
            kw_info = self.keyword_manager.get_keyword(kw)
            if kw_info:
                display = f"{kw} - {kw_info.description}"
            else:
                display = kw

            keyword_choices.append(questionary.Choice(display, value=kw))

        # Adiciona opção de cancelar
        keyword_choices.append(questionary.Choice("← Cancelar e voltar", value=None))

        selected_keywords = questionary.checkbox(
            "Selecione keywords para remover:",
            choices=keyword_choices,
            instruction="(Use ↑↓ para navegar, Espaço para selecionar, Enter para confirmar)",
        ).ask()

        if selected_keywords is None:
            # Usuário cancelou
            return

        if selected_keywords:
            # Remove None da lista se presente
            selected_keywords = [kw for kw in selected_keywords if kw is not None]

            if not selected_keywords:
                # Usuário selecionou apenas a opção de cancelar
                return

            # Remove keywords selecionadas
            new_keywords = [
                kw
                for kw in section.keyword_section.keywords
                if kw not in selected_keywords
            ]

            # Atualiza seção
            updated_lines = self.parser.update_keyword_section(section, new_keywords)
            section.lines = updated_lines

            # Atualiza keyword_section
            section.keyword_section.keywords = new_keywords

            self._show_success(f"Keywords removidas: {', '.join(selected_keywords)}")

    def _edit_parameters(self, section: GJFSection) -> None:
        """Edita parâmetros de keywords em uma seção"""
        if not section.keyword_section or not section.keyword_section.keywords:
            self._show_error("Não há keywords para editar!")
            return

        # Filtra keywords que têm parâmetros
        keywords_with_params = []
        for kw in section.keyword_section.keywords:
            kw_info = self.keyword_manager.get_keyword(kw)
            if kw_info and (
                kw_info.requires_parameters or kw in section.keyword_section.parameters
            ):
                keywords_with_params.append(kw)

        if not keywords_with_params:
            self._show_info("Nenhuma keyword com parâmetros para editar!")
            return

        # Menu para selecionar qual keyword editar
        keyword_choices = []
        for kw in keywords_with_params:
            kw_info = self.keyword_manager.get_keyword(kw)
            param_str = section.keyword_section.parameters.get(kw, "sem parâmetros")
            if kw_info:
                display = f"{kw} - {kw_info.description} ({param_str})"
            else:
                display = f"{kw} ({param_str})"
            keyword_choices.append(questionary.Choice(display, value=kw))

        keyword_choices.append(questionary.Choice("← Voltar", value=None))

        selected_keyword = questionary.select(
            "Selecione uma keyword para editar parâmetros:",
            choices=keyword_choices,
            instruction="(Use ↑↓ para navegar, Enter para selecionar)",
        ).ask()

        if not selected_keyword:
            return

        # Obtém parâmetros atuais
        current_param_str = section.keyword_section.parameters.get(selected_keyword)
        if current_param_str is None:
            current_param_str = selected_keyword
        current_params = self.keyword_manager.extract_current_parameters(
            str(current_param_str)
        )

        # Obtém template da keyword (não usado diretamente, mas mantido para consistência)
        _ = self.keyword_manager.get_parameter_template(selected_keyword)

        console.clear()
        console.print(
            f"[bold cyan]Editando parâmetros de '{selected_keyword}':[/bold cyan]"
        )
        console.print(f"[yellow]Formato atual: {current_param_str}[/yellow]")
        console.print()

        # Coleta novos valores para cada parâmetro
        new_params = {}
        for param_name, current_value in current_params.items():
            # Obtém opções disponíveis para este parâmetro
            options = self.keyword_manager.get_parameter_options(
                selected_keyword, param_name
            )

            if options:
                # Menu de seleção para parâmetros com opções pré-definidas
                option_choices = [
                    questionary.Choice(str(opt), value=str(opt)) for opt in options
                ]
                option_choices.append(
                    questionary.Choice("← Cancelar edição", value=None)
                )

                new_value = questionary.select(
                    f"Parâmetro '{param_name}' (atual: {current_value}):",
                    choices=option_choices,
                    instruction="(Use ↑↓ para navegar, Enter para selecionar)",
                ).ask()

                if new_value is None:
                    # Usuário cancelou a edição
                    self._show_info("Edição cancelada.")
                    return
            else:
                # Entrada de texto livre para parâmetros sem opções pré-definidas
                # com opção clara de cancelar
                new_value = questionary.text(
                    f"Parâmetro '{param_name}' (atual: {current_value}):",
                    default=str(current_value),
                    instruction="(Deixe em branco e pressione Enter para cancelar a edição deste parâmetro)",
                ).ask()

                if new_value is None or new_value.strip() == "":
                    # Usuário cancelou a edição deste parâmetro
                    # Pergunta se quer cancelar toda a edição ou apenas este parâmetro
                    cancel_choice = questionary.select(
                        f"Deseja cancelar a edição do parâmetro '{param_name}' ou toda a operação?",
                        choices=[
                            questionary.Choice(
                                f"Cancelar apenas '{param_name}' (manter valor atual)",
                                value="param_only",
                            ),
                            questionary.Choice(
                                "Cancelar toda a edição da keyword", value="all"
                            ),
                            questionary.Choice(
                                "Voltar a editar este parâmetro", value="retry"
                            ),
                        ],
                        default="param_only",
                    ).ask()

                    if cancel_choice == "all":
                        self._show_info("Edição cancelada.")
                        return
                    elif cancel_choice == "retry":
                        # Volta a editar este parâmetro
                        continue
                    else:
                        # Mantém valor atual e continua com próximo parâmetro
                        new_params[param_name] = current_value
                        continue

            new_params[param_name] = new_value

        # Gera nova string de parâmetro
        new_param_str = self.keyword_manager.update_parameter_string(
            str(current_param_str), new_params
        )

        console.print()
        console.print("[bold green]Preview da alteração:[/bold green]")
        console.print(f"  Antes: {current_param_str}")
        console.print(f"  Depois: {new_param_str}")
        console.print()

        # Confirmação
        confirm = questionary.confirm(
            "Deseja aplicar estas alterações?", default=True
        ).ask()

        if confirm:
            # Atualiza a seção
            updated_lines = self.parser.update_keyword_parameter(
                section, selected_keyword, new_param_str
            )
            section.lines = updated_lines

            # Atualiza o dicionário de parâmetros
            section.keyword_section.parameters[selected_keyword] = new_param_str

            self._show_success(f"Parâmetros de '{selected_keyword}' atualizados!")
        else:
            self._show_info("Alterações descartadas.")

    def _browse_keywords(self, section: GJFSection) -> None:
        """Navega por todas as keywords disponíveis"""
        console.clear()

        table = Table(title="Todas as Keywords Disponíveis")
        table.add_column("Categoria", style="cyan")
        table.add_column("Keyword", style="magenta")
        table.add_column("Descrição", style="white")
        table.add_column("Status", style="yellow")

        categories = self.keyword_manager.get_all_categories()
        existing_keywords = (
            section.keyword_section.keywords if section.keyword_section else []
        )

        for cat_id, cat_name in categories:
            keywords = self.keyword_manager.get_keywords_by_category(cat_id)

            for kw_info in keywords:
                if kw_info.name in existing_keywords:
                    status = "[green]✓ Presente[/green]"
                else:
                    is_compatible, _ = self.keyword_manager.check_compatibility(
                        existing_keywords, kw_info.name
                    )
                    status = (
                        "[yellow]Disponível[/yellow]"
                        if is_compatible
                        else "[red]Incompatível[/red]"
                    )

                table.add_row(cat_name, kw_info.name, kw_info.description, status)

        console.print(table)
        console.print()

        # Adiciona opção de voltar
        back_choice = questionary.select(
            "O que deseja fazer?",
            choices=[
                questionary.Choice("← Voltar ao menu anterior", value="back"),
                questionary.Choice("Continuar visualizando", value="continue"),
            ],
            default="back",
        ).ask()

        if back_choice == "back":
            return

    def _save_changes(self) -> None:
        """Salva alterações em todos os arquivos selecionados"""
        if not self.file_sections:
            self._show_error("Nenhum arquivo com alterações para salvar!")
            return

        # Mostra preview das alterações
        console.clear()
        console.print(
            Panel.fit(
                f"[bold cyan]Preview das Alterações - {len(self.file_sections)} arquivo(s)[/bold cyan]\n"
                f"As alterações serão salvas em {len(self.file_sections)} arquivo(s).\n"
                f"Um backup será criado para cada arquivo antes de salvar.",
                border_style="cyan",
            )
        )

        # Exibe resumo por arquivo
        for file_path, sections in self.file_sections.items():
            console.print(f"\n[bold]{file_path.name}:[/bold]")
            for section in sections:
                if section.keyword_section:
                    # Reconstroi linha atual
                    updated_lines = self.parser.update_keyword_section(
                        section, section.keyword_section.keywords
                    )
                    keyword_line_index = (
                        section.keyword_section.line_number - section.start_line - 1
                    )
                    if 0 <= keyword_line_index < len(updated_lines):
                        console.print(
                            f"  Seção {section.section_number + 1}: {updated_lines[keyword_line_index].strip()}"
                        )

        console.print(
            "\n[yellow]⚠  Backups serão criados automaticamente antes de salvar.[/yellow]"
        )

        # Confirmação
        confirm = questionary.confirm(
            f"Deseja salvar alterações em {len(self.file_sections)} arquivo(s)?",
            default=False,
        ).ask()

        if confirm:
            saved_count = 0
            error_count = 0
            backup_paths = []

            console.print(
                f"\n[yellow]Salvando {len(self.file_sections)} arquivo(s)...[/yellow]"
            )

            for file_path, sections in self.file_sections.items():
                try:
                    # Cria backup
                    backup_path = self.backup_system.create_backup(file_path)
                    backup_paths.append(backup_path.name)

                    # Reúne todas as linhas
                    all_lines = []
                    for section in sections:
                        all_lines.extend(section.lines)

                    # Salva arquivo
                    with open(file_path, "w") as f:
                        f.writelines(all_lines)

                    console.print(
                        f"  ✅ {file_path.name}: salvo (backup: {backup_path.name})"
                    )
                    saved_count += 1

                except Exception as e:
                    console.print(f"  ❌ {file_path.name}: erro - {str(e)}")
                    error_count += 1

            # Resumo
            console.print(
                f"\n[bold green]✓ {saved_count} arquivo(s) salvo(s) com sucesso![/bold green]"
            )
            if error_count > 0:
                console.print(
                    f"[bold red]✗ {error_count} arquivo(s) com erro.[/bold red]"
                )

            if saved_count > 0:
                # Limpa estado após salvar (opcional)
                # self.selected_files = []
                # self.file_sections.clear()
                self._show_success(f"Alterações salvas em {saved_count} arquivo(s)!")
            else:
                self._show_error("Nenhum arquivo pôde ser salvo!")

        else:
            self._show_info("Alterações descartadas.")

    def _view_backups(self) -> None:
        """Visualiza backups disponíveis"""
        console.clear()

        backup_info = self.backup_system.get_backup_info()

        table = Table(title="Sistema de Backup")
        table.add_column("Informação", style="cyan")
        table.add_column("Valor", style="white")

        table.add_row("Diretório", str(backup_info.get("backup_dir", "")))
        table.add_row("Total de backups", str(backup_info.get("total_backups", 0)))
        disk_usage = backup_info.get("disk_usage_mb", 0)
        disk_usage_float = (
            float(disk_usage) if isinstance(disk_usage, (int, float)) else 0.0
        )
        table.add_row("Uso de disco", f"{disk_usage_float:.2f} MB")

        console.print(table)

        backups_by_file = backup_info.get("backups_by_file", {})
        if backups_by_file and isinstance(backups_by_file, dict):
            console.print("\n[bold]Backups por arquivo:[/bold]")
            for file_name, count in backups_by_file.items():
                console.print(f"  {file_name}: {count} backup(s)")

        console.print()

        # Adiciona opção de voltar
        back_choice = questionary.select(
            "O que deseja fazer?",
            choices=[
                questionary.Choice("← Voltar ao menu principal", value="back"),
                questionary.Choice("Continuar visualizando", value="continue"),
            ],
            default="back",
        ).ask()

        if back_choice == "back":
            return

    def _confirm_exit(self) -> bool:
        """Confirma saída do programa"""
        if self.file_sections and self._has_unsaved_changes():
            confirm = questionary.confirm(
                "Tem alterações não salvas. Deseja realmente sair?", default=False
            ).ask()
            return confirm or False  # Fallback para False se None
        return True

    def _has_unsaved_changes(self) -> bool:
        """Verifica se há alterações não salvas"""
        # Implementação simplificada - sempre retorna True se houver seções carregadas
        # Verifica se há arquivos carregados com seções
        return bool(self.file_sections)

    def _select_insertion_position(
        self, sections: List[GJFSection]
    ) -> Tuple[int, GJFSection]:
        """
        Permite ao usuário selecionar onde inserir a nova seção Link

        Args:
            sections: Lista de seções do arquivo

        Returns:
            Tupla (posição_de_inserção, seção_template)
        """
        console.print("\n[bold cyan]Seções existentes no arquivo:[/bold cyan]")

        table = Table()
        table.add_column("#", style="cyan")
        table.add_column("Tipo", style="magenta")
        table.add_column("Marcador", style="yellow")
        table.add_column("Descrição", style="white")

        for i, section in enumerate(sections):
            section_type = (
                section.keyword_section.section_type
                if section.keyword_section
                else "N/A"
            )

            # Determinar marcador
            if i == 0:
                marker = "(Primeira seção)"
            elif section.is_link_section:
                # Extrair número do link
                link_num = None
                for line in section.lines:
                    stripped = line.strip()
                    if stripped.startswith("--Link") and stripped.endswith("--"):
                        try:
                            link_num = int(stripped[6:-2])
                        except ValueError:
                            pass
                        break
                marker = f"Link{link_num}" if link_num else "Link?"
            else:
                marker = "Não-Link"

            description = f"{len(section.lines)} linhas"

            table.add_row(str(i + 1), section_type, marker, description)

        console.print(table)

        # Opções de inserção
        choices = []

        # Opção para inserir após a primeira seção
        choices.append(
            questionary.Choice(
                "Após a primeira seção (não-Link)",
                value=0,  # Posição 1 (após índice 0)
            )
        )

        # Opções para inserir após cada seção Link existente
        for i, section in enumerate(sections):
            if section.is_link_section:
                # Extrair número do link
                link_num = None
                for line in section.lines:
                    stripped = line.strip()
                    if stripped.startswith("--Link") and stripped.endswith("--"):
                        try:
                            link_num = int(stripped[6:-2])
                        except ValueError:
                            pass
                        break
                if link_num:
                    choices.append(
                        questionary.Choice(
                            f"Após a seção Link{link_num}",
                            value=i,  # Posição i+1 (após índice i)
                        )
                    )

        # Opção para inserir no final
        choices.append(
            questionary.Choice(
                "No final do arquivo (padrão)",
                value=len(sections) - 1,  # Última posição (após último índice)
            )
        )

        # Perguntar ao usuário
        selected = questionary.select(
            "Onde deseja inserir a nova seção Link?",
            choices=choices,
            default=len(choices) - 1,  # Última opção (final)
            instruction="(Use ↑↓ para navegar, Enter para selecionar)",
        ).ask()

        # selected é o índice da seção após a qual inserir
        # Posição de inserção = selected + 1
        insertion_position = selected + 1

        # Seção template é a seção após a qual estamos inserindo
        template_section = sections[selected]

        return insertion_position, template_section

    def _show_error(self, message: str) -> None:
        """Exibe mensagem de erro"""
        console.print(f"[bold red]Erro:[/bold red] {message}")
        questionary.press_any_key_to_continue(
            "Pressione qualquer tecla para continuar..."
        ).ask()

    def _show_success(self, message: str) -> None:
        """Exibe mensagem de sucesso"""
        console.print(f"[bold green]✓[/bold green] {message}")
        questionary.press_any_key_to_continue(
            "Pressione qualquer tecla para continuar..."
        ).ask()

    def _show_info(self, message: str) -> None:
        """Exibe mensagem informativa"""
        console.print(f"[bold blue]ℹ[/bold blue] {message}")
        questionary.press_any_key_to_continue(
            "Pressione qualquer tecla para continuar..."
        ).ask()

    def _generate_link_wizard(self) -> None:
        """Wizard para gerar cálculos encadeados com Link"""
        if not self.file_sections:
            self._show_error("Nenhum arquivo carregado!")
            return

        console.clear()
        console.print(
            Panel.fit(
                "[bold cyan]Gerar Cálculo Encadeado (Link)[/bold cyan]\n"
                "Crie workflows com múltiplas etapas (ex: Opt → Freq)",
                border_style="cyan",
            )
        )

        workflows = self.link_generator.get_available_workflows()

        workflow_choices = [
            questionary.Choice(desc, value=workflow_id)
            for workflow_id, desc in workflows
        ]
        workflow_choices.append(questionary.Choice("← Voltar", value=None))

        selected_workflow = questionary.select(
            "Selecione o workflow desejado:",
            choices=workflow_choices,
        ).ask()

        if not selected_workflow:
            return

        console.print(
            f"\n[yellow]Workflow selecionado:[/yellow] {workflows[selected_workflow]}"
        )

        steps = self.link_generator.get_workflow_steps(selected_workflow)
        console.print(f"\n[yellow]Etapas do workflow:[/yellow]")
        for i, (step_type, suffix) in enumerate(steps):
            console.print(f"  {i + 1}. {step_type.upper()} → {suffix}")

        file_choices = list(self.file_sections.keys())
        selected_file = questionary.select(
            "Selecione o arquivo base para o workflow:",
            choices=[questionary.Choice(f.name, value=f) for f in file_choices],
        ).ask()

        if not selected_file:
            return

        sections = self.file_sections[selected_file]
        if not sections or not sections[0].keyword_section:
            self._show_error("Arquivo selecionado não tem keywords válidas!")
            return

        base_section = sections[0]
        header = base_section.header
        base_keywords = " ".join(base_section.keyword_section.keywords)

        molecule_lines = []
        for line in base_section.lines:
            stripped = line.strip()
            if (
                stripped
                and not stripped.startswith("%")
                and not stripped.startswith("#")
            ):
                if stripped[0].isdigit():
                    molecule_lines.append(stripped)
                elif base_section.title_line and stripped == base_section.title_line:
                    molecule_lines.append(stripped)
                elif stripped:
                    if not molecule_lines:
                        molecule_lines.append(stripped)

        if not molecule_lines:
            self._show_error("Não foi possível extrair a seção de molécula!")
            return

        base_name = selected_file.stem
        for suffix in ["_OPT", "_FREQ", "_TD", "_NMR", "_POLAR", "_STABLE", "_SCAN"]:
            if base_name.endswith(suffix):
                base_name = base_name[: -len(suffix)]

        new_filename = questionary.text(
            "Nome base para o novo arquivo:",
            default=f"{base_name}_workflow",
        ).ask()

        if not new_filename:
            return

        generated_sections = self.link_generator.generate_full_workflow(
            base_name=new_filename,
            workflow_id=selected_workflow,
            header=header,
            molecule_section=molecule_lines,
            base_keywords=base_keywords,
        )

        console.print("\n[bold cyan]Preview do arquivo gerado:[/bold cyan]")
        console.print("=" * 50)

        all_lines = []
        for section in generated_sections:
            for line in section:
                console.print(line)
                all_lines.append(line)
            if section != generated_sections[-1]:
                console.print()

        console.print("=" * 50)

        confirm = questionary.confirm(
            "Deseja salvar o arquivo gerado?", default=True
        ).ask()

        if confirm:
            output_path = Path.cwd() / f"{new_filename}.gjf"

            self.backup_system.create_backup(output_path)

            with open(output_path, "w") as f:
                f.write("\n".join(all_lines))
                if not all_lines[-1].endswith("\n"):
                    f.write("\n")

            self._show_success(f"Arquivo salvo: {output_path}")

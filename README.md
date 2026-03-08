# GJF Editor

Editor de Keywords Gaussian com interface wizard interativa.

## 📋 Funcionalidades

- **Edição interativa de keywords**: Adicione, remova ou edite keywords em arquivos .gjf
- **Compatibilidade automática**: Verifica compatibilidade entre keywords
- **Edição de parâmetros**: Edite parâmetros de keywords como `td=(nstates=50,root=1)`
- **Sistema de backup**: Cria backups automáticos antes de salvar alterações
- **Interface wizard**: Navegação intuitiva com opções de "voltar" em todos os menus
- **Estrutura Hierárquica**: Keywords organizadas por categorias (DFT, bases, solventes, etc.)
- **Suporte a Múltiplas Seções**: Detecta automaticamente seções `--LinkX--`
- **Edição em lote multi-arquivo**: Selecione múltiplos arquivos .gjf e aplique as mesmas modificações a todas as seções do mesmo tipo (OPT/TD)

## Instalação

1. Clone o repositório ou copie os arquivos
2. Crie e ative o ambiente virtual:
   ```bash
   uv venv
   source .venv/bin/activate
   ```
3. Instale as dependências:
   ```bash
   uv pip install -r requirements.txt
   ```

## Estrutura do Projeto

```
gjf_editor/
├── src/                    # Código fonte
│   ├── parser.py          # Parser de arquivos .gjf
│   ├── keywords.py        # Gerenciador de keywords
│   ├── interface.py       # Interface CLI wizard
│   └── backup.py          # Sistema de backup
├── data/                  # Dados de keywords
│   └── keywords.json      # Lista completa de keywords Gaussian
├── backups/               # Backups automáticos
├── main.py               # Ponto de entrada
├── requirements.txt      # Dependências
└── README.md            # Esta documentação
```

## Organograma do Sistema

### Arquitetura Multi-Arquivo

```
┌─────────────────────────────────────────────────────────────────────┐
│                      ARQUITETURA DO GJF EDITOR                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  +-------------------+    +-------------------+    +-------------+  │
│  │   CLIInterface    │    │    GJFParser      │    │  Keyword    │  │
│  │  (Wizard Multi-   │◄──►│   (Análise de     │◄──►│  Manager    │  │
│  │    Arquivo)       │    │   Arquivos .gjf)  │    │ (Regras &   │  │
│  +-------------------+    +-------------------+    │  Dados)     │  │
│         │                      │                   +-------------+  │
│         │                      │                         │          │
│         ▼                      ▼                         ▼          │
│  +-------------------+    +-------------------+    +-------------+  │
│  │  BackupSystem     │    │  Múltiplos        │    │  Arquivo    │  │
│  │  (Gestão de       │    │  Arquivos .gjf    │    │  keywords   │  │
│  │   Versões)        │    │  Selecionados     │    │  .json      │  │
│  +-------------------+    +-------------------+    +-------------+  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### Fluxo de Funcionamento (Multi-Arquivo)

```
┌─────────────────┐
│   INICIALIZAÇÃO │
└────────┬────────┘
         ▼
┌─────────────────┐
│  SELEÇÃO MÚLTIPLA│
│  • Checkbox      │
│  • "Selecionar   │
│    todos"        │
│  • Validação     │
└────────┬────────┘
         ▼
┌─────────────────┐
│ CARREGAMENTO    │
│  • Parser por   │
│    arquivo      │
│  • Tratamento   │
│    de erros     │
│  • Agrupamento  │
│    por tipo     │
└────────┬────────┘
         ▼
┌─────────────────┐
│  EDIÇÃO EM LOTE │
│  • Escolha tipo │
│    (OPT/TD)     │
│  • Aplicação    │
│    uniforme     │
│  • Preview      │
└────────┬────────┘
         ▼
┌─────────────────┐
│   SALVAMENTO    │
│  • Backup       │
│    individual   │
│  • Atualização  │
│    simultânea   │
└─────────────────┘
```

### Componentes e Responsabilidades

| Componente | Responsabilidade | Interação com Multi-Arquivo |
|------------|------------------|-----------------------------|
| **CLIInterface** | Orquestração do fluxo wizard, interface com usuário | Gerencia `selected_files` e `file_sections`, valida compatibilidade estrutural |
| **GJFParser** | Análise de arquivos .gjf, detecção de seções (`--LinkX--`) | Processa cada arquivo independentemente, retorna estrutura uniforme |
| **KeywordManager** | Gerenciamento hierárquico de keywords, regras de compatibilidade | Fornece dados consistentes para todas as seções do mesmo tipo |
| **BackupSystem** | Criação e gestão de backups automáticos | Cria backup individual para cada arquivo antes de modificações |
| **GJFSection** | Representação de uma seção de cálculo (dados) | Instância independente por seção em cada arquivo |
| **KeywordSection** | Representação de keywords dentro de uma seção | Contém tipo (OPT/TD/unknown) para agrupamento |

### Fluxo Detalhado de Edição em Lote

```
1. SELEÇÃO → 2. CARREGAMENTO → 3. AGRUPAMENTO → 4. EDIÇÃO → 5. SALVAMENTO
     │              │                │              │             │
     ▼              ▼                ▼              ▼             ▼
  Arquivos      Parser por     Seções por    Ações aplicadas  Backup por
   .gjf         arquivo com    tipo (OPT/    a todas as       arquivo +
                tratamento     TD/unknown)   seções do tipo   salvamento
                de erros                     selecionado      simultâneo
```

## Uso

### Modo Interativo (Recomendado)
```bash
gjf_editor
```

O wizard guiará você através dos passos:
1. **Seleção múltipla de arquivos** - Selecione um ou mais arquivos `.gjf` usando checkboxes, com opções "Selecionar todos" e "Deselecionar todos"
2. **Carregamento e análise** - Cada arquivo é analisado independentemente, detectando seções (`--LinkX--`) e tipos (OPT/TD/unknown)
3. **Edição em lote** - Para cada tipo de seção encontrado:
   - Escolha qual tipo de seção editar (OPT/TD)
   - Visualize keywords atuais de todas as seções selecionadas
   - Adicione novas keywords a todas as seções do tipo selecionado
   - Remova keywords existentes de todas as seções do tipo selecionado
   - Edite parâmetros de keywords em todas as seções simultaneamente
4. **Salvamento com backup** - Confirme e crie backups automáticos individuais para cada arquivo antes de salvar as alterações simultâneas
5. **Ver backups** - Gerencie cópias de segurança de todos os arquivos modificados

### Teste dos Componentes
```bash
python test_components.py
```

## Formatos Suportados

### Arquivos .gjf
- Múltiplas seções com `--LinkX--`
- Linhas de keywords começando com `#p`
- Keywords com parâmetros: `td=(nstates=50,root=1)`
- Métodos com bases: `b3lyp/6-311g(d,p)`

### Keywords Reconhecidas
- **Métodos DFT**: `b3lyp`, `pbe0`, `m06-2x`, `wb97xd`, etc.
- **Bases**: `6-31g`, `6-311g(d,p)`, `cc-pvdz`, `def2-svp`, etc.
- **Semi-empíricos**: `pm3`, `am1`, `pm6`, `pm7`
- **Cálculos**: `opt`, `freq`, `td`, `cis`, `mp2`
- **Solventes**: `scrf`, `pcm`, `smd`
- **Opções**: `nosymm`, `empiricaldispersion`, `pop`, etc.

## Sistema de Backup

- Backups automáticos na pasta `backups/`
- Nomeação: `{arquivo}_{timestamp}.gjf.bak`
- Mantém todos os backups (sem limitação)
- Visualização via menu "Ver backups"

## Validação de Compatibilidade

O sistema verifica:
- **Exclusividade mútua**: `opt` e `td` não podem estar juntos
- **Requisitos**: `td` requer método DFT ou HF
- **Recomendações**: `opt` recomenda `freq` após otimização

## Exemplo de Uso

1. Execute `gjf_editor` (ou `python -m src.gjf_editor.cli`)
2. No menu principal, escolha "Selecionar arquivo .gjf"
3. Selecione múltiplos arquivos usando checkboxes (ex: `Teste1.gjf`, `Teste2.gjf`, `Teste3.gjf`)
4. Escolha "Editar keywords" - o sistema carregará e analisará todos os arquivos
5. Se houver múltiplos tipos de seção, escolha qual tipo editar (ex: OPT)
6. Para adicionar keywords a todas as seções OPT selecionadas:
   - Escolha "Adicionar keywords a todas"
   - Selecione `freq` e `nosymm` das categorias disponíveis
7. Para remover keywords de todas as seções OPT:
   - Escolha "Remover keywords de todas"
   - Selecione `empiricaldispersion` para remover
8. Escolha "Salvar alterações" - backups automáticos serão criados para cada arquivo
9. Verifique os backups criados na pasta `backups/`

## Personalização

### Adicionar Novas Keywords
Edite `data/keywords.json` para adicionar:
- Novas categorias
- Keywords personalizadas
- Regras de compatibilidade

### Modificar Comportamento
- `src/parser.py`: Algoritmo de parsing
- `src/keywords.py`: Gerenciamento de keywords
- `src/interface.py`: Fluxo do wizard

## Limitações Conhecidas

1. **Interface**: Requer terminal interativo (não funciona em modo batch)
2. **Parsing**: `método/base` tratado como keyword única
3. **Compatibilidade**: Regras básicas implementadas

## Próximas Melhorias

- [ ] Modo batch com arquivo de configuração YAML
- [ ] Separação de método e base no parsing
- [ ] Interface web opcional
- [ ] Mais regras de compatibilidade
- [ ] Export/import de configurações

## Licença

Projeto para uso acadêmico e de pesquisa.

## Contribuição

1. Reporte issues no repositório
2. Sugira novas keywords ou categorias
3. Melhore a validação de compatibilidade
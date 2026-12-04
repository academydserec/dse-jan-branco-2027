# Como replicar este projeto (portfólio de engenharia de dados)

Guia para quem quer montar um projeto equivalente — do zero ou partindo deste repositório —
e apresentá-lo como portfólio. Ele cobre o que instalar, o que rodar, quanto custa em
tempo e disco, o que adaptar e como contar a história do projeto.

## 1. Pré-requisitos

| Item | Versão / observação |
|---|---|
| Python | 3.11+ |
| Git | qualquer versão recente |
| Disco | ~1 GB para a amostra; 15–25 GB para o Brasil inteiro (cache `.dbc` + Parquet) |
| Rede | acesso a `ftp.datasus.gov.br` (porta 21, FTP passivo) e `apisidra.ibge.gov.br` |
| Compilador C | só se o `pip install pyreaddbc` não achar wheel pronta; no Windows, use o Docker se der erro |
| Docker (opcional) | para rodar sem instalar Python localmente |
| Conta no GitHub | para CI e para publicar o portfólio |

Nenhuma conta, chave de API ou cadastro é necessária: todas as fontes são públicas.

> Redes corporativas costumam bloquear FTP. Se o download travar, teste em outra rede ou
> use o workflow `Pipeline (amostra)` do GitHub Actions, que roda na nuvem.

## 2. Rodar em 10 minutos (amostra)

```powershell
git clone <url-do-seu-fork>
cd dse-jan-branco-2027
python -m venv .venv
.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
pytest                                # testes, sem rede
jb run --years 2019-2023 --monthly-years 2023 --ufs AC,RR --municipal
jb status                             # o que foi ingerido
jb docs                               # gera docs/DICIONARIO_DADOS.md
```

Com Docker:

```powershell
docker compose run --rm pipeline run --years 2019-2023 --monthly-years 2023 --ufs AC,RR
```

Resultado: `data/janeiro_branco.duckdb`, `data/gold/*.parquet|csv` e
`data/gold/_qualidade.json`. Para consultar:

```powershell
python -c "import duckdb; print(duckdb.connect('data/janeiro_branco.duckdb').sql('FROM gold_capacidade_uf'))"
```

## 3. Rodar o Brasil inteiro

```powershell
jb run --years 2010-2023 --monthly-years 2018-2023 --municipal --workers 8
```

| Fonte | Arquivos | Observação |
|---|---|---|
| SIM 2010–2023 | 378 | o mais pesado em linhas (todas as causas de óbito) |
| SINAN 2010–2023 | 14 | nacional; 2024+ fica em `PRELIM` e é buscado automaticamente |
| SIH 2018–2023 | 1.944 | mensal; reduza `--monthly-years` se o tempo for curto |
| RAAS 2018–2023 | 1.944 | mensal |
| CNES (1 competência) | 54 | foto da rede |

Conte com **algumas horas** na primeira execução (depende do FTP do DATASUS, que é
lento e às vezes instável). Tudo é idempotente e com cache: se cair, rode de novo e ele
continua de onde parou. Execuções seguintes, só com `jb silver && jb gold`, levam minutos.

Dica: rode por fonte para acompanhar melhor:

```powershell
jb extract --sources sim,ibge --years 2010-2023
jb extract --sources sih,raas --monthly-years 2018-2023 --workers 8
jb silver
jb gold
jb quality
```

## 4. Orquestrar com Dagster (opcional)

```powershell
pip install -e ".[dagster]"
$env:DAGSTER_HOME = "$PWD\dagster_home"     # bash: export DAGSTER_HOME=$PWD/dagster_home
dagster dev                                 # http://localhost:3000
```

Na interface:
1. **Assets → bronze/ibge_*** → *Materialize* (denominadores primeiro).
2. **bronze/sim** → *Materialize* → escolha partições (ex.: UF `AC`, anos `2019…2023`).
3. silver e gold se materializam sozinhas (automação *eager*); os 23 checks aparecem
   na aba **Checks** de cada tabela gold.
4. Ligue os schedules em **Automation** se quiser atualização mensal.

O `dagster_home/dagster.yaml` limita a 4 conexões simultâneas ao FTP (`pool datasus_ftp`).
Sem `DAGSTER_HOME`, o Dagster usa uma instância temporária e esse limite não vale.

## 5. Se for construir do zero: a ordem que funciona

1. **Uma fonte, uma UF, um ano.** Baixe `DOAC2022.dbc` à mão, leia com `pyreaddbc` +
   `dbfread`, entenda as colunas. Leia o dicionário oficial da base (no próprio FTP,
   pasta `DOCS` de cada sistema).
2. **Bronze → silver → uma gold.** Taxa de suicídio por UF/ano já é um resultado
   apresentável.
3. **Testes desde o começo.** Decodificação de idade e filtros de CID são onde mais se
   erra; teste com casos pequenos montados à mão.
4. **Generalize o extrator** quando entrar a segunda fonte (não antes).
5. **Qualidade e cobertura** assim que surgir o primeiro número estranho — vai surgir.
6. **CI, Docker e documentação** antes de divulgar.
7. **Orquestrador** quando o pipeline já roda de ponta a ponta pelo CLI — ele organiza o que existe, não substitui o desenho.
8. **Dashboard por último**, consumindo só a gold.

## 6. Armadilhas (e onde este projeto as trata)

| Armadilha | Sintoma | Tratamento |
|---|---|---|
| Formato `.dbc` | pandas não lê | `pyreaddbc.dbc2dbf` + `dbfread` (`extract/datasus.py`) |
| Encoding | acentos quebrados | `iso-8859-1` na leitura |
| Idade codificada | idades de 400+ anos | 1º dígito é a unidade (`transform/common.py`) |
| UF de ocorrência × residência | taxa inflada em UFs com hospitais de referência | sempre residência |
| Recorte parcial | 25 UFs com zero óbitos | tabela de cobertura |
| Ano incompleto (SIH/RAAS) | queda falsa no último ano | `meses_cobertos` + check `sih_ano_completo` |
| Denominador do ano de censo | degrau em 2022 | documentado; taxa padronizada ajuda a comparar |
| Arquivo ainda não publicado | erro 550 no FTP | `FileNotPublished` vira aviso, não falha |
| FTP instável | timeouts | retry + cache `.part` atômico |
| Sexo com códigos diferentes por base | SIH usa `3` = feminino | dicionários por base em `reference.py` |
| Limite de 100 mil valores da API SIDRA | erro 400 na população municipal | consulta em blocos de anos (`fetch_estimates`) |
| Objeto muda de tipo entre builds | erro de catálogo no DuckDB | `register_silver` remove a tabela/view antes de recriar |
| Taxa municipal com poucos casos | municípios pequenos no topo do ranking | média móvel 3 anos + `populacao_pequena` |

## 7. Como adaptar para fazer o seu

Mesmas fontes, outro tema — basta trocar filtros e golds:

| Tema | Mudança principal |
|---|---|
| Violência contra a mulher | SINAN/VIOL com `LES_AUTOP = 2`, `CS_SEXO = F`; SIM X85–Y09 |
| Saúde materna | SINASC (`DN{UF}{AAAA}`) + SIM com `OBITOGRAV/OBITOPUERP` |
| Acidentes de trânsito | SIM V01–V89 + SIH capítulo XIX |
| Doenças respiratórias | SIH capítulo J + dados do INMET (clima) |
| Dengue/arboviroses | SINAN `DENG{AA}` + clima |

Passos: nova entrada em `extract/sources.py` → transform em `transform/` → contrato em
`SILVER_CONTRACTS` → SQL em `GOLD` → checks em `quality.py` → testes.

## 8. Como apresentar no portfólio

**README do repositório** (o que recrutador lê em 1 minuto):
- 1 frase de problema ("Onde a rede de saúde mental não acompanha a demanda?");
- diagrama da arquitetura;
- 3 números/achados com gráfico (ex.: UFs com maior taxa padronizada; variação pós-pandemia; CAPS por 100 mil vs. taxa);
- como rodar em 3 comandos;
- badge do CI passando.

**O que destacar numa entrevista** (e onde está no código):

| Competência | Evidência |
|---|---|
| Ingestão resiliente | retry, cache, escrita atômica, tolerância a arquivo não publicado |
| Modelagem em camadas | bronze/silver/gold com responsabilidades claras |
| Idempotência e incrementalidade | partições Hive, reprocessamento por mtime |
| Contratos de dados | `SILVER_CONTRACTS` + teste que quebra com schema errado |
| Qualidade de dados | `quality.py`, severidades, relatório JSON, exit code no CI |
| Linhagem/observabilidade | manifesto, `_arquivo`, `_ingerido_em`, `jb status` |
| Conhecimento de domínio | decodificação de idade, residência × ocorrência, padronização etária |
| Privacidade | minimização de colunas, pseudonimização, só agregados na gold |
| Orquestração | Dagster: assets, partições, checks bloqueantes, pools, schedules, automação |
| Engenharia de software | testes (42), lint, CI, Docker, CLI, docs geradas do código |

**Conteúdo para o Janeiro Branco** (LinkedIn/Medium, uma série curta):
1. "Os dados públicos de saúde mental no Brasil: onde estão e como ler" (fontes e armadilhas);
2. "Taxa bruta engana: padronização por idade na prática";
3. "Capacidade instalada vs. demanda: um mapa por UF";
4. "O que mudou depois da pandemia" (com as limitações explícitas).

Ao publicar números sobre suicídio, siga as recomendações da OMS para comunicação
responsável: não detalhar métodos em manchetes, não usar linguagem sensacionalista e
sempre incluir canais de ajuda — **CVV: ligue 188 (24h, gratuito) ou cvv.org.br**.

## 9. Checklist final

- [ ] `pytest` e `ruff check` passam localmente e no CI
- [ ] `jb run` da amostra funciona num clone limpo (teste em outra pasta)
- [ ] `jb quality` sem falhas; alertas entendidos e explicados
- [ ] `docs/DICIONARIO_DADOS.md` regenerado (`jb docs`)
- [ ] README com diagrama, achados e como rodar
- [ ] Limitações documentadas (não esconda — mostrar que você as conhece conta pontos)
- [ ] Dados fora do Git (`data/` no `.gitignore`); publique a gold como release ou artefato do CI

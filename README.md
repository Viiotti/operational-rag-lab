# Operational RAG Lab

Uma cópia constar em um relatório de restauração não prova que continua disponível. Este lab sintético compara recuperação lexical histórica com uma consulta separada, somente leitura, ao catálogo atual. Nada acessa dados reais, rede, modelos ou serviços externos.

## Executar

Requer Python 3 com `sqlite3` compilado com FTS5; não há dependências externas.

```sh
python3 lab.py
python3 lab.py --json
python3 -m unittest discover -v
```

`python3 lab.py` percorre os casos. `--json` emite somente JSON determinístico (`schema_version: 1`, `lab: operational-rag-lab`); a exportação canônica está em `fixtures/expected.json`.

Saída observada no caso em que o catálogo diverge do relatório:

```text
[withdrawn] A cópia validada ainda está disponível?
  retrieval: report-restore v1, policy-retention v1
  naive: {'state': 'available', 'reason': 'historical-report-says-available', 'evidence_ids': ['report-restore']}
  verified: {'state': 'withdrawn', 'reason': 'catalog-confirmed', 'evidence_ids': ['catalog-withdrawn']}
```

## Contrato da exportação

Os cenários comparativos têm IDs `available`, `withdrawn`, `missing`, `invalid-record`, `wrong-id` e `unavailable`; cada um inclui `question`, `candidates` e `outcome`. Cada candidato tem `id`, `revision`, `source` relativo e `excerpt`. `outcome.naive` e `outcome.verified` contêm `state`, `reason` e `evidence_ids`; `outcome.catalog` é o registro validado (com `id`, `revision`, `state` e `evidence_id`) ou `null`. Ausência/falha/confusão de ID não é evidência de disponibilidade nem de retirada.

O cenário `rebuild` tem ID `rebuild`. Para tornar explícita a comparação, `outcome.before` e `outcome.after` são listas de candidatos; cada candidato inclui seus dados de recuperação e `verdict` (`state`, `reason`, `evidence_ids`), além de `catalog` quando houver registro válido. Os dois lados usam o mesmo catálogo somente leitura. A revisão do Markdown muda de v1 para v2 numa cópia temporária da fonte; um índice FTS5 novo é construído do zero. Nenhuma fixture do checkout é alterada.

## Arquitetura

```text
Markdown sintético ──> índice SQLite FTS5 descartável ──> candidatos históricos
Catálogo JSON sintético ──> leitura pelo ID consultado ──> veredito atual
```

A consulta histórica é idêntica nos modos ingênuo e verificado, com desempate pelo ID. O modo ingênuo repete o estado do relatório; o verificado só confirma um registro válido do catálogo. O índice é derivado e reconstruível, nunca fonte de estado atual.

## Fontes e licença

- [SQLite FTS5](https://www.sqlite.org/fts5.html) — mecanismo lexical utilizado.
- [NVIDIA RAG Blueprint: ingestão](https://github.com/NVIDIA-AI-Blueprints/rag/blob/7406dc7dedd6/docs/api-ingestor.md), [avaliação](https://github.com/NVIDIA-AI-Blueprints/rag/blob/7406dc7dedd6/scripts/eval/README.md), [observabilidade](https://github.com/NVIDIA-AI-Blueprints/rag/blob/7406dc7dedd6/docs/observability.md) e [AI-Q Deep Researcher](https://docs.nvidia.com/aiq-blueprint/2.2.1/architecture/agents/deep-researcher.html) são referências de desenho; nenhum código ou recurso desses projetos foi incorporado.

As fixtures e o código deste lab são originais e sintéticos. A licença de distribuição ainda não foi definida; não reutilize nem redistribua antes da revisão de licença.

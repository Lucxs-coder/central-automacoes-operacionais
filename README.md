# Central de Automações Operacionais

Projeto de portfólio que demonstra uma rotina de importação CSV com validação, consolidação em SQLite e histórico de execução. Os arquivos de exemplo usam dados sintéticos.

## Como executar

Requer Python 3.10 ou posterior. Abra um terminal na pasta do projeto.

```bash
python central.py importar exemplos/movimentos.csv
python central.py resumo
python central.py historico
```

O primeiro lote produz 60 e 35 unidades em 12/01 para as unidades A e B, respectivamente, e 27 em 13/01 para a unidade B. O histórico registra o resultado de cada tentativa.

## O que acontece em uma reexecução

- O mesmo arquivo é identificado pelo hash e recebe o status `IGNORADO`.
- Um movimento repetido com os mesmos dados é aproveitado sem duplicação, mesmo em outro arquivo.
- Quando um ID já cadastrado chega com valores divergentes, o lote inteiro é revertido. O histórico registra a falha e a execução retorna código 1.
- Cada arquivo usa uma transação própria. Uma falha em um lote permite processar os demais arquivos da mesma chamada.

Para simular um conflito depois da primeira importação, execute `python central.py importar exemplos/conflito.csv`. O resumo permanece igual e o histórico registra `FALHA`.

## Estrutura

| Arquivo | Conteúdo |
| --- | --- |
| `central.py` | Importação, validação e consultas de resumo e histórico |
| `exemplos/movimentos.csv` | Lote sintético válido |
| `exemplos/conflito.csv` | Lote que demonstra a reversão |

O banco `central.sqlite` é criado localmente. Para escolher outro local, use `python central.py --banco caminho.sqlite historico`.

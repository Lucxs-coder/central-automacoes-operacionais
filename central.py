"""Consolida arquivos operacionais sintéticos e registra cada execução."""

import argparse
import csv
import hashlib
import io
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS execucoes (
    id INTEGER PRIMARY KEY,
    momento TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    arquivo TEXT NOT NULL,
    status TEXT NOT NULL,
    detalhe TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lotes (
    hash TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS movimentos (
    id TEXT PRIMARY KEY,
    dia TEXT NOT NULL,
    unidade TEXT NOT NULL,
    quantidade INTEGER NOT NULL
);
"""


def ler_movimentos(conteudo):
    leitor = csv.DictReader(io.StringIO(conteudo.decode("utf-8-sig"), newline=""))
    if leitor.fieldnames != ["id", "data", "unidade", "quantidade"]:
        raise ValueError("Cabeçalho esperado: id,data,unidade,quantidade")

    movimentos = {}
    for linha in leitor:
        try:
            codigo = linha["id"].strip()
            unidade = linha["unidade"].strip()
            dia = date.fromisoformat(linha["data"]).isoformat()
            quantidade = int(linha["quantidade"])
            if not codigo or not unidade or quantidade < 0 or None in linha:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            raise ValueError(f"Linha {leitor.line_num} inválida") from None
        registro = (codigo, dia, unidade, quantidade)
        if codigo in movimentos and movimentos[codigo] != registro:
            raise ValueError(f"Linha {leitor.line_num} conflita com outra linha do lote")
        movimentos[codigo] = registro

    if not movimentos:
        raise ValueError("Arquivo sem movimentos")
    return list(movimentos.values())


def registrar(conexao, arquivo, status, detalhe):
    conexao.execute(
        "INSERT INTO execucoes (arquivo, status, detalhe) VALUES (?, ?, ?)",
        (arquivo.name, status, detalhe),
    )


def importar(conexao, arquivo):
    try:
        conteudo = arquivo.read_bytes()
        hash_lote = hashlib.sha256(conteudo).hexdigest()
        registros = ler_movimentos(conteudo)
        with conexao:
            lote = conexao.execute(
                "INSERT OR IGNORE INTO lotes VALUES (?)", (hash_lote,)
            )
            if lote.rowcount == 0:
                registrar(conexao, arquivo, "IGNORADO", "Lote já processado")
                return True

            inseridos = 0
            for registro in registros:
                atual = conexao.execute(
                    "SELECT * FROM movimentos WHERE id = ?", (registro[0],)
                ).fetchone()
                if atual is None:
                    conexao.execute("INSERT INTO movimentos VALUES (?, ?, ?, ?)", registro)
                    inseridos += 1
                elif atual != registro:
                    raise ValueError(f"Movimento {registro[0]} conflita com o histórico")
            registrar(conexao, arquivo, "SUCESSO", f"{inseridos} movimento(s) novo(s)")
        return True
    except (OSError, ValueError, sqlite3.IntegrityError) as erro:
        with conexao:
            registrar(conexao, arquivo, "FALHA", str(erro))
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banco", default="central.sqlite")
    operacoes = parser.add_subparsers(dest="operacao", required=True)
    importar_cmd = operacoes.add_parser("importar")
    importar_cmd.add_argument("arquivos", nargs="+", type=Path)
    operacoes.add_parser("resumo")
    operacoes.add_parser("historico")
    args = parser.parse_args()

    with closing(sqlite3.connect(args.banco)) as conexao:
        conexao.executescript(SCHEMA)
        if args.operacao == "importar":
            resultados = [importar(conexao, arq) for arq in args.arquivos]
            print(f"{sum(resultados)}/{len(resultados)} arquivo(s) sem erro. Consulte o histórico.")
            return int(not all(resultados))
        if args.operacao == "resumo":
            linhas = conexao.execute("""
                SELECT dia, unidade, COUNT(*), SUM(quantidade)
                FROM movimentos GROUP BY dia, unidade ORDER BY dia, unidade
            """)
        else:
            linhas = conexao.execute("""
                SELECT momento, arquivo, status, detalhe FROM execucoes ORDER BY id
            """)
        for linha in linhas:
            print(" | ".join(map(str, linha)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Avalia as soluções em `solucoes/` e compara com os valores de referência.

Para cada instância listada em `referencias/best_objectives.csv`:
  * verifica a viabilidade da solução (restrições de LB/UB e de estoque);
  * calcula o valor objetivo (unidades / corredores);
  * calcula o gap e a razão em relação ao melhor valor conhecido.

Uso:
    uv run scripts/avaliar.py                    # todos os datasets
    uv run scripts/avaliar.py --datasets b x     # só os datasets avaliados na fase final
    uv run scripts/avaliar.py --checker-oficial  # confere também com oficial/checker.py
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from wave_picking import avaliar, ler_instancia, ler_solucao  # noqa: E402


def checker_oficial(instancia: Path, solucao: Path) -> tuple[bool, float | None]:
    saida = subprocess.run(
        [sys.executable, str(RAIZ / "oficial" / "checker.py"), str(instancia), str(solucao)],
        capture_output=True, text=True, check=True,
    ).stdout
    viavel = "Is solution feasible: True" in saida
    m = re.search(r"Objective function value:\s*([-\d.eE+]+)", saida)
    return viavel, float(m.group(1)) if m else None


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--datasets", nargs="+", default=["a", "b", "x"])
    p.add_argument("--solucoes", type=Path, default=RAIZ / "solucoes")
    p.add_argument("--saida", type=Path, default=RAIZ / "resultados" / "comparacao.csv")
    p.add_argument("--checker-oficial", action="store_true")
    args = p.parse_args()

    with open(RAIZ / "referencias" / "best_objectives.csv") as f:
        referencias = [r for r in csv.DictReader(f) if r["dataset"] in args.datasets]

    linhas = []
    for ref in referencias:
        ds, nome, melhor = ref["dataset"], ref["instance"], float(ref["best_objective"])
        arq_inst = RAIZ / "datasets" / ds / nome
        arq_sol = args.solucoes / ds / nome
        linha = {"dataset": ds, "instancia": nome, "melhor": melhor,
                 "objetivo": None, "viavel": False, "razao": 0.0, "gap_%": None, "obs": ""}

        if not arq_sol.exists():
            linha["obs"] = "sem solução"
        else:
            try:
                av = avaliar(ler_instancia(arq_inst), ler_solucao(arq_sol))
            except (ValueError, IndexError) as e:
                linha["obs"] = f"formato inválido: {e}"
            else:
                linha["objetivo"] = av.objetivo
                linha["viavel"] = av.viavel
                linha["obs"] = av.motivo
                if args.checker_oficial:
                    ok, obj = checker_oficial(arq_inst, arq_sol)
                    if ok != av.viavel or (ok and abs(obj - av.objetivo) > 1e-6):
                        linha["obs"] += f" | DIVERGE do checker oficial ({ok}, {obj})"
                if av.viavel:
                    linha["razao"] = av.objetivo / melhor
                    linha["gap_%"] = 100 * (melhor - av.objetivo) / melhor
        linhas.append(linha)

    print(f"{'inst':<20}{'objetivo':>12}{'melhor':>12}{'gap %':>9}  obs")
    for ds in args.datasets:
        bloco = [l for l in linhas if l["dataset"] == ds]
        if not bloco:
            continue
        for l in bloco:
            obj = f"{l['objetivo']:.2f}" if l["viavel"] else "INVIÁVEL" if l["objetivo"] is not None else "-"
            gap = f"{l['gap_%']:.2f}" if l["gap_%"] is not None else "-"
            print(f"{ds + '/' + l['instancia'][:-4]:<20}{obj:>12}{l['melhor']:>12.2f}{gap:>9}  {l['obs']}")
        viaveis = sum(l["viavel"] for l in bloco)
        media = sum(l["razao"] for l in bloco) / len(bloco)
        print(f"-- dataset {ds}: {viaveis}/{len(bloco)} viáveis, razão média obj/melhor = {media:.4f}\n")

    total = sum(l["razao"] for l in linhas) / len(linhas) if linhas else 0.0
    print(f"== razão média global (instâncias inviáveis/ausentes contam 0): {total:.4f}")

    args.saida.parent.mkdir(parents=True, exist_ok=True)
    with open(args.saida, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        w.writeheader()
        w.writerows(linhas)
    print(f"tabela salva em {args.saida.relative_to(RAIZ) if args.saida.is_relative_to(RAIZ) else args.saida}")


if __name__ == "__main__":
    main()

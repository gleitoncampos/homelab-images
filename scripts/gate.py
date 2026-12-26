"""Gate de vulnerabilidade sobre o JSON do Trivy, com aceite por VEX com validade.

Uso: python3 scripts/gate.py --trivy <json> --vex <vex.json> [--hoje AAAA-MM-DD] --saida <resumo.json>
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path


def ler_vex(caminho):
    return json.loads(caminho.read_text()).get("statements", []) if caminho.is_file() else []


def vigentes(statements, hoje):
    """Statements que aceitam uma CVE hoje."""
    return [
        s
        for s in statements
        if s.get("status") in ("not_affected", "false_positive")
        and date.fromisoformat(s.get("validade", "0001-01-01")) >= hoje
    ]


def avaliar(scan, statements, hoje):
    aceitas = {s["vulnerability"]["name"] for s in vigentes(statements, hoje)}
    resumo = {
        "bloqueios": [],
        "aguardando_upstream": [],
        "sem_correcao": [],
        "aceitas_vex": [],
        "avisos": [],
        "contagem": dict.fromkeys(("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"), 0),
    }
    vistas, ids = set(), set()
    for resultado in scan.get("Results") or []:
        for v in resultado.get("Vulnerabilities") or []:
            chave = (v["VulnerabilityID"], v["PkgName"], v["InstalledVersion"])
            if chave in vistas:
                continue
            vistas.add(chave)
            ids.add(v["VulnerabilityID"])
            item = {
                "id": v["VulnerabilityID"],
                "pacote": v["PkgName"],
                "severidade": v["Severity"],
                "corrigida_em": v.get("FixedVersion", ""),
            }
            resumo["contagem"][item["severidade"]] += 1
            if item["id"] in aceitas:
                resumo["aceitas_vex"].append(item)
            elif item["severidade"] in ("CRITICAL", "HIGH"):
                if not item["corrigida_em"]:
                    resumo["sem_correcao"].append(item)
                elif resultado.get("Class") == "os-pkgs":
                    resumo["bloqueios"].append(item)
                    print(
                        f"BLOQUEIO {item['id']} {item['pacote']} {v['InstalledVersion']}"
                        f" -> {item['corrigida_em']}",
                        file=sys.stderr,
                    )
                else:
                    resumo["aguardando_upstream"].append(item)
    citadas = dict.fromkeys(s["vulnerability"]["name"] for s in statements)
    resumo["avisos"] = [f"VEX cita {nome} ausente do scan" for nome in citadas if nome not in ids]
    return resumo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trivy", type=Path, required=True)
    parser.add_argument("--vex", type=Path, required=True)
    parser.add_argument("--hoje", type=date.fromisoformat, default=date.today())
    parser.add_argument("--saida", type=Path, required=True)
    args = parser.parse_args()

    resumo = avaliar(json.loads(args.trivy.read_text()), ler_vex(args.vex), args.hoje)
    args.saida.write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n")
    return 1 if resumo["bloqueios"] else 0


if __name__ == "__main__":
    sys.exit(main())

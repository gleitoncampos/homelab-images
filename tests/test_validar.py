import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FIXTURES = RAIZ / "tests" / "fixtures" / "validar"


def validar(caso):
    proc = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "validar.py"), "--raiz", str(FIXTURES / caso)],
        capture_output=True,
        text=True,
    )
    assert proc.stderr == ""
    return proc.returncode, proc.stdout.splitlines()


def test_imagem_valida_passa():
    assert validar("valida") == (0, [])


def test_sem_imagens_passa():
    assert validar("sem_imagens") == (0, [])


def test_campo_obrigatorio_ausente_reprova():
    assert validar("campo_ausente") == (1, ["ERRO x: campo licenca ausente"])


def test_from_sem_digest_reprova():
    assert validar("from_sem_digest") == (1, ["ERRO x: FROM sem digest"])


def test_rootless_excecao_completa_passa():
    assert validar("excecao_completa") == (0, [])


def test_rootless_excecao_sem_motivo_reprova():
    assert validar("excecao_sem_motivo") == (1, ["ERRO x: exceção de rootless sem motivo"])


def test_rootless_excecao_sem_mitigacao_reprova():
    assert validar("excecao_sem_mitigacao") == (1, ["ERRO x: exceção de rootless sem mitigacao"])


def test_user_root_com_rootless_true_reprova():
    assert validar("user_root") == (1, ["ERRO x: rootless: true, mas o último USER é 0:0"])


def test_vex_sem_validade_reprova():
    assert validar("vex_sem_validade") == (
        1,
        ["ERRO x: VEX CVE-2026-0001 sem validade em AAAA-MM-DD"],
    )


def test_diretorio_sem_target_no_bake_reprova():
    assert validar("diretorio_sem_target") == (1, ["ERRO x: sem target no docker-bake.hcl"])


def test_target_sem_diretorio_reprova():
    assert validar("target_sem_diretorio") == (
        1,
        ["ERRO y: target no docker-bake.hcl sem diretório em images/"],
    )


def test_tag_diferente_do_from_reprova():
    assert validar("tag_diferente") == (
        1,
        ["ERRO x: tag v3.13.2 difere da tag do FROM final (v3.14.0)"],
    )


def test_tag_do_from_segue_o_estagio_final():
    assert validar("tag_estagio_final") == (0, [])


def test_contexto_git_tag_e_sha7():
    assert validar("contexto_git_ok") == (0, [])
    assert validar("contexto_git_tag_errada") == (
        1,
        ["ERRO x: tag abcdef0 difere dos 7 primeiros caracteres do SHA (0123456)"],
    )


def test_proprio_sem_digest_passa():
    assert validar("proprio") == (0, [])


def test_proprio_tag_fora_do_dockerfile_reprova():
    assert validar("proprio_tag_ausente") == (1, ["ERRO x: tag 1.1.0 não aparece no Dockerfile"])


def test_proprio_from_externo_sem_digest_reprova():
    assert validar("proprio_from_sem_digest") == (1, ["ERRO x: FROM sem digest"])


def test_proprio_tag_casa_como_token():
    assert validar("proprio_tag_token") == (1, ["ERRO x: tag 1.0.0 não aparece no Dockerfile"])


def test_user_root_no_estagio_final_reprova():
    erro = (1, ["ERRO x: rootless: true, mas o último USER é root"])
    assert validar("user_root_estagio_final") == erro
    assert validar("user_root_herdado") == erro
    assert validar("user_root_so_no_build") == (0, [])


def test_proprio_tag_com_prefixo_v_e_nome_de_arquivo_passa():
    assert validar("proprio_tag_prefixo_v") == (0, [])
    assert validar("proprio_tag_nome_arquivo") == (0, [])

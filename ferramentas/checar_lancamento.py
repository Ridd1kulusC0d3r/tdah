#!/usr/bin/env python3
"""Verificador de lançamento: só deixa o Agora ir para o ar em estrutura da empresa, nunca em conta pessoal.

Confere quatro travas (domínio, banco de dados, versionamento, hospedagem) e as contas de publicação,
a partir de config/lancamento.json (+ variáveis de ambiente do CI) e do que de fato vai para o público.

  python3 ferramentas/checar_lancamento.py --etapa loja     # antes de gerar o AAB assinado da Google Play
  python3 ferramentas/checar_lancamento.py --etapa site     # antes de publicar o site/protótipo
  python3 ferramentas/checar_lancamento.py --etapa servidor # antes de subir o servidor com contas e dados

Sai com código 1 e a lista do que falta quando alguma trava está aberta. Só biblioteca padrão.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent.parent

# e-mails de provedores pessoais e hospedagens ligadas a uma pessoa, não à empresa
EMAIL_PESSOAL = re.compile(r"[\w.+-]+@(gmail|googlemail|hotmail|outlook|live|yahoo|icloud|proton|protonmail|bol|uol|terra)\.[a-z.]+", re.I)
HOST_PESSOAL = re.compile(r"\b[\w-]+\.github\.io\b|\bgithub\.com/[\w-]+/|\bnetlify\.app\b|\bpages\.dev\b|\bvercel\.app\b", re.I)
# o que permanece mesmo assim (créditos de licença de fonte, por exemplo)
PERMITIDO = re.compile(r"github\.com/googlefonts/", re.I)

CONFIRMACOES = {
    "dominio_registrado_no_cnpj": "Domínio registrado em nome do CNPJ (não da pessoa física)",
    "email_no_dominio_com_2fa": "E-mail de contato no domínio da empresa, com verificação em duas etapas",
    "repositorio_na_organizacao": "Código numa organização do GitHub da empresa (não em conta pessoal)",
    "hospedagem_na_conta_da_empresa": "Site e servidor hospedados em conta da empresa",
    "play_console_conta_de_organizacao": "Google Play Console como conta de organização (CNPJ + D-U-N-S)",
    "chave_de_upload_no_cofre_da_empresa": "Chave de upload do app guardada no cofre de senhas da empresa",
    "backup_e_restauracao_testados": "Backup do banco cifrado, fora do servidor, e restauração testada (docs/PRODUCAO.md)",
    "dois_administradores_em_cada_conta": "Pelo menos duas pessoas com acesso de administrador a cada conta",
}
# o que cada etapa exige
ETAPAS = {
    "loja": ["dominio_registrado_no_cnpj", "email_no_dominio_com_2fa", "repositorio_na_organizacao", "hospedagem_na_conta_da_empresa",
             "play_console_conta_de_organizacao", "chave_de_upload_no_cofre_da_empresa", "dois_administradores_em_cada_conta"],
    "site": ["dominio_registrado_no_cnpj", "email_no_dominio_com_2fa", "repositorio_na_organizacao", "hospedagem_na_conta_da_empresa",
             "dois_administradores_em_cada_conta"],
    "servidor": list(CONFIRMACOES),
}


def carregar(caminho):
    cfg = json.loads(Path(caminho).read_text(encoding="utf-8"))
    # o CI pode sobrescrever pelos mesmos nomes usados no app
    for chave, env in (("contato_publico", "AGORA_CONTATO_PUBLICO"), ("privacidade_url", "AGORA_PRIVACIDADE_URL"), ("site_url", "AGORA_SITE_URL")):
        if os.environ.get(env, "").strip():
            cfg[chave] = os.environ[env].strip()
    return cfg


def no_dominio(host, dominio):
    host = (host or "").lower().rstrip(".")
    return bool(dominio) and (host == dominio or host.endswith("." + dominio))


def dono_do_repositorio():
    """Dono do repositório remoto (no CI vem de GITHUB_REPOSITORY)."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if repo:
        return repo.split("/")[0]
    try:
        url = subprocess.run(["git", "-C", str(RAIZ), "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""
    m = re.search(r"github\.com[:/]([\w.-]+)/", url)
    return m.group(1) if m else ""


def arquivos_publicos(etapa):
    """O que chega ao público em cada etapa."""
    if etapa in ("loja", "servidor"):
        www = RAIZ / "android" / "www"
        yield from (p for p in www.rglob("*") if p.is_file() and p.suffix in (".html", ".js", ".json", ".css", ".txt"))
        yield from (RAIZ / "play" / "textos").glob("*.txt")
    if etapa in ("site", "servidor"):
        proto = RAIZ / "prototipo"
        yield from (p for p in proto.rglob("*") if p.is_file() and p.suffix in (".html", ".js", ".json", ".css", ".md", ".txt")
                    and p.name != "PUBLICAR.md")  # instruções de hospedagem, não conteúdo do site
        yield from (p for p in (RAIZ / "site").rglob("*") if p.is_file() and p.suffix in (".html", ".js", ".css"))
    yield RAIZ / "PRIVACIDADE.md"


def verificar(cfg, etapa, repo_dono=None):
    falhas = []
    dominio = (cfg.get("dominio") or "").strip().lower()

    # 1. domínio
    if not dominio or "." not in dominio:
        falhas.append("Domínio: preencha \"dominio\" em config/lancamento.json com o domínio da empresa (ex.: lumeclinica.com).")
    contato = (cfg.get("contato_publico") or "").strip().lower()
    if not contato or "@" not in contato:
        falhas.append("Contato: preencha \"contato_publico\" com o e-mail público da empresa.")
    elif not no_dominio(contato.split("@", 1)[1], dominio):
        falhas.append(f"Contato: {contato} não está no domínio da empresa ({dominio or 'não definido'}).")
    priv = urlparse(cfg.get("privacidade_url") or "")
    if priv.scheme != "https" or not no_dominio(priv.hostname, dominio):
        falhas.append(f"Privacidade: a política precisa estar em https no domínio da empresa (hoje: {cfg.get('privacidade_url') or 'vazio'}).")
    if etapa in ("site", "servidor"):
        site = urlparse(cfg.get("site_url") or "")
        if site.scheme != "https" or not no_dominio(site.hostname, dominio):
            falhas.append(f"Site: o endereço público precisa ser https no domínio da empresa (hoje: {cfg.get('site_url') or 'vazio'}).")

    # pacote do Android: permanente depois da primeira publicação, então tem de seguir o domínio da empresa
    if etapa in ("loja", "servidor") and dominio:
        gradle = (RAIZ / "android" / "android" / "app" / "build.gradle").read_text(encoding="utf-8")
        m = re.search(r'applicationId\s+"([\w.]+)"', gradle)
        esperado = ".".join(reversed(dominio.split(".")))
        if not m or not (m.group(1) + ".").startswith(esperado + "."):
            falhas.append(f"Pacote do Android: applicationId \"{m.group(1) if m else '?'}\" não segue o domínio ({esperado}.…). "
                          "Ele não muda depois da primeira publicação na Play: ajuste antes de enviar.")
        cap = json.loads((RAIZ / "android" / "capacitor.config.json").read_text(encoding="utf-8")).get("appId")
        if m and cap != m.group(1):
            falhas.append(f"Pacote do Android: appId do Capacitor (\"{cap}\") difere do applicationId (\"{m.group(1)}\").")

    # 2. versionamento
    org = (cfg.get("github_organizacao") or "").strip()
    dono = repo_dono if repo_dono is not None else dono_do_repositorio()
    if not org:
        falhas.append("Versionamento: preencha \"github_organizacao\" com a organização do GitHub da empresa.")
    elif dono and dono.lower() != org.lower():
        falhas.append(f"Versionamento: o repositório está em \"{dono}\", não na organização \"{org}\". Transfira o repositório.")

    # 3 e 4. confirmações que só uma pessoa pode dar (hospedagem, banco, contas)
    conf = cfg.get("confirmacoes") or {}
    for chave in ETAPAS[etapa]:
        if conf.get(chave) is not True:
            falhas.append(f"Confirmação pendente: {CONFIRMACOES[chave]}.")

    # nada de conta pessoal no que vai para o público
    for arq in arquivos_publicos(etapa):
        if not arq.exists():
            continue
        texto = arq.read_text(encoding="utf-8", errors="ignore")
        for m in list(EMAIL_PESSOAL.finditer(texto)) + list(HOST_PESSOAL.finditer(texto)):
            trecho = texto[max(0, m.start() - 10):m.end() + 30]
            if PERMITIDO.search(trecho):
                continue
            falhas.append(f"Conta pessoal no material público: {arq.relative_to(RAIZ)} contém \"{m.group(0)}\".")
            break
    return falhas


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--etapa", choices=sorted(ETAPAS), required=True)
    ap.add_argument("--config", default=str(RAIZ / "config" / "lancamento.json"))
    a = ap.parse_args()
    falhas = verificar(carregar(a.config), a.etapa)
    if falhas:
        print(f"Lançamento bloqueado ({a.etapa}): {len(falhas)} pendência(s).\n")
        for f in falhas:
            print(" -", f)
        print("\nO que fazer: docs/ESTRUTURA-HOMOLOGADA.md")
        sys.exit(1)
    print(f"Estrutura homologada para a etapa \"{a.etapa}\": pode publicar.")


if __name__ == "__main__":
    main()

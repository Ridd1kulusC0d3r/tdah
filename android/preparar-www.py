#!/usr/bin/env python3
"""Copia o app web (../app) para www/ e grava a configuração do Android.

A URL da API vem da variável AGORA_API_URL (ex.: https://agora.seudominio.com.br).
Sem ela, o app funciona só com os dados do aparelho (sem conta, planos ou vínculo).
"""
import json
import os
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ORIGEM = AQUI.parent / "app"
DESTINO = AQUI / "www"
LANCAMENTO = AQUI.parent / "config" / "lancamento.json"
FORA = {"pro.html", "admin.html", "checkout-simulado.html", "sw.js", "manifest.webmanifest"}  # painel, administração e checkout ficam só na web



def pagina_privacidade():
    """PRIVACIDADE.md (gerado por ferramentas/gerar_prototipo.py) como página dentro do app: abre sem internet."""
    import html
    import re
    md = (AQUI.parent / "PRIVACIDADE.md").read_text(encoding="utf-8")

    def inline(t):
        t = html.escape(t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
        return re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', t)

    out, lista, tabela = [], False, []
    for linha in md.splitlines() + [""]:
        if tabela and not linha.startswith("|"):
            cab, *corpo = [c for c in tabela if not re.fullmatch(r"\|[-| ]+\|", c)]
            celulas = lambda l: [inline(c.strip()) for c in l.strip("|").split("|")]
            out.append("<div class=t><table><tr>" + "".join(f"<th>{c}</th>" for c in celulas(cab)) + "</tr>"
                       + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in celulas(l)) + "</tr>" for l in corpo) + "</table></div>")
            tabela = []
        if lista and not linha.startswith("- "):
            out.append("</ul>"); lista = False
        if linha.startswith("|"):
            tabela.append(linha)
        elif linha.startswith("# "):
            out.append(f"<h1>{inline(linha[2:])}</h1>")
        elif linha.startswith("## "):
            out.append(f"<h2>{inline(linha[3:])}</h2>")
        elif linha.startswith("- "):
            if not lista:
                out.append("<ul>"); lista = True
            out.append(f"<li>{inline(linha[2:])}</li>")
        elif linha.strip() == "---":
            out.append("<hr>")
        elif linha.strip():
            out.append(f"<p>{inline(linha)}</p>")
    return ("<!doctype html><html lang=pt-BR><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>Política de privacidade · Agora</title><link rel=stylesheet href='fonts/fonts.css'><style>"
            "body{margin:0;padding:20px 18px 40px;font:17px/1.6 'Atkinson Next',system-ui,sans-serif;background:#edefea;color:#18211d}"
            "main{max-width:42rem;margin:0 auto}h1{font-size:1.7rem;line-height:1.15}h2{font-size:1.2rem;margin-top:1.6em}"
            ".t{overflow-x:auto}table{border-collapse:collapse;font-size:15px}td,th{border:1px solid #d5d9d1;padding:8px;text-align:left;vertical-align:top}"
            "a{color:#0b6b57}.voltar{display:inline-block;margin-bottom:12px}"
            "@media (prefers-color-scheme:dark){body{background:#111513;color:#e7ebe6}td,th{border-color:#2c332f}a{color:#4fbf9f}}</style></head>"
            "<body><main><a class=voltar href='index.html#mais'>‹ Voltar ao app</a>" + "\n".join(out) + "</main></body></html>")


if DESTINO.exists():
    shutil.rmtree(DESTINO)
DESTINO.mkdir()
for arq in ORIGEM.iterdir():
    if arq.is_file() and arq.name not in FORA:
        shutil.copy2(arq, DESTINO / arq.name)
    elif arq.is_dir() and arq.name == "fonts":  # fontes hospedadas no próprio app
        shutil.copytree(arq, DESTINO / arq.name)
api = os.environ.get("AGORA_API_URL", "").rstrip("/")
cfg = {"plataforma": "android"}
if api:
    cfg["api"] = api
# endereço da política de privacidade (a Play exige um link público; o app mostra em Mais)
# política de privacidade: endereço oficial (variável ou config/lancamento.json); sem ele, a cópia que vai dentro do app
oficial = json.loads(LANCAMENTO.read_text(encoding="utf-8")).get("privacidade_url", "") if LANCAMENTO.exists() else ""
cfg["privacidade"] = os.environ.get("AGORA_PRIVACIDADE_URL", "").strip() or oficial or (api + "/privacidade.html" if api else "privacidade.html")
(DESTINO / "privacidade.html").write_text(pagina_privacidade(), encoding="utf-8")
if not api:
    # sem servidor: vitrine com os serviços que podem aparecer no Android (atendimento e interesse), pedidos por e-mail
    sys.path.insert(0, str(AQUI.parent / "server"))
    import catalogo as cat
    from config import Config
    (DESTINO / "catalogo.json").write_text(json.dumps(cat.Catalogo(Config(), None).publico("android", False, ["pessoas"]),
                                                      ensure_ascii=False, indent=1), encoding="utf-8")
(DESTINO / "config.js").write_text(
    "// Gerado por android/preparar-www.py. Não edite à mão.\n"
    f"window.AGORA_CONFIG = {json.dumps(cfg)};\n", encoding="utf-8")
print(f"www/ pronto ({len(list(DESTINO.iterdir()))} arquivos). API: {api or '(nenhuma: só dados do aparelho)'} · privacidade: {cfg['privacidade']}")

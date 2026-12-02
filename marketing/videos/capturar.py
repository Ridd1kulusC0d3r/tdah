#!/usr/bin/env python3
"""Captura as telas do app Agora (build Android, sem servidor) usadas nos vídeos,
com a posição dos elementos que os vídeos destacam.

  python3 capturar.py   → capturas/*.png (390x844 a 2x = 780x1688) e capturas/caixas.json
"""
import datetime as dt
import functools
import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parent.parent
WWW = REPO / "android" / "www"
OUT = AQUI / "capturas"
LIMPAR = ".banner{display:none!important}.toast{display:none!important}*{caret-color:transparent!important}"

PREPARA = """() => {
  S = exemplo();
  delete S._demo;
  S.profile.name = 'Bia';
  S.routines = S.routines.filter(r => !r.from);
  S.tasks = S.tasks.filter(t => !t.from);
  S.tasks[0].title = 'Enviar a proposta para o cliente';
  S.tasks[0].steps = [];
  S.tasks[0].priority = 'alta';
  S.tasks[0].due = diasAtras(-1);
  S.tasks[0].energy = 'media';
  S.courses.forEach(c => { c.priority = 'baixa'; c.deadline = null; });
  S.settings.showMeds = true;
  S.checkins[hoje()] = { mood: 3, energy: 3, sleepH: 6.5, sleepQ: 3, activityMin: 0, activityType: '', meds: true, note: '' };
  S.routineRuns = (S.routineRuns || []).concat([{ routineId: 'r1', date: hoje(), done: 4, total: 4 }]);
  lsSet(S); go('agora');
}"""

# nome → seletor CSS, ou "texto:..." para o menor elemento visível que contém o texto, ou "card:..." para o cartão que o contém
CAIXAS_JS = """(mapa) => {
  const r = {};
  const menor = (txt) => { let best = null; for (const el of document.querySelectorAll('body *')) {
      const b = el.getBoundingClientRect(); if (!b.width || !b.height) continue;
      if (el.textContent.includes(txt) && (!best || best.contains(el))) best = el; } return best; };
  for (const [nome, sel] of Object.entries(mapa)) {
    let el = null;
    if (sel.startsWith('texto:')) el = menor(sel.slice(6));
    else if (sel.startsWith('card:')) { const m = menor(sel.slice(5)); el = m && m.closest('.card, section, .sheet'); }
    else el = document.querySelector(sel);
    if (!el) { r[nome] = null; continue; }
    const b = el.getBoundingClientRect();
    r[nome] = [b.x * 2, b.y * 2, b.width * 2, b.height * 2].map(Math.round);
  }
  return r;
}"""


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    subprocess.run([sys.executable, str(REPO / "android" / "preparar-www.py")], check=True, capture_output=True)
    OUT.mkdir(exist_ok=True)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(WWW)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}/index.html"
    caixas = {}
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                            locale="pt-BR", timezone_id="America/Sao_Paulo", color_scheme="light", reduced_motion="reduce")
        pg = ctx.new_page()
        pg.clock.install(time=dt.datetime(2026, 12, 1, 10, 12, tzinfo=dt.timezone(dt.timedelta(hours=-3))))
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))

        def abrir():
            pg.goto(base)
            pg.wait_for_selector(".now")
            pg.evaluate(PREPARA)
            pg.wait_for_selector(".now")

        def foto(nome, mapa=None):
            pg.add_style_tag(content=LIMPAR)
            pg.wait_for_timeout(250)
            pg.screenshot(path=str(OUT / f"{nome}.png"))
            caixas[nome] = pg.evaluate(CAIXAS_JS, mapa or {})
            faltando = [k for k, v in caixas[nome].items() if v is None]
            print(nome, "faltando:" if faltando else "", *faltando)

        abrir()
        foto("01-agora", {"card": ".now", "why": ".now .why", "split": "[data-act=split]", "menos": ".now [data-act=small]",
                          "focus": ".now [data-act=focus]", "titulo": ".now h2"})
        pg.click("[data-go=tarefas]")
        foto("02-tarefas", {"dump": "#dump"})
        pg.click("[data-go=agora]")
        pg.click("[data-act=split]")
        pg.wait_for_selector("#sug")
        pg.click("#sug")
        pg.wait_for_timeout(150)
        foto("03-quebrar", {"sheet": ".sheet", "campo": ".sheet textarea", "sug": "#sug", "ok": "#ok"})
        pg.click("#ok")
        pg.wait_for_selector(".steps li")
        foto("04-passos", {"passos": ".now .steps", "cur": ".steps li.cur", "focus": ".now [data-act=focus]", "menos": ".now [data-act=small]"})
        pg.click(".now [data-act=small]")
        pg.wait_for_timeout(300)
        foto("05-cabe-menos", {"sheet": ".sheet", "passo": ".sheet input", "tempo": ".sheet select", "comecar": "texto:Começar este passo"})
        abrir()
        pg.click("[data-act=split]")
        pg.click("#sug")
        pg.click("#ok")
        pg.wait_for_selector(".steps li")
        pg.click("[data-act=dur][data-n='15']")
        pg.click("[data-act=focus]")
        pg.wait_for_selector("#clock")
        pg.evaluate("FOCO.end = Date.now() + 9*60*1000 + 42*1000")
        pg.wait_for_timeout(1100)
        foto("06-foco", {"ring": ".ring", "clock": "#clock", "sons": "texto:ruído branco", "titulo": "texto:Enviar a proposta"})
        pg.evaluate("FOCO.end = Date.now()")
        pg.wait_for_selector("[data-fim]")
        pg.click("[data-feel=fluiu]")
        pg.fill("#fProx", "revisar o valor da segunda página")
        foto("07-fim-foco", {"sheet": ".sheet", "prox": "#fProx", "fim": "texto:Vou retomar depois", "avancei": "[data-fim=avancei]",
                             "concluir": "[data-fim=concluir]"})
        pg.click("[data-fim=avancei]")
        pg.wait_for_selector(".now")
        foto("08-onde-parei", {"parou": ".resume-context", "card": ".now"})
        pg.evaluate("window.scrollTo(0, 700)")
        foto("08b-placar", {"voltei": "texto:Dias em que voltei", "score": ".score"})
        pg.evaluate("window.scrollTo(0, 0)")
        pg.click("[data-go=rotinas]")
        foto("09-rotinas", {"manha": "card:Arranque da manhã", "noite": "card:Desligar o dia"})
        pg.click("[data-go=diario]")
        foto("10-diario", {"humor": "card:Como está o seu humor", "energia": "card:Energia", "sono": "card:Sono da última noite"})
        pg.click("[data-go=painel]")
        foto("11-painel", {"pistas": "texto:São pistas para observar", "titulo": "texto:Painel"})
        pg.evaluate("window.scrollTo(0, 99999)")
        foto("11b-painel-fim", {"dados": "texto:O que seus dados mostram"})
        pg.evaluate("window.scrollTo(0, 0)")
        pg.click("[data-go=mais]")
        foto("13-mais", {"dados": "texto:Seus dados"})
        pg.click("[data-act=preparo]")
        pg.wait_for_timeout(400)
        foto("12-preparo", {"titulo": "texto:Preparar minha", "levar": "texto:O que quero levar"})
        print("erros:", erros)
        b.close()
    srv.shutdown()
    (OUT / "caixas.json").write_text(json.dumps(caixas, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

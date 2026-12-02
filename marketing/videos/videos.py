#!/usr/bin/env python3
"""Os 4 vídeos do Agora (3 Shorts 9:16 e 1 vídeo 16:9 para o YouTube), sem voz.

Cada cena tem a narração escrita e o tempo calculado por ela (RITMO palavras por segundo),
então a voz gerada depois encaixa nos cortes. Legendas na tela são frases curtas, não a narração inteira.

  python3 capturar.py                  → capturas/ (telas do app, com a posição dos destaques)
  python3 videos.py amostra            → render/amostras/*.png (quadros para conferir)
  python3 videos.py render [nome ...]  → render/<nome>.mp4
  python3 videos.py roteiro            → roteiros.md e roteiros.json
"""
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CAIXAS = json.loads((AQUI / "capturas" / "caixas.json").read_text(encoding="utf-8"))
RITMO = 2.6     # palavras por segundo da narração (pt-BR, ritmo natural)
PAUSA = 0.35    # entre frases
FPS = 30


def cx(tela, nome):
    b = CAIXAS[tela][nome]
    assert b, f"caixa {tela}:{nome}"
    return b


def palavras(s):
    return len(re.findall(r"[\wÀ-ú%]+", s))


class Cena:
    def __init__(self, fmt, falas, lead=0.35, cauda=0.55, **kw):
        self.fmt, self.falas, self.kw = fmt, falas, kw
        self.inicios, t = [], lead
        for f in falas:
            self.inicios.append(t)
            t += palavras(f) / RITMO + PAUSA
        self.fim_falas = t - PAUSA
        self.dur = round(self.fim_falas + cauda, 2)

    def tempo(self, v):
        """'s1+0.4' → início da frase 1 + 0,4 s"""
        if isinstance(v, (int, float)):
            return v
        m = re.fullmatch(r"s(\d+)([+-][\d.]+)?", v)
        return round(self.inicios[int(m.group(1))] + float(m.group(2) or 0), 3)

    def spec(self):
        def res(o):
            if isinstance(o, dict):
                return {k: (self.tempo(v) if k in ("at", "out", "volta", "saida", "enterAt", "some", "zera") else res(v)) for k, v in o.items()}
            if isinstance(o, list):
                return [res(x) for x in o]
            return o
        s = {"fmt": self.fmt, "dur": self.dur}
        s.update(res(self.kw))
        return s


def fim(fmt, cta, chamada):
    return Cena(fmt, [chamada], cauda=1.6, special={"type": "fim", "cta": cta,
                "sub": "Sem conta e sem anúncios. Seus dados ficam no celular."})


def short_lista():
    v = "v"
    return [
        Cena(v, ["Sua lista tem quarenta e sete itens.", "E você não começou nenhum."],
             caption=[{"at": "s0", "text": "Sua lista tem *47 itens*."}, {"at": "s1", "text": "E nenhum começou.", "menor": True}],
             special={"type": "lista", "dur": 3.8}),
        Cena(v, ["Pra muita gente com TDAH, lista grande não organiza.", "Ela trava."],
             caption=[{"at": "s0", "text": "Lista grande *não organiza*."}, {"at": "s1", "text": "Ela trava.", "menor": True}],
             special={"type": "lista", "parada": True}),
        Cena(v, ["O Agora mostra uma coisa só: a sua próxima ação.", "E explica por que escolheu essa."],
             caption=[{"at": "s0", "text": "Uma coisa só: a *próxima ação*."}, {"at": "s1", "text": "E o motivo da escolha.", "menor": True}],
             phone={"enter": True, "imgs": [{"src": "01-agora"}],
                    "hl": [{"at": "s0+1.0", "out": "s1", "box": cx("01-agora", "titulo")}, {"at": "s1+0.5", "box": cx("01-agora", "why")}],
                    "zoom": [{"at": "s1", "dur": 0.9, "k": 1.35, "box": cx("01-agora", "why")}]}),
        Cena(v, ["Travou mesmo assim? Quebre em passos pequenos."],
             caption=[{"at": "s0", "text": "Travou? *Quebre em passos.*"}],
             phone={"imgs": [{"src": "01-agora"}, {"src": "03-quebrar", "at": "s0+1.3"}],
                    "tap": [{"at": "s0+0.8", "box": cx("01-agora", "split")}],
                    "hl": [{"at": "s0+1.8", "box": cx("03-quebrar", "campo")}],
                    "zoom": [{"at": 0, "dur": 0.01, "k": 1.35, "box": cx("01-agora", "why")},
                             {"at": "s0+0.2", "dur": 0.6, "k": 1.35, "box": cx("01-agora", "split")},
                             {"at": "s0+1.3", "dur": 0.8, "k": 1.25, "box": cx("03-quebrar", "campo")}]}),
        Cena(v, ["O primeiro passo é pequeno de propósito.", "Começar é a parte difícil."],
             caption=[{"at": "s0", "text": "O primeiro passo é *pequeno de propósito*."}, {"at": "s1", "text": "Começar é a parte difícil.", "menor": True}],
             phone={"imgs": [{"src": "04-passos"}],
                    "hl": [{"at": "s0+0.6", "box": cx("04-passos", "cur")}],
                    "zoom": [{"at": 0, "dur": 0.01, "k": 1.25, "box": cx("04-passos", "passos")},
                             {"at": "s0+0.2", "dur": 1.0, "k": 1.5, "box": cx("04-passos", "cur")}]}),
        fim(v, "Teste grátis no Android: *link na bio*.", "O Agora está em teste no Android. Quer testar antes de todo mundo? Link na bio."),
    ]


def short_bateria():
    v = "v"
    return [
        Cena(v, ["Tem dia que a bateria acorda em dez por cento."],
             caption=[{"at": "s0", "text": "Tem dia que a bateria acorda em *10%*."}],
             special={"type": "bateria", "ate": 10}),
        Cena(v, ["E o plano de ontem continua cobrando como se fosse cem."],
             caption=[{"at": "s0", "text": "E o plano de ontem cobra *como se fosse 100*."}],
             phone={"enter": True, "imgs": [{"src": "01-agora"}], "hl": [{"at": "s0+1.2", "box": cx("01-agora", "card")}]}),
        Cena(v, ["No Agora, você toca em: hoje cabe menos."],
             caption=[{"at": "s0", "text": "Toque em *Hoje cabe menos*."}],
             phone={"imgs": [{"src": "01-agora"}, {"src": "05-cabe-menos", "at": "s0+1.9"}],
                    "tap": [{"at": "s0+1.4", "box": cx("01-agora", "menos")}],
                    "hl": [{"at": "s0+0.6", "out": "s0+1.6", "box": cx("01-agora", "menos")}],
                    "zoom": [{"at": "s0", "dur": 0.8, "k": 1.4, "box": cx("01-agora", "menos")},
                             {"at": "s0+1.9", "dur": 0.6, "k": 1.25, "box": cx("05-cabe-menos", "passo")}]}),
        Cena(v, ["O app propõe uma versão possível: um passo de dois minutos.", "O plano original continua guardado."],
             caption=[{"at": "s0", "text": "Uma versão possível: *2 minutos*."}, {"at": "s1", "text": "O plano original fica guardado.", "menor": True}],
             phone={"imgs": [{"src": "05-cabe-menos"}],
                    "hl": [{"at": "s0+0.8", "box": cx("05-cabe-menos", "passo")}, {"at": "s0+1.8", "box": cx("05-cabe-menos", "tempo")}],
                    "zoom": [{"at": 0, "dur": 0.01, "k": 1.25, "box": cx("05-cabe-menos", "passo")},
                             {"at": "s0+1.4", "dur": 1.0, "k": 1.3, "box": cx("05-cabe-menos", "tempo")}]}),
        Cena(v, ["Depois, foco com o tempo à vista. Sem adivinhar quanto falta."],
             caption=[{"at": "s0", "text": "Foco com o *tempo à vista*."}],
             phone={"imgs": [{"src": "06-foco"}], "hl": [{"at": "s0+1.0", "box": cx("06-foco", "ring")}],
                    "zoom": [{"at": "s0", "dur": 1.2, "k": 1.15, "box": cx("06-foco", "ring")}]}),
        Cena(v, ["Avançou só um pouco? Conta.", "Você anota onde parou e volta dali."],
             caption=[{"at": "s0", "text": "Avançou um pouco? *Conta.*"}, {"at": "s1", "text": "E o app guarda onde você parou.", "menor": True}],
             phone={"imgs": [{"src": "07-fim-foco"}, {"src": "08-onde-parei", "at": "s1+0.3"}],
                    "hl": [{"at": "s0+0.5", "out": "s1+0.1", "box": cx("07-fim-foco", "avancei")}, {"at": "s1+0.9", "box": cx("08-onde-parei", "parou")}],
                    "tap": [{"at": "s1-0.2", "box": cx("07-fim-foco", "avancei")}],
                    "zoom": [{"at": 0, "dur": 0.01, "k": 1.12, "box": cx("07-fim-foco", "avancei")},
                             {"at": "s1+0.3", "dur": 0.8, "k": 1.35, "box": cx("08-onde-parei", "parou")}]}),
        fim(v, "Teste grátis no Android: *link na bio*.", "O Agora está em teste no Android. Quer testar antes de todo mundo? Link na bio."),
    ]


def short_voltar():
    v = "v"
    return [
        Cena(v, ["Ficou três dias sem abrir o app?"],
             caption=[{"at": "s0", "text": "Ficou *3 dias* sem abrir o app?"}],
             special={"type": "sequencia", "zera": "s0+1.3"}),
        Cena(v, ["Muito app zera a sua sequência e faz você se sentir em falta."],
             caption=[{"at": "s0", "text": "Muito app *zera tudo* e cobra."}],
             special={"type": "sequencia", "zera": -1}),
        Cena(v, ["O Agora conta os dias em que você voltou.", "Não os dias em que faltou."],
             caption=[{"at": "s0", "text": "O Agora conta os dias em que você *voltou*."}, {"at": "s1", "text": "Não os que faltou.", "menor": True}],
             phone={"enter": True, "imgs": [{"src": "08b-placar"}], "hl": [{"at": "s0+1.3", "box": cx("08b-placar", "voltei")}],
                    "zoom": [{"at": "s0+0.6", "dur": 1.0, "k": 1.6, "box": cx("08b-placar", "voltei")}]}),
        Cena(v, ["E guarda onde você parou: o próximo passo, a página, o material."],
             caption=[{"at": "s0", "text": "E guarda *onde você parou*."}],
             phone={"imgs": [{"src": "08-onde-parei"}], "hl": [{"at": "s0+0.9", "box": cx("08-onde-parei", "parou")}],
                    "zoom": [{"at": "s0", "dur": 1.0, "k": 1.4, "box": cx("08-onde-parei", "parou")}]}),
        Cena(v, ["Um diário de um minuto vira um painel de pistas.", "Pistas para observar, não diagnóstico."],
             caption=[{"at": "s0", "text": "Diário de *1 minuto*."}, {"at": "s1", "text": "Pistas para observar, não diagnóstico.", "menor": True}],
             phone={"imgs": [{"src": "10-diario"}, {"src": "11-painel", "at": "s1"}],
                    "hl": [{"at": "s0+0.6", "out": "s1", "box": cx("10-diario", "humor")}, {"at": "s1+0.6", "box": cx("11-painel", "pistas")}],
                    "zoom": [{"at": "s1", "dur": 0.9, "k": 1.45, "box": cx("11-painel", "pistas")}]}),
        fim(v, "Teste grátis no Android: *link na bio*.", "O Agora está em teste no Android. Quer testar antes de todo mundo? Link na bio."),
    ]


def youtube():
    h = "h"
    return [
        Cena(h, ["Se você tem TDAH, ou se reconhece no jeito TDAH de funcionar, já sabe:", "o difícil não é saber o que fazer. É começar."],
             caption=[{"at": "s0", "text": "Saber o que fazer *não é o difícil*."}, {"at": "s1+1.2", "text": "Difícil é *começar*."}]),
        Cena(h, ["O Agora é um organizador que responde uma pergunta só: o que dá para começar agora?"],
             special={"type": "titulo", "sub": "o que dá para começar agora?"}),
        Cena(h, ["Na tela inicial, ele escolhe uma tarefa pelo prazo, pela prioridade e pela energia que você tem hoje.", "E mostra por que escolheu."],
             olho="01 · Próxima ação",
             caption=[{"at": "s0", "text": "Uma tarefa escolhida por *prazo, prioridade e energia*."}, {"at": "s1", "text": "Com o motivo à vista.", "menor": True}],
             phone={"enter": True, "imgs": [{"src": "01-agora"}],
                    "hl": [{"at": "s0+1.2", "out": "s1", "box": cx("01-agora", "titulo")}, {"at": "s1+0.4", "box": cx("01-agora", "why")}],
                    "zoom": [{"at": "s1", "dur": 0.8, "k": 1.4, "box": cx("01-agora", "why")}]}),
        Cena(h, ["Se travar, toque em quebrar em passos.", "Ele sugere um começo pequeno, como abrir o arquivo. Pequeno de propósito."],
             olho="02 · Passos pequenos",
             caption=[{"at": "s0", "text": "Travou? *Quebre em passos.*"}, {"at": "s1", "text": "O primeiro é pequeno de propósito.", "menor": True}],
             phone={"imgs": [{"src": "01-agora"}, {"src": "03-quebrar", "at": "s0+1.4"}, {"src": "04-passos", "at": "s1+2.0"}],
                    "tap": [{"at": "s0+0.9", "box": cx("01-agora", "split")}],
                    "hl": [{"at": "s0+1.9", "out": "s1+1.9", "box": cx("03-quebrar", "campo")}, {"at": "s1+2.5", "box": cx("04-passos", "cur")}],
                    "zoom": [{"at": "s0", "dur": 0.6, "k": 1.3, "box": cx("01-agora", "split")},
                             {"at": "s0+1.4", "dur": 0.8, "k": 1.25, "box": cx("03-quebrar", "campo")},
                             {"at": "s1+2.0", "dur": 0.8, "k": 1.4, "box": cx("04-passos", "cur")}]}),
        Cena(h, ["Em dia de bateria fraca, hoje cabe menos encolhe o passo para dois, cinco ou dez minutos, sem apagar o plano."],
             olho="03 · Hoje cabe menos",
             caption=[{"at": "s0", "text": "Bateria fraca? *Hoje cabe menos.*"}, {"at": "s0+3.4", "text": "2, 5 ou 10 minutos. O plano fica guardado.", "menor": True}],
             phone={"imgs": [{"src": "04-passos"}, {"src": "05-cabe-menos", "at": "s0+1.9"}],
                    "tap": [{"at": "s0+1.4", "box": cx("04-passos", "menos")}],
                    "hl": [{"at": "s0+2.4", "box": cx("05-cabe-menos", "passo")}, {"at": "s0+3.4", "box": cx("05-cabe-menos", "tempo")}],
                    "zoom": [{"at": "s0", "dur": 0.7, "k": 1.3, "box": cx("04-passos", "menos")},
                             {"at": "s0+1.9", "dur": 0.8, "k": 1.25, "box": cx("05-cabe-menos", "tempo")}]}),
        Cena(h, ["No foco, o tempo fica visível num anel, com ruído branco, rosa, marrom, chuva ou ondas.",
                 "No fim, você diz se concluiu, se avançou um pouco ou se vai retomar depois."],
             olho="04 · Foco",
             caption=[{"at": "s0", "text": "O tempo *à vista*, num anel."}, {"at": "s1", "text": "No fim: concluí, avancei ou retomo depois.", "menor": True}],
             phone={"imgs": [{"src": "06-foco"}, {"src": "07-fim-foco", "at": "s1"}],
                    "hl": [{"at": "s0+0.8", "out": "s0+2.6", "box": cx("06-foco", "ring")}, {"at": "s0+2.8", "out": "s1", "box": cx("06-foco", "sons")},
                           {"at": "s1+0.8", "box": cx("07-fim-foco", "avancei")}],
                    "zoom": [{"at": "s0+2.6", "dur": 0.8, "k": 1.35, "box": cx("06-foco", "sons")}, {"at": "s1", "dur": 0.8, "k": 1.3, "box": cx("07-fim-foco", "avancei")}]}),
        Cena(h, ["Se parou no meio, o app guarda onde: a página, o material, o próximo passo."],
             olho="05 · Onde parei",
             caption=[{"at": "s0", "text": "Parou no meio? Ele guarda *onde*."}],
             phone={"imgs": [{"src": "08-onde-parei"}], "hl": [{"at": "s0+0.9", "box": cx("08-onde-parei", "parou")}],
                    "zoom": [{"at": "s0+0.2", "dur": 1.0, "k": 1.45, "box": cx("08-onde-parei", "parou")}]}),
        Cena(h, ["As rotinas são sequências curtas, com tempo por passo e lembrete. Para começar a manhã ou desligar o dia."],
             olho="06 · Rotinas",
             caption=[{"at": "s0", "text": "Rotinas curtas, *com tempo por passo*."}, {"at": "s0+3.6", "text": "E lembrete na hora certa.", "menor": True}],
             phone={"imgs": [{"src": "09-rotinas"}], "hl": [{"at": "s0+1.0", "box": cx("09-rotinas", "manha")}]}),
        Cena(h, ["O diário leva um minuto: humor, energia, sono e atividade.", "No painel, isso vira gráficos e pistas para observar. Pistas, não diagnóstico."],
             olho="07 · Diário e painel",
             caption=[{"at": "s0", "text": "Diário de *um minuto*."}, {"at": "s1", "text": "Pistas para observar, não diagnóstico.", "menor": True}],
             phone={"imgs": [{"src": "10-diario"}, {"src": "11-painel", "at": "s1"}],
                    "hl": [{"at": "s0+0.8", "out": "s1", "box": cx("10-diario", "humor")}, {"at": "s1+2.6", "box": cx("11-painel", "pistas")}],
                    "zoom": [{"at": "s1+2.2", "dur": 0.8, "k": 1.45, "box": cx("11-painel", "pistas")}]}),
        Cena(h, ["E antes da terapia, três perguntas e um resumo dos seus registros para levar à sessão.", "Você revisa tudo antes de compartilhar."],
             olho="08 · Antes da terapia",
             caption=[{"at": "s0", "text": "Um resumo para *levar à sessão*."}, {"at": "s1", "text": "Você revisa tudo antes.", "menor": True}],
             phone={"imgs": [{"src": "12-preparo"}], "hl": [{"at": "s0+1.2", "box": cx("12-preparo", "levar")}],
                    "zoom": [{"at": "s0+0.6", "dur": 1.0, "k": 1.3, "box": cx("12-preparo", "levar")}]}),
        Cena(h, ["Sem conta e sem anúncios. Tudo fica no seu celular.", "Você pode copiar um backup ou apagar tudo quando quiser."],
             olho="09 · Seus dados",
             caption=[{"at": "s0", "text": "Seus dados *ficam no celular*."}],
             special={"type": "itens", "itens": [{"t": "Sem conta", "at": "s0+0.2"}, {"t": "Sem anúncios", "at": "s0+1.0"},
                                                {"t": "Tudo no aparelho", "at": "s0+1.9"}, {"t": "Backup ou apagar quando quiser", "at": "s1+0.3"}]}),
        Cena(h, ["O Agora é uma ferramenta de apoio à organização. Não é dispositivo médico e não substitui tratamento."],
             caption=[{"at": "s0", "text": "Apoio à *organização*."},
                      {"at": "s0+2.6", "text": "Não é dispositivo médico e não substitui tratamento. Em crise: CVV 188.", "menor": True}]),
        fim(h, "Teste grátis no Android: *link na descrição*.",
            "Ele está em teste fechado no Android. Se quiser testar e ajudar a melhorar, o link está na descrição."),
    ]


VIDEOS = {
    "short-01-lista-infinita": ("Short 1 · A lista infinita", short_lista),
    "short-02-bateria-fraca": ("Short 2 · Dia de bateria fraca", short_bateria),
    "short-03-voltar-sem-culpa": ("Short 3 · Voltar sem culpa", short_voltar),
    "youtube-conheca-o-agora": ("YouTube · Conheça o Agora", youtube),
}


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def palco():
    if not (AQUI / "fonts").exists():  # as mesmas fontes do app
        shutil.copytree(AQUI.parent.parent / "app" / "fonts", AQUI / "fonts")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(AQUI)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    b = pw.chromium.launch()
    return srv, pw, b, f"http://127.0.0.1:{srv.server_port}/palco.html"


def abrir_pagina(b, url, fmt):
    W, H = (1920, 1080) if fmt == "h" else (1080, 1920)
    pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    pg.goto(url)
    pg.evaluate("document.fonts.ready")
    return pg


def preparar(pg, spec, t0=0):
    spec = dict(spec, t0=t0)
    pg.evaluate("s => setScene(s)", spec)
    pg.evaluate("Promise.all([...document.images].map(i => i.decode().catch(() => 0)))")
    pg.evaluate("document.fonts.ready")


def amostra(args):
    out = AQUI / "render" / "amostras"
    out.mkdir(parents=True, exist_ok=True)
    srv, pw, b, url = palco()
    pedidos = args or ["short-01-lista-infinita:0:1.5", "short-01-lista-infinita:2:3.5", "short-02-bateria-fraca:3:3.5",
                       "short-03-voltar-sem-culpa:2:3", "short-01-lista-infinita:5:3", "youtube-conheca-o-agora:2:4.5",
                       "youtube-conheca-o-agora:10:4", "youtube-conheca-o-agora:12:3", "youtube-conheca-o-agora:1:2.5"]
    pags = {}
    for p in pedidos:
        nome, i, t = p.split(":")
        cenas = VIDEOS[nome][1]()
        c = cenas[int(i)]
        pg = pags.get(c.fmt) or pags.setdefault(c.fmt, abrir_pagina(b, url, c.fmt))
        preparar(pg, c.spec())
        pg.evaluate(f"seek({float(t)})")
        arq = out / f"{nome}-c{i}-t{t}.png"
        pg.screenshot(path=str(arq))
        print(arq.name)
    b.close(); pw.stop(); srv.shutdown()


def render(nomes):
    srv, pw, b, url = palco()
    dest = AQUI / "render"
    for nome in nomes or VIDEOS:
        titulo, fn = VIDEOS[nome]
        cenas = fn()
        fmt = cenas[0].fmt
        pg = abrir_pagina(b, url, fmt)
        partes, t0 = [], 0.0
        tmpdir = dest / f".{nome}"
        tmpdir.mkdir(parents=True, exist_ok=True)
        for i, c in enumerate(cenas):
            preparar(pg, c.spec(), t0)
            n = round(c.dur * FPS)
            final = tmpdir / f"cena{i:02d}.mp4"
            tmp = tmpdir / f"cena{i:02d}.tmp.mp4"
            ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), str(tmp)],
                                  stdin=subprocess.PIPE)
            for f in range(n):
                pg.evaluate(f"seek({f / FPS})")
                ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
            ff.stdin.close()
            assert ff.wait() == 0, f"ffmpeg falhou na cena {i}"
            os.replace(tmp, final)
            partes.append(final)
            t0 += c.dur
            print(f"{nome} cena {i}: {c.dur:.2f}s", flush=True)
        lista = tmpdir / "lista.txt"
        lista.write_text("".join(f"file '{p.name}'\n" for p in partes))
        saida = dest / f"{nome}.mp4"
        tmp = dest / f".{nome}.tmp.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
                        "-movflags", "+faststart", str(tmp)], check=True)
        os.replace(tmp, saida)
        print(f"→ {saida.name} {t0:.1f}s")
        pg.close()
    b.close(); pw.stop(); srv.shutdown()


def roteiro():
    dados, md = {}, ["# Roteiros dos vídeos do Agora", "",
                     f"Tempo calculado a {RITMO} palavras por segundo, com {PAUSA:.2f} s entre frases. "
                     "Cada fala começa no tempo indicado; a voz precisa caber até o início da fala seguinte.", ""]
    for nome, (titulo, fn) in VIDEOS.items():
        cenas, t0, itens = fn(), 0.0, []
        md += [f"## {titulo}", "", f"Arquivo `{nome}.mp4` · formato {'16:9 (1920×1080)' if cenas[0].fmt == 'h' else '9:16 (1080×1920)'}", "",
               "| Cena | Começa | Fala (narração) | Na tela |", "|---|---|---|---|"]
        for i, c in enumerate(cenas):
            sp = c.spec()
            tela = " / ".join(x["text"].replace("*", "") for x in sp.get("caption", []))
            if sp.get("special", {}).get("type") == "fim":
                tela = sp["special"]["cta"].replace("*", "")
            if sp.get("special", {}).get("type") == "titulo":
                tela = "Agora · " + sp["special"]["sub"]
            for j, f in enumerate(c.falas):
                ini = t0 + c.inicios[j]
                itens.append({"cena": i + 1, "inicio": round(ini, 2), "fala": f, "max": round((t0 + c.inicios[j + 1] if j + 1 < len(c.falas) else t0 + c.dur) - ini, 2)})
                md.append(f"| {i + 1} | {int(ini // 60)}:{ini % 60:05.2f} | {f} | {tela if j == 0 else ''} |")
            t0 += c.dur
        md += ["", f"Duração total: {t0:.1f} s", ""]
        dados[nome] = {"titulo": titulo, "duracao": round(t0, 2), "falas": itens}
    (AQUI / "roteiros.md").write_text("\n".join(md), encoding="utf-8")
    (AQUI / "roteiros.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    for n, d in dados.items():
        print(n, d["duracao"], "s,", len(d["falas"]), "falas")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "roteiro"
    {"amostra": amostra, "render": render, "roteiro": lambda a: roteiro()}[cmd](sys.argv[2:])

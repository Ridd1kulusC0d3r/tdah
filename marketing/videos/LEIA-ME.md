# Vídeos do Agora (3 Shorts 9:16 e 1 vídeo 16:9)

Os vídeos são gerados a partir das telas reais do app (build da Google Play, com dados de exemplo da usuária fictícia Bia).
Cada cena tem a narração escrita em `videos.py`; o tempo da cena sai da narração, então a voz gravada depois encaixa nos cortes.

    python3 capturar.py          # telas do app em capturas/
    python3 videos.py roteiro    # roteiros.md e roteiros.json (falas com tempo)
    python3 videos.py amostra    # alguns quadros em render/amostras/ para conferir
    python3 videos.py render     # render/*.mp4 (30 fps, H.264, sem áudio)

Precisa de Playwright com Chromium e ffmpeg. `palco.html` desenha cada quadro (legendas com marca-texto, celular com zoom e destaques, cenas especiais e cartão final com o CRP).

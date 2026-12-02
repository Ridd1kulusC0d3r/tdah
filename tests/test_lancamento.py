"""Verificador de lançamento: nada vai ao ar em conta pessoal nem fora da estrutura da empresa.

Rodar:  python3 -m unittest tests.test_lancamento -v
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import checar_lancamento as cl  # noqa: E402

COMPLETO = {
    "dominio": "lumeclinica.com",
    "contato_publico": "contato@lumeclinica.com",
    "privacidade_url": "https://agora.lumeclinica.com/privacidade.html",
    "site_url": "https://agora.lumeclinica.com/",
    "github_organizacao": "lume-clinica",
    "confirmacoes": {k: True for k in cl.CONFIRMACOES},
}


class TestLancamento(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, str(RAIZ / "android" / "preparar-www.py")], check=True, capture_output=True)

    def falhas(self, cfg, etapa="loja", dono="lume-clinica", pacote="com.lumeclinica.agora"):
        original = cl.RAIZ
        gradle = (RAIZ / "android" / "android" / "app" / "build.gradle").read_text(encoding="utf-8")
        cl_read = Path.read_text

        def ler(self_, *a, **k):  # simula o applicationId sem mexer no arquivo
            t = cl_read(self_, *a, **k)
            if self_.name in ("build.gradle", "capacitor.config.json"):
                return t.replace("br.com.agoratdah.app", pacote)
            return t
        Path.read_text = ler
        try:
            return cl.verificar(cfg, etapa, repo_dono=dono)
        finally:
            Path.read_text = cl_read
            cl.RAIZ = original
            assert gradle

    def test_config_do_repositorio_bloqueia_hoje(self):
        cfg = json.loads((RAIZ / "config" / "lancamento.json").read_text(encoding="utf-8"))
        f = cl.verificar(cfg, "loja", repo_dono="conta-pessoal")
        self.assertTrue(any(x.startswith("Domínio") for x in f))
        self.assertTrue(any("Confirmação pendente" in x for x in f))
        r = subprocess.run([sys.executable, str(RAIZ / "ferramentas" / "checar_lancamento.py"), "--etapa", "loja"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, "o CI não gera o AAB enquanto houver pendência")

    def test_estrutura_completa_libera(self):
        self.assertEqual(self.falhas(COMPLETO), [])
        self.assertEqual(self.falhas(COMPLETO, "site"), [])

    def test_conta_pessoal_e_dominio_errado(self):
        f = self.falhas(dict(COMPLETO, contato_publico="fulano@gmail.com"))
        self.assertTrue(any("Contato" in x for x in f))
        f = self.falhas(dict(COMPLETO, privacidade_url="https://alguem.github.io/agora/privacidade.html"))
        self.assertTrue(any("Privacidade" in x for x in f))
        f = self.falhas(COMPLETO, dono="conta-pessoal")
        self.assertTrue(any("Versionamento" in x for x in f), "repositório fora da organização bloqueia")
        f = self.falhas(COMPLETO, pacote="br.com.agoratdah.app")
        self.assertTrue(any("applicationId" in x for x in f), "pacote do Android precisa seguir o domínio")
        f = self.falhas(dict(COMPLETO, confirmacoes=dict(COMPLETO["confirmacoes"], play_console_conta_de_organizacao=False)))
        self.assertEqual(len(f), 1)

    def test_material_publico_sem_conta_pessoal(self):
        cfg = json.loads((RAIZ / "config" / "lancamento.json").read_text(encoding="utf-8"))
        f = cl.verificar(cfg, "loja", repo_dono="x")
        self.assertFalse([x for x in f if x.startswith("Conta pessoal")], "o app e os textos da loja não citam conta pessoal")
        alvo = RAIZ / "android" / "www" / "teste-pessoal.txt"
        alvo.write_text("fale com fulano@gmail.com ou veja https://fulano.github.io/app", encoding="utf-8")
        try:
            f = cl.verificar(cfg, "loja", repo_dono="x")
            self.assertTrue([x for x in f if x.startswith("Conta pessoal")])
        finally:
            alvo.unlink()


if __name__ == "__main__":
    unittest.main()

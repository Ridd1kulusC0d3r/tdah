# Estrutura homologada para colocar o Agora no ar

O Agora só vai ao público em estrutura da empresa (CNPJ), nunca em conta pessoal. Isso vale para as quatro travas que costumam barrar um app na hora de publicar (domínio, banco de dados, versionamento e hospedagem) e para as contas de publicação.

Quem garante é o **verificador de lançamento** (`ferramentas/checar_lancamento.py`). Ele lê `config/lancamento.json` e o que de fato vai para o público, e bloqueia:

| Etapa | Onde roda | O que fica bloqueado |
|---|---|---|
| `loja` | GitHub Actions › Android, antes do AAB | O AAB assinado para a Google Play não é gerado |
| `site` | GitHub Actions › Protótipo, antes do deploy | O site não é publicado |
| `servidor` | Você, antes de `docker compose up` em produção | Nada sobe com contas e dados reais (ver `docs/PRODUCAO.md`) |

    python3 ferramentas/checar_lancamento.py --etapa loja

Enquanto houver pendência, ele lista cada uma e sai com erro. O APK de teste continua sendo gerado (só nos artefatos da execução), para você testar.

## As quatro travas

| Trava | Hoje (02/12/2026) | Como tem de ficar | Como o verificador confere |
|---|---|---|---|
| **Domínio** | Nenhum domínio próprio; contato provisório `contato@psicologotech.com.br`; pacote do Android `br.com.agoratdah.app` (domínio que não é seu) | Domínio registrado no CNPJ; e-mail de contato nesse domínio; política de privacidade e site em `https://` nesse domínio; pacote do Android derivado dele (ex.: `com.lumeclinica.agora`) | `dominio`, `contato_publico`, `privacidade_url`, `site_url` no mesmo domínio; `applicationId` começa pelo domínio invertido |
| **Banco de dados** | App da loja sem banco (dados só no aparelho); servidor com SQLite cifrado, backup cifrado para S3 | Servidor e backup em conta da empresa, restauração testada, decisão registrada (abaixo) | Confirmação `backup_e_restauracao_testados` (etapa `servidor`) |
| **Versionamento** | Repositório na conta pessoal do GitHub | Repositório numa organização do GitHub da empresa, com dois administradores | `github_organizacao` igual ao dono do repositório no CI |
| **Hospedagem** | Site sem hospedagem; APK de teste estava em Releases da conta pessoal (removido do fluxo) | Site e servidor em contas da empresa, no domínio próprio | `hospedagem_na_conta_da_empresa` + endereços no domínio |

Contas de publicação, também conferidas: Google Play Console como **conta de organização** (CNPJ + número D-U-N-S), chave de upload no **cofre da empresa**, **duas pessoas** com acesso de administrador em cada conta.

O verificador também varre o app, os textos da loja, o site e a política atrás de e-mail de provedor pessoal (Gmail, Hotmail, Outlook, Yahoo, iCloud…) e de endereços de hospedagem pessoal (`*.github.io`, `github.com/<pessoa>/`, `*.netlify.app`, `*.pages.dev`, `*.vercel.app`).

## O que fazer, na ordem

1. **Escolher o domínio do Agora** e registrar no CNPJ. A escolha decide o nome do pacote do Android, que **não muda depois da primeira publicação na Play**. Opções que já existem nos seus planos: `lumeclinica.com` (marca da clínica) ou `psicologotech.com.br`. `.com.br` se registra no Registro.br com CNPJ; `.com` num registrador como Cloudflare, em nome da empresa.
2. **E-mail no domínio**, com verificação em duas etapas (Google Workspace, Zoho Mail ou o do provedor). Crie `contato@` e use-o em todas as contas abaixo.
3. **Organização no GitHub** (gratuita) criada com o e-mail da empresa, com você e mais uma pessoa como donos. Depois: *Settings › Transfer ownership* deste repositório para a organização. Issues, histórico, secrets e chaves de deploy vão junto, e os links antigos redirecionam ([documentação](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository)). Atualize o remoto local com `git remote set-url origin <novo endereço>`.
4. **Hospedagem na conta da empresa**: site no GitHub Pages da organização ou no Cloudflare Pages, com o domínio próprio (ex.: `agora.lumeclinica.com`). Servidor, quando houver contas, numa VPS contratada no CNPJ (`docs/PRODUCAO.md`).
5. **Play Console como organização**: pede número D-U-N-S (gratuito, pela Dun & Bradstreet), site e e-mail **não pessoais** da empresa, telefones verificados ([requisitos](https://support.google.com/googleplay/android-developer/answer/13628312?hl=pt-br)). Conta de organização também dispensa o teste fechado de 12 testadores por 14 dias, que é regra das contas pessoais novas.
6. **Chave de upload no cofre da empresa** (Bitwarden ou 1Password da organização), com acesso para duas pessoas. A cópia no seu computador sai de lá.
7. **Trocar o pacote do Android** para o domínio escolhido em `android/android/app/build.gradle` (`namespace` e `applicationId`) e em `android/capacitor.config.json` (`appId`), antes do primeiro envio à Play.
8. **Preencher `config/lancamento.json`**: domínio, contato, endereços, organização e as confirmações. Cada confirmação é você declarando que aquilo foi feito; marque `true` só depois de feito.
9. Rodar o verificador. Quando ele disser "pode publicar", o CI volta a gerar o AAB assinado e a publicar o site.

## Decisão registrada: banco de dados

- **App da loja (sem servidor):** não há banco. Os dados ficam no aparelho da pessoa; a política de privacidade diz isso.
- **Servidor (contas, vínculo, pagamentos):** SQLite em modo WAL, campos de saúde cifrados (ChaCha20-Poly1305) com a chave fora do banco, backup diário cifrado para armazenamento S3 em conta da empresa, restauração ensaiada a cada semestre (`docs/PRODUCAO.md` e `docs/INCIDENTES.md`). É adequado para o volume esperado nos primeiros milhares de usuários; a troca para PostgreSQL gerenciado entra quando houver mais de um servidor de aplicação.

## O que já ficou garantido no código

- O app não traz nenhum endereço de conta pessoal: sem endereço oficial, a política de privacidade vai **dentro do app** (`privacidade.html`, abre sem internet).
- O contato público sai de `config/lancamento.json` (ou da variável `AGORA_CONTATO_PUBLICO`).
- O APK de teste não é mais publicado na página de Releases do repositório; testadores recebem o app pelo teste interno ou fechado da Play.
- `tests/test_lancamento.py` prova que o verificador bloqueia hoje, libera com a estrutura completa e pega conta pessoal, domínio errado, repositório fora da organização e pacote do Android fora do domínio.

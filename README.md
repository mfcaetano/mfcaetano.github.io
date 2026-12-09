# mfcaetano.github.io

Site acadêmico de **Marcos F. Caetano**, Professor Associado do Departamento de
Ciência da Computação da Universidade de Brasília.

- Produção: <https://mfcaetano.github.io>
- Sandbox: <https://ia-sandbox/> (redireciona de `http://ia-sandbox/`)
- Repositório: <https://github.com/mfcaetano/mfcaetano.github.io>

## Stack

- **Astro 7** (saída 100% estática, sem servidor em produção).
- **TypeScript** para a camada de dados.
- **CSS próprio** com tema claro/escuro e layout responsivo.
- **Python 3** para importar o XML do Lattes e as páginas públicas do SIGAA.
- **GitHub Actions** para publicar no GitHub Pages.
- Servidor estático mínimo (`scripts/serve.mjs`) para o sandbox `ia-sandbox`.

## Estrutura

```
content/                 conteúdo curado (não gerado)
  site.yml               bio, research statement, temas, DOIs destacados, contato
  projects.yml           traduções/resumos dos projetos
  agenda.yml             agenda acadêmica
  news/*.md              notícias em Markdown
src/data/                dados gerados e versionados
  profile.json           formação, cargos, prêmios, idiomas, links
  publications.json      80 publicações normalizadas + BibTeX
  projects.json          20 projetos
  supervisions.json      25 concluídas + 3 em andamento
  service.json           comitês, bancas, revisão, gestão
  teaching.json          disciplinas, pós-graduação, extensão
  meta.json              contagens e data de atualização
src/pages/               páginas Astro
src/components/          componentes reutilizáveis
src/layouts/             layout base (head, navegação, rodapé)
src/styles/global.css    design system
scripts/                 importadores, servidor e preparação da foto
deploy/                  unidade systemd do sandbox
reports/                 relatório da última importação
```

## Desenvolvimento

```bash
npm install
npm run dev        # http://localhost:4321
npm run build      # gera dist/
npm run preview    # pré-visualiza o build
npm run check      # checagem de tipos do Astro
```

## Atualização dos dados

O fluxo completo está em [`CONTENT.md`](CONTENT.md). Resumo:

```bash
make import XML=~/dados/lattes.xml   # Lattes -> src/data/*.json
make sigaa                           # SIGAA -> src/data/teaching.json
make photos                          # src/assets/caetano.jpg -> public/images
make build                           # valida o site
```

O XML bruto do Lattes **nunca é commitado**: ele contém CPF, RG, data de
nascimento e e-mail pessoal. O importador emite apenas campos públicos e um
teste de privacidade interrompe a geração se algum desses valores aparecer no
JSON.

## Publicação

### GitHub Pages

O workflow `.github/workflows/deploy.yml` roda em cada push para `main`:

1. instala dependências;
2. roda `astro check` e `astro build`;
3. publica `dist/` no GitHub Pages.

### Sandbox `ia-sandbox`

O site é servido pela unidade `mfcaetano-site.service` nas portas 80/443, usando
o certificado existente em `/home/mfcaetano/.config/mfcaetano-site/certs/`. O serviço
anterior (`aprender-notas`) foi apenas parado e desabilitado; os arquivos
continuam intactos.

Para reinstalar ou atualizar o serviço:

```bash
npm run build
sudo systemctl disable --now aprender-notas   # apenas se ainda estiver ativo
sudo cp deploy/mfcaetano-site.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mfcaetano-site
```

Para restaurar o sistema anterior:

```bash
sudo systemctl disable --now mfcaetano-site
sudo systemctl enable --now aprender-notas
```

## Privacidade e integridade

- Campos sensíveis do Lattes são bloqueados por `scripts/import_lattes.py`.
- Títulos e nomes de veículos são mantidos como publicados; a interface é em inglês.
- Contagens, datas e links são derivados do XML; textos editoriais ficam em
  `content/`.

## Licença

Código do site: MIT. Conteúdo acadêmico e textos: © Marcos F. Caetano.

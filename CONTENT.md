# Guia de atualização do site

O site tem três camadas de conteúdo:

1. **Gerada do Lattes** — publicações, projetos, orientações, bancas, formação,
   cargos e prêmios.
2. **Gerada do SIGAA** — disciplinas, turmas e atividades de extensão.
3. **Curada** — bio, research statement, temas, notícias, agenda, traduções de
   projetos, DOIs destacados e contato.

## 1. Atualizar o currículo Lattes

1. Exporte o XML atualizado do Lattes.
2. Rode:

   ```bash
   make import XML=/caminho/para/arquivo.xml
   ```

   O comando reescreve `src/data/profile.json`, `publications.json`,
   `projects.json`, `supervisions.json`, `service.json` e `meta.json`, além de
   `src/data/publications.bib` e `reports/import-report.md`.

3. Confira o relatório e o diff:

   ```bash
   git diff --stat
   git diff src/data/publications.json | head -80
   ```

4. Valide e publique:

   ```bash
   make build
   git add -A
   git commit -m "Update Lattes data"
   git push
   ```

> **Nunca commite o XML bruto.** Ele contém CPF, RG, data de nascimento e
> e-mail pessoal. O `.gitignore` bloqueia `*.xml` e o importador tem uma
> verificação de privacidade.

## 2. Atualizar disciplinas e extensão (SIGAA)

```bash
make sigaa
```

O script acessa as páginas públicas do SIGAA:

- <https://sigaa.unb.br/sigaa/public/docente/disciplinas.jsf?siape=2518570>
- <https://sigaa.unb.br/sigaa/public/docente/extensao.jsf?siape=2518570>

Se o SIGAA mudar o HTML, ajuste `scripts/import_sigaa.py`. O JSON gerado é
versionado; o build do site não depende do SIGAA estar no ar.

## 3. Bio, research statement e temas

Edite `content/site.yml`:

- `bio`: parágrafos da página About.
- `researchStatement`: texto da home e da página Research.
- `themes`: os quatro temas, com título, resumo e tags.
- `selectedPublications`: lista de DOIs exibidos na home.
- `contact`: endereço, escritório e nota para estudantes.
- `teachingNote`: texto introdutório da página Teaching.

## 4. Projetos

`content/projects.yml` contém a camada em inglês dos projetos. As chaves são os
IDs gerados pelo importador (`p<ano>-<slug>`); se um título mudar no Lattes, o ID
muda e a entrada antiga deixa de casar. Nesse caso:

1. rode `make import`;
2. confira os novos IDs em `src/data/projects.json`;
3. atualize as chaves em `content/projects.yml`.

Campos: `title`, `summary`, `theme` (`5g`, `wireless`, `ai`, `systems`,
`collaboration`) e `featured` (destaque na home).

## 5. Notícias

Crie um arquivo em `content/news/`:

```markdown
---
title: "Título da notícia"
date: 2026-12-09
dateLabel: "9 Dec 2026"
summary: "Resumo curto exibido nas listas."
order: 1
---

Texto da notícia em Markdown.
```

`order` controla a posição: **1 é a mais recente**. Ajuste as demais notícias ao
inserir uma nova.

## 6. Agenda

Edite `content/agenda.yml`:

```yaml
- date: "2027.1"
  type: "Teaching"
  title: "Data Structures (CIC0090) and Computer Networks (CIC0124)"
  detail: "Undergraduate courses, 60 hours each."
  status: "upcoming"   # ou "ongoing"
  order: 1
```

## 7. Foto

Substitua `src/assets/caetano.jpg` e rode:

```bash
make photos
```

O script gera versões 400/800/1200 px em JPEG e WebP em `public/images/`.

## 8. Links de perfil

ORCID, Google Scholar, GitHub, Lattes e SIGAA estão definidos em
`scripts/import_lattes.py` (função `build_profile`). Se um link mudar, edite o
valor correspondente e rode `make import`.

## 9. Publicar

- **GitHub Pages:** `git push` para `main`; o workflow cuida do resto.
- **Sandbox:** após `make build`, o serviço `mfcaetano-site` já serve o novo
  `dist/` (não é preciso reiniciar).

## 10. Checklist antes de publicar

```bash
make check      # tipos
make build      # build estático
```

Depois abra localmente (`npm run preview`) ou no sandbox e confira:

- home, publicações, pesquisa, ensino, serviço, CV, notícias, agenda, contato;
- filtros de publicações e botão “Copy BibTeX”;
- tema claro/escuro e menu mobile;
- links de DOI, Lattes, ORCID, Scholar e GitHub.

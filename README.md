<p align="center">
  <img src="assets/luminadocs-wordmark.svg" width="540" alt="LuminaDocs — atlas para código vivo" />
</p>

<p align="center">
  <strong>Seu repositório tem uma geografia. Encontre o caminho.</strong><br />
  Um atlas interativo para explorar dependências, acoplamento e arquivos que evoluem juntos.
</p>

<p align="center">
  <a href="#o-que-você-encontra">Explorar</a> ·
  <a href="#primeiros-passos">Começar</a> ·
  <a href="#como-a-análise-funciona">Como funciona</a> ·
  <a href="#limites-e-privacidade">Limites</a>
</p>

---

## Um mapa, em vez de uma lista

Uma árvore de arquivos diz **o que existe**. O LuminaDocs também ajuda a entender **o que se conecta**, **quais áreas concentram relações** e **quais arquivos costumam mudar na mesma entrega**. Cole a URL de um repositório público do GitHub e investigue o mapa: aproxime, arraste, filtre, procure um módulo e inspecione suas conexões.

O visual toma emprestado o vocabulário dos atlas impressos: papel, tinta, rotas, coordenadas e notas de campo. As cores servem para leitura do mapa; a ferramenta não depende de geração de texto ou de serviços de IA.

## O atlas em movimento

![Ilustração do atlas baseada no grafo demonstrativo](assets/atlas-illustration.png)

![Animação ilustrativa do atlas baseada no grafo demonstrativo](assets/atlas-illustration.gif)

> Ilustrações produzidas com os mesmos nós e conexões do modo de demonstração. Elas apresentam a ideia do mapa; abra a aplicação para explorar a interface real. Não são capturas de tela.

## O que você encontra

| Camada | Pergunta que ajuda a responder | Como ler |
| --- | --- | --- |
| Estrutura | Onde ficam os arquivos e módulos? | Nós de arquivo e suas relações no atlas espacial. |
| Dependências | O que importa ou referencia o quê? | Arestas direcionadas entre arquivos resolvidos localmente. |
| Acoplamento | Que arquivos são pontos de passagem? | Número de conexões e classificação relativa por centralidade. |
| Coevolução | Que arquivos aparecem juntos nos commits? | Arestas de histórico com contagem de mudanças conjuntas. |
| Exploração | Por onde começar uma investigação? | Busca, seleção, detalhes, filtros e zoom. |

**Casos de uso:** integração de novos integrantes, planejamento de refatoração, reconhecimento de áreas delicadas antes de uma mudança e revisão de como a arquitetura evoluiu nos commits recentes.

## Primeiros passos

### Docker Compose

Requisitos: Docker com Compose e acesso ao GitHub para analisar repositórios públicos.

```bash
docker compose up --build
```

Abra **http://localhost:8080**. A API responde em **http://localhost:8000** e a documentação interativa em **http://localhost:8000/docs**.

### Desenvolvimento local

Requisitos: Python 3.11+, Node.js 20+, Git e npm.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e './backend[dev]'
uvicorn backend.main:app --reload --port 8000
```

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

Abra **http://localhost:5173**. O servidor Vite encaminha chamadas `/api` para a API local. No Windows, ative o ambiente virtual com `.venv\\Scripts\\activate`.

## Como a análise funciona

```mermaid
flowchart LR
    A["URL pública do GitHub"] --> B["Clonagem temporária e limitada"]
    B --> C["Inventário de arquivos"]
    C --> D["Extração de imports"]
    B --> E["Histórico de commits"]
    D --> F["Grafo navegável"]
    E --> F
```

1. A API valida a URL antes da clonagem e impõe limites de tempo, tamanho e quantidade de arquivos.
2. O analisador percorre os arquivos relevantes, identifica imports e tenta resolver dependências internas do repositório.
3. O histórico Git é examinado para contar pares de arquivos modificados no mesmo commit.
4. As métricas e as relações são enviadas ao navegador como dados estruturados; a exploração do mapa acontece no cliente.

O inventário cobre até **2.500 arquivos de código** e a coevolução considera até **120 commits recentes**. O parser Tree-sitter apoia a extração quando há gramática disponível; linguagens ou construções não reconhecidas podem usar uma extração lexical mais simples.

**Interpretação:** uma ligação de dependência representa uma referência identificada e resolvida; uma ligação de coevolução representa correlação observada em commits, não causalidade. Centralidade elevada indica muitas relações detectadas, não prova um problema de arquitetura. Dependências dinâmicas, reflexão, geração de código e aliases fora do escopo de resolução podem ficar fora do mapa.

## Estrutura do projeto

```text
luminadocs/
├── backend/          API, ingestão Git, análise estática e testes
├── frontend/         Interface React, mapa interativo e tema cartográfico
├── assets/           Marca, captura e demonstração do produto
├── compose.yaml      Aplicação completa em contêineres
└── README.md
```

## API

A documentação OpenAPI está em `/docs` quando a API está em execução. O frontend consome `/api` por meio do proxy de desenvolvimento ou do servidor web de produção.

| Método | Rota | Uso |
| --- | --- | --- |
| `GET` | `/api/health` | Estado do serviço. |
| `GET` | `/api/demo` | Atlas demonstrativo sem acesso ao GitHub. |
| `POST` | `/api/analyze` | Analisa `{"url":"https://github.com/owner/repo"}`. |

A resposta de análise inclui `repo`, `nodes`, `edges`, `stats`, `summary`, `hotspots`, `cochanges` e `warnings`. Nós podem representar arquivos ou módulos; relações são classificadas como `contains`, `imports` ou `cochange`.

## Limites e privacidade

- A análise de URL é voltada a **repositórios públicos do GitHub**. Não forneça tokens ou credenciais na URL.
- Um clone temporário é processado pelo servidor; o conteúdo não é enviado a um modelo de IA.
- O mapa é uma aproximação operacional da arquitetura. Um vínculo em commit também pode resultar de mudanças de documentação, formatação ou manutenção em lote.
- Projetos grandes são amostrados conforme os limites configurados. A cobertura informada na interface deve ser considerada ao interpretar o resultado.
- Para uso aberto na internet, coloque a API atrás de autenticação, limites de requisições e isolamento de execução apropriados ao ambiente.

## Desenvolvimento

```bash
python -m pytest backend/tests
cd frontend && npm run build
```

**Licença:** MIT · **Projeto:** [allyxzs](https://github.com/allyxzs)

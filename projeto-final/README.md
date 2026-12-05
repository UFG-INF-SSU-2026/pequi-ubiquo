# Tower AI · Projeto final

A Beta 1.0.2 usa a rede de sensores acústicos com captura simultânea, transcrição no encerramento e uso alternado da GPU durante a inferência. O [Acervo](docs/ACERVO.md) reúne a arquitetura, o histórico do DEARS v2.3 e as evidências de teste.

[Relatório técnico da Beta 1.0.2](docs/relatorio-tecnico-beta-1.0.2.pdf) · [Apresentação final](docs/apresentacao.pdf) · [Roteiro de 15 minutos](docs/roteiro-apresentacao.pdf) · [Guia rápido para a equipe](docs/guia-rapido-tower-ai.pdf) · [Artigo técnico](docs/artigo.pdf)

Para recompilar o relatório, execute `tectonic projeto-final/docs/relatorio-tecnico-beta-1.0.2.tex` na raiz Git. [Fonte LaTeX do relatório](docs/relatorio-tecnico-beta-1.0.2.tex)

| Diretório | Responsabilidade |
| --- | --- |
| mobile/ | APK Android para criação, ingresso, sensoriamento acústico e controles da reunião. |
| processamento/ | Ingresso HTTPS, orquestração, PostgreSQL, IA local, geração e exportação da ata. |
| broker/ | RabbitMQ no computador dedicado à mensageria da sala. |
| docs/ | Acervo, especificação, requisitos, evidências e aceite. |
| docs/tickets/ | Índice e fichas dos passos de implementação. |
| templates/ | Espaço reservado para os modelos de documentação do grupo. |

[Arquitetura vigente](docs/rede-sensores-v3.md) · [DEARS v2.3](docs/dears/DEARS-v2.3.md) · [Requisitos funcionais](docs/requisitos-funcionais.md) · [Requisitos não funcionais](docs/requisitos-nao-funcionais.md) · [Evidências e aceite](docs/testes-e-evidencias.md) · [Testes automatizados](docs/testes-automatizados.md) · [Tickets](docs/tickets/README.md)

A checagem do acervo é executável a partir da raiz do repositório com `python -B projeto-final/docs/verificar_acervo.py`.

Para instalar o APK e vincular o Processamento ao Broker em Windows ou Ubuntu, siga o [guia da Beta](release/README.md). A captura simultânea é habilitada na abertura comum. [Contrato e inferência multicanal](docs/transcricao-multicanal.md)

Agentes e integrantes usam o mesmo checklist de início, construção e encerramento. [Instruções do agente](AGENTS.md) · [Protocolo de execução](docs/protocolo-de-execucao.md)

O [TF-01](docs/tickets/TF-01-fundacao.md) registrou a preparação e a verificação inicial da bancada. Consulte os estados e dependências para retomar o trabalho. [Ambiente e contratos](docs/ambiente-e-contratos.md) · [Índice de tickets](docs/tickets/README.md)

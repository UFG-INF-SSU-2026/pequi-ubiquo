# Tower AI · Projeto final

Área de desenvolvimento da arquitetura consolidada no DEARS v2.3. O [Acervo](docs/ACERVO.md) é o ponto de partida para entender as decisões, localizar as evidências e escolher o próximo ticket.

| Diretório | Responsabilidade |
| --- | --- |
| mobile/ | APK Android para cadastro, ingresso, captura, controles de fala e transcrição ao vivo. |
| processamento/ | Ingresso HTTPS, orquestração, PostgreSQL, IA local, geração e exportação da ata. |
| broker/ | RabbitMQ no computador dedicado à mensageria da sala. |
| docs/ | Acervo, especificação, requisitos, evidências e aceite. |
| docs/tickets/ | Índice e fichas dos passos de implementação. |
| templates/ | Espaço reservado para os modelos de documentação do grupo. |

[DEARS completo](docs/dears/DEARS-v2.3.md) · [Resumo de arquitetura](docs/especificacao.md) · [Requisitos funcionais](docs/requisitos-funcionais.md) · [Requisitos não funcionais](docs/requisitos-nao-funcionais.md) · [Evidências e aceite](docs/testes-e-evidencias.md) · [Testes automatizados](docs/testes-automatizados.md) · [Tickets](docs/tickets/README.md)

A checagem do acervo é executável a partir da raiz do repositório com `python -B projeto-final/docs/verificar_acervo.py`.

Para instalar a alpha da rede de sensores e testar com Androids, use o [guia da alpha](release/README.md). O instalador atualizado do Processamento está em `dados/releases/0.2.0-alpha.2/`. O APK compatível está em `dados/releases/0.2.0-alpha.1/`. [Arquitetura v3](docs/rede-sensores-v3.md)

Agentes e integrantes usam o mesmo checklist de início, construção e encerramento. [Instruções do agente](AGENTS.md) · [Protocolo de execução](docs/protocolo-de-execucao.md)

O [TF-01](docs/tickets/TF-01-fundacao.md) registrou a preparação e a verificação inicial da bancada. Consulte os estados e dependências para retomar o trabalho. [Ambiente e contratos](docs/ambiente-e-contratos.md) · [Índice de tickets](docs/tickets/README.md)

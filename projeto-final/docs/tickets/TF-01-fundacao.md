# TF-01 · Preparar o ambiente e a base de contratos

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | docs, mobile, processamento e broker |
| Depende de | Ponto de entrada. |
| Rastreabilidade | RNF01, RNF03, RNF09, RNF10, RNF13, RNF15 |
| Cenários de aceite | AC01, AC11 |

## Motivação

Os módulos serão desenvolvidos em paralelo e precisam usar os mesmos endereços, identidades, versões de contrato e procedimento offline.

## Entrega

- Inventariar os dois computadores, o roteador e os quatro Androids. Registrar sistema operacional, SDK, JDK, recursos de CPU/GPU/VRAM e armazenamento necessários.
- Definir os endereços locais e SANs, portas e ordem de preparação. Registrar versões e processo de obtenção, conferência e disponibilização local dos modelos e dependências.
- Partir do [OpenAPI local](../dears/contratos/tower-ai-ingresso-openapi-v2-3-proposta.json) e do [AsyncAPI local](../dears/contratos/tower-ai-eventos-asyncapi-v2-3-proposta.json). Definir versionamento dos envelopes e exemplos sanitizados. Registrar como as implementações passam a consumir essas versões.
- Identificar candidatos de reaproveitamento no Marco 4 e registrar a decisão por módulo. Fixar a política para arquivos de configuração de exemplo e dados de reunião.

## Critérios de conclusão

- Mapa físico e configuração de exemplo distinguem host do broker, host de processamento e clientes. Conforme a decisão registrada abaixo, a fundação usa a bancada provisória e verifica os dois papéis com serviços TLS em endereços de loopback distintos. O ensaio com os dois computadores na LAN da sala e WAN desligada é parte do TF-15.
- Uma pessoa do grupo consegue inspecionar dependências, ambiente offline, limites de contrato e proposta de adaptação antes de iniciar os outros tickets.

## Testes automatizados · TA01

- **Níveis.** Q0 e Q3. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Executar Q0, a validação estática da configuração e os testes de fundação. A suíte usa duas origens locais, certificados de teste e respostas identificadas por papel.
- **O que conferir.** Links, requisitos, fichas e anexos são verificáveis localmente. O HTTPS do processamento e o TLS na porta de teste do broker respondem com as identidades esperadas. Uma CA que não é confiável provoca recusa.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Execução em 29/11/2026, no workspace do Pequi Ubíquo com base Git `3164501`. A estação foi autorizada para os dois papéis na bancada. O responsável aprovou validar os simuladores locais neste ticket e medir o fluxo na LAN da sala em TF-15. O broker dedicado, o computador de processamento definitivo, o roteador e os modelos/versões dos Androids serão registrados no ambiente de implantação.

| Controle | Resultado |
| --- | --- |
| Rastreio de início | TF-01 foi o primeiro ticket sem dependências. O recorte cobre RNF01, RNF03, RNF09, RNF10, RNF13, RNF15, AC01 e AC11 por TA01. |
| Q0 de início | Passou na raiz Git. A linha de base identificou 15 tickets a fazer. |
| Configuração | `python -B projeto-final/docs/verificar_fundacao.py validar` passou para endereços distintos, PostgreSQL em interface local e versões dos contratos. |
| TA01 | Quatro testes passaram em 0,608 s com Python 3.14 da .venv do Marco 4. Validaram o exemplo, erros de configuração, as duas origens TLS de loopback e a recusa de CA não confiável. |
| Q0 de encerramento | Passou com a matriz atualizada e com os estados das fichas iguais aos do índice. |
| Próxima comprovação no ambiente real | TF-03 e TF-05 implementam broker real e autenticação de cliente. TF-15 executa o fluxo com os dois computadores e a WAN desligada. |

O Codex organizou configuração e inventário, implementou a checagem e executou os testes. Os hashes dos pesos e executáveis, comandos e resultados estão registrados em [Ambiente e contratos](../ambiente-e-contratos.md) e [Testes e evidências](../testes-e-evidencias.md). [Índice de tickets](README.md)

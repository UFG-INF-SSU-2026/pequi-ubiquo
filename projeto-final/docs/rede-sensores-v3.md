# Arquitetura da rede de sensores acústicos v3

A sala v3 usa dispositivos sem perfil nominal. O celular criador exerce a autoridade da reunião por meio da credencial emitida pelo processamento. Os demais ingressam com o código curto. O microfone ativo é escolhido pelo processamento e pode pertencer a qualquer aparelho pronto. [Plano de implementação](plano-implementacao-rede-sensores-acusticos.md) · [Proposta e oito pontos da auditoria](proposta-rede-sensores-acusticos.md)

```mermaid
flowchart LR
    D[Celulares Android] -->|HTTPS criação e ingresso| P[Processamento]
    D -->|AMQPS qualidade e áudio| R[RabbitMQ]
    R -->|Medições e PCM| P
    P -->|Concessão versionada| R
    R -->|Controle e transcrição| D
    P -->|PDFs disponíveis| W[Catálogo web na LAN]
```

## Contratos e persistência

| Área | Regra da v3 |
| --- | --- |
| Ingresso HTTPS | O criador resgata o pareamento local, cria a sala com ciência de captação e pode configurar uma duração em segundos. O membro apresenta o código de seis dígitos e a chave pública do aparelho. Aplicar a idempotência de ingresso e limitar tentativas de códigos inválidos. [OpenAPI v3](contratos-rede-sensores/ingresso-openapi-v3.json) |
| Identidade | A associação técnica entre sala, participante e aparelho continua servindo à autorização. Em salas v3 os campos de perfil nominal ficam vazios no banco. A migração acrescenta dados da rede de sensores e preserva as salas e os PDFs anteriores. |
| Medição AMQP | A rota existente `sensing.ambient` aceita o evento v3 de fonte ativa ou passiva. Ele carrega atividade de voz, nível, relação fala-ruído e saturação, com sessão, sequência e horário para descartar leituras antigas. O PCM segue pela rota atual de áudio e obedece à concessão vigente. [Schema da medição v3](contratos-rede-sensores/medicao-captacao-v3.json) |
| Ciclo e temporizador | O aparelho criador inicia, pausa, retoma e confirma o encerramento. O processador contabiliza tempo ativo persistido, suspende a contagem na pausa e usa a mesma finalização na expiração. Novas concessões cessam ao finalizar e o código da sala deixa de servir para ingresso. |
| Catálogo web | O processo HTTP de consulta serve apenas PDFs disponíveis na LAN. A origem web e o endereço do processamento são entradas próprias da configuração. |

## Rastreabilidade da migração

| Requisitos afetados | Cenários para salas v3 |
| --- | --- |
| RF01, RF18, RF19 e RNF02, RNF06 | AC01 e TA04/TA05/TA07 verificam **Criar**, **Conectar**, código curto, ciência persistida e autorização técnica. |
| RF02–RF07, RF09–RF13, RF17, RF20–RF21 e RNF04, RNF05, RNF07, RNF12 | AC02–AC06 e AC09–AC10 verificam controles do criador, temporizador, ausência de controle pela fala, fonte automática exclusiva, histerese, continuidade da transcrição e recuperação. TA06/TA08/TA09/TA11/TA14 exercitam essas condições. |
| RF08, RF14–RF16 e RNF03, RNF11, RNF14 | AC07–AC08 e TA12/TA13 verificam o dreno e PDF, a liberação da sala e consulta web sem credencial. |
| RNF01, RNF03 e RNF06, RNF09, RNF13 | AC01, AC10–AC11 e TA03/TA15/TA16 verificam a configuração por terminal, a capacidade, a proteção da mensageria e o fluxo na LAN. |

Os cenários da [versão 2.3](dears/DEARS-v2.3.md) documentam o comportamento de salas anteriores. As verificações da v3 aplicam a [estratégia de testes](testes-automatizados.md) e os critérios detalhados do [plano](plano-implementacao-rede-sensores-acusticos.md).

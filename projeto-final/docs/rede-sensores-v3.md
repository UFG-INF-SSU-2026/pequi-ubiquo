# Arquitetura da rede de sensores acústicos v3

A Beta 1.0 adota esta arquitetura como definitiva. Cada celular habilitado envia seu PCM durante a reunião. O Processamento conserva os canais separados e gera a transcrição global por falante depois do encerramento. A sala usa identidades técnicas sem perfil nominal. O celular criador controla o ciclo da reunião e os demais ingressam com o código curto. [Contrato multicanal](transcricao-multicanal.md) · [Instalação e vínculo dos computadores](../release/README.md)

```mermaid
flowchart LR
    D[Celulares Android] -->|HTTPS criação e ingresso| P[Processamento]
    D -->|AMQPS PCM de cada celular| R[Broker RabbitMQ]
    P -->|mTLS configuração e permissões| R
    R -->|AMQPS áudio e eventos| P
    P -->|Estado e confirmações| R
    R -->|Estado e confirmações| D
    P -->|Blocos e resultados persistidos| B[(PostgreSQL)]
    P -->|Após encerramento e dreno| I[Pyannote, GSS e Whisper]
    I -->|Transcrição consolidada| Q[Qwen local]
    Q --> A[Ata em PDF]
    A --> W[Catálogo HTTP na LAN]
```

## Contratos e persistência

| Área | Regra da v3 |
| --- | --- |
| Ingresso HTTPS | O criador resgata o pareamento local, cria a sala com ciência de captação e pode configurar uma duração em segundos. O membro apresenta o código de seis dígitos e a chave pública do aparelho. Aplicar a idempotência de ingresso e limitar tentativas de códigos inválidos. [OpenAPI v3](contratos-rede-sensores/ingresso-openapi-v3.json) |
| Identidade | A associação técnica entre sala, participante e aparelho continua servindo à autorização. Em salas v3 os campos de perfil nominal ficam vazios no banco. A migração acrescenta dados da rede de sensores e preserva as salas e os PDFs anteriores. |
| Interface Android | **Criar** e **Conectar** abrem o ingresso. A tela indica a captação local e o APK acompanha a finalização. A transcrição fica na ata. |
| Captura e transporte | Cada aparelho autorizado envia PCM mono de 16 kHz em blocos versionados. As confirmações de admissão seguem o commit no banco. A reconstrução alinha os canais por timestamps e usa os blocos disponíveis. [Contrato AMQP de áudio v4](contratos-rede-sensores/audio-frame-multicanal-v4.json) |
| Ciclo e temporizador | O aparelho criador inicia, pausa, retoma e confirma o encerramento. O Processamento contabiliza o tempo ativo, suspende a contagem na pausa e também finaliza na expiração. O código deixa de aceitar ingressos, os fluxos drenam por até 12 s e a ata é encaminhada ao worker. |
| Inferência local | Pyannote Community-1 diariza a referência montada. Em GPU NVIDIA compatível, o GSS separa regiões com cobertura simultânea e libera a GPU para o Whisper. O processo do Whisper termina e a transcrição é salva antes de o Qwen carregar para sintetizar a ata. Whisper e Qwen podem usar CPU quando a aceleração fica indisponível. Os dados de cobertura e fallback sustentam a apuração de completude para auditoria. [Pipeline multicanal](transcricao-multicanal.md) |
| Catálogo web | O serviço HTTP lista, exibe e entrega os PDFs disponíveis na LAN sem login. A síntese publica os itens verificáveis e preserva as evidências da transcrição para consulta. Todas as atas mostram o aviso padrão de versão beta. A origem web e os endereços do processamento e do broker são entradas próprias da configuração. [Configurar IP](../broker/configurar-ip.md) |

## Rastreabilidade da migração

| Requisitos afetados | Cenários para salas v3 |
| --- | --- |
| RF01, RF18, RF19 e RNF02, RNF06 | AC01 e TA04/TA05/TA07 verificam **Criar**, **Conectar**, código curto, ciência persistida e autorização técnica. |
| RF02–RF07, RF09–RF13, RF17, RF20–RF21 e RNF04, RNF05, RNF07, RNF12 | AC02–AC06 e AC09–AC10 verificam controles do criador, temporizador, captura simultânea, sincronização, recuperação e transcrição por falante. TA06, TA08, TA09 e TA14 exercitam essas condições. |
| RF08, RF14–RF16 e RNF03, RNF11, RNF14 | AC07–AC08 e TA12/TA13 verificam o dreno e PDF, a liberação da sala e consulta web sem credencial. |
| RNF01, RNF03 e RNF06, RNF09, RNF13 | AC01, AC10–AC11 e TA03/TA15/TA16 verificam a configuração por terminal, a capacidade, a proteção da mensageria e o fluxo na LAN. |

Os cenários da [versão 2.3](dears/DEARS-v2.3.md) documentam salas anteriores. A seleção exclusiva, a histerese e o Qwen3-ASR ficam registrados no [plano das rodadas](plano-transcricao-encerramento.md) como modos anteriores. A Beta aplica a [estratégia de testes](testes-automatizados.md) e os [critérios de aceitação multicanal](transcricao-multicanal.md#requisitos-do-modo-multicanal).

## Pontos a aferir em sala

O aceite físico mede captura simultânea, sobreposição e lacunas com dois ou mais celulares, além da geração da ata com a WAN desligada depois da preparação. O ensaio de bancada com entradas sintéticas verifica os serviços e runtimes reais. [Evidências](testes-e-evidencias.md)

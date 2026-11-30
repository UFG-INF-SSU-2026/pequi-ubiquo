# TF-11 · Transformar RMS/VAD passivos em aviso de captação

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | mobile, broker e processamento |
| Depende de | [TF-07](TF-07-controles-android.md), [TF-08](TF-08-audio-duravel.md) |
| Rastreabilidade | RF06, RF12, RNF02, RNF05, RNF10, RNF13 |
| Cenários de aceite | AC06, AC10 |

## Motivação

O aviso torna visível como observações de celulares diferentes influenciam a coordenação da reunião.

## Entrega

- Calcular RMS/VAD localmente nos nós passivos e publicar só os indicadores. Aplicar validade temporal e estado de saúde por dispositivo.
- Cruzar atividade passiva recente com silêncio persistente no áudio admitido do ativo. Diferenciar sala sem titular, silêncio normal, dados vencidos e possível problema. Enviar aviso operacional ao APK do coordenador.
- Calibrar janela, limiares e quantidade de sinais nos aparelhos do grupo. Conferir segregação no tráfego, na persistência e na entrada do gerador de ata.

## Critérios de conclusão

- Somente o cenário com sinais recentes e condição de captação satisfaz o gatilho definido. Espera sem titular e sinal vencido têm estado explícito. O coordenador consegue ver o aviso.
- Nenhuma amostra PCM passiva aparece na rede. Telemetria fica fora do snapshot, prompt e evidências da ata.

## Testes automatizados · TA11

- **Níveis.** Q1, Q2, Q3 e Q5. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Fornecer combinações controladas de RMS, VAD, silêncio, validade e saúde de nó. Inspecionar corpo dos eventos passivos e o snapshot de teste. Comparar alertas com e sem telemetria recente.
- **O que conferir.** Aviso só aparece no cenário previsto, a espera sem orador é reconhecida e PCM passivo ou indicadores de telemetria não entram na ata.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Implementado em 30/11/2026 sobre o TF-09 local, com base Git `b8dd87a`. O Codex integrou o AudioRecord à extração de RMS/VAD, validou as filas efêmeras e mediu a resposta do detector com sinais controlados. Q0 inicial indicou nove tickets concluídos.

| Controle | Resultado |
| --- | --- |
| Requisitos exercitados | RF06, RF12, RNF02, RNF05, RNF10 e RNF13 no fluxo passivo. O ensaio cobre parte de AC06 e AC10. |
| Q0 final | Ficha e índice atualizados. |
| TA11 · Q1 e Q2 | Casos de espera sem orador, silêncio normal, leitura vencida, áudio presente e combinação positiva. O cartão do coordenador mostrou as condições esperadas no Android. |
| TA11 · Q3 | No RabbitMQ, somente o coordenador recebeu o aviso ao combinar dois sensores e silêncio ativo. O validador recusou telemetria com PCM. O banco e o snapshot de teste conservaram a separação dos dados de monitoramento. Na regressão com dois Androids, o APK observador publicou os indicadores pelo transporte real. |
| TA11 · Q5 | O detector reconheceu quatro janelas de 1 s no WAV pt-BR, com RMS entre −25,66 e −21,48 dBFS. Silêncio, nível constante e ruído branco controlado permaneceram sem VAD positivo. |

Os parâmetros de bancada são dois sensores recentes, leituras de até 4 s, RMS passivo mínimo de −42 dBFS com VAD positivo e quatro frames ativos consecutivos em até −46 dBFS. Calibração, falsos avisos e consumo em quatro aparelhos físicos continuam no TF-14 e no TF-15. [Ensaios e comandos](../testes-e-evidencias.md#ensaios-dos-tf-10-e-tf-11) · [Índice de tickets](README.md)

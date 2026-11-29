# TF-11 · Transformar RMS/VAD passivos em aviso de captação

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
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

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

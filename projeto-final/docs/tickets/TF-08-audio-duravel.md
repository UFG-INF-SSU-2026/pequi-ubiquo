# TF-08 · Transportar e admitir áudio ativo com recibo durável

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
| Área | mobile, broker e processamento |
| Depende de | [TF-06](TF-06-controle-de-turno.md), [TF-07](TF-07-controles-android.md) |
| Rastreabilidade | RF03, RF04, RF10, RF11, RF13, RF17, RNF03, RNF04, RNF07, RNF08, RNF16 |
| Cenários de aceite | AC05, AC09 |

## Motivação

Transcrição e dreno dependem de PCM associado a um turno e de uma regra para perda, reenvio e corte.

## Entrega

- Gerar frames PCM16 de 500 ms no APK, inclusive final curto, com identidade do turno, seq e offset. Limitar buffer temporário do cliente.
- Publicar pelo broker com a semântica de confirm definida. No processamento, validar concessão, payload, sequência e corte, gravar admissão durável e encaminhar por outbox ao fluxo do STT.
- Distinguir confirm do broker e recibo de admissão. Reconciliar duplicatas, bytes divergentes, atrasos, sequência ausente e retransmissão permitida.

## Critérios de conclusão

- Teste integrado registra PCM válido uma vez, rejeita dado fora do turno ou corte e aceita reenvio legítimo sem duplicar áudio. Testar frame final curto e reordenação antes do dreno.
- Uma sequência irrecuperável é registrada como lacuna com evidência. APK recebe recuperação consistente após perda de conexão.

## Testes automatizados · TA08

- **Níveis.** Q1 e Q3. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Usar PCM16 sintético com offsets conhecidos. Enviar frame regular, final curto, duplicata, conteúdo divergente, chegada tardia e sequência fora do corte. Simular falha entre admissão e entrega ao STT.
- **O que conferir.** O recibo durável corresponde ao registro real. Reenvio legítimo não duplica áudio e um trecho irrecuperável vira lacuna explícita.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

# TF-08 · Transportar e admitir áudio ativo com recibo durável

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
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

Implementado sobre `ccf6ba3` na bancada Windows x64, com PostgreSQL 18.7 e RabbitMQ 4.4.1 em contêineres, Gradle 9.2.1, SDK 36 e dois AVDs Android 15/API 35. O Codex implementou o buffer, a admissão e a recuperação, atualizou o contrato local e conferiu o fluxo com testes automatizados.

| Controle | Resultado |
| --- | --- |
| Requisitos exercitados | RF03, RF04, RF10, RF11, RF13, RF17, RNF03, RNF04, RNF07, RNF08 e RNF16 na fronteira de captura e entrega ao STT. A evidência cobre parte de AC05 e AC09. |
| Q0 inicial | Acervo íntegro com 33 documentos, 272 links locais e 16 tickets. |
| Q0 final | Acervo íntegro com o estado do TF-08 atualizado na ficha e no índice. |
| TA08 · Q1 | O buffer Android conservou o PCM em little-endian, respeitou o limite e tratou o frame curto. Após reconectar, só ofereceu os frames ainda presentes e solicitados pelo corte. |
| TA08 · Q3 PostgreSQL | PCM sintético verificou hash, offset, formato, sessão, reordenação, corte, duplicata, bytes divergentes e perdas irrecuperáveis. A falha após gravar o PCM e antes de publicar ao STT preservou tanto o conteúdo quanto o ID da outbox na nova tentativa. |
| TA08 · Q3 e Q4 | Dois APKs capturaram PCM, trocaram a palavra, reconectaram um titular e recuperaram o frame curto do turno interrompido. O consumidor de teste autenticado como STT conferiu os mesmos bytes e hashes persistidos nos quatro turnos. O teste integrado também protege a leitura dos inteiros AMQP de 64 bits enviados pelo APK. |

O limite inicial é de 32 frames pendentes em RAM e 30 s para recuperar lacunas após o corte. Perda do estado local registra a cauda do turno como desconhecida. TF-14 mede a capacidade e o prazo de recuperação na LAN. TF-09 implementa a transcrição. TF-15 realiza o ensaio físico com quatro Androids e a saída para a internet desligada. [Comandos e resultados](../testes-e-evidencias.md#verificação-do-tf-08) · [Teste de admissão](../../processamento/tests/test_audio_admission.py) · [Teste integrado](../../processamento/tests/test_ingress_transport.py) · [Índice de tickets](README.md)

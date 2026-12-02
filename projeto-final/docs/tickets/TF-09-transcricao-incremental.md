# TF-09 · Produzir parciais e finais de transcrição ao vivo

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | processamento e mobile |
| Depende de | [TF-08](TF-08-audio-duravel.md) |
| Rastreabilidade | RF13, RF17, RNF01, RNF04, RNF07, RNF08, RNF10, RNF14, RNF16 |
| Cenários de aceite | AC05, AC10 |

## Motivação

O fluxo de captura simultânea e a evidência desta evolução estão na [implementação multicanal](../transcricao-multicanal.md).

A primeira rodada acrescentou e validou em bancada a transcrição somente após o encerramento. O texto abaixo registra o fluxo incremental anterior e seus critérios originais. [Plano das rodadas](../plano-transcricao-encerramento.md)

A reunião precisa de texto revisável em tempo de uso e de segmentos finais que possam sustentar a ata e os comandos.

## Entrega

- Preparar pesos locais de Whisper large-v3-turbo, carregar e medir aquecimento no host previsto. Implementar buffer de PCM admitido por turno e janelas incrementais.
- Publicar parciais revisadas e finais duráveis com identidade, revisão e offsets. Atualizar o APK por substituição da hipótese anterior. Expor trecho estável ao fluxo de intenção.
- Instrumentar espera, tempo de inferência, publicação, atraso percebido e backlog. Ajustar cadência e janela com corpus pt-BR identificado.

## Critérios de conclusão

- Na entrada de teste, as parciais são substituídas e os segmentos finais sobrevivem ao reinício. O worker recupera a partir dos frames admitidos quando previsto.
- Há medições reproduzíveis de primeira parcial, p95 contínuo, backlog e erros. Resultados e condições permitem avaliar as metas RNF04.

## Testes automatizados · TA09

- **Níveis.** Q1, Q3 e Q5. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Usar saída fixa do modelo para publicar duas revisões e um final. Reiniciar o worker com frames admitidos preservados. Instrumentar um ensaio de primeira parcial e p95 contínuo com modelo local e corpus pt-BR.
- **O que conferir.** O APK substitui parcial, preserva segmentos finais e o relatório mede latência real até exibição, quantidade de revisões e backlog.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Implementado em 30/11/2026 sobre `b8dd87a`, na bancada Windows x64 com RTX 5060 Ti, PostgreSQL 18.7, RabbitMQ 4.4.1, SDK 36 e AVDs Android 15/API 35. O Codex implementou o worker e a projeção Android, atualizou o contrato e verificou a persistência, a recuperação e as medições na bancada.

O worker começa com 2 s de PCM, reavalia a cada segundo adicional e lê até 20 s de áudio ainda sujeito a revisão, com cerca de 0,5 s de contexto anterior. A passagem de contexto respeita as bordas dos frames e as lacunas conhecidas. Em janelas abertas, o prefixo só é consolidado quando duas hipóteses consecutivas concordam nos termos e seus tempos e o trecho fica a pelo menos 650 ms do fim da janela. No corte, a janela restante é consolidada e o dreno registra as perdas conhecidas.

| Controle | Resultado |
| --- | --- |
| Requisitos exercitados | RF13, RF17, RNF01, RNF04, RNF07, RNF08, RNF10, RNF14 e RNF16 na produção, transporte, exibição e recuperação de texto. TA09 cobre parte de AC05 e AC10. |
| Q0 inicial | Acervo íntegro, com 33 documentos, 277 links locais e TF-08 concluído no commit de base. |
| Q0 final | Acervo íntegro, com a ficha e o índice atualizados. |
| TA09 · Q1 | Os testes de regra verificaram acordo entre hipóteses, revisão, corte e avanço em silêncio. No JVM, parciais antigas e finais reentregues conservaram um único texto por segmento. |
| TA09 · Q3 | RabbitMQ e PostgreSQL entregaram duas revisões com o mesmo ID e um final após substituir o worker. O histórico devolveu o final com o orador. O teste de lacuna confirmou que o worker espera durante a janela de recuperação, transcreve separadamente os dois trechos e sinaliza a perda no dreno. |
| TA09 · Q5 | Whisper large-v3-turbo local em CUDA/FP16. Na amostra pt-BR reproduzida três vezes, a primeira parcial teve p95 de 2,681 s e a latência contínua teve p95 de 1,271 s. O APK abriu uma nova conexão e recuperou o texto final. |

O TF-10 usa os segmentos finais como fonte de texto estável. O TF-14 mede a capacidade com a carga da apresentação, e o TF-15 executa o ensaio físico. [Ensaio, comandos e evidências](../testes-e-evidencias.md#reprodução-do-ensaio-do-tf-09) · [Acervo](../ACERVO.md) · [Índice de tickets](README.md)

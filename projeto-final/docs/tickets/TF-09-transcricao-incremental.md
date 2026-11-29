# TF-09 · Produzir parciais e finais de transcrição ao vivo

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
| Área | processamento e mobile |
| Depende de | [TF-08](TF-08-audio-duravel.md) |
| Rastreabilidade | RF13, RF17, RNF01, RNF04, RNF07, RNF08, RNF10, RNF14, RNF16 |
| Cenários de aceite | AC05, AC10 |

## Motivação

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

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

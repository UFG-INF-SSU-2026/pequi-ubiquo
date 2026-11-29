# TF-12 · Drenar turnos, gerar a ata e salvar o PDF no computador

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
| Área | processamento |
| Depende de | [TF-06](TF-06-controle-de-turno.md), [TF-08](TF-08-audio-duravel.md), [TF-09](TF-09-transcricao-incremental.md) |
| Rastreabilidade | RF03, RF07, RF08, RF14, RF17, RNF01, RNF05, RNF08, RNF14, RNF16 |
| Cenários de aceite | AC07, AC09, AC11 |

## Motivação

A qualidade da ata depende de fechar todos os turnos e congelar um conjunto de segmentos finais com completude conhecida.

## Entrega

- Implementar FINALIZING, revogação, corte e dreno de todos os turnos. Persistir snapshot imutável somente após reconciliação ou autorização explícita de versão parcial.
- Integrar Qwen2.5-7B-Instruct local ao contrato de ata. Conferir fatos, decisões, ações, responsáveis e prazos contra evidências do texto final. Renderizar PDF e guardar versão, hash e completude.
- Exibir conclusão autorizada no APK. Permitir salvamento exclusivamente pela aplicação no computador de processamento. Tratar falhas de renderização e novas tentativas idempotentes.

## Critérios de conclusão

- Pauta conhecida produz ata conferível e PDF local após dreno. Uma falha de geração preserva dados e permite retomar pelo mesmo snapshot.
- Uma lacuna irrecuperável fica explícita antes do PDF parcial. O encerramento completo exige snapshot e artefato persistidos. Verificar a fronteira de acesso ao PDF.

## Testes automatizados · TA12

- **Níveis.** Q1 e Q3. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Simular o dreno com frames em ordem, finais atrasados e lacunas. Usar snapshot conhecido e resposta fixa do modelo para conferir evidências e PDF. Forçar falha na geração e repetir pelo mesmo snapshot.
- **O que conferir.** Texto e hash ficam vinculados à versão. Falha preserva material conciliado, lacuna é explicitada e o arquivo é salvo na aplicação local.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

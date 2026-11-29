# TF-06 · Implementar o ciclo da sala e o protocolo de turnos

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
| Área | processamento |
| Depende de | [TF-02](TF-02-postgresql.md), [TF-05](TF-05-ingresso-certificado.md) |
| Rastreabilidade | RF02, RF03, RF04, RF07, RF09, RF10, RF11, RF17, RF21, RNF06, RNF07, RNF08, RNF12, RNF16 |
| Cenários de aceite | AC02, AC03, AC09 |

## Motivação

Uma autoridade serializada precisa proteger o turno antes de aceitar voz e áudio real.

## Entrega

- Fixar as transições da sala e os invariantes de identidade, versão, lease, ACK, revalidação de destino e corte. Aprovar a semântica do recibo e da revogação sem ACK com o responsável.
- Implementar START, PAUSE, RESUME, HANDOFF, RECLAIM_TOKEN, RELEASE_TURN, GET_STATE e END com autorização e persistência. Preparar a transição para o dreno do TF-12.
- Exercitar troca solicitada pelo coordenador ou titular, ausência de coordenador na devolução, disputa entre voz e tela, reentrega e PAUSE/END durante transferência.
- Restaurar snapshots após reconexão e impedir novas concessões com prazo ou versão obsoletos.

## Critérios de conclusão

- Testes de domínio demonstram no máximo uma concessão vigente, autorização por papel, resposta a ação obsoleta, reentrega idempotente e pausa que preserva texto. A reprovação de alvo antes da revogação preserva o turno atual.
- Com adaptador de controle, verificar revogação, ACK, sequência de nova concessão e bloqueio quando a expiração segura não pode ser confirmada.

## Testes automatizados · TA06

- **Níveis.** Q1 e Q3. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Usar relógio controlado e testes parametrizados de transições e papéis. Disputar a sala entre duas mudanças, provocar destino obsoleto, PAUSE/END concorrente e perda de ACK. Confirmar transação no PostgreSQL.
- **O que conferir.** Exclusão mútua, deduplicação e versão são preservadas. A concessão depende de revogação confirmada ou recuperação segura, e ação obsoleta tem resultado observável.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

# TF-02 · Criar persistência transacional no computador de processamento

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | processamento |
| Depende de | [TF-01](TF-01-fundacao.md) |
| Rastreabilidade | RF01, RF03, RF13, RF16, RF17, RF19, RNF07, RNF08, RNF09, RNF11, RNF16 |
| Cenários de aceite | AC05, AC08, AC09 |

## Motivação

A sala, os turnos e o trabalho durável precisam de uma fonte de verdade comum antes de serem expostos ao broker.

## Entrega

- Revisar o DER e o destino dos frames temporários. Criar migrações para perfis, sala, dispositivos e certificados, turnos, admissão, segmentos, lacunas, snapshots e versões de ata.
- Implementar as transações de estado e inbox/outbox. Aplicar unicidade onde o contrato exige deduplicação por mensagem, turno/seq e segmento. Separar arquivos de dados da configuração distribuída.
- Preparar banco de teste descartável, dados mínimos de exemplo e procedimento de reinício e backup. Reservar os controles necessários para a política de retenção a validar no TF-13.

## Critérios de conclusão

- Migrações em banco vazio criam os vínculos e restrições esperados. Reiniciar mantém registros persistidos. Campos Nome e Sobrenome e nome de exibição cumprem o contrato.
- Um teste repete a gravação lógica e outro interrompe entre commit e publicação, preservando o efeito e a outbox para retomada.

## Testes automatizados · TA02

- **Níveis.** Q1 e Q3. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Aplicar migrações em um PostgreSQL descartável. Criar uma sala e um turno, repetir a mesma gravação e simular interrupção entre commit e publicação. Rodar teste da transformação de Nome e Sobrenome.
- **O que conferir.** As restrições evitam duplicidade. O estado confirmado e o item de outbox sobrevivem ao reinício, e a identificação é preservada para exibição.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Execução em 29/11/2026 sobre `692da44`, após confirmar a conclusão do TF-01. Na bancada Windows x64, o Docker Desktop executou PostgreSQL 18.7 em `linux/amd64`. A suíte usou Python 3.14.6 e psycopg 3.3.9. O Codex implementou as migrações, a interface de persistência e os testes de integração.

| Controle | Resultado |
| --- | --- |
| Rastreabilidade | RF01, RF03, RF13, RF16, RF17, RF19, RNF07, RNF08, RNF09, RNF11 e RNF16 por meio da persistência. TA02 cobre a base dos cenários AC05, AC08 e AC09. |
| Q0 de início | Passou com TF-01 concluído. |
| TA02 · Q1 e Q3 | Seis testes passaram em 3,521 s com `python -B -m unittest discover -s tests -v` a partir do módulo. Cobriram perfil composto, homônimos, aplicação repetida de migração, vínculos entre salas, limite de um turno vigente, idempotência de frame e final, rollback, reinício com outbox pendente e backup restaurado em banco novo. |
| Decisão de implementação | PCM temporário em `bytea`, com hash e marcador de descarte. O commit une inbox, efeito e outbox. A validação de tamanho, vazão e tempos do fluxo segue no TF-14, e o prazo e a execução da retenção ficam no TF-13. |
| Q0 de encerramento | Inclui a checagem de estados e links. O verificador ignora os diretórios locais usados para dependências, certificados e dados de ensaio. |

[Migrações e operação](../../processamento/README.md) · [Testes PostgreSQL](../../processamento/tests/test_postgres.py) · [Evidência consolidada](../testes-e-evidencias.md) · [Índice de tickets](README.md)

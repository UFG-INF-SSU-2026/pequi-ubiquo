# TF-13 · Implementar histórico local, revisão e retenção

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
| Área | processamento |
| Depende de | [TF-12](TF-12-dreno-e-ata.md) |
| Rastreabilidade | RF14, RF15, RF16, RF18, RNF08, RNF09, RNF11, RNF14 |
| Cenários de aceite | AC08 |

## Motivação

O produto precisa preservar a versão efetivamente publicada, aplicar permissões e dar destino definido aos dados coletados.

## Entrega

- Definir com o responsável papéis de consulta, revisão e publicação e prazos de retenção de áudio, texto, telemetria e PDF.
- Implementar consulta local e nova versão da ata com vínculo ao snapshot e registro de autoria e alterações. Preservar rastro entre versões e hashes.
- Implementar descarte configurável e preparar backup/restauração. Exercitar expiração, consulta após reinício e coerência entre banco e arquivos.

## Critérios de conclusão

- Reiniciar e abrir a mesma reunião permite encontrar versão e hash originais. Revisar cria uma versão rastreável com acesso autorizado.
- Política de descarte aprovada funciona em teste controlado e o histórico apresenta estado compatível com a retenção.

## Testes automatizados · TA13

- **Níveis.** Q1 e Q3. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Criar histórico de teste com duas versões e perfis de permissão. Reiniciar serviço e servidor de banco de teste. Acelerar relógio para validar retenção e restaurar backup com arquivos de teste.
- **O que conferir.** Histórico e hashes são recuperáveis. Revisão gera versão rastreável. Descarte e consulta seguem as regras aprovadas.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

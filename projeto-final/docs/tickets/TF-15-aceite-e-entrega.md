# TF-15 · Executar o aceite sem internet e consolidar a entrega

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
| Área | docs e todos os módulos |
| Depende de | [TF-14](TF-14-recuperacao-e-medicao.md) |
| Rastreabilidade | RF01, RF02, RF04, RF05, RF06, RF07, RF08, RF09, RF12, RF13, RF14, RF16, RF17, RF19, RF20, RF21, RNF01, RNF03, RNF04, RNF05, RNF09, RNF12, RNF13, RNF14, RNF16 |
| Cenários de aceite | AC01, AC02, AC03, AC04, AC05, AC06, AC07, AC08, AC09, AC10, AC11 |

## Motivação

O fluxo completo e reproduzível é a evidência de que o projeto final realiza as decisões da engenharia de produto.

## Entrega

- Identificar revisão candidata, versões de APK, modelos e infraestrutura. Preparar quatro Androids, computador do broker e processamento na mesma LAN. Desligar WAN antes de iniciar.
- Executar o roteiro de aceite, registrar as evidências do ingresso, transferência por voz/tela, aviso, recuperação, dreno e PDF local e repetir testes afetados.
- Atualizar implantação, diagrama, contratos, testes, artigo e registro de uso de IA. Relacionar o feedback do professor a alteração, evidência e situação. Preparar demonstração a partir da versão testada.

## Critérios de conclusão

- Fluxo integrado sem internet tem resultado por cenário, com revisão, equipamentos e links. Artefatos, comandos e artigo descrevem a mesma versão.
- O grupo consegue repetir o roteiro e recuperar o PDF local e o histórico após reinício. Pendências observadas ficam registradas com impacto e ticket relacionado.

## Testes automatizados · TA15

- **Níveis.** Q0, Q3, Q4 e Q5. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Rodar Q0 e regressões afetadas na revisão candidata. Executar o roteiro ponta a ponta com a WAN desligada e gravar evidências automatizadas e observações dos quatro celulares. Relacionar os resultados aos AC.
- **O que conferir.** Revisão, comandos, relatórios e artefatos descrevem a mesma versão. Cada cenário tem resultado, evidência e pendência com impacto registrado.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

# TF-03 · Configurar RabbitMQ, TLS e isolamento do tráfego

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
| Área | broker e processamento |
| Depende de | [TF-01](TF-01-fundacao.md) |
| Rastreabilidade | RF01, RF11, RF17, RNF01, RNF03, RNF06, RNF07, RNF09, RNF10 |
| Cenários de aceite | AC01, AC09, AC11 |

## Motivação

A fronteira da mensageria é independente do processamento e deve encaminhar eventos locais com identidade e privilégios testáveis.

## Entrega

- Configurar RabbitMQ no computador dedicado, certificado com SAN local, autenticação por certificado e política de permissões. Restringir administração e preparar exemplo sem credenciais reais.
- Definir vhost por sala, exchange de ingresso por dispositivo, distribuição para workers e filas autorizadas de controle/transcrição. Confirmar o ciclo de provisionamento usado pelo TF-05.
- Configurar confirms, ACKs de consumo manual e limites de filas conforme cada fluxo. Definir quais eventos exigem durabilidade e como observar atraso, reentrega e backlog.

## Critérios de conclusão

- Cliente de teste autorizado publica na própria interface. Identidade inválida, publicação fora da permissão e leitura de controle de outro aparelho são recusadas.
- O computador de processamento recebe e confirma uma mensagem na LAN sem internet. O grupo consegue reiniciar o broker e observar a política de reentrega escolhida.

## Testes automatizados · TA03

- **Níveis.** Q3. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Subir vhost de teste, CA transitória e duas identidades. Publicar com cada origem e tentar uma operação fora da permissão usando apenas recursos descartáveis. Reentregar um evento crítico após interrupção.
- **O que conferir.** Identidade válida opera em seus recursos. Acesso cruzado é recusado. O consumidor recebe a reentrega conforme a política e o relatório registra estado de confirmação.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

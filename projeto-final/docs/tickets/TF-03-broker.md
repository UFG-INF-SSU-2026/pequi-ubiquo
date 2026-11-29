# TF-03 · Configurar RabbitMQ, TLS e isolamento do tráfego

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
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

Execução em 29/11/2026 sobre `692da44`, com TF-01 concluído. Na bancada Windows x64, RabbitMQ 4.4.1 e um cliente Python/Pika 1.5.0 rodaram em contêineres separados `linux/amd64`, numa rede Docker interna sem rota externa. O Codex implementou a topologia, a configuração mTLS, o cliente e o ensaio automatizado.

| Controle | Resultado |
| --- | --- |
| Rastreabilidade | RF01, RF11, RF17, RNF01, RNF03, RNF06, RNF07, RNF09 e RNF10 pela configuração e consumo AMQPS. TA03 cobre a fronteira do broker nos cenários AC01, AC09 e AC11. |
| Q0 de início | Passou com TF-01 concluído. |
| TA03 · Q3 | O cenário de integração passou em 25,689 s com `python -B -m unittest discover -s tests -v` a partir do módulo. Duas identidades publicaram nos próprios recursos. A suíte recusou certificado ausente, CA não confiável, SAN incorreto, identidade desconhecida, acesso a outro vhost, escrita e leituras cruzadas e declaração indevida. Publicação sem rota foi recusada. O processamento recebeu a mensagem persistente, interrompeu antes do ACK e, após reiniciar o broker, confirmou a reentrega por ACK manual. |
| Decisão de implementação | As filas críticas são duráveis e recusam publicação quando cheias. Telemetria, heartbeats e parciais usam filas com TTL. O provisionamento local registra ACLs por dispositivo e identidades de serviço distintas. O TF-05 integra emissão, autorização e revogação pelo ingresso. |
| Implantação física | Docker isolado cobriu a bancada com serviços reais. O equipamento dedicado, o SAN do ambiente e a integração com APKs na LAN física seguem nos TF-05 e TF-15. |
| Q0 de encerramento | Inclui a checagem de estados, links e referências do AsyncAPI atualizado. |

[Operação e topologia](../../broker/README.md) · [Teste RabbitMQ](../../broker/tests/test_broker.py) · [Evidência consolidada](../testes-e-evidencias.md) · [Índice de tickets](README.md)

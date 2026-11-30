# TF-05 · Integrar pareamento, ingresso HTTPS e AMQPS/mTLS

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | mobile, processamento e broker |
| Depende de | [TF-02](TF-02-postgresql.md), [TF-03](TF-03-broker.md), [TF-04](TF-04-perfil-android.md) |
| Rastreabilidade | RF01, RF18, RF19, RNF01, RNF03, RNF06, RNF09, RNF15 |
| Cenários de aceite | AC01, AC11 |

## Motivação

O primeiro fluxo integrado deve provar que cada APK e o coordenador entram pela identidade certa antes de receber permissões de sala.

## Entrega

- Fechar com o responsável validade, tentativas, política de aprovação, revogação e comportamento após resposta perdida. Documentar a credencial individual proposta no DEARS e seu vínculo ao dispositivo.
- Implementar exibição e consumo transacional do código presencial de uso único. Validar Nome e Sobrenome antes de habilitar o coordenador, parear pelo HTTPS e emitir chave de ingresso da sala separada.
- Implementar ingresso de participante por chave, ciência e CSR. Emitir certificado individual, provisionar a identidade e permissões e configurar o cliente Android para validar SAN e conectar em AMQPS/mTLS.
- Verificar que chaves privadas ficam no Keystore ou em armazenamento local protegido, e que valores de códigos e credenciais ficam fora dos logs.

## Critérios de conclusão

- Dois Androids emulados executam os papéis de coordenador e participante na mesma sala, com identidades certificadas distintas. Código vencido, repetido, tentativa concorrente e credenciais inválidas são recusados conforme o contrato.
- HTTPS e AMQPS operam na bancada local de simulação. O aceite físico com a WAN desligada segue no TF-15 conforme decisão do responsável.

## Testes automatizados · TA05

- **Níveis.** Q2, Q3 e Q4. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Executar pareamento e ingresso com fixtures de códigos, CA e identidades. Testar vencimento, uso repetido e duas solicitações para o mesmo código. Conectar um APK de teste ao broker com identidade recém-emitida.
- **O que conferir.** Só um consumo habilita o coordenador. Chave de ingresso é distinta. Certificado e papel determinam acesso em HTTPS e AMQPS, e o código ou chave privada fica fora do relatório.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Em 29/11/2026, o responsável confirmou código presencial válido por cinco minutos com até cinco erros, ingresso direto pela chave da sala, certificado de 12 horas e emissão de um novo código se a resposta de pareamento se perder. O provisionamento e a revogação usam serviço HTTPS interno com mTLS no computador do RabbitMQ.

Implementação na base `692da44`, na bancada Windows x64. O Codex implementou e verificou a emissão X.509, as transações de ingresso e a administração do RabbitMQ. O servidor emite uma credencial HTTPS de coordenação e uma credencial AMQPS separada, vinculadas à chave P-256 do aparelho. A chave de ingresso da sala tem 128 bits e autoriza entrada em WAITING por até 12 horas. As retentativas usam o mesmo vínculo entre perfil, chave pública e sala.

| Controle | Resultado |
| --- | --- |
| Rastreabilidade | RF01, RF18, RF19, RNF01, RNF03, RNF06, RNF09 e RNF15 por pareamento, ingresso e provisionamento. TA05 prepara AC01 e AC11. |
| Q0 de início | Passou com TF-01, TF-02 e TF-03 concluídos. |
| TA05 · Q3 | Seis testes de ingresso passaram com PostgreSQL 18.7, RabbitMQ 4.4.1, Python 3.14.6 e cryptography 47.0.0. A integração percorreu os dois serviços HTTPS, distinguiu os papéis, publicou por AMQPS e revogou a conexão aberta e o acesso futuro. Os casos transacionais cobriram vencimento, bloqueio, consumo concorrente, repetição e retomada de revogação. |
| TA05 · Q4 em bancada | Em Android 15/API 35 emulado, `IngressConnectionTest` assinou o CSR no Keystore, pareou, criou sala com mTLS HTTPS e publicou no RabbitMQ por AMQPS com confirm. A suíte completa do processamento passou com 13 testes, incluindo essa instrumentação acionada pelo ADB. |
| Aceite em simulação | Na base `3108936`, dois AVDs Android 15/API 35 em x86-64 usaram o mesmo vhost com duas identidades mTLS SASL EXTERNAL. O coordenador criou a sala, o participante entrou por chave, ambos publicaram com confirm e a revogação derrubou a conexão do participante e bloqueou a reconexão. Dois testes de transporte passaram em 25,146 s e cinco testes de pareamento passaram em 2,560 s, incluindo vencimento, reuso, concorrência e recuperação da revogação. A prova com quatro aparelhos e dois computadores na LAN com WAN desligada permanece no TF-15. |

[Operação no processamento](../../processamento/README.md) · [Administração do RabbitMQ](../../broker/README.md) · [Testes e evidências](../testes-e-evidencias.md) · [Índice de tickets](README.md)

# TF-05 · Integrar pareamento, ingresso HTTPS e AMQPS/mTLS

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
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

- Um Android físico pareia, cria sala e conecta com identidade autorizada. Outro ingressa como participante. Código vencido, repetido, tentativa concorrente e certificado inválido são recusados conforme o contrato.
- HTTPS e AMQPS operam na LAN sem internet e a identidade autenticada distingue o coordenador do participante.

## Testes automatizados · TA05

- **Níveis.** Q2, Q3 e Q4. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Executar pareamento e ingresso com fixtures de códigos, CA e identidades. Testar vencimento, uso repetido e duas solicitações para o mesmo código. Conectar um APK de teste ao broker com identidade recém-emitida.
- **O que conferir.** Só um consumo habilita o coordenador. Chave de ingresso é distinta. Certificado e papel determinam acesso em HTTPS e AMQPS, e o código ou chave privada fica fora do relatório.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

# Estratégia de testes automatizados

A verificação acompanha os [tickets](tickets/README.md) desde a fundação. Cada ticket informa o teste automatizado que deve ser entregue junto com o comportamento, a fronteira exercitada e o resultado esperado. Os cenários de produto AC01–AC11 continuam detalhados em [testes e evidências](testes-e-evidencias.md).

Nesta etapa, a checagem do acervo é executável. Os demais testes abaixo são especificações para as implementações correspondentes. O aceite em quatro Androids e dois computadores será executado após a integração do software.

## Níveis e execução

| Nível | Onde acontece | O que verifica | Forma de executar |
| --- | --- | --- | --- |
| Q0 · Acervo | Repositório local | Importação do DEARS, links, anexos, contratos JSON, RF/RNF, dependências, cenários e seções de qualidade dos tickets | `python -B projeto-final/docs/verificar_acervo.py` na raiz do repositório. Disponível nesta etapa. |
| Q1 · Unidade no processamento | Ambiente Python isolado | Perfil, regras de autorização, versão e lease, seleção de nomes, quadros de áudio, lacunas, aviso acústico, composição do snapshot e validação da ata | Proposta para TF-01 e TF-02. Executar `python -m pytest -q tests/unitarios` a partir de processamento/ após preparar a suíte. |
| Q2 · Android local | Gradle e JVM | Validação de campos, estados de interface e microfone, seleção, cancelamento, ordenação e inibição de estado antigo | Após TF-04, executar `./gradlew testDebugUnitTest` em mobile/. Em Windows, usar `gradlew.bat`. |
| Q3 · Contrato e integração | Banco e broker de teste, CA e identidades transitórias | Formatos OpenAPI/AsyncAPI, persistência, outbox, mTLS, autorização, recebimentos e reentregas | Proposta. Executar `python -m pytest -q tests/contratos tests/integracao` no processamento com serviços do ambiente de teste disponíveis. Provisionar o broker pelo módulo broker/. |
| Q4 · Android instrumentado | Emulador ou aparelho de teste | Fluxo de tela, serviço de microfone, permissão, TLS/Keystore e homologação do comportamento sob interrupção | Após TF-05 e TF-07, executar `./gradlew connectedDebugAndroidTest` em mobile/. Interrupções que dependam do hardware complementam a suíte no aparelho real. |
| Q5 · Fluxo, falhas e métricas | Serviços isolados e clientes de teste na LAN | Execução do fluxo, falhas controladas, captura de logs e extração de métricas. Cenários de interface em aparelho real usam o mesmo roteiro e registram as observações necessárias | O TF-14 fixa o comando da suíte ponta a ponta e do benchmark. O TF-15 o aplica na LAN com WAN desligada, registra resultados e combina execução automatizada e verificação física. |

Os comandos de Q1 a Q5 são pontos de partida de implementação. O ticket que introduzir o respectivo executor registra o comando realmente disponível, dependências e fixtures. A suíte automática do Marco 4 tem evidência e comando próprios. [Evidências anteriores](testes-e-evidencias.md#resultados-já-observados)

## Como preparar os testes

1. Partir do comportamento público do ticket e de pelo menos um caso normal e um caso limite que seja relevante para ele. Combinar regras de unidade com integração sempre que o risco depender do serviço real.
2. Dar aos testes seus próprios banco, vhost, CA, salas e identidades descartáveis. Usar nomes fictícios e áudio sintético nas regressões automatizadas. Conferir que o destino da execução é o ambiente de teste antes de desligar, reiniciar ou simular falhas.
3. Forçar relógio e versões controladas quando o alvo for lease, ordenação ou validade. Simular reentrega, atraso e perda de ACK com barreiras verificáveis. Usar espera com limite e condição observável nos testes de rede.
4. Substituir modelos pesados por saídas fixas e verificáveis nos testes de regra. Repetir as validações de latência, reconhecimento e fidelidade em CPU/GPU e aparelhos previstos no ensaio.
5. Executar casos de papel e sala usando identidades de teste. Verificar o efeito e a origem da mensagem, além dos códigos de sucesso ou recusa.
6. Preservar privacidade nas evidências. Usar IDs de correlação, resultados e amostras sintéticas. Guardar credenciais, chaves privadas, áudio de pessoas e dados operacionais fora dos relatórios versionados.

## Critério de qualidade do ticket

- A ficha descreve o teste de cada comportamento relevante, o nível e a fronteira usada, o resultado esperado e o comando reproduzível assim que houver implementação.
- Executar Q0 no início e depois da última alteração, inclusive em trabalho documental. Para concluir um ticket de software, rodar também as verificações TA, a suíte do módulo e os testes de integração afetados. Falhas observadas ficam ligadas ao ticket e à evidência correspondente. [Checklist de encerramento](protocolo-de-execucao.md#checklist-de-encerramento)
- Registrar revisão, comando, ambiente de teste, fixture, total de casos, resultado e localização do relatório. Resultados de benchmark incluem quantidade de amostras, percentis e condições do ambiente. O registro aceita aprovado, reprovado ou pendente com impacto explicado.
- A execução automatizada pode coletar evidências do aceite físico, como estados e métricas. Instalação e operação nos quatro celulares, teste com WAN desligada e conferência da ata usam confirmação no ambiente representativo.

## Catálogo de verificações

Cada TA corresponde ao bloco de qualidade de um ticket. A [matriz de rastreabilidade](tickets/README.md#rastreabilidade-inicial) liga requisitos aos tickets e aos cenários AC. Os níveis abaixo indicam onde automatizar cada verificação.

| Controle | Ticket | Níveis | Casos que precisam constar na suíte |
| --- | --- | --- | --- |
| TA01 | TF-01 | Q0, Q3 | Estrutura e contratos íntegros e prova inicial de dois serviços TLS simulados na bancada. A prova representativa da LAN sem internet está em TA15. |
| TA02 | TF-02 | Q1, Q3 | Migrações em banco vazio, gravação idempotente e recuperação depois de commit com evento pendente. |
| TA03 | TF-03 | Q3 | TLS com identidades de teste, isolamento por dispositivo/sala, confirms e reentrega. |
| TA04 | TF-04 | Q2, Q4 | Campos obrigatórios, Nome composto, persistência do perfil e chave mantida no Keystore. |
| TA05 | TF-05 | Q2, Q3, Q4 | Código de uso único e vencimento, credencial individual, ingresso AMQPS/mTLS e permissão resultante. |
| TA06 | TF-06 | Q1, Q3 | Transições válidas, papel, versão, lease, exclusão mútua e corridas de transferência. |
| TA07 | TF-07 | Q2, Q4 | Cancelamento local, confirmações por papel, captura pronta antes do ACK e atualização após reconexão. |
| TA08 | TF-08 | Q1, Q3 | Sequência, offset, final curto, deduplicação, dado fora do corte e lacuna explícita. |
| TA09 | TF-09 | Q1, Q3, Q5 | Revisões de parcial, segmentos finais duráveis, backlog e latência até o APK. |
| TA10 | TF-10 | Q1, Q2, Q3, Q5 | Nome inteiro e sobrenome, falsos alvos, ambiguidade privada e confirmação ligada ao turno. |
| TA11 | TF-11 | Q1, Q2, Q3, Q5 | VAD/RMS passivos, silêncio persistente e validade temporal, sem PCM passivo ou evidência de ata. |
| TA12 | TF-12 | Q1, Q3 | Barreira de dreno, reconciliação, snapshot, PDF rastreável e recuperação de falha de geração. |
| TA13 | TF-13 | Q1, Q3 | Histórico após reinício, versões por papel, descarte e restauração, consistência entre banco e arquivo. |
| TA14 | TF-14 | Q3, Q4, Q5 | Falhas e concorrência, reconciliação, trechos de log, p95 e capacidade com configuração registrada. |
| TA15 | TF-15 | Q0, Q3, Q4, Q5 | Execução repetível do aceite offline, relatórios por cenário e consistência entre versão e documentação. |
| TA16 | TF-16 | Q0, Q3 | Formalização da decisão local de configuração. Após aprovação do desenho, testes de conexão válida, erro de TLS e diagnóstico para o operador. |

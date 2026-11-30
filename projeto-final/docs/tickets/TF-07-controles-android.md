# TF-07 · Implementar controles de fala e serviço de microfone no APK

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | mobile e processamento |
| Depende de | [TF-04](TF-04-perfil-android.md), [TF-06](TF-06-controle-de-turno.md) |
| Rastreabilidade | RF02, RF03, RF07, RF09, RF10, RF11, RF18, RF21, RNF02, RNF06, RNF12, RNF15 |
| Cenários de aceite | AC02, AC03, AC09 |

## Motivação

Os papéis de coordenação e fala precisam virar ações visíveis com prevenção de toque acidental e confirmação de prontidão real.

## Entrega

- Implementar estados visíveis e ações por papel. Usar painel rolável para escolher e confirmar um destino. Fechar e “Ninguém / voltar” ficam no estado local da interface.
- Implementar avisos de confirmação de fim da própria fala e de finalização. Exibir encerramento individual ao participante titular e finalização ao coordenador.
- Conectar foreground service de microfone e AudioRecord. Vincular ativação, pausa, revogação e indicadores ao turno. Emitir ACK_ACTIVE após captura pronta e ACK_REVOKED após parar a captura ativa.
- Recuperar snapshot após interrupção, invalidar seletor antigo e verificar comportamento em tela bloqueada, chamada e perda de permissão.

## Critérios de conclusão

- Com dois APKs e orquestrador, coordenador e titular conseguem encaminhar a fala e a ação cancelada preserva o turno. O serviço mostra prontidão somente com a captura e o token válidos.
- O APK indica modos de microfone, enfrenta interrupção sem restaurar token anterior e distingue as confirmações de fala e reunião.

## Testes automatizados · TA07

- **Níveis.** Q2 e Q4. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Testar estados da tela com serviço de microfone controlado e observar comandos publicados. Na instrumentação, abrir e cancelar o seletor, confirmar destino, simular interrupção e reaplicar snapshot.
- **O que conferir.** Cancelamento produz zero comandos. Fluxos de encerramento respeitam papel. ACK_ACTIVE exige captura pronta e token vigente. A interface invalida ações de uma concessão antiga.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Execução sobre `3108936`, com Gradle 9.2.1, SDK 36 e dois AVDs Android 15/API 35. O Codex implementou os controles Compose, a sessão AMQPS e o serviço de microfone em primeiro plano.

| Controle | Resultado |
| --- | --- |
| Requisitos exercitados | A interface e a captação aplicam RF02, RF03, RF07, RF09–RF11, RF18 e RF21. TA07 prepara AC02, AC03 e AC09. |
| TA07 · Q2 | Build offline e testes JVM passaram. O teste de lease recusou sessão incorreta, prazo vencido e versão antiga. Permitiu uma nova versão válida na devolução rápida, preservando a referência temporal original. |
| TA07 · Q4 interface | Dois testes Compose passaram junto com a regressão de perfil. Verificaram cancelamento sem publicação, confirmação manual para destino e finalização, seletor invalidado por versão e encerramento exclusivo do participante titular. |
| TA07 · Q4 captação | Os dois APKs usaram o AudioRecord na transferência e na devolução. Bloqueio de tela encerrou a captação sem restaurar o turno no desbloqueio. Dois testes focados confirmaram disarm após mudança para modo de comunicação e indisponibilidade após revogar a permissão pelo ADB. |

A publicação de PCM segue no TF-08 e a telemetria passiva no TF-11. O comportamento nos aparelhos físicos integra o TF-15. [Teste dos controles](../../mobile/app/src/androidTest/java/br/ufg/towerai/MeetingControlsTest.kt) · [Teste do microfone](../../mobile/app/src/androidTest/java/br/ufg/towerai/MicrophoneServiceTest.kt) · [Índice de tickets](README.md)

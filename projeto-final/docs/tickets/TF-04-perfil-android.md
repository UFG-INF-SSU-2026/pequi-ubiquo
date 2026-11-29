# TF-04 · Criar o APK base e o perfil nominal

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | mobile |
| Depende de | [TF-01](TF-01-fundacao.md) |
| Rastreabilidade | RF18, RF19, RNF02, RNF15 |
| Cenários de aceite | AC01 |

## Motivação

Coordenador e participantes precisam de um perfil válido e de uma identidade de dispositivo antes do pareamento ou do ingresso.

## Entrega

- Criar a estrutura Kotlin/Compose e a navegação inicial. Avaliar reaproveitamento da base Android do Marco 4 e registrar comandos de compilação.
- Implementar Nome e Sobrenome como campos obrigatórios distintos. Preservar prenome composto, vários sobrenomes e grafia de exibição. Salvar o perfil local e bloquear ações enquanto estiver incompleto.
- Preparar a geração da chave no Android Keystore, a integração de permissão de microfone e a apresentação da ciência de captura. Conectar os contratos de rede no TF-05.

## Critérios de conclusão

- APK compila e instala em aparelho ou emulador compatível. Campos em branco ou somente espaços impedem seguir. Um perfil com Nome Maria Eduarda e Sobrenome Oliveira Costa persiste e é exibido corretamente após reiniciar.
- Chave privada fica no Keystore. Há evidência de compilação e de um teste da regra do perfil e da transição de primeira abertura.

## Testes automatizados · TA04

- **Níveis.** Q2 e Q4. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Validar em JVM Nome e Sobrenome vazios, espaços e composição do nome de exibição. Na instrumentação, preencher Maria Eduarda e Oliveira Costa, reiniciar o APK e verificar persistência e referência à chave no Keystore.
- **O que conferir.** Perfil inválido bloqueia as ações. Perfil composto e chave do dispositivo continuam válidos após a reabertura do aplicativo.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Execução em 29/11/2026 sobre `692da44`, na bancada Windows x64. O Codex reaproveitou a estrutura de compilação do Marco 4 e implementou o perfil, a identidade e a primeira navegação do novo APK. O aplicativo tem ID próprio e suporta Android 10 ou superior.

| Controle | Resultado |
| --- | --- |
| Rastreabilidade | RF18, RF19, RNF02 e RNF15 pela primeira abertura, perfil, ciência e identidade. TA04 prepara AC01. |
| Q0 de início | Passou com TF-01 concluído. |
| TA04 · Q2 | Build offline de `assembleDebug`, `testDebugUnitTest` e `assembleDebugAndroidTest` passou com JDK 21, Gradle 9.2.1 e SDK 36. Dois testes JVM cobriram campos inválidos e preservação do nome composto. |
| TA04 · Q4 | Ambos os APKs instalaram em Android 15/API 35 x86-64 emulado. `ProfileFlowTest` passou em 4,428 s. Confirmou ação bloqueada sem os dois campos, exibição de Maria Eduarda Oliveira Costa após reabrir e assinatura com a mesma chave privada não exportável. |

[Compilação do módulo](../../mobile/README.md) · [Teste instrumentado](../../mobile/app/src/androidTest/java/br/ufg/towerai/ProfileFlowTest.kt) · [Índice de tickets](README.md)

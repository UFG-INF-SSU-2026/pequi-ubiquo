# TF-04 · Criar o APK base e o perfil nominal

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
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

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

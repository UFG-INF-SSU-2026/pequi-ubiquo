# Mobile Android

APK nativo em Kotlin e Jetpack Compose para Android 10 ou superior, com ID `br.ufg.towerai.finalapp`. O perfil local conserva Nome e Sobrenome separados. A primeira abertura exige os dois campos e prepara uma chave P-256 que fica no Android Keystore. A ciência de captação antecede a entrada na sala e a permissão de microfone é solicitada por ação na tela.

O APK age conforme o estado oficial e confirma atuação após o microfone estar pronto para o token vigente. No modo passivo, calcula RMS/VAD no aparelho e envia apenas os indicadores. Na ambiguidade, recebe candidatos em sua fila de controle somente se originou o pedido como titular.

Trilha inicial [perfil Android](../docs/tickets/TF-04-perfil-android.md), [ingresso integrado](../docs/tickets/TF-05-ingresso-certificado.md), [controles e microfone](../docs/tickets/TF-07-controles-android.md), [captura e transporte](../docs/tickets/TF-08-audio-duravel.md).

## Compilação e testes

A estrutura reutiliza as versões e o Gradle Wrapper do Marco 4. Prepare JDK 17 ou superior, SDK Platform 36, Build Tools 36.0.0 e Platform-Tools. Indique a pasta do SDK com `ANDROID_HOME` ou `local.properties`. O arquivo local fica fora do Git.

```powershell
.\gradlew.bat :app:assembleDebug :app:testDebugUnitTest :app:assembleDebugAndroidTest
.\gradlew.bat :app:connectedDebugAndroidTest
```

Em Linux ou macOS, use `bash gradlew` com as mesmas tarefas. O teste instrumentado usa dados fictícios e verifica bloqueio inicial, nome composto, reabertura e assinatura com a mesma chave não exportável.

## Conectar à sala

Importe o certificado público da CA de confiança e informe a origem HTTPS do computador de processamento, incluindo a porta. O coordenador seleciona **Coordenação**, informa o código presencial e cria a sala. O participante informa o ID e a chave recebidos do coordenador. Depois de obter a credencial, use **Conectar ao RabbitMQ**. O APK verifica o SAN do host de cada serviço, assina o CSR no Keystore e usa o certificado de sessão em AMQPS com SASL EXTERNAL. O endereço AMQPS vem da resposta HTTPS autenticada.

Ao configurar a bancada, use os procedimentos dos dois hosts e verifique primeiro com dados de teste. [Processamento](../processamento/README.md) · [RabbitMQ](../broker/README.md)

## Controle da reunião

Depois de conectar ao broker, conceda a permissão e toque em **Habilitar microfone da sala** com o APK visível. O serviço Android exibe uma notificação. O coordenador inicia, pausa, retoma e finaliza a reunião. O titular vigente pode passar a palavra pelo seletor. O participante titular pode confirmar **Encerrar minha fala**, devolvendo ao coordenador elegível. O painel atualiza a vez de falar quando o orquestrador recebe a confirmação de captura pronta.

O serviço conclui a parada da captura antes de confirmar a revogação. Tela bloqueada, perda de permissão, desconexão e expiração do lease invalidam a captura. O retorno usa sincronização da sala e uma nova concessão. [Controle da sala](../docs/tickets/TF-06-controle-de-turno.md) · [Controles Android](../docs/tickets/TF-07-controles-android.md)

O APK publica PCM mono de 16 kHz e 16 bits em frames de 500 ms e sela o trecho final antes de reportar a última sequência produzida. Conserva até 32 frames pendentes em memória enquanto o app mantém a sala aberta. O recibo de admissão do PostgreSQL libera o frame do buffer. Após reconectar, o APK solicita o estado e retransmite os intervalos autorizados pelo corte, com a identidade da sessão de captura original. A telemetria passiva segue no TF-11. [Áudio durável](../docs/tickets/TF-08-audio-duravel.md)

O painel de transcrição exibe o nome do orador, a hipótese mais recente e os segmentos finais. Ao reconectar, o APK consulta os finais em páginas privadas e une o histórico aos eventos ao vivo por turno e segmento. [Transcrição incremental](../docs/tickets/TF-09-transcricao-incremental.md)

O titular pode dizer “Tower, passe a palavra para Maria Eduarda Costa” e fazer uma pausa curta para a transcrição consolidar a fala. Use o campo **Nome** inteiro e pelo menos um **Sobrenome**. O próprio titular recebe no APK as orientações ou as escolhas de um nome ambíguo. “Tower, encerrar minha fala” abre uma confirmação para o titular participante. “Tower, encerre a reunião” abre a confirmação de encerramento para o coordenador titular. [Comandos de voz](../docs/tickets/TF-10-intencao-e-nomes.md)

Em reunião ativa, um aparelho com microfone habilitado pode mostrar **Sensoriamento passivo**. O coordenador vê o estado da captação e decide se intervém quando o cartão indica uma possível falha. [Monitoramento de captação](../docs/tickets/TF-11-sensoriamento-passivo.md)

Após **Finalizar a reunião**, o APK acompanha o dreno e a geração da ata. Se houver perda irrecuperável, o coordenador revisa os intervalos na tela e pode confirmar uma ata parcial. Se a geração falhar, ele pode iniciar nova tentativa. Quando a ata está pronta, o APK informa a conclusão. O PDF é salvo pelo aplicativo do computador de processamento. [Dreno e ata](../docs/tickets/TF-12-dreno-e-ata.md)

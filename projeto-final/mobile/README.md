# Mobile Android

APK nativo em Kotlin e Jetpack Compose para Android 10 ou superior, com ID `br.ufg.towerai.finalapp`. O fluxo v3 começa com **Criar** e **Conectar**, sem cadastro nominal. Uma chave P-256 no Android Keystore identifica tecnicamente o aparelho. A ciência de captação é registrada na primeira utilização aplicável e a permissão de microfone é solicitada nos fluxos de criação e ingresso.

O APK informa a qualidade da captação enquanto disponível. O processador escolhe a fonte e autoriza o envio de PCM por um aparelho de cada vez. Os sensores passivos enviam somente as medições locais. [Arquitetura v3](../docs/rede-sensores-v3.md)

Trilha inicial [perfil Android](../docs/tickets/TF-04-perfil-android.md), [ingresso integrado](../docs/tickets/TF-05-ingresso-certificado.md), [controles e microfone](../docs/tickets/TF-07-controles-android.md), [captura e transporte](../docs/tickets/TF-08-audio-duravel.md).

## Compilação e testes

A estrutura reutiliza as versões e o Gradle Wrapper do Marco 4. Prepare JDK 17 ou superior, SDK Platform 36, Build Tools 36.0.0 e Platform-Tools. Indique a pasta do SDK com `ANDROID_HOME` ou `local.properties`. O arquivo local fica fora do Git.

```powershell
.\gradlew.bat :app:assembleDebug :app:testDebugUnitTest :app:assembleDebugAndroidTest
.\gradlew.bat :app:connectedDebugAndroidTest
```

Em Linux ou macOS, use `bash gradlew` com as mesmas tarefas. O teste instrumentado verifica as duas ações iniciais, a persistência da ciência e a chave de aparelho não exportável.

## Conectar à sala

Importe o certificado público da CA de confiança e informe a origem HTTPS do processamento, incluindo a porta. No celular responsável, toque em **Criar**, informe o código de pareamento mostrado pelo computador e crie a sala. Nos demais aparelhos, toque em **Conectar** e informe o código de seis dígitos mostrado pelo criador. A conexão AMQPS ocorre em segundo plano após o ingresso HTTPS. O aplicativo confirma a conexão ou orienta uma nova tentativa.

Ao configurar a bancada, use os procedimentos dos dois hosts e verifique primeiro com dados de teste. [Processamento](../processamento/README.md) · [RabbitMQ](../broker/README.md)

## Controle da reunião

Conceda a permissão de microfone ao preparar o ingresso. O serviço Android se habilita ao abrir a sala e exibe uma notificação. O celular criador inicia, pausa, retoma e finaliza manualmente. A duração opcional configurada na criação permite encerrar por tempo de reunião ativa. O painel mostra se o próprio aparelho está enviando áudio. A fala é transcrita como conteúdo da reunião.

O serviço conclui a parada da captura antes de confirmar a revogação. Tela bloqueada, perda de permissão, desconexão e expiração do lease invalidam a captura. O retorno usa sincronização da sala e uma nova concessão. [Controle da sala](../docs/tickets/TF-06-controle-de-turno.md) · [Controles Android](../docs/tickets/TF-07-controles-android.md)

O APK publica PCM mono de 16 kHz e 16 bits em frames de 500 ms e sela o trecho final antes de reportar a última sequência produzida. Conserva até 32 frames pendentes em memória enquanto o app mantém a sala aberta. O recibo de admissão do PostgreSQL libera o frame do buffer. Após reconectar, o APK solicita o estado e retransmite os intervalos autorizados pelo corte, com a identidade da sessão de captura original. A telemetria passiva segue no TF-11. [Áudio durável](../docs/tickets/TF-08-audio-duravel.md)

O painel de transcrição exibe o nome do orador, a hipótese mais recente e os segmentos finais. Ao reconectar, o APK consulta os finais em páginas privadas e une o histórico aos eventos ao vivo por turno e segmento. [Transcrição incremental](../docs/tickets/TF-09-transcricao-incremental.md)

O titular pode dizer “Tower, passe a palavra para Maria Eduarda Costa” e fazer uma pausa curta para a transcrição consolidar a fala. Use o campo **Nome** inteiro e pelo menos um **Sobrenome**. O próprio titular recebe no APK as orientações ou as escolhas de um nome ambíguo. “Tower, encerrar minha fala” abre uma confirmação para o titular participante. “Tower, encerre a reunião” abre a confirmação de encerramento para o coordenador titular. [Comandos de voz](../docs/tickets/TF-10-intencao-e-nomes.md)

Em reunião ativa, um aparelho com microfone habilitado pode mostrar **Sensoriamento passivo**. O coordenador vê o estado da captação e decide se intervém quando o cartão indica uma possível falha. [Monitoramento de captação](../docs/tickets/TF-11-sensoriamento-passivo.md)

Após **Finalizar a reunião**, o APK acompanha o dreno e a geração da ata. Se houver perda irrecuperável, o coordenador revisa os intervalos na tela e pode confirmar uma ata parcial. Se a geração falhar, ele pode iniciar nova tentativa. Quando a ata está pronta, o APK informa a conclusão. O PDF é salvo pelo aplicativo do computador de processamento. [Dreno e ata](../docs/tickets/TF-12-dreno-e-ata.md)

# Mobile Android

APK nativo em Kotlin e Jetpack Compose para Android 10 ou superior, com ID `br.ufg.towerai.finalapp`. O fluxo v3 começa com **Criar** e **Conectar**, sem cadastro nominal. Uma chave P-256 no Android Keystore identifica tecnicamente o aparelho. A ciência de captação é registrada na primeira utilização aplicável e a permissão de microfone é solicitada nos fluxos de criação e ingresso.

Na Beta 1.0, a tela indica se o microfone local está captando. Os aparelhos habilitados enviam PCM simultaneamente e a transcrição é gerada após o encerramento. [Captura multicanal](../docs/transcricao-multicanal.md) · [Arquitetura da Beta](../docs/rede-sensores-v3.md)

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

Conceda a permissão de microfone ao preparar o ingresso. O serviço Android se habilita ao abrir a sala e exibe uma notificação. O celular criador inicia, pausa, retoma e finaliza manualmente. A duração opcional configurada na criação permite encerrar por tempo de reunião ativa. A fala transcrita alimenta a ata, consultada depois no catálogo web.

O serviço conclui a parada da captura antes de confirmar a revogação. Tela bloqueada, perda de permissão, desconexão e expiração do lease invalidam a captura. O retorno usa sincronização da sala e uma nova concessão. [Controle da sala](../docs/tickets/TF-06-controle-de-turno.md) · [Controles Android](../docs/tickets/TF-07-controles-android.md)

O APK publica PCM mono de 16 kHz e 16 bits em blocos anunciados pela sala, de 6 s por padrão. O fluxo conserva em memória os blocos pendentes e envia o marcador final no encerramento da captura. O recibo de admissão durável libera o bloco do buffer. Após reconectar, o APK sincroniza a sala e retransmite blocos pendentes enquanto o período ainda aceita áudio. [Áudio durável](../docs/tickets/TF-08-audio-duravel.md) · [Contrato do PCM multicanal](../docs/contratos-rede-sensores/audio-frame-multicanal-v4.json)

Após **Finalizar a reunião**, o APK acompanha o dreno e a geração da ata. Se houver perda irrecuperável, o criador revisa os intervalos na tela e pode confirmar uma ata parcial. Se a geração falhar, ele pode iniciar nova tentativa. Quando a ata está pronta, o APK informa a conclusão. O catálogo web oferece visualização e download do PDF. [Dreno e ata](../docs/tickets/TF-12-dreno-e-ata.md)

Os fluxos anteriores de transcrição ao vivo, comandos de voz e aviso de sensoriamento passivo estão registrados no [TF-09](../docs/tickets/TF-09-transcricao-incremental.md), [TF-10](../docs/tickets/TF-10-intencao-e-nomes.md) e [TF-11](../docs/tickets/TF-11-sensoriamento-passivo.md).

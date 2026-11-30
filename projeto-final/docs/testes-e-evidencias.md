# Testes, evidências e aceite

O histórico abaixo sustenta decisões de reuso e aponta riscos. O aceite do Tower AI v2.3 será executado após a implementação, na LAN e nos equipamentos do grupo.

O plano de automação especifica o que cada ticket deve testar, como reproduzir e como registrar o resultado. [Testes automatizados](testes-automatizados.md)

## Resultados já observados

| Evidência | Resultado | Alcance |
| --- | --- | --- |
| Marco 4, revisão 3164501 | Suíte Python reexecutada na preparação do projeto final com 20 testes aprovados em 9,442 s. Comando a partir de marco-4/servidor exibido abaixo. | Abrange a API HTTPS, fluxos, autorização, persistência e PDF do Marco 4. [Verificação](../../marco-4/docs/verificacao.md) · [Log original](../../marco-4/docs/evidencias/testes-servidor-4.1.4.txt) |
| Android 4.0.1 do Marco 4 | Histórico registra três testes JVM e dois instrumentados, com instalação e interação em Android emulado. | Evidência registrada no marco. [Execução Android](../../marco-4/docs/evidencias/android.txt) |
| Pipeline local do Marco 4 | Ensaio padrão com 17 s de fala sintética, Whisper Turbo em CUDA e Qwen2.5-7B em CPU. Registrou uma decisão e duas ações e recuperou a reunião após reinício. Tempo de 29,86 s para o fluxo completo. | Pauta curta e sintética nas fronteiras do Marco 4. [Resultado](../../marco-4/docs/evidencias/ensaio-padrao.json) |
| Sondagem do Whisper Turbo | Fala sintética pt-BR de 16,226 s. RTX 5060 Ti, faster-whisper 1.2.1, CTranslate2 4.9.0 e FP16. Preparação do modelo em 4,161 s e primeira decodificação do áudio completo em 9,992 s. As medições com o modelo aquecido estão descritas abaixo. | Inferência isolada na estação de trabalho. Latência até a parcial no APK depende também de captura, janela, rede e aplicação. [DEARS, § 14.4](dears/DEARS-v2.3.md#144-evidências-disponíveis) |
| Comando nominal sintético | Em três frases dirigidas a Maria Costa, Maria Lima e Maria, as duas primeiras perderam ou trocaram o sobrenome no prefixo de 3 s. Os sobrenomes esperados apareceram a partir de 4 s nessas amostras. A ativação foi transcrita como “Tower”, “Tauer” e “Trauer”. | Justifica avaliar trecho completo e estável e medir falso alvo com as vozes do grupo. [DEARS, § 14.4](dears/DEARS-v2.3.md#144-evidências-disponíveis) |

```powershell
# Em marco-4/servidor, com a .venv do Marco 4 e HTTPS de loopback disponível
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

### Método da sondagem do Whisper Turbo

A sondagem usou o checkpoint local do Marco 4. A fala de teste foi sintetizada com uma voz pt-BR e normalizada para PCM mono a 16 kHz. Cada medição consumiu todos os segmentos retornados pelo modelo, com `language=pt`, `beam_size=3`, `vad_filter=True` e `condition_on_previous_text=False`. [Script de síntese](../../marco-4/servidor/tests/voz-de-teste.ps1) · [Normalização em `ensaio.load_pcm`](../../marco-4/servidor/ensaio.py)

| Janela | Medições | Posições iniciais distintas | Mediana | Máximo |
| --- | --- | --- | --- | --- |
| 2 s | 6 | 1 | 185 ms | 197 ms |
| 6 s | 18 | 3 | 217 ms | 239 ms |
| 12 s | 18 | 3 | 283 ms | 348 ms |

Todas as janelas retornaram texto e reutilizaram a mesma gravação. A sondagem de comandos usou prefixos de 2 a 6 s, conforme a duração da frase, com silêncio ao final das amostras. A taxa de erro de palavras e o p95 de latência até o APK ficam para testes com amostras e equipamentos representativos.

### Checagem inicial do acervo local

Na etapa de importação, `python -B projeto-final/docs/verificar_acervo.py` passou na raiz do repositório. A checagem confirmou os links e a cobertura dos 37 requisitos, 15 tickets, 11 cenários de aceite, 15 controles de qualidade, 11 diagramas e dois contratos. Em amostras alteradas em memória, também detectou um link inexistente e um ticket sem a seção de testes exigida.

### Checagem do protocolo de execução

Na preparação do protocolo, Q0 passou antes e depois da alteração, executado na raiz Git do Pequi Ubíquo. A versão revisada também confere o encaminhamento entre os dois arquivos AGENTS.md e os checklists de início, construção e encerramento. Amostras em memória confirmaram a detecção da falta de encaminhamento, de checklist de construção e da indicação de Q0 no encerramento. O Codex auxiliou na revisão dos documentos, na preparação do protocolo e na execução dessas verificações. [Protocolo](protocolo-de-execucao.md)

### Verificação do TF-01

Q0 passou no início e no encerramento. A verificação estática de ambiente passou. Os quatro testes TA01 passaram em 0,608 s na bancada autorizada, com dois simuladores TLS em endereços de loopback diferentes e recusa do certificado do broker quando sua CA estava ausente. O responsável deixou a prova na LAN da sala com a WAN desligada para o TF-15. [Condições e comandos](ambiente-e-contratos.md) · [Registro do TF-01](tickets/TF-01-fundacao.md)

### Verificação do TF-02 e do TF-03

Em 29/11/2026, na bancada Windows x64 com Docker Engine 29.8.2 no Docker Desktop, os dois serviços rodaram em contêineres Linux x86-64 descartáveis. O Q0 passou no início, e os quatro testes de regressão TA01 passaram no ambiente virtual do Marco 4.

| Evidência | Resultado |
| --- | --- |
| TA02 | Seis testes passaram em 3,521 s. A suíte confirmou perfil composto, integridade de sala e turno, gravação idempotente, rollback e retomada da outbox após reinício do PostgreSQL. O dump de um banco descartável foi restaurado em outro banco e preservou perfil e turno. [Registro TF-02](tickets/TF-02-postgresql.md) |
| TA03 | Um cenário de integração passou em 25,689 s. Cliente e broker em rede Docker interna confirmaram mTLS, ACL por dispositivo e sala, confirm de publicação e ACK manual após reentrega com reinício do RabbitMQ. A prova na LAN física da sala segue no TF-15. [Registro TF-03](tickets/TF-03-broker.md) |

As imagens verificadas na bancada foram `postgres:18.7` (`sha256:64c8b0d31e4ab6ea665e8426ea406a94bf52de3c05b3a4a8bf713704eefa9328`) e `rabbitmq:4.4.1` (`sha256:aa82e78ca0dfa59f4eeb9e8086ac7b5c8e0b31a7bb978d948c6d32756802fb27`). Os comandos de preparação e execução estão nos módulos. [Processamento](../processamento/README.md) · [Broker](../broker/README.md)

### Verificação do TF-04 e do TF-05

Em 29/11/2026, Q0 passou antes e depois das mudanças. A regressão da fundação passou com quatro testes, e TA03 repetiu aprovação de mTLS, ACL e reentrega em rede Docker interna. Os testes de persistência do TA02 passaram na suíte de processamento.

| Evidência | Resultado |
| --- | --- |
| TA04 | Build offline com Gradle 9.2.1, AGP 9.0.1, JDK 21.0.13 e SDK 36. Dois testes JVM e um teste instrumentado passaram. O APK e o APK de teste foram instalados em Android 15/API 35 x86-64 emulado. [Registro do perfil](tickets/TF-04-perfil-android.md) |
| TA05 | Sete testes de ingresso passaram dentro de uma suíte de 13 testes do processamento, em 27,054 s. A primeira prova Android demonstrou o coordenador no emulador. O aceite com dois emuladores foi executado na continuação abaixo. [Registro do ingresso](tickets/TF-05-ingresso-certificado.md) |

O APK debug validado tem SHA-256 `0B7D47D5260E96749C023596EA82D8DC8F264B5170D4FEF514C1E552BAFA315B`. Os comandos do ensaio estão nos módulos. [APK e instrumentação](../mobile/README.md) · [Integração com Docker e ADB](../processamento/README.md)

### Aceite em dois emuladores e controle da fala

Sessão de 29/11/2026 sobre `3108936`, com dois AVDs Android 15, serviços locais, PostgreSQL 18.7 e RabbitMQ 4.4.1. As tarefas `assembleDebug`, `testDebugUnitTest` e `assembleDebugAndroidTest` passaram no Gradle offline. A suíte do processamento rodou com `python -B -m unittest discover -s tests -v` e `TOWER_ANDROID_TEST_SERIAL` e `TOWER_ANDROID_TEST_PEER` apontando para emuladores diferentes.

| Evidência | Resultado |
| --- | --- |
| TA05 | Dois APKs conectaram ao mesmo vhost por TLS e SASL EXTERNAL com credenciais distintas. Vencimento, reuso e concorrência pelo código, CA inválida e revogação passaram. O TF-05 fechou com o aceite em simulação autorizado pelo responsável. [TF-05](tickets/TF-05-ingresso-certificado.md) |
| TA06 | Cinco testes de domínio e persistência passaram. Na integração, a autoridade recebeu ACKs, transferiu e devolveu a palavra, e encerrou a concessão antes de atingir o estado FINALIZING. [TF-06](tickets/TF-06-controle-de-turno.md) |
| TA07 | Dois testes Compose, o teste JVM do lease e o fluxo com AudioRecord nos dois AVDs passaram. Bloqueio de tela revogou a fala sem concedê-la outra vez ao desbloquear. Os testes focados de permissão revogada e de mudança para modo de comunicação passaram em 2,278 s e 1,886 s. [TF-07](tickets/TF-07-controles-android.md) |

A suíte do processamento passou com 19 testes em 48,974 s. Também passaram quatro testes TA01, um ensaio TA03 e a regressão instrumentada do perfil. A saída WAN desligada e os quatro aparelhos na LAN física integram o TF-15.

### Verificação do TF-08

Em 29/11/2026, o fluxo em dois Androids 15/API 35 entregou PCM de quatro turnos ao consumidor de teste da fila `q.audio.chunks`, com bytes e SHA-256 iguais aos do PostgreSQL. Um APK reconectou durante a reunião, recuperou o frame final do turno interrompido e só retomou a captura após uma nova concessão. A regressão também confirmou a parada por bloqueio da tela, a devolução ao coordenador e a transição para finalização.

| Execução | Resultado |
| --- | --- |
| Processamento com os dois AVDs, PostgreSQL 18.7 e RabbitMQ 4.4.1 | 21 testes passaram em 63,115 s, incluindo corte, duplicata, frame divergente, lacuna irrecuperável e retomada da outbox após uma falha de publicação. |
| Build offline e testes JVM | APK e instrumentação compilados. Os cinco testes JVM passaram. |
| Instrumentação Android | Cinco testes passaram em 9,101 s para perfil, controles e microfone. |
| Regressões de fundação e broker | Os quatro testes TA01 e o cenário mTLS e reentrega do TA03 passaram. |
| Q0 e diff | Verificação do acervo na raiz Git no início e no fechamento e checagem de whitespace do diff. |

Na bancada, o SDK local estava em `projeto-final/dados/android-toolchain/sdk` e o JDK era a versão 21. O APK de depuração e a instrumentação foram instalados nos dois AVDs com `adb install -r`. Os comandos abaixo usam `adb` e Python no PATH e o Docker Desktop ativo.

```powershell
# Da raiz Git
python -B projeto-final/docs/verificar_acervo.py
git -c core.safecrlf=false diff --check
& 'marco-4/servidor/.venv/Scripts/python.exe' -B -m unittest discover -s projeto-final/docs -p test_fundacao.py -v

# Em projeto-final/mobile
.\gradlew.bat --offline :app:assembleDebug :app:testDebugUnitTest :app:assembleDebugAndroidTest
adb -s emulator-5564 shell am instrument -w -e class br.ufg.towerai.MicrophoneServiceTest,br.ufg.towerai.MeetingControlsTest,br.ufg.towerai.ProfileFlowTest br.ufg.towerai.finalapp.test/androidx.test.runner.AndroidJUnitRunner

# Em projeto-final/processamento
$env:TOWER_ANDROID_TEST_SERIAL = 'emulator-5564'
$env:TOWER_ANDROID_TEST_PEER = 'emulator-5566'
$env:TOWER_ADB = (Get-Command adb).Source
& '../dados/venv/Scripts/python.exe' -B -m unittest discover -s tests -v

# Em projeto-final/broker
$env:TOWER_OPENSSL = 'C:/Program Files/Git/usr/bin/openssl.exe'
python -B -m unittest discover -s tests -v
```

O aceite AC05 inclui transcrição, que segue no TF-09. A verificação em LAN física sem internet segue no TF-15. [Registro do TF-08](tickets/TF-08-audio-duravel.md)

### Reprodução do ensaio do TF-09

O ensaio TA09 usa a fala sintética em português brasileiro criada pelo roteiro do Marco 4. A referência textual fica no executor. O ensaio detecta a primeira amostra acima do limiar de início, fornece o restante do áudio em tempo real pela fila de ingresso e usa certificados e o PostgreSQL da bancada. Um APK ingressa na sala, desenha a transcrição e reconecta para verificar o histórico final. A aferição da diferença dos relógios usa sete consultas ADB. O relatório registra a menor ida e volta e a estimativa de erro correspondente. [Síntese de teste](../../marco-4/servidor/tests/voz-de-teste.ps1) · [Métricas e referência pt-BR](../processamento/tests/ta09_metrics.py)

Use o SDK local para gerar e instalar o APK e o APK de instrumentação. Inicie dois AVDs Android 15 para rodar a regressão do TF-08 junto com o TF-09. Prepare uma instalação com `requirements.txt`, `requirements-amqp.txt` e `requirements-stt.txt` e as bibliotecas de GPU. O modelo já deve estar no disco da bancada. Os comandos seguintes usam Docker Desktop e ADB de loopback.

```powershell
# Da raiz Git, quando precisar gerar o WAV local
$wav = Join-Path (Resolve-Path 'projeto-final/dados').Path 'ta09-pt.wav'
powershell.exe -NoProfile -File marco-4/servidor/tests/voz-de-teste.ps1 -Saida $wav

# Em projeto-final/mobile, com ANDROID_HOME e JAVA_HOME configurados
.\gradlew.bat --offline :app:assembleDebug :app:testDebugUnitTest :app:assembleDebugAndroidTest

# Em projeto-final/processamento, após instalar os APKs nos emuladores
$env:HF_HUB_OFFLINE = '1'
$env:TOWER_ANDROID_TEST_SERIAL = 'emulator-5564'
$env:TOWER_ANDROID_TEST_PEER = 'emulator-5566'
$env:TOWER_ADB = (Get-Command adb).Source
$env:TOWER_STT_DEVICE = 'cuda'
$env:TOWER_STT_MODEL_PATH = '<diretório local do checkpoint convertido>'
$env:TOWER_STT_WAV = $wav
$env:TOWER_STT_REPORT = Join-Path (Resolve-Path '../dados').Path 'ta09-resultados.json'
& '../dados/venv/Scripts/python.exe' -B -m unittest discover -s tests -v
```

A primeira parcial mede o intervalo até o primeiro desenho a partir do início da fala. A latência contínua mede o intervalo da última amostra de cada janela até seu desenho e exclui a primeira parcial. O relatório contém p50, p95, máximo e número de amostras, inferência, espera, publicação, fila, áudio ainda sujeito a revisão e WER/CER do texto final. A referência de comparação é a decodificação do mesmo WAV inteiro com o mesmo checkpoint, sem janela incremental.

Na regressão dos TF-10 e TF-11, a bancada passou a executar inferência em um fluxo separado do envio de áudio e do controle. O relatório passou a observar o atraso de envio da própria fixture. A verificação do histórico usa a notificação de dreno dos turnos antes de comparar os finais exibidos com os recuperados após reconectar.

**Resultado em 30/11/2026.** Estação Windows x64 com RTX 5060 Ti, CUDA/FP16, faster-whisper 1.2.1 e CTranslate2 4.9.0. O checkpoint local era a revisão `0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf` do modelo convertido usado no Marco 4. O hash SHA-256 de `model.bin` era `e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da`. O carregamento levou 5,853 s e o aquecimento, 0,702 s.

O WAV `ta09-pt.wav` tinha hash SHA-256 `87495bd69d133669395efef446949374b93c25d9c1249db2b8072a445d84043e` e 16,106 s de PCM após remover 120 ms iniciais. Houve três reproduções em um AVD Android 15 via ADB de loopback. A medição de diferença de relógios teve incerteza estimada em 14,67 ms. O APK desenhou 39 parciais e recuperou os finais ao conectar novamente.

| Métrica | Amostras | p50 | p95 | Máximo |
| --- | ---: | ---: | ---: | ---: |
| Primeira parcial desde o início da fala | 3 | 2,659 s | 2,681 s | 2,681 s |
| Latência contínua até o desenho | 36 | 0,763 s | 1,271 s | 1,322 s |
| Espera após admissão do último frame da janela | 48 | 158,0 ms | 286,3 ms | 349,6 ms |
| Inferência | 48 | 245,0 ms | 292,1 ms | 311,3 ms |
| Publicação da parcial | 48 | 1,4 ms | 2,4 ms | 3,2 ms |
| Áudio ainda sujeito a revisão | 48 | 1,100 s | 2,420 s | 2,420 s |
| Mensagens adicionais na fila de áudio | 48 | 0 | 0 | 0 |

O texto incremental teve WER de 3,57% e CER de 2,26% nas três reproduções. Foi omitido um `até` entre 28 palavras avaliadas. O mesmo WAV inteiro produziu WER e CER de 0% com o mesmo checkpoint. Os p95 ficaram abaixo de 3 s nesta bancada. As três medições de primeira parcial usam a mesma fala sintética. A avaliação com vozes do grupo, ruído e a LAN da apresentação continua nos TF-14 e TF-15.

A suíte de 25 testes do processamento passou com os dois AVDs. Passaram também o caso adicional de lacuna irrecuperável, a repetição do TA09 com o WAV gerado da referência, seis testes JVM, cinco instrumentados de perfil, controles e microfone e a regressão do broker. O caso adicional pode ser repetido com `python -B -m unittest discover -s tests -p test_ingress_transport.py -k explicit_gap -v` no ambiente do processamento. [TA09](tickets/TF-09-transcricao-incremental.md)

### Ensaios dos TF-10 e TF-11

Os testes de voz usaram Whisper large-v3-turbo em CUDA/FP16 e a voz Microsoft Maria. O corpus pt-BR contém quatro pedidos explícitos e três controles de fala genérica, negação e citação. O Whisper produziu as variantes `Tower` e `Tauer`. Na passagem nominal, o ensaio enviou PCM em tempo real ao validador, passou pelo STT e pelo classificador e observou a oferta ao participante esperado. Os dois ACKs de atuação foram produzidos pela fixture. [Corpus](../processamento/tests/ta10-corpus.json) · [Teste integrado](../processamento/tests/test_ingress_transport.py)

O teste do aviso usou quatro frames silenciosos do titular e sinais de dois dispositivos independentes, autenticados pelo RabbitMQ. Conferiu ausência de aviso com um só sensor, sinal vencido, espera sem titular e áudio ativo presente. A integração rejeitou um payload de telemetria com campo PCM. O snapshot da sala, a outbox e as tabelas de áudio foram conferidos. O detector Android também foi exercitado com silêncio, tom, nível constante, ruído branco e a fala pt-BR do corpus. [Detector e teste JVM](../mobile/app/src/test/java/br/ufg/towerai/PassiveMeterTest.kt)

| Medição na bancada de 30/11/2026 | Resultado |
| --- | --- |
| Reconhecimento do TA10 | Quatro pedidos explícitos interpretados, zero acionamentos indevidos nos três controles e zero alvos errados no caso nominal. |
| Troca nominal do TA10 | 5,383 s desde o início da fala e 36,13 ms da intenção validada até o ACK_ACTIVE simulado, em um caso. |
| Complemento com modelo local | Qwen2.5-7B-Instruct Q4_K_M em CPU pelo llama.cpp confirmou “gostaria de passar a palavra para Ana Costa” em 4,89 s. O prazo do cliente foi ajustado de 3 s para 5,5 s. O pedido conserva 8 s de validade no orquestrador. |
| Detector do TA11 | Quatro janelas pt-BR com VAD positivo e RMS entre −25,66 e −21,48 dBFS. |
| Regressão do TA09 | p95 de 2,411 s até a primeira parcial e 0,340 s nas parciais contínuas. A primeira parcial teve três amostras e a latência contínua, 36. O atraso de envio da fixture teve p95 de 30,75 ms. |

A primeira execução longa encontrou esgotamento de portas locais ao abrir conexões PostgreSQL a cada consulta. Os workers passaram a reutilizar uma conexão por loop, com transações independentes. A regressão confirma que a sessão permanece utilizável depois de rollback e que a reconexão do APK recupera os finais de todos os turnos drenados.

Passaram 34 testes do processamento em 144,992 s, incluindo TA09, TA10 e a integração do TA11 com dois AVDs Android 15. O Gradle compilou os APKs e passou oito testes JVM. A instrumentação passou sete testes em 11,338 s. Q0 e a checagem do diff passaram no fechamento.

Para preparar os áudios e repetir o TA10 e a regressão, parta da raiz Git com o ambiente do TF-09 disponível.

```powershell
$dados = (Resolve-Path 'projeto-final/dados').Path
$env:TOWER_VOICE_CORPUS = Join-Path $dados 'ta10-audios'
$env:TOWER_VOICE_REPORT = Join-Path $dados 'ta10-resultados.json'
powershell.exe -NoProfile -File 'projeto-final/processamento/tests/sintetizar-ta10.ps1' -Saida $env:TOWER_VOICE_CORPUS
$env:TOWER_PASSIVE_PCM = Join-Path $dados 'ta11-passive.pcm'
$env:TOWER_SENSING_REPORT = Join-Path $dados 'ta11-resultados.txt'
# Em projeto-final/processamento, com o checkpoint do TF-09 e o ambiente do Whisper ativos
& '../dados/venv/Scripts/python.exe' -B -c 'from pathlib import Path; import os,sys; sys.path.insert(0,"tests"); from ta09_metrics import load_audio; Path(os.environ["TOWER_PASSIVE_PCM"]).write_bytes(load_audio(Path(os.environ["TOWER_VOICE_CORPUS"]) / "passar.wav")[0])'
& '../dados/venv/Scripts/python.exe' -B -m unittest discover -s tests -v
# Em projeto-final/mobile, com o SDK e o JDK do TF-09
.\gradlew.bat --offline :app:assembleDebug :app:testDebugUnitTest :app:assembleDebugAndroidTest
adb -s emulator-5564 shell am instrument -w -e class br.ufg.towerai.AcousticControlsTest,br.ufg.towerai.MeetingControlsTest,br.ufg.towerai.ProfileFlowTest,br.ufg.towerai.MicrophoneServiceTest br.ufg.towerai.finalapp.test/androidx.test.runner.AndroidJUnitRunner
```

Para o aceite físico, repita frases com todas as vozes, homônimos e ruído da sala. Registre a latência até o ACK_ACTIVE real e verifique a resposta do coordenador quando dois sensores detectam fala e o microfone ativo entrega silêncio. [TF-10](tickets/TF-10-intencao-e-nomes.md) · [TF-11](tickets/TF-11-sensoriamento-passivo.md) · [TF-15](tickets/TF-15-aceite-e-entrega.md)

### Verificação do TF-12

Bancada de 30/11/2026 com PostgreSQL 18.7, RabbitMQ 4.4.1, Python 3.14 e dois AVDs Android 15. A suíte do processamento passou 39 testes em 158,914 s, incluindo as regressões de áudio e voz do TF-09 e do TF-10. O caso facultativo com Qwen rodou separadamente. O Gradle compilou o APK e passou oito testes JVM. A instrumentação passou oito testes, incluindo o diálogo de autorização de ata parcial.

| Caso do TA12 | Resultado |
| --- | --- |
| Ata completa | Após pausa, retomada e fim do último turno curto, o orquestrador aguardou o ACK de parada e os recibos duráveis de todos os turnos. O snapshot foi congelado antes da geração. O fechamento foi publicado depois da persistência do PDF, da versão e do SHA-256. |
| Ata parcial | Após 12 s, o aviso manteve a barreira de encerramento. Uma lacuna irrecuperável exigiu autorização explícita do coordenador. A autorização ficou registrada e o PDF exibiu a condição parcial e o intervalo ausente. |
| Falha e recuperação | Uma falha de renderização foi injetada. A tentativa seguinte usou o mesmo snapshot e a mesma versão com outro identificador de job. O PDF salvo manteve o SHA-256 registrado. |
| Fronteira de acesso | O salvamento local recusou a cópia de um artefato com conteúdo adulterado. A rota de ingresso respondeu `404 ROUTE_UNKNOWN` à tentativa de obter o PDF por HTTPS com certificado de sala válido. A abertura da aplicação local Tk foi verificada na bancada. |
| Evidência e modelo | Quatro testes de ata passaram, incluindo a pauta fictícia com Qwen2.5-7B-Instruct Q4_K_M em CPU por loopback via llama.cpp. A decisão de publicar o manual e a ação atribuída a Ana Costa até sexta-feira estavam na transcrição. O validador rejeitou citações inventadas e um responsável identificado apenas por substring. |
| Inspeção do PDF | `pdfinfo` confirmou o formato A4 dos três exemplos. A inspeção visual da ata completa, da parcial e da gerada pelo Qwen conferiu títulos, aviso de lacuna e apêndice de citações. |

Para repetir, prepare as dependências, os serviços locais e o modelo conforme as instruções do processamento. Use o ambiente do TF-09 para a regressão completa com voz e áudio. [Processamento](../processamento/README.md) · [Testes do modelo e do PDF](../processamento/tests/test_minutes.py) · [Integração com broker e banco](../processamento/tests/test_ingress_transport.py) · [Teste do APK](../mobile/app/src/androidTest/java/br/ufg/towerai/MinutesPanelTest.kt)

```powershell
# Em projeto-final/processamento, com o ambiente de integração preparado
python -B -m unittest discover -s tests -v
$env:TOWER_MINUTES_SAMPLE_DIR = (Resolve-Path '../dados').Path
python -B -m unittest discover -s tests -p test_ingress_transport.py -k minutes_ -v
# Com o llama-server do teste iniciado em loopback nessa porta
$env:TOWER_MINUTES_TEST_URL = 'http://127.0.0.1:8081'
python -B -m unittest discover -s tests -p test_minutes.py -v
# Em projeto-final/mobile, com o SDK e o JDK configurados
.\gradlew.bat --offline :app:assembleDebug :app:testDebugUnitTest :app:assembleDebugAndroidTest
adb -s emulator-5564 shell am instrument -w -e class br.ufg.towerai.AcousticControlsTest,br.ufg.towerai.MeetingControlsTest,br.ufg.towerai.ProfileFlowTest,br.ufg.towerai.MicrophoneServiceTest,br.ufg.towerai.MinutesPanelTest br.ufg.towerai.finalapp.test/androidx.test.runner.AndroidJUnitRunner
```

Os exemplos usam dados fictícios e ficam no diretório local ignorado pelo Git. A validação com quatro celulares físicos e dois computadores na LAN da sala sem internet segue no TF-15. [TF-12](tickets/TF-12-dreno-e-ata.md) · [TF-15](tickets/TF-15-aceite-e-entrega.md)

## Cenários de aceite do projeto final

Os cenários estão **planejados**. Cada ticket pode exercitar uma parte com testes de domínio, contrato ou integração antes do ensaio completo. Registrar versão, host, versões do Android, relógio de medição, parâmetros, ações, resultados e links de evidência.

| ID | Cenário | Aceite |
| --- | --- | --- |
| AC01 | Primeira abertura e ingresso local | Validar Nome e Sobrenome com campo vazio ou só espaços e com nome composto. Parear coordenador por código de uso único. Criar sessão, ingressar participantes por chave distinta e estabelecer AMQPS/mTLS. Rejeitar código vencido ou reutilizado, certificado sem confiança e ação fora do papel. |
| AC02 | Ciclo e autoridade | Coordenador inicia, pausa, retoma e confirma fechamento. Captura e telemetria param na pausa e texto é preservado. Exercitar conta, sala e papéis e verificar que o aviso de falar segue captura pronta e concessão válida. |
| AC03 | Passagem manual e fim da própria fala | Coordenador passa a palavra fora do turno e titular escolhe outro participante. Fechar seletor preserva o turno. Participante titular confirma fim da fala pela tela e por voz em repetições separadas. Coordenador disponível recebe a devolução. Se indisponível, a sala aguarda ação autorizada sem orador. |
| AC04 | Voz e desambiguação | Testar “Maria Eduarda Costa” para Nome Maria Eduarda e Sobrenome Oliveira Costa, além de Nome ou sobrenome omitido. Homônimos mostram candidatos só no celular do titular solicitante. Testar negação, palavra de ativação, escolha obsoleta e confirmação do END explícito apenas pelo coordenador. |
| AC05 | Captura e transcrição | PCM ativo em frames de 500 ms, incluindo final curto. Admitir só turno válido, deduplicar reenvio e preservar offsets. Revisão de parcial substitui texto e finais sobrevivem à reconexão. Medir primeira parcial, latência contínua, revisão, backlog e erros em português. |
| AC06 | Contexto e segregação | Induzir atividade passiva recente e silêncio do microfone ativo. Comparar com silêncio normal, amostra vencida e sala sem titular. Mostrar aviso ao coordenador quando aplicável. Verificar tráfego, snapshot e ata para confirmar que PCM passivo permanece no aparelho e telemetria está segregada. |
| AC07 | Dreno, ata e exportação | Encerrar, confirmar cortes e conciliar todos os finais. Comparar decisões, ações, responsáveis e prazos com pauta conhecida. Tratar lacuna de forma explícita. Salvar o PDF pela aplicação no computador gerador e verificar o limite de acesso do APK. |
| AC08 | Histórico, versões e retenção | Reabrir reunião após reinício e conferir versão e hash do PDF. Revisar o conteúdo criando versão rastreável. Ensaiar descarte configurado, restauração e permissões de consulta. |
| AC09 | Falhas e recuperação | Exercitar perda de Wi-Fi, entrada tardia/duplicada, falta de ACK, expiração, PAUSE/END concorrentes e reinícios dos serviços. Recuperar estado oficial, impedir token antigo, reconciliar lacunas e conferir que o estado persistido continua recuperável. |
| AC10 | Desempenho e capacidade | Medir no ambiente da apresentação com quatro Androids e, em ensaio próprio, até dez. Registrar p95 de primeira parcial e parcial contínua, handoff após intenção validada e desde a fala, trânsito no broker, uso de CPU/GPU/VRAM, filas e carga/energia dos aparelhos. |
| AC11 | Fluxo integrado sem internet | Usar quatro Androids, computador RabbitMQ e computador de processamento na mesma LAN. Desligar WAN antes do início. Com modelos e certificados preparados, executar do pareamento até leitura do histórico e salvamento local do PDF. |

### Preparação e ordem do ensaio integrado

1. Registrar a revisão candidata, os equipamentos, a origem e a versão dos modelos e a configuração da LAN. Validar os SANs dos dois computadores. Desligar a saída para a internet.
2. Ingressar quatro aparelhos, iniciar e passar a palavra por voz. Executar a ambiguidade e a escolha no celular correto. Mostrar cancelamento do seletor e troca manual.
3. Confirmar fim voluntário do turno, induzir aviso de captação e desconectar um aparelho. Reconectar, conferir o estado e tentar uma seleção antiga.
4. Encerrar pelo coordenador, conferir o dreno, a ata e o PDF local. Reiniciar o componente de persistência e consultar o histórico.
5. Anexar resultado por cenário com estado aprovado, reprovado ou pendente. Relacionar cada apontamento do professor a alteração, evidência e situação. Atualizar instruções, diagrama, documentação e artigo da versão demonstrada.

O DEARS propõe p95 de 100 ms de trânsito no broker em LAN saudável, metas de 3 s para transcrição parcial e handoff p95 de 2 s após intenção validada. Fixar a forma de medir cada intervalo, incluindo sincronização ou estimativa quando os eventos são registrados por máquinas diferentes. Reportar quantidade de amostras, condições e limites junto dos números.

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

### Verificação dos TF-13 e TF-14

Em 30/11/2026, a bancada Windows x64 usou o workspace sobre `d975e41`, PostgreSQL 18.7 e RabbitMQ 4.4.1 em Docker descartável. A suíte ampliada com dois Androids emulados e Whisper local aprovou 43 dos 44 casos em 156,063 s. O caso restante, que exige o Qwen local, passou na execução separada do arquivo de testes de ata, com quatro casos em 39,880 s.

| Evidência | Resultado observado |
| --- | --- |
| TA13 | Três testes passaram. A chave da sala A recusou a publicação do snapshot da sala B. A versão 2 preservou as páginas da primeira e registrou o hash anterior. O reinício do PostgreSQL e a restauração em outro banco e diretório preservaram o SHA-256. Com relógio controlado, o PCM expirou no primeiro dia, o texto separado no sétimo e os PDFs no nonagésimo. O estado expirado continuou visível com seu hash. [Teste](../processamento/tests/test_history.py) · [TF-13](tickets/TF-13-historico-e-retencao.md) |
| TA14 em bancada | O teste de broker passou em 26,954 s e confirmou a reentrega após reinício de publicação persistente ainda sem ACK. O teste concorrente confirmou que PAUSE e END sobre a mesma versão aceitam uma transição e rejeitam a obsoleta. Em loopback com Android emulado, o p95 foi de 2,454 s até a primeira parcial (3 repetições) e de 381 ms para exibição contínua (36 parciais). [Teste de turno](../processamento/tests/test_turn_control.py) · [TF-14](tickets/TF-14-recuperacao-e-medicao.md) |
| Preparação do TA15 | O Gradle compilou os APKs de depuração e instrumentação offline. Passaram oito testes JVM e oito testes instrumentados em Android 15 emulado, estes em 15,502 s. O Qwen2.5-7B em CPU gerou a ata de teste e passou na verificação de evidências. O ADB listou apenas os dois emuladores iniciados para o ensaio. O SHA-256 do APK de depuração foi `0C07E2EF318755F5FF7EAB24B46D6CAC082B47D38B56968114AB4C73F06F15F7`. [TF-15](tickets/TF-15-aceite-e-entrega.md) |

```powershell
# Em projeto-final/processamento, com as dependências do módulo, Docker e OpenSSL
python -B -m unittest discover -s tests -v
# Em projeto-final/mobile, com o SDK e o JDK configurados
.\gradlew.bat --offline --no-daemon assembleDebug testDebugUnitTest assembleDebugAndroidTest
adb devices -l
```

Para repetir a execução ampliada, configure os dois emuladores e o checkpoint local conforme os ensaios dos TF-09 e TF-10 acima. A execução de ata com Qwen usa a variável e o comando do TF-12.

### Ensaio com quatro clientes simulados

Em 30/11/2026, o Codex ampliou e executou a integração em Windows sobre a base `d975e41` com alterações locais. Um coordenador e três participantes Python ingressaram por HTTPS e receberam certificados distintos. Com RabbitMQ 4.4.1 e PostgreSQL 18.7 descartáveis e conexões locais, o teste enviou PCM sintético, injetou uma falha no renderizador e verificou a nova tentativa sobre o mesmo snapshot. Cada cliente recebeu uma única confirmação de ata completa. As respostas de ingresso dos participantes omitiram a chave do histórico. A exportação autorizada pelo histórico preservou o SHA-256 do PDF original. O decodificador e o modelo de geração usaram saídas controladas nesta rodada. [Teste de integração](../processamento/tests/test_ingress_transport.py)

Para repetir, use `python -B ensaiar.py bancada` em `projeto-final` com o ambiente do processamento configurado. Para executar apenas esse cenário, use `python -B -m unittest discover -s tests -p test_ingress_transport.py -k minutes_wait_for_all_drains -v` dentro de `processamento`. A prova cobre partes de AC01, AC07 e AC08. Microfones, Wi-Fi, desempenho na LAN e o fluxo com a WAN desligada seguem na rodada física. [TF-15](tickets/TF-15-aceite-e-entrega.md)

A rodada de regressão passou em Q0, em 46 casos do processamento e no teste de reentrega do broker. Cinco casos opcionais que dependem de emuladores ou modelos locais ficaram fora desta rodada. O relatório e os logs ficaram no diretório local `dados/ensaios/bancada-1796077362285530600/`.

### Alpha com um coordenador

O Codex empacotou a versão `0.1.0-alpha.1` sobre a base `d975e41` com alterações locais. Os instaladores Windows foram executados em pastas de ensaio. Com PostgreSQL e RabbitMQ iniciados a partir da instalação, o APK instrumentado em Android 15 emulado pareou, criou a sala por HTTPS, conectou por AMQPS, começou a captar e pausou. O banco ficou com uma sala pausada, um dispositivo e três frames admitidos. O teste usou loopback com ADB reverse. Os logs ficaram localmente em `dados/ensaios/alpha-1796078156448776900/`.

No Ubuntu 26.04 do WSL, os dois `.deb` foram extraídos e seus comandos geraram e importaram a configuração TLS. O WSL estava sem acesso integrado ao daemon Docker e o fluxo completo desta rodada foi executado no Windows. Transcrição, geração de PDF e teste físico em LAN seguem os roteiros próprios. [Guia dos instaladores](../release/README.md)

O Codex regenerou os dois instaladores Windows da alpha com atalhos na área de trabalho e uma opção marcada por padrão para abrir o terminal ao concluir. Em cópias de ensaio com identificadores próprios, a instalação silenciosa criou ambos os atalhos e a reinstalação os recriou após a remoção. O comando de cada atalho exibiu `configurar` e `subir`, e os desinstaladores removeram os atalhos de ensaio. Os logs estão em `dados/ensaios/atalhos-windows/`. O ensaio silencioso não aciona a abertura ao concluir o assistente gráfico.

O Codex acrescentou `sala-local` ao instalador Windows do Processamento para a bancada de um PC do TF-15, com foco no preparo de AC01 e nos requisitos RNF01 e RNF06. A cópia de ensaio instalou o atalho que invoca o modo local. Em duas rodadas com Docker Desktop em modo Linux, o assistente selecionou o IPv4 Ethernet, verificou TLS na administração do broker e no ingresso, gerou o código de seis dígitos e separou `ca.crt` para o celular. RabbitMQ e PostgreSQL ficaram saudáveis. Ctrl+Break encerrou os serviços, preservou os volumes e a segunda rodada reutilizou a mesma CA. Os registros estão em `dados/ensaios/sala-local-1796079117655423600/`. O preparo usou as imagens existentes no Docker. Esta rodada não verificou a conexão a partir de um Android físico.

Em um teste posterior com um coordenador, uma reunião já encerrada ficou no dreno quando o Whisper retomou a captura persistida. O Codex corrigiu o avanço de janelas cheias durante o dreno e conferiu que elas continuam revisáveis durante a captação. Com Whisper e Qwen executados localmente, a sala chegou a `CLOSED`, a ata ficou `READY` e o SHA-256 do PDF em disco conferiu com o banco. A suíte do processamento executou 51 testes, com 5 opcionais pulados. A exportação pela tela de histórico ficou para o coordenador com a chave da ata.

Em novo ensaio no Windows, a cópia isolada do instalador do Processamento criou o atalho da sala local. O comando do atalho iniciou RabbitMQ, PostgreSQL, Whisper e Qwen antes de liberar o pareamento. Um coordenador simulado pareou via HTTPS, enviou fala sintética em português por AMQPS e encerrou a reunião. O Whisper gravou um segmento final e o histórico exportou o PDF com a chave do coordenador. O SHA-256 conferiu com o banco. Os logs estão em `dados/ensaios/sala-ia-1796080751160538000/`. A instalação das dependências também passou em um ambiente Python 3.14 novo. Este ensaio usou modelos locais e loopback.

### Registro documental da auditoria de 30/11/2026

O Codex formalizou as oito pendências relatadas pelo responsável e vinculou os itens aos requisitos e aos cenários de aceite do acervo. No workspace Windows sobre `d975e41`, com Python 3.14.6, `python -B projeto-final/docs/verificar_acervo.py` passou antes e depois da edição. Os comportamentos relatados ficam para verificação na próxima sessão. [Auditoria para a próxima sessão](auditoria-proxima-sessao.md)

O Codex registrou a proposta de arquitetura e sua rastreabilidade com os oito pontos e os contratos atuais. No workspace Windows sobre `d975e41`, o mesmo comando Q0 passou antes e depois da revisão documental. A viabilidade da seleção automática e os resultados da auditoria serão registrados após o ensaio. [Proposta de rede de sensores acústicos](proposta-rede-sensores-acusticos.md)

O Codex organizou o desenvolvimento e o empacotamento em sete etapas com critérios de verificação. No workspace Windows sobre `d975e41`, Q0 passou antes e depois de registrar o plano. O relatório da execução reunirá as evidências de cada etapa e os pacotes gerados. [Plano de implementação](plano-implementacao-rede-sensores-acusticos.md)

O Codex implementou a arquitetura v3 sobre a base `d975e41` com as alterações de trabalho existentes. A rodada final do processamento registrou 57 casos, com cinco pulados, e a prova de troca via RabbitMQ passou separadamente. O APK e o instalador Windows 0.2.0-alpha.1 foram gerados. O relatório registra os oito pontos, a limitação do áudio virtual passivo e os hashes dos artefatos. [Relatório de implementação e ensaio](relatorio-ensaio-auditoria.md)

### Correção da consulta a PDFs no instalador · 01/12/2026

Na instalação Windows 0.2.0-alpha.1, o catálogo retornava HTTP 200 na lista e HTTP 404 ao abrir ou baixar uma ata. O gerador gravava os PDFs na pasta indicada por `TOWER_MINUTES_DIR`, enquanto o catálogo usava a pasta padrão baseada no caminho do módulo. O Codex centralizou a escolha da pasta no código compartilhado pelo gerador, pelo catálogo e pela aplicação local. A regressão `test_minutes_web.py` falhou antes da mudança e passou depois. O teste integrado `minutes_wait_for_all_drains_and_retry` também passou. RF14, RF16, AC07, AC08 e TA13.

O pacote Windows foi gerado com `python -B release/empacotar.py --componente processamento --sem-apk`. Após instalar o Processamento 0.2.0-alpha.2 e iniciá-lo pelo atalho normal, as duas rotas da mesma ata retornaram HTTP 200 com `application/pdf`. O SHA-256 das duas respostas coincidiu com o PDF original, cujo hash permaneceu igual após a atualização. [Guia da alpha](../release/README.md)

No mesmo workspace, o Codex retirou **Tópicos discutidos** do modelo de impressão das próximas atas e aplicou o arquivo verificado à instalação local. Uma amostra com o mesmo trecho no resumo e nos tópicos foi gerada pelo ReportLab, conferida por extração de texto e renderizada com `pdftoppm`. O PDF exibe **Resumo executivo**, **Decisões**, **Plano de ação** e **Evidências da transcrição**. A suíte `test_minutes.py` teve três testes aprovados e o ensaio opcional de Qwen foi pulado. RF08, AC07 e TA12.

### Ajustes de interface e prova multiplataforma · 01/12/2026

| Verificação | Resultado |
| --- | --- |
| Android 15 | O Gradle offline compilou a versão 0.2.0-alpha.3. Passaram oito testes JVM e 12 instrumentados, incluindo o novo caso do indicador de captação, com espera, silêncio, sinal e mudança da concessão. A captura de tela confirma a posição dos botões na abertura. |
| Broker | `python -B -m unittest discover -s tests -v`, a partir de `broker/`, aprovou o TA03 no Windows com Docker Desktop e no Ubuntu 26.04 WSL2 com Docker Engine Linux. O cenário verifica mTLS, ACL, confirmações e reentrega após reinício. O pacote Ubuntu foi refeito para garantir leitura dos certificados no contêiner mesmo quando a importação usa `umask 077`. |
| Processamento | `python -B -m unittest discover -s tests -v`, a partir de `processamento/`, registrou 54 casos aprovados e cinco opcionais pulados em cada plataforma. Os casos incluem seleção por qualidade via RabbitMQ, encerramento por temporizador, geração de ata com modelo controlado, consulta HTTP e integridade dos bytes do download. Na execução dos pacotes Ubuntu, o broker e o PostgreSQL ficaram saudáveis, as migrações passaram, o pareamento gerou código e o catálogo retornou HTTP 200. |
| Modelos reais no Ubuntu | O Whisper large-v3-turbo em CPU transcreveu 28 palavras da fala sintética em português. O Qwen2.5-7B-Instruct em CPU, servido em loopback pelo llama.cpp, produziu citações aceitas pelo processamento. A prova gerou PDF com **Resumo executivo** e sem o título **Tópicos discutidos**. |
| Release | Cinco artefatos da 0.2.0-alpha.3 foram empacotados e tiveram seus SHA-256 conferidos. O APK na pasta local de release corresponde ao build instalado no emulador. |

Os artefatos e logs estão no diretório local `projeto-final/dados/ensaios/multiplataforma-v3/`, com o estado por tarefa em `retomada.md`. A bancada Ubuntu rodou no WSL2. A eleição acústica entre vários celulares físicos permanece para ensaio em sala. [Arquitetura v3](rede-sensores-v3.md) · [Guia da release](../release/README.md) · [Procedimento de retomada](protocolo-de-execucao.md)

### Captação em dois cômodos e geração da ata · 01/12/2026

A versão 0.2.0-alpha.4 trata as regressões de sensoriamento e finalização observadas em dois celulares. Na versão anterior, a sensibilidade do detector de fala podia excluir um sinal fraco e claro. A seleção também podia manter o titular indefinidamente com medições ausentes ou incompatíveis com o sensor passivo, mesmo havendo fala nesse segundo aparelho.

- **TA06, TA07 e TA11 · AC05, AC06 e AC10.** A regressão JVM reproduz um sinal de baixo nível acima do piso de ruído. Com o corpus pt-BR atenuado para RMS máximo de −45 dBFS por bloco, o detector marcou fala em 13 de 16 janelas completas. A suíte do seletor cobre silêncio, ausência de leitura, alternância dos papéis e rejeição de janelas fracas, antigas ou repetidas. A integração com RabbitMQ e PostgreSQL confirma a concessão ao membro e a admissão de PCM depois da troca.
- **TA12 · AC07.** A regressão integrada refaz a geração a partir do mesmo conjunto congelado de segmentos. Com uma citação sem apoio, o PDF preserva os itens verificáveis, avisa sobre a omissão e fica disponível para visualização e download. As rotas retornaram HTTP 200 e o hash correspondeu ao arquivo persistido.

Em Windows, a suíte do processamento registrou 59 casos aprovados e cinco opcionais pulados. O Gradle executou nove testes JVM e a instrumentação reportou 12 casos no Android 15. Um reprocessamento em bancada da transcrição da reunião real, que tinha quatro rejeições anteriores, produziu um PDF separado com os sete segmentos preservados e avisou sobre um item omitido. O ensaio com a versão corrigida em dois celulares físicos permanece pendente. Scripts e logs estão em `projeto-final/dados/ensaios/correcao-alpha4/`. [Arquitetura v3](rede-sensores-v3.md)

### Primeira rodada da transcrição no encerramento · 01/12/2026

- **TA09 e TA12.** Os testes de integração com RabbitMQ e PostgreSQL confirmaram que o modo Qwen3-ASR espera o fim da sala e o corte da captura. A pausa e o fechamento de um turno anterior mantêm o PCM persistido. A finalização processa blocos de 6 s e caudas, aguarda frames pendentes, respeita lacunas e publica apenas segmentos finais. Um PDF ficou disponível no catálogo do ensaio.
- **Modelo.** O Qwen3-ASR-1.7B executou em Python 3.12, com `qwen-asr 0.0.6`, PyTorch 2.11/CUDA 12.8 e RTX 5060 Ti. O áudio sintético pt-BR de 16,226 s foi dividido em 6 s, 6 s e 4,226 s. A inferência somou cerca de 2 s após o carregamento. A taxa de erro de palavras foi 7,14% nessa amostra. Houve repetição de “feira” e “Bruno vai” saiu como “não vai”. A segunda rodada vai medir o efeito das bordas e a ocorrência de inversões de sentido.
- **Ponta a ponta com modelos reais.** Uma sala v3 descartável recebeu o corpus como PCM via RabbitMQ e admitiu o último fragmento após a revogação. O contador registrou zero inferências antes do encerramento. Qwen3-ASR e Qwen2.5-7B produziram o PDF em 40,12 s após encerrar. O tempo inclui a geração da ata em CPU e vale para esta amostra e estação.
- **Regressão.** A suíte geral de processamento passou em 60 casos, com cinco opcionais pulados. A rodada focada posterior passou nos dois casos do ASR final, incluindo o teste acrescentado de lacuna. Os pacotes da 0.2.0-alpha.5 foram gerados e conferidos por SHA-256. O ASR real desta rodada foi executado em Windows.

Logs, script de retomada e resultado do corpus em `projeto-final/dados/ensaios/qwen3-rodada1/`. [Plano das rodadas](plano-transcricao-encerramento.md)

### Distribuição do Processamento 0.2.0-alpha.5 · 01/12/2026

- **Windows x64.** O lançador empacotado baixou os ambientes, o Qwen3-ASR-1.7B, as duas partes do Qwen2.5-7B-Instruct e o llama.cpp em uma pasta nova de bancada. A preparação foi repetida sem Python no PATH, com acesso à internet bloqueado e um perfil antigo com caminhos inválidos. Os componentes já instalados foram reaproveitados.
- **Fluxo integrado.** Com os modelos baixados nessa instalação, uma sala v3 descartável recebeu o áudio sintético pelo RabbitMQ e gerou o PDF em 49,99 s após o encerramento. Antes do fechamento houve zero inferências de ASR. Os três blocos finais duraram 6 s, 6 s e 4,226 s.
- **Ubuntu 26.04 x64 em WSL.** A simulação do apt resolveu as dependências do pacote. O .deb extraído preparou o Python, a variante CPU do PyTorch e os modelos na conta da bancada. Com a internet bloqueada no ensaio, o Qwen3-ASR transcreveu os três blocos em CPU em 30,58 s, incluindo o carregamento. O Qwen2.5-7B consumiu a transcrição e gerou a ata em PDF pela mesma rotina do aplicativo.
- **Regressão.** Q0 passou. O Processamento aprovou 61 casos e pulou cinco opcionais. A regressão do Broker aprovou o caso de reentrega AMQPS após reinício quando executada com `TOWER_OPENSSL` apontando para o OpenSSL do Git.

O teste Windows usou Docker Desktop e o Visual C++ Redistributable já presentes. A instalação interativa dessas dependências em um Windows limpo fica pendente. Logs, PDFs da bancada e roteiro de retomada ficam em `projeto-final/dados/ensaios/distribuicao-alpha5/`. [Instalação da alpha.5](../release/README.md)

### Verificação da transcrição multicanal · 01/12/2026

A [ficha multicanal](transcricao-multicanal.md) registra o contrato, a regressão com serviços reais e o procedimento para comparar fidelidade com o canal único. O ensaio alpha.6 exercitou os modelos reais com cinco canais sintéticos e serviços locais. A validação física permanece ligada ao TF-14 e ao TF-15.

### Verificação do Processamento alpha.8

No teste de campo, a consulta aos metadados confirmou um aparelho cadastrado com 56,013 s de áudio, dois falantes identificados, nenhuma sobreposição detectada e quatro marcadores de trechos inaudíveis. O GSS ficou sem entrada simultânea. O teste de regressão de ingresso detectou que a consulta anterior apresentava a sala ao controle durante a importação. Com a correção, a sala apareceu após a confirmação no banco. O RabbitMQ e o PostgreSQL eram reais. As verificações do catálogo confirmaram HTTP 200 para o PDF e 204 para o favicon.

Execute `python -B -m unittest -v test_multichannel test_minutes test_minutes_web` com `processamento/` e `processamento/tests/` no `PYTHONPATH`. Passaram 17 testes e um caso opcional de Qwen foi omitido. Passaram quatro testes integrados de ingresso, captura e ata em `test_ingress_transport.IngressTransportTests` e três casos de `python -B release/test_alpha_multichannel.py`. O log da reprodução com a consulta anterior está em `dados/ensaios/alpha8-provisionamento-red.log`. O instalador Windows foi gerado com `python -B release/empacotar.py --componente processamento --sem-apk`.

O teste `test_multichannel_real_models_publish_the_minutes_pdf` passou com cinco canais sintéticos e Pyannote, GPU-GSS, Whisper e Qwen reais. O PDF registrou dois falantes e a transcrição contou quatro segmentos sobrepostos, sem fallback. O log está em `dados/ensaios/alpha8-multicanal-real/teste.log`. A diarização usou áudio em memória e já não exibiu o aviso de TorchCodec. O rastreio em `dados/ensaios/alpha8-diarizacao-aviso.log` localizou o aviso de desvio padrão na sondagem interna do limite de amostras do modelo, que usa tensores aleatórios. Nenhum aparelho Android estava conectado ao ADB para o ensaio físico.

### Verificação da Beta 1.0

Em 02/12/2026, a distribuição `1.0.0-beta.1` foi preparada a partir do APK alpha.6, do Processamento alpha.8 e do Broker alpha.6. A Beta mantém a captura simultânea e o processamento no encerramento como arquitetura definitiva. A entrega cobre TF-16 e TA16, com vínculos a TF-03, TF-05, RNF01, RNF03, RNF06, RNF09, AC01 e AC11. [Arquitetura](rede-sensores-v3.md) · [Guia de operação](../release/README.md)

Os dois lançadores Windows foram executados em pastas vazias e com o Python retirado do PATH de teste. Baixaram Python 3.14.10 e criaram a configuração e o vínculo pelo ZIP. Os .deb instalaram Docker Engine, Compose v2 e bibliotecas declaradas em Ubuntu 26.04 no WSL. A compilação Gradle produziu o APK e o APK de teste. O `aapt` confirmou a versão `1.0.0-beta.1` e o código 7. Os cinco testes de `python -B release/test_alpha_multichannel.py` passaram, incluindo o download de imagem ausente e o pedido de token seguido de reutilização do checkpoint. A consulta anônima real ao Community-1 retornou HTTP 401 com `GatedRepoError`.

No Ubuntu, `dados/ensaios/beta1-ubuntu-smoke.sh` executou os dois serviços instalados em endereços distintos no WSL e em diretórios de dados inicialmente vazios. A preparação baixou as dependências, instalou e fez uma alocação CUDA com CuPy no ambiente do GSS, baixou o Whisper e o Qwen públicos e usou uma cópia do checkpoint Community-1 já autorizado. O Qwen abriu em loopback, o PostgreSQL aplicou as 13 migrações e o catálogo respondeu HTTP 200. O Processamento emitiu um código de pareamento. A administração do Broker aceitou o certificado do Processamento e respondeu HTTP 204 ao provisionar uma sala fictícia. A fila `q.minutes.generate` foi criada no RabbitMQ real.

O runtime instalado no Ubuntu diarizou a amostra sintética em modo offline e produziu cinco intervalos. O `apksigner verify` confirmou a identidade de assinatura do APK da alpha.6 no APK beta. Os logs de preparação Linux, compilação e vínculo ficam em `dados/ensaios/beta1-*.log`. O APK e os quatro instaladores estão em `dados/releases/1.0.0-beta.1/` com os hashes SHA-256 verificados. O teste de campo com dois computadores físicos, dois celulares e a WAN desligada segue no TF-15. O Codex auxiliou no empacotamento, na documentação e na execução dos testes.

### Verificação da Beta 1.0.1

A Beta 1.0.1 inclui a recuperação automática de credenciais do PostgreSQL no Processamento. O caso de regressão do TA16 recria o contêiner mantendo o volume, substitui as senhas da configuração e consulta uma linha gravada antes da troca. O teste passou no Windows e com o inicializador extraído do arquivo `tower-ai-processamento-ubuntu-1.0.1.deb` no Ubuntu 26.04 em WSL. Um segundo caso confirmou que uma porta divergente impede a sincronização.

Os logs ficam em `dados/ensaios/v1.0.1-windows-regressao.log` e `dados/ensaios/v1.0.1-ubuntu-regressao.log`. A distribuição inclui o APK, os quatro instaladores, o guia e o manifesto SHA-256. O APK usa o código 8 e a identidade de assinatura da Beta 1.0. A verificação Q0 foi executada sobre o acervo atualizado.

### Materiais para a apresentação final · 04/12/2026

Revisão documental sobre `18ca6d2`, vinculada ao TF-15 e aos cenários vigentes de ingresso, transporte, ata e operação na LAN. A apresentação passou de sete para 17 slides. O roteiro de oito páginas reserva 15 minutos, com 2 min 40 s para a demonstração. O guia de duas páginas cobre o uso, os mecanismos e uma proposta de processo de engenharia. Os materiais usam a Beta v1.0.1 e citam o ensaio acústico controlado da alpha.6. [Slides](apresentacao.pdf) · [Roteiro](roteiro-apresentacao.pdf) · [Guia](guia-rapido-tower-ai.pdf) · [Contrato multicanal](transcricao-multicanal.md)

O Codex auxiliou na redação, na organização dos tempos e na diagramação. No Windows, os slides foram compilados com Tectonic e tema UFGTeX. Os PDFs foram renderizados com `pdftoppm`, conferidos visualmente e verificados por extração de texto e contagem de páginas. O Q0 foi executado com `python -B projeto-final/docs/verificar_acervo.py` no início e ao final. O aceite físico integrado segue pendente no TF-15.

### Verificação da Beta 1.0.2

Em 04/12/2026, a árvore local sobre `44bd6d0` foi empacotada com `python -B release/empacotar.py` (Windows, Inno Setup 6.7.3) e `python3 -B release/empacotar.py --sem-apk` (Ubuntu 26.04 WSL, `dpkg-deb`), a partir de `projeto-final/`. A edição Ubuntu do Processamento recomenda `libvulkan1`. O manifesto em `dados/releases/1.0.2/SHA256SUMS.txt` foi conferido para o APK, os dois `.exe` e os dois `.deb`.

No Android, `gradlew.bat :app:testDebugUnitTest :app:assembleDebug :app:assembleDebugAndroidTest --offline --console=plain` passou, com dez testes JVM registrados. O `aapt` confirmou `br.ufg.towerai.finalapp`, versão `1.0.2`, código 9 e API mínima 29. O `apksigner verify --print-certs` confirmou o mesmo certificado de debug da Beta 1.0.1. Os arquivos `.exe` dos dois componentes informaram a versão `1.0.2` nos metadados.

No Ubuntu, `apt-get -s install` resolveu a atualização dos dois componentes. O executor `dados/ensaios/v1.0.2-ubuntu-verificacao.sh` conferiu versão, arquitetura, arquivos CUDA/Vulkan, inicializadores e geração e importação do vínculo em diretórios isolados. Os logs do empacotamento e da validação ficam em `dados/ensaios/v1.0.2-*.log`. O Q0 passou antes e depois da entrega. O Codex executou o empacotamento, as verificações e a revisão do relatório, dos slides, do artigo, do roteiro e do guia. [Relatório técnico](relatorio-tecnico-beta-1.0.2.pdf) · [TF-15](tickets/TF-15-aceite-e-entrega.md)

No ensaio de cinco canais do TF-14, a soma dos tempos medidos após o dreno foi de 132,1 s com Whisper e Qwen em CPU e 44,8 s com os dois na GPU. A projeção com 12 s de dreno é de 144,1 s para 56,8 s, com redução aproximada de 61%. Trata-se de uma estimativa até o fim da síntese, sem tempo de fila, renderização ou disponibilização pelo catálogo. [Condições e logs do ensaio](tickets/TF-14-recuperacao-e-medicao.md#ciclo-de-inferência-na-gpu--04122026)

O Codex converteu o relatório da Beta 1.0.2 para uma fonte LaTeX autônoma em A4. As cinco páginas foram compiladas com Tectonic e renderizadas com `pdftoppm` para revisão visual. A conferência comparou os nomes dos cinco pacotes, seus hashes e os tempos da edição anterior. O Q0 passou após a revisão documental. [Fonte LaTeX](relatorio-tecnico-beta-1.0.2.tex) · [Relatório técnico](relatorio-tecnico-beta-1.0.2.pdf)

### Revisão do artigo da Beta 1.0.2 · 06/12/2026

Revisão documental sobre a base 0576d75, vinculada ao TF-15 e aos cenários vigentes de ingresso, captação, publicação da ata e operação na LAN. O artigo explica os comportamentos de RF01, RF06, RF08, RF11, RF13, RF14 e RF17 e as condições de RNF01, RNF06, RNF07 e RNF11. A descrição do ingresso HTTPS e dos blocos AMQP foi confrontada com a implementação. Os resultados de TA08, TA09, TA12, TA14 e TA16 foram incorporados em prosa e tabelas, sem mudança nos contratos ou nos executores.

A revisão incluiu a limitação observada na reunião de 06/12 em que a equipe apresentou o projeto. Foram conferidos no PDF fornecido pela equipe os trechos E0002 e E0079 e a ocorrência de E0079 no resumo executivo. Essa observação documenta erros de transcrição e sua propagação para o resumo. O aceite físico integrado com a WAN desligada segue pendente.

O Codex auxiliou na redação, na preparação das referências e na diagramação. No Windows, o artigo foi compilado com Tectonic em modo offline e renderizado com `pdftoppm`. As 14 páginas foram conferidas visualmente e por extração de texto. Os sete links bibliográficos foram checados no PDF. O Q0 foi executado antes e após a revisão com `python -B projeto-final/docs/verificar_acervo.py`. [Artigo técnico](artigo.pdf)

Na revisão seguinte do mesmo artigo, o Codex redesenhou os canais de ingresso, mensageria, administração, persistência e consulta, e acrescentou o fluxo do encerramento até o PDF. As duas figuras foram conferidas com a arquitetura vigente e a sequência de inferência multicanal, associadas a AC01, AC05 e AC07 e às evidências de TA05, TA08, TA09 e TA12. A versão de 15 páginas foi compilada com Tectonic em modo offline e renderizada com `pdftoppm`. O Q0 passou antes e depois da alteração. O aceite físico integrado permanece pendente.

## Cenários de aceite do projeto final

Esta seção mantém os cenários da versão 2.3. Para as salas atuais, use a matriz de rastreabilidade e os cenários da [rede de sensores v3](rede-sensores-v3.md).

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

O executor [ensaiar.py](../ensaiar.py) roda as regressões de bancada ou guia o ensaio com os equipamentos da sala. Em ambos os modos ele registra revisão, estado do workspace e resultado em um diretório próprio sob `projeto-final/dados/ensaios`. O modo sala grava o relatório após cada cenário. Os exemplos abaixo partem da raiz Git.

```powershell
# Com as dependências de processamento, Docker e OpenSSL já preparados
python -B projeto-final/ensaiar.py bancada
# Inclui compilação offline e testes JVM, com o SDK e o JDK configurados
python -B projeto-final/ensaiar.py bancada --android
# Os IPs e seriais abaixo são exemplos. Informe o coordenador primeiro.
python -B projeto-final/ensaiar.py sala tf14 --serial coord p1 p2 p3 --ingresso 192.168.1.10:8443 --broker 192.168.1.11:5671 --apk projeto-final/mobile/app/build/outputs/apk/debug/app-debug.apk
```

Use `sala tf15` para guiar os onze casos da versão candidata. Forneça o caminho do ADB em `--adb` se ele estiver fora do PATH, e repita `--modelo` para cada arquivo de peso da revisão. Prepare o APK instalado, os serviços, os certificados e a coleta de séries antes da rodada. O roteiro consulta os quatro aparelhos pelo ADB e bloqueia emuladores e redirecionamentos `adb reverse` nas portas do ensaio. A sondagem TCP parte do computador que executa o roteiro. A confirmação do TLS no APK e da topologia sem WAN vem das evidências do cenário.

Nos passos de desempenho, apresente um CSV UTF-8 com cabeçalho `condicao,metrica,valor_ms` e uma amostra por linha, usando ponto decimal. Use `lan_saudavel` e as métricas `primeira_parcial`, `parcial_continua`, `handoff` e `broker`. Identifique as rodadas sob falha com condições próprias, como `queda_wifi`. O roteiro calcula distribuições por condição e verifica os limites para a LAN saudável. O CSV é preparado a partir da instrumentação e da coleta do ensaio. Registre junto à evidência os relógios, os intervalos medidos e as séries de CPU, GPU, VRAM e fila. O roteiro consulta a bateria no início e no fim. Registre se os aparelhos estiveram ligados por USB durante a medição.

O operador executa as ações físicas, inclusive o corte de WAN e de Wi-Fi, a reprodução da fala, os reinícios e a inspeção da ata. O roteiro guarda a observação e a referência da evidência por etapa. Para aprovar AC07 e AC08, confira os hashes do PDF exportado e reexportado após reinício. O código de saída é 0 para a rodada aprovada, 1 para reprovação ou falha na suíte de bancada e 2 para pendência ou interrupção do ensaio. [Estratégia de testes](testes-automatizados.md)

Em 30/11/2026, `python -B projeto-final/ensaiar.py bancada --android` terminou com código 0 no workspace sobre `d975e41`. Q0 passou. Em processamento, passaram 46 casos, incluindo os sete do executor, e cinco opcionais foram pulados nesta rodada. O teste de reentrega do broker passou. O Gradle offline aprovou a compilação e a tarefa de testes JVM. Os logs e os códigos de saída estão em `projeto-final/dados/ensaios/bancada-1796076873582390100`. O ADB não registrou celulares físicos, e o modo sala gerou relatório de interrupção com código 2.

1. Registrar a revisão candidata, os equipamentos, a origem e a versão dos modelos e a configuração da LAN. Validar os SANs dos dois computadores. Desligar a saída para a internet.
2. Ingressar quatro aparelhos, iniciar e passar a palavra por voz. Executar a ambiguidade e a escolha no celular correto. Mostrar cancelamento do seletor e troca manual.
3. Confirmar fim voluntário do turno, induzir aviso de captação e desconectar um aparelho. Reconectar, conferir o estado e tentar uma seleção antiga.
4. Encerrar pelo coordenador, conferir o dreno, a ata e o PDF local. Reiniciar o componente de persistência e consultar o histórico.
5. Anexar resultado por cenário com estado aprovado, reprovado ou pendente. Relacionar cada apontamento do professor a alteração, evidência e situação. Atualizar instruções, diagrama, documentação e artigo da versão demonstrada.

O DEARS propõe p95 de 100 ms de trânsito no broker em LAN saudável, metas de 3 s para transcrição parcial e handoff p95 de 2 s após intenção validada. Fixar a forma de medir cada intervalo, incluindo sincronização ou estimativa quando os eventos são registrados por máquinas diferentes. Reportar quantidade de amostras, condições e limites junto dos números.

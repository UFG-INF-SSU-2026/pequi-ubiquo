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

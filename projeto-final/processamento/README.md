# Processamento

Aplicação que roda no segundo computador da LAN. Concentrará serviço HTTPS de pareamento e ingresso, orquestrador, PostgreSQL, transcrição e síntese locais. A aplicação desse computador consulta o histórico, revisa e salva as versões da ata em PDF.

O orquestrador é a autoridade da sala e do token. Valida a origem autenticada, decide admissões e transições, persiste efeitos e publica os eventos de saída. Whisper, o classificador de intenções e o gerador de atas devolvem resultados para validação. O PDF deriva de segmentos finais reconciliados.

Trilha inicial [persistência](../docs/tickets/TF-02-postgresql.md), [ingresso](../docs/tickets/TF-05-ingresso-certificado.md), [orquestração](../docs/tickets/TF-06-controle-de-turno.md), [dreno e PDF](../docs/tickets/TF-12-dreno-e-ata.md).

## Rede de sensores acústicos v3

O ingresso v3 recebe a chave pública do aparelho, atribui o controle ao criador e aceita membros pelo código de seis dígitos. Na Beta 1.0, os aparelhos autorizados captam simultaneamente e o Processamento inicia a inferência depois do dreno. A seleção por `sensing.ambient` pertence ao modo anterior de fonte única. [Arquitetura da Beta](../docs/rede-sensores-v3.md) · [Instalação e operação](../release/README.md)

O catálogo pode rodar com `python -B -m tower_minutes.web --bind 127.0.0.1 --port 8780`. Use o mesmo `TOWER_DATABASE_URL` e `TOWER_MINUTES_DIR` do gerador. O instalador oferece configuração de endereço e inicia o catálogo local quando a origem HTTP aponta para o computador de processamento. [Guia do instalador](../release/README.md)

## PostgreSQL local

Use PostgreSQL 18.7 no computador de processamento. O Compose publica a porta 5432 em loopback. Prepare a imagem antes de desligar a WAN e armazene o volume em disco com controle de acesso e criptografia. Crie `dados/postgres-password` com a senha administrativa, em uma única linha, fora do Git. No diretório deste módulo:

```powershell
docker compose up -d --wait
docker compose exec postgres psql -U postgres -d tower
```

No `psql`, crie a conta local da aplicação e informe a senha solicitada por `\password`.

```sql
CREATE ROLE tower_app LOGIN;
\password tower_app
ALTER DATABASE tower OWNER TO tower_app;
```

Instale [psycopg](requirements.txt) com `python -m pip install -r requirements.txt` no ambiente virtual do processamento. Para uso offline, prepare a wheelhouse da plataforma antes do ensaio. Informe a senha de `tower_app` pelo arquivo de senhas do libpq, com acesso restrito ao operador. Use `PGPASSFILE` para apontar para esse arquivo local. Aplique as migrações com o banco vazio ou no próximo início:

```powershell
$env:TOWER_DATABASE_URL = 'postgresql://tower_app@127.0.0.1:5432/tower'
python -B -m tower_persistence.migrate
```

A migração usa lock de banco, registra a ordem e verifica o hash de migrações aplicadas. As dependências seguem participação e certificados, captura, depois atas e mensageria.

### Estado e dados recuperáveis

- `Store.apply_once` trava a sala, deduplica por consumidor e ID de mensagem e confirma o trabalho, a inbox e a outbox juntos. O adaptador chamador dá ACK só após retorno com sucesso. Use a origem autenticada na chave do consumidor quando a mensagem vier de um APK.
- `RoomTransaction` grava turno, versão da sala, frames e finais. A chave turno/seq deduplica PCM. A chave turno/segmento deduplica finais. Dados diferentes com a mesma chave geram erro. Regras de lease, corte e continuidade seguem TF-06 e TF-08.
- O PCM admitido fica temporariamente em `bytea` para participar da mesma transação do registro de admissão. `purged_at` permite descartar o conteúdo mantendo hash e metadados. TF-13 define prazo e remoção de dados, incluindo cópias e backups. A ata referencia o arquivo de PDF local por versão e hash.
- `Store.publish_next` confirma a saída depois que seu callback retorna do confirm do RabbitMQ. Em falha, o evento aguarda nova tentativa com o mesmo ID. Uma queda depois do confirm e antes do registro pode gerar nova entrega. O consumidor tem de deduplicar. Configure tempo limite na conexão do publicador.
- Os loops de controle e STT reutilizam uma conexão PostgreSQL por worker. Cada operação mantém seu limite transacional e libera o lock ao terminar.

### Reinício e backup

Use `docker compose restart postgres` e aguarde o banco responder. Execute a migração ao retomar a aplicação. Para um backup lógico local, use `pg_dump` e copie o dump para `dados/` protegido. A validação de restauração usa um banco novo.

```powershell
docker compose exec -T postgres pg_dump -U postgres -Fc -f /tmp/tower.dump tower
docker compose cp postgres:/tmp/tower.dump ./dados/tower.dump
docker compose exec -T postgres rm /tmp/tower.dump
docker compose cp ./dados/tower.dump postgres:/tmp/tower-restore.dump
docker compose exec -T postgres createdb -U postgres -O tower_app tower_restored
docker compose exec -T postgres pg_restore -U postgres --exit-on-error -d tower_restored /tmp/tower-restore.dump
docker compose exec -T postgres rm /tmp/tower-restore.dump
```

Para copiar banco e PDFs no mesmo ponto, interrompa novas reuniões, aguarde a finalização das atas e encerre os processos de escrita, inclusive a janela local de atas e o worker que executa o descarte. Faça o dump e copie a raiz de atas preservando os caminhos relativos. Guarde o segredo de ingresso e as credenciais separadamente, com acesso restrito. O material de recuperação precisa respeitar o menor prazo dos dados que contém. Antes de recolocar o serviço em operação, restaure em banco e pasta separados e compare os hashes das versões disponíveis com os do histórico.

Execute TA02 deste diretório com `python -B -m unittest discover -s tests -v`, com Docker e a imagem PostgreSQL 18.7 disponíveis. A suíte cria o banco descartável, publicando uma porta de loopback escolhida pelo Docker.

## Pareamento e ingresso HTTPS

Aplique as migrações e instale `requirements.txt` e `requirements-amqp.txt`. Defina as variáveis no ambiente do operador. Os caminhos de chaves e segredos são locais, com leitura restrita à conta do serviço.

| Variável | Valor ou origem |
| --- | --- |
| `TOWER_DATABASE_URL` | DSN do PostgreSQL local. |
| `TOWER_INGRESS_SECRET` | Caminho de um arquivo com pelo menos 32 bytes aleatórios, preservado junto às configurações protegidas. |
| `TOWER_ISSUER_CHAIN`, `TOWER_ISSUER_KEY` | Cadeia PEM com o certificado da CA emissora primeiro e a sua chave privada protegida. |
| `TOWER_HTTPS_CERT`, `TOWER_HTTPS_KEY`, `TOWER_HTTPS_CLIENT_CA` | Certificado HTTPS com SAN da LAN, sua chave e a confiança usada para verificar os certificados de pareamento. |
| `TOWER_HTTPS_BIND`, `TOWER_HTTPS_PORT` | Interface do serviço. Padrão `127.0.0.1:8443`. |
| `TOWER_AMQPS_URI` | Origem AMQPS do outro computador, com SAN correspondente. |
| `TOWER_BROKER_ADMIN_URL`, `TOWER_BROKER_ADMIN_CA` | Origem HTTPS interna do broker e CA usada para validar esse servidor. |
| `TOWER_PROCESSING_ADMIN_CERT`, `TOWER_PROCESSING_ADMIN_KEY` | Certificado exclusivo para a administração mTLS e a sua chave. Registre o SHA-256 do certificado no broker. |

```powershell
python -B -m tower_ingress.httpd serve
```

Em outro terminal local com a mesma configuração, `python -B -m tower_ingress.httpd pair` exibe um código único para mostrar presencialmente ao coordenador. Se perder a resposta do pareamento, gere um novo código. `python -B -m tower_ingress.httpd revoke <room_id> <device_id>` revoga a identidade. A remoção do acesso no RabbitMQ é retomada se a administração estiver indisponível. O serviço também remove acessos de dispositivos com certificado vencido.

TA05 usa um PostgreSQL e um RabbitMQ descartáveis e dois pontos HTTPS com certificados de teste. Execute `python -B -m unittest discover -s tests -v` com as imagens locais e as bibliotecas Python instaladas. [Configuração do broker](../broker/README.md) · [Registro do TF-05](../docs/tickets/TF-05-ingresso-certificado.md)

Para incluir o cliente Android no ensaio de bancada, instale o APK debug e o APK instrumentado em um emulador descartável, configure `TOWER_ANDROID_TEST_SERIAL` com o serial do ADB e rode a suíte de novo. Use `TOWER_ADB` se o executável estiver fora do PATH. A fixture usa redirecionamentos ADB locais e remove os redirecionamentos ao encerrar. Ela provisiona uma identidade por CSR assinado no Android Keystore e exercita o HTTPS e a conexão AMQPS. [Compilar o APK e os testes](../mobile/README.md)

## Controle de sala

Aplique as migrações e execute `python -B -m tower_control.worker` com o ingresso e RabbitMQ ativos. Reuse `TOWER_DATABASE_URL` e `TOWER_AMQPS_URI` do processamento. Configure `TOWER_AMQP_CA`, `TOWER_VALIDATOR_CERT`, `TOWER_VALIDATOR_KEY`, `TOWER_ORCHESTRATOR_CERT` e `TOWER_ORCHESTRATOR_KEY` com arquivos locais. Os certificados cliente usam CN `tower-svc-validator` e `tower-svc-orchestrator`. O consumidor obtém o autor e a sala da fila provisionada, confirma a entrega após a transação de controle e entrega a outbox com publisher confirms.

O controle aceita comandos e ACKs do APK, usa heartbeat e revoga concessões vencidas. O validador admite PCM do titular vigente e recupera as lacunas autorizadas pelo corte. Uma transação grava o frame, o recibo privado para o APK e a referência de encaminhamento. A outbox publica o PCM de `audio_frames` na fila `q.audio.chunks` com ID estável e hash SHA-256. A janela inicial de recuperação é de 30 s desde o corte e deixa os intervalos restantes como `IRRECOVERABLE`. [Áudio durável](../docs/tickets/TF-08-audio-duravel.md)

## Transcrição local

Por padrão, o worker de atas reconstrói os canais e executa Pyannote, GPU-GSS quando disponível e Faster-Whisper após drenar o áudio. Os procedimentos abaixo atendem ao modo legado de fonte única. [Preparação offline e operação](../docs/transcricao-multicanal.md#execução-local)

Aplique as migrações, prepare `requirements-stt.txt` e as bibliotecas CUDA da bancada, e disponibilize o checkpoint convertido local do **Whisper large-v3-turbo**. Informe o diretório em `TOWER_STT_MODEL_PATH`. O worker exige os pesos e o tokenizer locais e executa em CUDA/FP16 por padrão. Emita um certificado cliente com CN `tower-svc-stt` e configure `TOWER_STT_CERT` e `TOWER_STT_KEY`. Reuse `TOWER_DATABASE_URL`, `TOWER_AMQPS_URI` e `TOWER_AMQP_CA` do controle. [Runtime faster-whisper](https://github.com/SYSTRAN/faster-whisper/tree/v1.2.1)

```powershell
python -B -m tower_stt.worker
```

Execute o worker STT em processo separado do controle. Ele consulta o PCM admitido para reconstruir o contexto e usa a fila de áudio como sinal de chegada. As parciais são efêmeras. O cursor, a revisão e cada final ficam persistidos no PostgreSQL. A outbox entrega finais e drenos à fila interna do STT, de onde o orquestrador os projeta para o APK. O TF-12 usa a barreira de finalização para gerar a ata. [Transcrição incremental](../docs/tickets/TF-09-transcricao-incremental.md)

Para repetir o ensaio de controle em dois Androids descartáveis, configure também `TOWER_ANDROID_TEST_PEER` com o segundo serial e rode a suíte de processamento com os dois APKs instalados. [TF-06](../docs/tickets/TF-06-controle-de-turno.md) · [TF-07](../docs/tickets/TF-07-controles-android.md)

## Comandos de voz

Execute o classificador em processo separado. Emita o certificado cliente com CN `tower-svc-intent`, informe seu caminho e o da chave em `TOWER_INTENT_CERT` e `TOWER_INTENT_KEY` e reutilize `TOWER_DATABASE_URL`, `TOWER_AMQPS_URI` e `TOWER_AMQP_CA`.

```powershell
python -B -m tower_intent.worker
```

Os comandos principais usam regras locais. Para habilitar as formulações complementares, carregue o Qwen2.5-7B-Instruct Q4_K_M no servidor local do llama.cpp ou Ollama e aponte `TOWER_INTENT_MODEL_URL` para a origem HTTP de loopback. O orquestrador revalida a fala, o nome, o papel e o turno antes de aceitar o candidato. [Servidor llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) · [TF-10](../docs/tickets/TF-10-intencao-e-nomes.md)

## Monitoramento de captação

O worker de controle cruza o RMS e VAD efêmeros dos APKs passivos com o RMS das últimas amostras admitidas do titular. As amostras dos passivos ficam nos aparelhos. O card de captação é privado do coordenador e não é usado como entrada da transcrição nem de um snapshot da ata. [TF-11](../docs/tickets/TF-11-sensoriamento-passivo.md)

## Ata e salvamento do PDF

Aplique as migrações e instale `requirements-minutes.txt` no ambiente do processamento. Carregue o Qwen2.5-7B-Instruct Q4_K_M por um servidor local do llama.cpp com HTTP em loopback e contexto de 4.096 tokens ou mais. Configure `TOWER_MINUTES_MODEL_URL` com sua origem. Emita um certificado cliente com CN `tower-svc-minutes`, indique o certificado e a chave por `TOWER_MINUTES_CERT` e `TOWER_MINUTES_KEY` e reutilize `TOWER_DATABASE_URL`, `TOWER_AMQPS_URI` e `TOWER_AMQP_CA`.

```powershell
python -B -m tower_minutes.worker
```

Os arquivos são gravados em `projeto-final/dados/atas` por padrão. Use `TOWER_MINUTES_DIR` para um caminho local dedicado, configurado tanto no worker quanto na aplicação de atas. Restrinja a pasta, o DSN e o arquivo `TOWER_INGRESS_SECRET` à conta que opera o processamento. No computador de processamento, abra a aplicação com o DSN e o mesmo segredo usado pelo ingresso.

A coordenação obtém a chave privada da ata no APK após criar uma sala. Na aplicação local, use **Abrir com chave…**, escolha uma versão e use **Salvar PDF…**. A chave vale para uma única sala e deve ser guardada pelo coordenador. A revogação do dispositivo da coordenação invalida o acesso se a sala não tem outro dispositivo de coordenação habilitado. Em reunião anterior à mudança, o operador pode recuperar a chave a partir do segredo de ingresso e do ID da sala usando `tower_minutes.access.history_key` e entregá-la presencialmente após verificar a identidade do coordenador.

**Publicar correção…** cria uma nova versão a partir da versão mais recente. A correção fica em uma seção própria do PDF e o histórico registra autoria, versão anterior e hashes. O PDF original permanece disponível durante o prazo de retenção.

O worker aplica o descarte a reuniões fechadas, a partir do horário de encerramento. Os limites configuráveis são `TOWER_RETENTION_AUDIO_DAYS` (1), `TOWER_RETENTION_TRANSCRIPT_DAYS` (1 a 7, padrão 7) e `TOWER_RETENTION_MINUTES_DAYS` (1 a 90, padrão 90). Use a mesma configuração no worker e na aplicação local. A transcrição embutida no PDF segue o prazo da ata. A telemetria passiva expira em segundos nas filas temporárias e não é gravada no PostgreSQL. O histórico mantém IDs, versão, SHA-256 e estado de expiração para identificar PDFs removidos.

O operador aplica os mesmos prazos a cópias exportadas e backups. No RabbitMQ, confira mensagens residuais e filas de falha do vhost da sala fechada. Depois de conferir o dreno e o PDF local, descarte os resíduos com áudio ou telemetria até o primeiro dia e os resíduos com texto até o sétimo. Considere o prazo mais curto para filas que possam conter várias categorias. Registre IDs e contagens sem copiar o conteúdo das mensagens. [Operação do broker](../broker/README.md)

```powershell
python -B -m tower_minutes.local
```

A lista apresenta versões prontas de salas fechadas. A cópia local é validada pelo SHA-256 antes de concluir o salvamento. O APK exibe o estado e apresenta ao coordenador a confirmação de ata parcial ou a nova tentativa quando necessário. [TF-12](../docs/tickets/TF-12-dreno-e-ata.md)

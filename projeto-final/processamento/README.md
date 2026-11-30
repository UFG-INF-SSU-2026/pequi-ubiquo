# Processamento

Aplicação que roda no segundo computador da LAN. Concentrará serviço HTTPS de pareamento e ingresso, orquestrador, PostgreSQL, transcrição e síntese locais. A aplicação desse computador consulta o histórico, revisa e salva as versões da ata em PDF.

O orquestrador é a autoridade da sala e do token. Valida a origem autenticada, decide admissões e transições, persiste efeitos e publica os eventos de saída. Whisper, o classificador de intenções e o gerador de atas devolvem resultados para validação. O PDF deriva de segmentos finais reconciliados.

Trilha inicial [persistência](../docs/tickets/TF-02-postgresql.md), [ingresso](../docs/tickets/TF-05-ingresso-certificado.md), [orquestração](../docs/tickets/TF-06-controle-de-turno.md), [dreno e PDF](../docs/tickets/TF-12-dreno-e-ata.md).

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

O dump inclui os dados presentes no banco durante a cópia. Preserve a cópia do PDF em conjunto com o seu registro no banco quando o TF-12 disponibilizar o artefato. Verifique histórico, hashes e outbox no banco restaurado antes de usá-lo para retomar produção.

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

O TF-09 consome os frames e produz texto. O TF-12 usa a barreira de finalização para gerar a ata.

Para repetir o ensaio de controle em dois Androids descartáveis, configure também `TOWER_ANDROID_TEST_PEER` com o segundo serial e rode a suíte de processamento com os dois APKs instalados. [TF-06](../docs/tickets/TF-06-controle-de-turno.md) · [TF-07](../docs/tickets/TF-07-controles-android.md)

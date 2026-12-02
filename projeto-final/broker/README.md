# Broker RabbitMQ

O RabbitMQ roda em um computador dedicado na LAN. Este módulo configura AMQP 0-9-1 sobre TLS mútuo, identidades por dispositivo e vhosts por sala. A autoridade do turno e a persistência ficam no computador de processamento.

Confirmar publicação é responsabilidade do broker. O processamento confirma admissão durável com a semântica acordada no contrato. Configuração de exemplo deve permitir provisionar o ambiente sem incluir chaves privadas ou credenciais de uso real.

Primeiro passo [RabbitMQ, topologia e ACL](../docs/tickets/TF-03-broker.md).

Para instalar a Beta 1.0 em outra máquina, importe no Broker o ZIP gerado pelo Processamento. O guia acompanha os instaladores. A configuração manual do Compose abaixo também pode ser usada em desenvolvimento. [Roteiro da Beta](../release/README.md)

## Subir o broker local

No diretório deste módulo, use a imagem RabbitMQ 4.4.1 preparada no Docker. O Compose usa a imagem disponível localmente e um volume persistente. Em `certificados/`, coloque `ca.crt`, `server.crt` e `server.key`. Restrinja a chave privada ao operador e ao processo do RabbitMQ. O certificado do broker deve ter `serverAuth` e SAN com o IP ou nome que o APK e o processamento vão usar. A chave de assinatura da CA permanece com o serviço de emissão protegido.

O endereço de publicação inicial é `127.0.0.1:5671`. Na sala, defina `TOWER_AMQPS_BIND` com o IP da interface LAN do computador dedicado. O arquivo de ambiente e os certificados ficam em caminhos locais ignorados pelo Git.

```powershell
docker compose up -d --wait
docker compose ps
```

O broker aceita SASL EXTERNAL e verifica certificados de cliente. Configure certificados cliente com `clientAuth`. O contêiner publica apenas AMQPS e a administração é local pelo `rabbitmqctl`. O banco de definições começa sem vhosts e usuários padrão quando o volume está vazio.

## Provisionar salas e dispositivos

A cada nova sala, o controlador autoriza a criação de um vhost identificado por `room_id`. O provisionador gera as definições com a lista dos dispositivos autorizados e importa no computador do broker. Na bancada, o operador executa esses passos com IDs de teste.

```powershell
New-Item -ItemType Directory -Force dados | Out-Null
python -B topologia.py sala01 dev_a dev_b | Set-Content -Encoding ascii dados/sala01.local.json
docker compose cp dados/sala01.local.json rabbitmq:/tmp/sala01.json
docker compose exec -T rabbitmq rabbitmqctl import_definitions /tmp/sala01.json
```

- IDs usam de 1 a 64 caracteres ASCII entre letras, dígitos, hífen e sublinhado. O CN do certificado de um APK é `tower-device-<device_id>`. Certificados de serviço usam `tower-svc-validator`, `tower-svc-orchestrator`, `tower-svc-stt`, `tower-svc-intent` ou `tower-svc-minutes`. A identidade `tower-svc-operator` pode consumir a fila de falhas.
- A ACL do RabbitMQ restringe cada APK à sua exchange de ingresso e às suas filas de controle e live. A fila de ingresso identifica a origem para o validador. Valide sala, emissor, papel e turno no processamento antes de encaminhar dados.
- O gerador é aditivo. No TF-05, a administração HTTPS recebe também as identidades que precisam ser revogadas, remove seus usuários de conexão e sincroniza as permissões da lista ativa. Uma nova credencial de sala recebe um ID de dispositivo distinto.

### Administração entre computadores

Suba o RabbitMQ e execute `python -B admin_server.py` neste diretório. O serviço usa HTTPS interno com mTLS e executa a sincronização com o CLI local do RabbitMQ. Configure no firewall a origem do computador de processamento quando vincular o serviço à interface LAN.

| Variável | Valor ou origem |
| --- | --- |
| `TOWER_BROKER_ADMIN_BIND`, `TOWER_BROKER_ADMIN_PORT` | Interface e porta do serviço. Padrão `127.0.0.1:8444`. |
| `TOWER_BROKER_ADMIN_CERT`, `TOWER_BROKER_ADMIN_KEY` | Certificado de servidor HTTPS com SAN do endereço publicado e chave local. |
| `TOWER_BROKER_ADMIN_CA` | CA que valida o certificado administrativo do processamento. |
| `TOWER_PROCESSING_CERT_SHA256` | SHA-256 em hexadecimal do certificado cliente DER do processamento. Identidades de APK são recusadas mesmo que a CA seja confiável. |

A única operação é `POST /v1/rooms/sync`, com ID de sala, lista de IDs autorizados e lista de IDs revogados. Provisione pelo computador de processamento no fluxo normal. [Configuração do ingresso](../processamento/README.md)

## Entrega, recuperação e monitoramento

| Fluxo | Política |
| --- | --- |
| Entrada crítica, áudio admitido, controle, finais, intenção e ata | Filas clássicas duráveis no nó único e publicação persistente. Limites iniciais por fila de 2.048 mensagens e 64 MiB, com recusa quando cheia. O publicador mantém o item para nova tentativa em caso de NACK, perda de conexão ou ausência de rota. |
| Telemetria, heartbeat, parciais e live | Filas separadas com até 256 mensagens e TTL inicial de 5 s para ingresso efêmero e telemetria, 30 s para heartbeats da sala, 15 s para parciais e live. O cliente restaura o estado e o texto final persistido após reconexão. |
| Falhas permanentes | `tower.dlx` recebe encaminhamentos para observação em `q.dead.letter`. O processamento registra a falha de domínio antes do ACK ou da rejeição definitiva. |

O cliente Python em [processamento](../processamento/broker_client.py) valida o servidor e aguarda confirm para publicações obrigatoriamente roteadas. Use ACK manual após persistência, canais distintos para áudio e controle, e prefetch inicial de 1 por consumidor ordenado. Reentrega identifica uma segunda tentativa; deduplique pelo ID e pelos vínculos de domínio. O RabbitMQ confirma roteamento e armazenamento conforme a política da fila. A aplicação confirma admissão somente após commit.

```powershell
docker compose exec -T rabbitmq rabbitmqctl list_queues -p sala01 name messages_ready messages_unacknowledged consumers
docker compose exec -T rabbitmq rabbitmqctl list_connections user vhost state
docker compose restart rabbitmq
```

Acompanhe mensagens prontas, pendências de ACK e consumidores por fila. Registre `message_id`, indicador de reentrega e atraso a partir de `timestamp_utc` em processamento, sem logar payload. Confira `q.dead.letter` para diagnosticar falhas permanentes. O nó único preserva mensagens persistentes após reinício com o mesmo volume.

TA03 roda de maneira descartável. Prepare as imagens `rabbitmq:4.4.1` e `python:3.14-slim` e baixe a wheel antes do ensaio. No diretório deste módulo:

```powershell
python -m pip download --no-deps -r ../processamento/requirements-amqp.txt -d ../dados/wheelhouse
$env:TOWER_OPENSSL = 'C:/Program Files/Git/usr/bin/openssl.exe'
python -B -m unittest discover -s tests -v
```

Em Linux, OpenSSL no PATH também é aceito. A suíte sobe a configuração deste módulo em rede interna sem rota externa, monta a wheel local e gera duas CAs e certificados exclusivos para a execução. O ensaio físico usa os dois computadores, SANs, endereços e roteador da sala no TF-15.

# Ambiente e contratos de fundação

Registro do TF-01. A estação disponível foi autorizada como bancada provisória para os dois papéis. A implantação do Tower AI usa computador dedicado ao RabbitMQ e outro para o processamento. O cartão de rede, os endereços e os certificados da sala são aferidos no ambiente que o grupo selecionar.

## Inventário e atribuição

| Papel ou recurso | O que está identificado | Na instalação da sala |
| --- | --- | --- |
| Bancada desta etapa | Windows Professional x64, build 26300, Intel i5-12600KF, 16 threads, 31,8 GiB de RAM, RTX 5060 Ti com 16.311 MiB de VRAM e aproximadamente 315 GiB livres no volume local. | A estação pode exercer os dois papéis durante a preparação. |
| Computador RabbitMQ | Um segundo computador, previsto com capacidade inferior à da estação de processamento. | Confirmar equipamento, sistema, espaço e endereço local. Os modelos e o PostgreSQL ficam no outro computador. |
| Computador de processamento | Estação acima como referência provisória. | Confirmar o host definitivo, disponibilidade dos pesos, aceleração, RAM e armazenamento temporário. |
| Quatro Androids físicos | O grupo informou quatro unidades. | Registrar modelos, versões e permissões ao conectar os aparelhos no ensaio integrado. |
| Roteador e LAN | A arquitetura define rede local única, com operação sem dependência de WAN. | Registrar equipamento, configuração de acesso local e endereços efetivos antes de ensaiar. |

Na bancada, o cliente Docker Compose 5.5.1 respondeu e a consulta ao motor Linux retornou socket ausente. O comando do ADB encontrou a ferramenta instalada, e sua tentativa de abrir o daemon no ambiente restrito falhou. O inventário dos aparelhos físicos depende do ambiente da sala.

## Endereços e fronteiras

A [configuração de exemplo](../ambiente.exemplo.json) usa nomes distintos e portas explícitas. Os nomes sob example.test são exemplos. Para usar em bancada ou na sala, copie o JSON para um caminho local e substitua os hosts pelos nomes ou IPs que a LAN resolve. Emita certificados com esses nomes ou IPs no SAN.

| Caminho | Porta inicial | Acesso |
| --- | --- | --- |
| APK → computador de processamento | 8443, HTTPS | Pareamento e ingresso. Porta usada como referência no Marco 4. |
| APK e processamento → computador RabbitMQ | 5671, AMQPS | Mensageria, identidade de cliente e permissões definidas nos TF-03 e TF-05. |
| Processamento → administração no computador RabbitMQ | 8444, HTTPS com mTLS | Sincronização das permissões do vhost e revogação de dispositivos. Só aceita o certificado administrativo dedicado do processamento. |
| Processamento → PostgreSQL | 5432, interface local | Banco acessado pelos processos do computador de processamento. |
| Processamento → runtimes de IA e armazenamento | Interface local do host | Transcrição, síntese, persistência e PDF. |

## Versões de partida

| Componente | Base para construção | Estado |
| --- | --- | --- |
| Android | Kotlin e Compose da base do Marco 4. SDK Platform 36, Build Tools 36.0.0, Gradle 9.2.1, AGP 9.0.1, Kotlin 2.0.21 na base e JDK 25 x64 disponível. O projeto final tem alvo inicial Android 10+. | Registros e SDK locais encontrados. Build e compatibilidade do novo APK ficam no TF-04. [Base do Marco 4](../../marco-4/docs/implantacao.md) · [AGP 9.0.1](https://developer.android.com/build/releases/agp-9-0-0-release-notes) |
| Processamento | Python 3.14.6 x64. faster-whisper 1.2.1 e CTranslate2 4.9.0 são a referência da sondagem anterior. llama.cpp b12590 no pacote Windows x64 CPU do Marco 4 é a base para o Qwen local. | Pesos e executável identificados na bancada. Dependências dos novos módulos serão fixadas nas respectivas entregas. [Dependências do Marco 4](../../marco-4/servidor/requirements.txt) · [Runtime local do Marco 4](../../marco-4/docs/implantacao.md) |
| RabbitMQ | RabbitMQ 4.4.1 como versão de partida. A imagem e o digest devem ser conferidos para o sistema e arquitetura do host dedicado no TF-03. | Versão publicada e suportada na data da preparação. Instalação e teste do broker real ficam no TF-03. [RabbitMQ — release information](https://www.rabbitmq.com/release-information) |
| PostgreSQL | PostgreSQL 18.7 como referência do TF-02. A série 18 atende ao projeto e está suportada. | Instalação, imagem/digest ou pacote e migrações ficam no TF-02. [PostgreSQL — política de versões](https://www.postgresql.org/support/versioning/) |

## Preparação offline

1. Em uma máquina com acesso à internet, obter os instaladores ou imagens para as arquiteturas dos hosts. Registrar origem, versão, plataforma e SHA-256 do arquivo, ou digest da imagem. Em Docker, exportar as imagens para um arquivo local e conferir a importação antes do ensaio. [Docker — image save](https://docs.docker.com/reference/cli/docker/image/save/)
2. Preparar SDK, JDK, wrapper Gradle e dependências da compilação no ambiente Android. Depois de criar o módulo e resolver suas dependências no TF-04, provar uma compilação local com o cache preparado, usando o modo offline do Gradle.
3. Preparar uma pasta de pacotes Python para a versão e o sistema de destino, junto com a lista de versões dos módulos implementados. Validar em ambiente novo uma instalação com os pacotes locais e sem consultar índice remoto. [pip — download](https://pip.pypa.io/en/stable/cli/pip_download/)
4. Preservar o snapshot convertido do Whisper como diretório completo e as duas partes do GGUF do Qwen. Verificar origens, revisões e hashes ao copiar. Carregar os modelos por caminho local nos TF-09 e TF-12.
5. Registrar o inventário usado no dia e disponibilizar as configurações sanitizadas. Dados de reuniões, configurações locais e material privado de certificados ficam fora dos artefatos versionados. Os testes usam identidades e entradas fictícias.

### Arquivos identificados por SHA-256 na bancada

| Arquivo | SHA-256 calculado |
| --- | --- |
| Whisper Turbo, model.bin no snapshot 0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf | e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da |
| Qwen2.5-7B-Instruct, q4_k_m-00001-of-00002.gguf | dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db |
| Qwen2.5-7B-Instruct, q4_k_m-00002-of-00002.gguf | 539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a |
| llama-server.exe do kit Windows do Marco 4 | 09010c9e9927fab84bc0796cf35e098cf600163c2b17ef0ef60fba3c092388d7 |

Esses hashes identificam os arquivos observados na estação e servem para conferir a cópia para outro host. O pacote final valida as dependências e o carregamento nos ambientes de destino.

## Consumo dos contratos

- Usar os dois rascunhos locais `2.3.0-draft` como fonte de rotas, mensagens e exemplos. O envelope AMQP usa `schema_version: 2`. Os endereços dos rascunhos são parâmetros de implantação. [OpenAPI](dears/contratos/tower-ai-ingresso-openapi-v2-3-proposta.json) · [AsyncAPI](dears/contratos/tower-ai-eventos-asyncapi-v2-3-proposta.json)
- TF-03 usa o AsyncAPI para a topologia e a autorização dos recursos do broker. TF-05 usa o OpenAPI para consumir pareamento e ingresso exigindo Nome e Sobrenome, e usa o AsyncAPI para a sessão autenticada. TF-06 e seguintes completam as regras de identidade, turno, ACK, captura e persistência.
- Alteração de formato ou semântica deve modificar a versão de contrato pertinente, os exemplos sanitizados, os consumidores e os testes impactados. A decisão funcional e o aceite permanecem rastreados no DEARS local e na ficha do ticket.

## Reaproveitamento por módulo

| Módulo | Usar como referência comprovada | Adaptar para o projeto final |
| --- | --- | --- |
| Mobile | Kotlin/Compose e AudioRecord do Marco 4. Validação de CA de LanApi e rotina de captura. | Perfil separado, identidade no Keystore, AMQPS/mTLS, serviço em primeiro plano e controles de turno. |
| Processamento | Carregamento local de Whisper e geração de ata em models.py, PDF em meeting_pdf.py e ensaio sintético em ensaio.py. | Ingresso certificado, persistência PostgreSQL, orquestração, revisão de parciais, dreno e histórico local. |
| Broker | Princípios de confirmação e isolamento por identidade do Marco 3. | AMQP 0-9-1 e ACLs por sala/dispositivo conforme RabbitMQ. O transporte MQTT histórico tem outro contrato. |

## Verificação TA01

Na raiz Git:

```powershell
python -B projeto-final/docs/verificar_acervo.py
python -B projeto-final/docs/verificar_fundacao.py validar
.\marco-4\servidor\.venv\Scripts\python.exe -B -m unittest discover -s projeto-final/docs -p test_fundacao.py -v
```

O comando `validar` confere origens separadas, porta local do PostgreSQL, versão dos contratos e os dois campos de perfil. A suíte usa a biblioteca cryptography do ambiente do Marco 4 para credenciais transitórias. Os papéis de processamento e broker são simulados em dois endereços de loopback, com CAs de teste. Ela valida o HTTPS, o TLS na porta do simulador de broker, os marcadores de papel e a recusa de uma cadeia não confiável. O broker de teste dessa suíte fala TLS. O protocolo AMQP, as permissões e o mTLS com certificado de cliente são verificados no TF-03 e TF-05.

Para repetir o teste em dois computadores da LAN, use o mesmo JSON preenchido com os endereços locais e certificados de teste com SAN correspondente. Em cada computador, execute o modo `servir` vinculando à sua interface da sala. De um cliente local, desligue apenas a WAN do ambiente de ensaio e rode o modo `sondar` com a CA de teste. Use terminais dedicados e encerre os simuladores ao final.

```powershell
# No computador de processamento
python -B projeto-final/docs/verificar_fundacao.py --config caminho/ambiente.local.json servir processamento --bind IP_PROCESSAMENTO --cert caminho/processamento.pem --key caminho/processamento-key.pem

# No computador do broker
python -B projeto-final/docs/verificar_fundacao.py --config caminho/ambiente.local.json servir broker --bind IP_BROKER --cert caminho/broker.pem --key caminho/broker-key.pem

# De um cliente na LAN de ensaio
python -B projeto-final/docs/verificar_fundacao.py --config caminho/ambiente.local.json sondar --ca caminho/ca-ensaio.pem
```

A [ficha do TF-01](tickets/TF-01-fundacao.md) guarda a evidência da bancada e a decisão de usá-la no aceite da fundação. O [roteiro de aceite](testes-e-evidencias.md) registra a prova integrada na LAN da sala com WAN desligada para o TF-15.

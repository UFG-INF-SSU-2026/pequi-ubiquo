# Especificação do sistema · Tower AI v2.3

Referência histórica para as salas v2.3. Requisitos, decisões e propostas detalhadas estão no [DEARS v2.3 completo](dears/DEARS-v2.3.md). Os [requisitos funcionais](requisitos-funcionais.md), os [requisitos não funcionais](requisitos-nao-funcionais.md) e os [testes](testes-e-evidencias.md) usam os mesmos identificadores em todo o acervo.

Os oito pontos da auditoria e os conflitos com esta revisão estão na [proposta de rede de sensores acústicos](proposta-rede-sensores-acusticos.md).

A [arquitetura da Beta 1.0](rede-sensores-v3.md) documenta a revisão vigente. As salas usam ingresso v3, captura simultânea e processamento após o encerramento. [Contrato multicanal](transcricao-multicanal.md)

## Propósito e escopo

O Tower AI coordena a palavra em uma reunião presencial, transcreve a fala autorizada e gera uma ata local. O aplicativo e os sensores distribuídos reagem ao turno, à conectividade e à qualidade da captação. No MVP, uma sala é processada por vez. O roteiro da apresentação usa quatro Androids e dois computadores. Um cenário de até dez aparelhos verifica capacidade em ensaio próprio.

A versão usa smartphones como nós físicos. ESP32 e microfones dedicados são possibilidades de evolução. Atribuição de autoria decorre do titular do turno. O microfone autorizado pode captar sons e vozes de terceiros próximos.

## Distribuição dos módulos

| Nó | Interfaces | Responsabilidades |
| --- | --- | --- |
| Android, em mobile/ | HTTPS para pareamento/ingresso no computador de processamento. AMQPS para comunicação com o RabbitMQ | Perfil, Keystore, modos de microfone, controles do turno, transcrição e estado no APK. |
| Computador do broker, em broker/ | AMQP 0-9-1 em TLS mútuo na LAN | RabbitMQ, autenticação por certificado, isolamento por sala, rotas e confirmações do broker. |
| Computador de processamento, em processamento/ | HTTPS local, AMQPS com o broker e interfaces internas para banco, modelos e exportação | Ingresso, autoridade de sessão, PostgreSQL, workers de transcrição/intenção/ata, monitoramento, histórico e PDF. |
| Roteador | LAN da sala | Comunicação local mesmo com a saída WAN desligada. Hosts e SANs são provisionados para os dois computadores. |

Dependências e pesos são preparados antes de operar offline. PostgreSQL e interfaces administrativas permanecem no perímetro de processamento ou de administração correspondente. Os rascunhos do DEARS propõem Kotlin/Compose, Python/FastAPI e SQLAlchemy. O TF-01 registra versões, hardware e comandos de instalação.

## Perfil, ingresso e identidade

- Na primeira abertura, Nome e Sobrenome são obrigatórios e separados, inclusive para o coordenador. Nome aceita o prenome composto inteiro. Sobrenome aceita um ou mais sobrenomes. O nome de exibição deriva dos campos e a identidade autenticada usa IDs próprios.
- A aplicação de processamento exibe um código de pareamento presencial, temporário e de uso único. O coordenador valida o serviço HTTPS, informa o código e vincula sua chave do APK à autorização de criar sala. A criação gera uma chave de ingresso separada do pareamento.
- O participante confirma ciência sobre captura e retenção e envia pelo HTTPS o perfil, a chave da sala e o CSR. A chave privada fica no Keystore. O servidor valida e provisiona certificado individual e permissões. O APK usa AMQPS/mTLS e recupera o estado oficial. Aprovação de entrada e detalhes de validade e tentativas seguem o TF-05.
- A origem autenticada e o recurso de ingresso determinam a identidade. A autorização de domínio ainda verifica papel, sala, turno e versão. O nome pode coincidir entre usuários e é dado de apresentação e resolução de fala.

## Estados da sala

| Estado | Comportamento |
| --- | --- |
| WAITING | Sala criada, ingresso permitido e microfones desligados. START autorizado abre reunião. END autorizado pode iniciar finalização. |
| ACTIVE | Início e retomada concedem a palavra ao coordenador elegível. A sala pode ter titular, estar em transferência ou aguardar titular. |
| PAUSED | Revogar e interromper áudio e telemetria. Reconciliar frames aceitos e preservar o texto. |
| RECOVERING | Invalidar concessões antigas, reconciliar sessões e lacunas e suspender nova captura. Voltar por pausa conciliada ou encaminhar para finalização. |
| FINALIZING | Bloquear novas concessões, revogar, fixar cortes, drenar todos os turnos e gerar o snapshot de ata. |
| FINALIZATION_FAILED | Preservar material reconciliado. Permitir nova tentativa ou a finalização parcial explicitamente autorizada. |
| CLOSED | Snapshot e PDF persistidos. A chave de ingresso é invalidada. Revisão cria uma versão local rastreável. |

O orquestrador serializa as mudanças por sala. A versão da sala e a versão do token identificam estados e concessões. No handoff, valida-se o destino antes de revogar e concede-se uma nova versão após ACK de parada ou reconciliação segura. A expiração do lease aciona revogação e mantém o bloqueio. O destino libera a indicação de fala depois de confirmar captura pronta com o token vigente. O recibo representa a maior sequência contígua persistida e informa separadamente o corte, o último frame tentado e as lacunas.

## Controle de fala e resolução nominal

- **Passagem manual.** Na sala ativa, o coordenador pode dirigir a palavra mesmo fora de seu turno. O titular pode escolher um próximo integrante. O painel rolável mantém a escolha local até a confirmação. “Ninguém / voltar” fecha o painel preservando o turno.
- **Passagem por voz.** Comando explícito em trecho completo e estável. A passagem automática exige o campo Nome inteiro na ordem cadastrada, ao menos um sobrenome do campo Sobrenome e destino único e elegível. Normalização preserva a grafia de exibição. Uma partícula isolada é insuficiente.
- **Informação faltante ou ambiguidade.** Se apenas uma pessoa corresponder a um comando incompleto, pedir a parte faltante. Se houver vários compatíveis, inclusive homônimos desconectados, preservar o turno e mostrar a lista somente no celular do titular solicitante. O servidor revalida identidade, candidato, disponibilidade e turno na confirmação. Um turno novo invalida a solicitação anterior.
- **Encerrar a própria fala.** O participante titular pede pela tela ou por voz e confirma no APK. Encerra o turno e devolve a palavra ao coordenador disponível. Se ele estiver indisponível, a sala aguarda sem orador, o coordenador é avisado e uma nova ação autorizada concede a palavra. A pessoa segue na sala e o áudio já admitido é reconciliado.
- **Encerrar a reunião.** Ação privativa do coordenador, com confirmação pela tela. Para abrir o aviso por voz, exige-se comando explícito de finalização e coordenador titular. Uma frase genérica como “estou encerrando” preserva a sala. Um pedido nominal completo continua sujeito ao fluxo de passagem.

Exemplo de perfil e aceite. Nome **Maria Eduarda** e Sobrenome **Oliveira Costa**. “Maria Eduarda Costa” satisfaz a forma nominal. “Maria Costa” pede o Nome completo se for a única correspondência compatível. “Maria Eduarda” pede um sobrenome.

## Dados, contratos e processamento

| Fronteira | Fluxo |
| --- | --- |
| HTTPS de pareamento e ingresso | Rascunhos do DEARS usam `POST /v2/coordinator/pairing/redeem`, `POST /v2/rooms` e `POST /v2/rooms/{room_id}/join`. Nome e Sobrenome são enviados como `given_name` e `family_name`. Certificados e autorização são individuais. |
| AMQP de entrada e controle | Vhost por sala, exchange de ingresso por dispositivo e filas de controle e transcrição autorizadas. Comandos incluem versão esperada. HANDOFF de titular e RELEASE_TURN vinculam o turno e a versão do token. Eventos privados de esclarecimento seguem a fila de controle do solicitante. |
| Áudio ativo | PCM16 little-endian, mono, 16 kHz. Frames regulares de 500 ms com 16.000 bytes, permitindo último frame curto. Metadados identificam sala, turno, versão, sequência e offset. Só áudio admitido chega ao STT. |
| Telemetria passiva | RMS em dBFS e VAD, com cadência inicial de 1 a 2 s. Amostras PCM passivas são descartadas no aparelho. Sala sem titular informa espera. Em turno ativo, atividade passiva recente combinada com silêncio persistente no titular pode gerar aviso ao coordenador. |
| Transcrição e intenção | Whisper large-v3-turbo via faster-whisper/CTranslate2. Janela útil inicial de cerca de 2 s, inferência periódica e janela adaptativa inicial de 6–20 s. O APK substitui hipóteses parciais pela revisão e exibe segmentos finais persistidos. Texto estável alimenta intenção candidata, validada pelo orquestrador. |
| Persistência | PostgreSQL registra sala, identidades, turnos, segmentos, snapshots, versões e inbox/outbox. PCM admitido fica em armazenamento temporário transacional. Idempotência por mensagem, turno/seq e segmento impede efeitos duplicados. |
| Dreno e ata | Reconciliar corte de cada turno, aguardar finais persistidos e sinalizar lacunas. O Qwen2.5-7B-Instruct sintetiza o snapshot final localmente. Validar estrutura, conteúdo e referências. Persistir metadados, completude, versão e hash do PDF. |
| Consulta e exportação | A chave de histórico entregue ao coordenador na criação autoriza consulta, exportação e publicação de correções da própria sala no computador de processamento. Cada correção gera um novo PDF com vínculo à versão anterior. |

Após o encerramento, o áudio é retido por 1 dia, a transcrição separada por 7 dias e as atas por 90 dias. A telemetria de captação é temporária e tem limite de 1 dia. A transcrição incorporada no PDF segue os 90 dias da ata para preservar o PDF publicado e seu SHA-256. [Decisão e verificação](tickets/TF-13-historico-e-retencao.md)

A entrega ao broker, o ACK do consumidor após persistência e o recibo de admissão durável à origem têm significados distintos. O TF-06 estabiliza a semântica de corte e validade do turno. O TF-08 define o que o APK pode retransmitir e o que o sistema registra como lacuna.

A versão documental é 2.3 e o envelope AMQP proposto usa `schema_version=2`. O TF-01 define como versionar os contratos durante a implementação. [OpenAPI local](dears/contratos/tower-ai-ingresso-openapi-v2-3-proposta.json) · [AsyncAPI local](dears/contratos/tower-ai-eventos-asyncapi-v2-3-proposta.json)

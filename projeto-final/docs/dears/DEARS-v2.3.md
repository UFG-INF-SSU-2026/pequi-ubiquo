# Documento de Especificação Arquitetural e Requisitos de Sistema

Cópia integral da revisão v2.3 consolidada em 29/11/2026. A edição local preserva o texto da especificação, as tabelas, os exemplos de contrato e os anexos. Os diagramas HTML podem ser abertos em um navegador a partir da pasta `diagramas/`.

[Acervo](../ACERVO.md) · [Histórico](historico-de-decisoes.md) · [Estratégia de testes automatizados](../testes-automatizados.md)

A evolução do fluxo de sala está documentada na [arquitetura da rede de sensores v3](../rede-sensores-v3.md).

**DEARS v2.3 — Cadastro nominal, controle de fala e plano de aceite · 29/11/2026**

> O projeto final evolui a base testada do Marco 4. A apresentação do Pequi Ubíquo em 04/12/2026 inclui quatro Androids físicos, RabbitMQ, ingresso certificado, troca nominal de palavra por voz e aviso de qualidade da captação com decisão do coordenador. O PDF é baixado exclusivamente pela aplicação de processamento no computador que o gera. A entrega consolidada está indicada para 11/12/2026. Os modelos da seção 16 são propostas para revisão. O controle de fala inclui transferência manual pelo coordenador ou titular, encerramento confirmado da fala de um participante e finalização da reunião reservada ao coordenador. O coordenador é habilitado a criar a sala por pareamento presencial com código de uso único exibido no computador de processamento. Os celulares e os dois computadores operam na mesma LAN, inclusive com a saída para a internet desligada. O RabbitMQ roda em computador dedicado. Ingresso, PostgreSQL e geração da ata ficam no computador de processamento. A v2.3 usa os campos obrigatórios Nome e Sobrenome desde a primeira abertura. Para a passagem automática por voz, o comando inclui todo o conteúdo de Nome e pelo menos um sobrenome do campo Sobrenome.

## Sumário

- [1. Visão geral do sistema](#1-visão-geral-do-sistema)
- [2. Proposta conceitual de hardware — fora do escopo](#2-proposta-conceitual-de-hardware--fora-do-escopo)
- [3. Requisitos do sistema](#3-requisitos-do-sistema)
- [4. Arquitetura de referência](#4-arquitetura-de-referência)
- [5. Máquina de estados da sala](#5-máquina-de-estados-da-sala)
- [6. Captura incremental, controle de turno e multissensoriamento](#6-captura-incremental-controle-de-turno-e-multissensoriamento)
- [7. Topologia RabbitMQ e contratos de mensagens](#7-topologia-rabbitmq-e-contratos-de-mensagens)
- [8. Encerramento e estrutura da ata](#8-encerramento-e-estrutura-da-ata)
- [9. Acervo de estudo — modelos e runtimes de IA](#9-acervo-de-estudo--modelos-e-runtimes-de-ia)
- [10. Acervo de estudo — segurança e ingresso certificado](#10-acervo-de-estudo--segurança-e-ingresso-certificado)
- [11. Persistência, confiabilidade e recuperação](#11-persistência-confiabilidade-e-recuperação)
- [12. Validação experimental e plano de implementação](#12-validação-experimental-e-plano-de-implementação)
- [13. Referências de estudo e decisões vigentes](#13-referências-de-estudo-e-decisões-vigentes)
- [14. Parecer, avaliação arquitetural e pauta de melhorias](#14-parecer-avaliação-arquitetural-e-pauta-de-melhorias)
- [15. Casos de uso e ciclo de vida da reunião](#15-casos-de-uso-e-ciclo-de-vida-da-reunião)
- [16. Modelos de arquitetura propostos](#16-modelos-de-arquitetura-propostos)

## 1. Visão geral do sistema

O **Tower AI** é um sistema distribuído local para captura coordenada de áudio em reuniões presenciais, transcrição incremental em quase tempo real e geração automatizada de atas estruturadas em PDF. Opera na rede interna da sala com APKs Android, RabbitMQ em um computador dedicado e modelos de IA locais no computador de processamento. A LAN pode operar sem acesso à internet.

- **Controle de fala.** No máximo um dispositivo por sala possui concessão vigente. O coordenador e o titular podem dirigir a palavra pela interface. O titular também pode usar um comando por voz. A passagem automática exige todo o conteúdo de Nome e pelo menos um sobrenome do campo Sobrenome. Esclarecimentos de nome ficam no celular de quem iniciou a troca. Um participante titular pode confirmar o fim da própria fala, devolvendo a palavra ao coordenador se ele estiver disponível.
- **Sensoriamento acústico cooperativo leve:** os demais smartphones extraem RMS em dBFS e VAD localmente. O orquestrador cruza atividade vocal passiva recente com silêncio persistente do microfone ativo e avisa o coordenador sobre possível falha de captação. O coordenador decide a intervenção. As amostras passivas permanecem nos aparelhos e a telemetria fica fora da transcrição e da ata.
- **Transcrição ao vivo:** frames de áudio de 500 ms, janelas adaptativas e resultados parciais revisáveis e finais persistidos.
- **Segurança:** chave temporária de ingresso, identidade individual, autorização por papel e canais TLS autenticados por certificados.
- **Resultado:** ata em PDF persistida no computador de processamento. Somente a aplicação nesse computador disponibiliza o arquivo para salvamento.

A atribuição de autoria é baseada na posse do token de fala, não em biometria vocal. O microfone ativo pode captar terceiros próximos: a identidade física do falante não é garantida.

## 2. Proposta conceitual de hardware — fora do escopo

Uma evolução possível utiliza microfones MEMS/I2S conectados diretamente a ESP32 ou múltiplos nós embarcados distribuídos. Cada canal atuaria como transdutor físico dedicado, com coleta simultânea e chaveamento lógico/físico, reduzindo a dependência de interfaces gráficas. MQTT/ESP-NOW exigiria gateway ou adaptação do protocolo atual.

**Delimitação.** A versão usa smartphones como nós sensores físicos. Avaliar a cooperação pelo aviso de qualidade da captação, pela saúde dos dispositivos e pela resposta visível no APK do coordenador. A evolução com ESP32 permanece registrada nesta seção.

## 3. Requisitos do sistema

### 3.1 Requisitos funcionais (RF)

| ID | Requisito | Critério de aceitação |
| --- | --- | --- |
| RF01 | Criação de sala e chave | Coordenador com Nome e Sobrenome preenchidos habilita sua identidade por pareamento presencial, usando um código de uso único exibido na aplicação de processamento. Com essa autorização cria a sala. O servidor gera uma chave de ingresso distinta para os participantes, que ingressam com Nome e Sobrenome preenchidos e identidade individual. |
| RF02 | Controle manual | Coordenador inicia, pausa, retoma e confirma o encerramento da reunião pelo APK. |
| RF03 | Preservação em pausa | Interromper captura e telemetria, consolidar frames admitidos, preservar texto, sem gerar ata. |
| RF04 | Exclusão mútua | No máximo um token vigente; frames aceitos apenas se autorizados. Início/retomada pelo coordenador. |
| RF05 | Passagem e retorno por voz | Transferência automática por voz exige comando explícito com o campo Nome completo, pelo menos um sobrenome cadastrado e uma correspondência elegível. O orquestrador resolve o destino antes da revogação. O titular pode solicitar retorno explícito ao coordenador. Ver RF20 e seção 6.4.1. |
| RF06 | Sensoriamento passivo | Nós sem token enviam RMS/VAD por dispositivo. O PCM passivo permanece no aparelho e a telemetria fica fora do corpus da ata. |
| RF07 | Encerramento manual/verbal | Somente o coordenador encerra a reunião, com confirmação no APK. O comando verbal exige pedido explícito de finalizar a reunião e coordenador como titular, conforme a seção 6.4. |
| RF08 | Ata PDF | Após dreno, gerar resumo, tópicos, decisões, plano de ação, responsáveis e prazos citados. |
| RF09 | Transferência manual | Na sala ativa, o coordenador pode transferir ou recuperar a palavra. O titular pode escolher manualmente um próximo integrante elegível. O painel exibe lista rolável e exige confirmação da escolha. Fechar o painel ou escolher “Ninguém / voltar” preserva o turno e não envia comando. |
| RF10 | Confirmação de atuação | ACK de revogação/concessão automático e obrigatório; alertar o novo orador somente com captura pronta e token válido. Não exigir aceitação humana no fluxo vigente (UC05, seção 15). |
| RF11 | Reconexão | Recuperar estado oficial sem retomar token antigo. |
| RF12 | Monitoramento | Exibir presença, heartbeat e atividade acústica agregada. Avisar o coordenador ao detectar sinais de possível falha na captação, cruzando atividade dos passivos com silêncio persistente do ativo. O coordenador decide se intervém. |
| RF13 | Transcrição ao vivo | Exibir texto parcial revisável e definitivo, associado ao turno. |
| RF14 | Acesso ao PDF | Notificar a conclusão conforme a autorização. Permitir baixar ou salvar o PDF exclusivamente pela aplicação de processamento no computador onde o arquivo foi gerado. |
| RF15 | Revisão humana | Permitir correção/publicação de nova versão de ata com rastreabilidade. |
| RF16 | Histórico | Consultar reuniões e atas conforme permissão e retenção. A exportação do PDF segue a restrição local do RF14. |
| RF17 | Recuperação | Recuperar sessão interrompida, reconciliar frames e informar lacunas. |
| RF18 | Transparência | Informar captura, finalidade e retenção no ingresso e indicar microfone/modo durante sessão. |
| RF19 | Perfil nominal obrigatório | Na primeira abertura, cada pessoa, inclusive o futuro coordenador, preenche Nome e Sobrenome em campos separados. Um nome composto é informado inteiro em Nome. O campo Sobrenome aceita um ou mais sobrenomes. O APK salva os valores localmente e exige ambos preenchidos antes de parear, criar ou ingressar. O nome de exibição resulta da composição dos dois campos e fica associado à identidade individual. |
| RF20 | Resolução nominal e desambiguação | Resolver o destino pelo cadastro e identificador. Para uma transferência automática, o texto deve incluir integralmente o campo Nome e ao menos um sobrenome do campo Sobrenome. Se faltar parte de Nome ou o sobrenome e houver uma única correspondência compatível, pedir a informação faltante somente ao titular. Em ambiguidade, exibir os candidatos exclusivamente no celular de quem deu o comando. Ele confirma um candidato elegível e o servidor revalida solicitante, escolha e turno. Ausência ou indisponibilidade mantém o titular e gera orientação privada. |
| RF21 | Encerramento voluntário do próprio turno | O participante titular pode pedir o fim da própria fala pelo APK ou por comando verbal explícito. A interface exige confirmação e permite desistir. Ao confirmar, o turno termina e a palavra volta apenas ao coordenador disponível. Se ele estiver indisponível, avisá-lo e aguardar sem orador até nova ação autorizada. O participante permanece na sessão e o texto já admitido é preservado. O coordenador administra a reunião e usa a finalização da chamada. |

### 3.2 Requisitos não funcionais (RNF)

| ID | Categoria | Especificação |
| --- | --- | --- |
| RNF01 | Operação local | Pareamento, ingresso, mensageria, persistência, inferência e salvamento do PDF funcionam entre os celulares e os dois computadores na mesma LAN, com a saída para a internet desligada. Modelos, dependências e certificados são preparados localmente antes da execução. |
| RNF02 | Android | APK nativo, AudioRecord e foreground service microphone, permissões explícitas. |
| RNF03 | Mensageria | Operar eventos de domínio via AMQP 0-9-1/TLS e usar HTTPS local para ingresso e credenciais. A aplicação de processamento acessa o PDF por interface local do mesmo computador. |
| RNF04 | Desempenho | Frames 500 ms, primeira parcial em até 3 s, latência de parcial contínua p95 até 3 s, metas experimentais (seção 6). |
| RNF05 | Isolamento da ata | Telemetria jamais integra corpus, prompt ou evidências da ata. |
| RNF06 | Autenticação/autorização | Identidade individual, vínculo à sala e privilégio mínimo por papel/dispositivo. |
| RNF07 | Confiabilidade | Idempotência, deduplicação, ordenação por turno, publisher confirms e ACK após persistência. |
| RNF08 | Persistência | Estado transacional, transcrições finais, recuperação e outbox. |
| RNF09 | Canal seguro | TLS 1.2/1.3, validação de certificado e hostname/SAN; mTLS para broker; proteção em repouso. |
| RNF10 | Observabilidade | Logs estruturados sem segredos/áudio; métricas de latência, filas, falhas, GPU. |
| RNF11 | Retenção | Política configurável de descarte de áudio, texto, telemetria e PDF. |
| RNF12 | Turno | Meta de handoff p95 até 2 s após intenção validada, em LAN saudável; medir também latência desde a fala. |
| RNF13 | Capacidade | MVP de uma sala, com limite de ingresso configurável. A apresentação utiliza quatro Androids físicos. O plano experimental inclui um cenário com até dez dispositivos. |
| RNF14 | Fidelidade | Ata baseada em segmentos finais; não inventar informações; evidências rastreáveis. |
| RNF15 | Compatibilidade | Android 10+ como alvo inicial proposto, validar versões e restrições. |
| RNF16 | Integridade | Nenhuma lacuna silenciosa; fechamento incompleto identificado e autorizado. |

## 4. Arquitetura de referência

### 4.1 Componentes

| Componente | Tecnologia proposta | Responsabilidade |
| --- | --- | --- |
| Tower AI Client | Kotlin, Jetpack Compose, AudioRecord, Android Keystore | Perfil inicial com Nome e Sobrenome em campos separados, lista de integrantes, captura, sensores passivos, controles, avisos autorizados, transcrição ao vivo e estado de geração da ata. |
| Serviço de ingresso | Python/FastAPI, HTTPS e CA privada | Rodar no computador de processamento. Validar pareamento presencial do coordenador, gerar e validar chave de ingresso da sala e provisionar identidades e certificados. |
| RabbitMQ | AMQP 0-9-1 / AMQPS | Rodar no computador dedicado ao broker. Encaminhar os fluxos de entrada, áudio, telemetria, controle, resultados e ata entre APKs e computador de processamento pela LAN. |
| Orquestrador / validador | Python, aio-pika ou Pika | Autoridade de sessão e token, validação de ingressos, resolução nominal determinística, persistência, aviso de qualidade da captação e recuperação. |
| Worker STT | faster-whisper + CTranslate2 + Whisper large-v3-turbo | Buffer por turno, inferência incremental, parciais e finais. |
| Worker de intenção | Regras + Qwen2.5-7B-Instruct como fallback | Classificar intenção candidata e extrair expressão nominal mencionada do texto estável; não escolhe identidade nem altera estado diretamente. |
| Worker de ata | Qwen2.5-7B-Instruct, Ollama ou llama.cpp | Síntese baseada em snapshot de transcrições finais, JSON validado. |
| Renderização PDF | ReportLab | Gerar PDF local a partir de JSON. A aplicação de processamento disponibiliza o salvamento exclusivamente no computador que gerou o arquivo. |
| Persistência | PostgreSQL + SQLAlchemy no computador de processamento, com repositório de arquivos local | Sessões, turnos, frames temporários, texto, outbox, metadados e atas. |
| Infraestrutura | Docker Compose; GPU NVIDIA/CUDA | Implantação local e observabilidade. |

### 4.2 Diagrama visual da arquitetura

[Diagrama · Arquitetura na LAN](diagramas/tower-ai-arquitetura-lan-v2-2.html)

Os resultados de STT, intenção e conclusão da ata retornam ao orquestrador pelo RabbitMQ. Somente áudio admitido chega ao STT. O aviso de captação nasce no monitoramento da sala. O worker de ata consome o snapshot final. A aplicação de processamento lê o PDF local para exportação no host. O ingresso HTTPS e os certificados estão na seção 10.

### 4.3 Implantação da sala

| Nó | Responsabilidade e acesso |
| --- | --- |
| Celulares Android | Conectam-se à LAN da sala. Usam HTTPS no computador de processamento para pareamento e ingresso, e AMQPS no computador do broker para eventos, captura e controle. |
| Computador do broker | Executa RabbitMQ e encaminha mensagens entre os APKs e o computador de processamento. Aplica autenticação e permissões do broker por identidade e recurso. |
| Computador de processamento | Hospeda o serviço HTTPS de ingresso, o orquestrador, PostgreSQL, modelos locais e aplicação de geração e exportação da ata. PostgreSQL é acessado pelos serviços desse computador. O PDF é salvo pela aplicação de processamento no próprio host. |
| Roteador da sala | Mantém a comunicação local entre os aparelhos, com ou sem saída para a internet. A implantação provisiona endereços locais e certificados válidos para os dois computadores. |

## 5. Máquina de estados da sala

[Diagrama · Estados da sala](diagramas/tower-ai-estados-v2.html)

| Estado | Comportamento | Transições permitidas |
| --- | --- | --- |
| WAITING | Sala criada antes de START; ingresso permitido; microfones MODE\_OFF. Distingue-se de PAUSED, que pressupõe reunião já iniciada. | ACTIVE, FINALIZING |
| ACTIVE | O primeiro token cabe ao coordenador. A sala pode ter titular, estar em transferência ou aguardar sem orador. PCM ativo é admitido para o titular vigente e os demais aparelhos aptos publicam telemetria passiva. | PAUSED, FINALIZING, RECOVERING |
| PAUSED | Revogar token, parar captura/telemetria e drenar frames aceitos; preservar conteúdo. | ACTIVE, FINALIZING, RECOVERING |
| RECOVERING | Invalidar concessões antigas, reconciliar estado e lacunas, suspender nova captura. | PAUSED, FINALIZING |
| FINALIZING | Parar captura, drenar todos os turnos, gerar snapshot e ata. | CLOSED, FINALIZATION\_FAILED |
| FINALIZATION\_FAILED | Lacuna irrecuperável ou erro de geração; preservar dados. | FINALIZING (retry ou fechamento parcial autorizado) |
| CLOSED | PDF persistido, chave de ingresso invalidada, sessão encerrada. | Terminal; revisões de ata não reabrem captura. |

O orquestrador mantém room\_version monotônica. Transições são transacionais, autorizadas por papel e idempotentes. RESUME exige pausa reconciliada e coordenador disponível. Heartbeats não acústicos podem continuar quando microfones estão desligados.

## 6. Captura incremental, controle de turno e multissensoriamento

### 6.1 Nova proposta de transcrição em quase tempo real

[Diagrama · Transcrição incremental](diagramas/tower-ai-transcricao.html)

Whisper large-v3-turbo não é streaming nativo: o sistema implementará a camada de streaming mediante reprocessamento de janelas móveis com contexto. Não mudar o modelo.

1. AudioRecord captura PCM signed 16-bit little-endian, mono, 16 kHz.
2. Publicar frames binários de 500 ms (16.000 bytes); último frame pode ser menor. Metadados AMQP incluem turno, versão, sequência e offset de amostras.
3. Orquestrador/validador verifica identidade, token e sequência, persiste frame temporário e encaminha por outbox à fila interna de áudio.
4. STT mantém buffer por room\_id + turn\_id, reordena por chunk\_seq e inicia decodificação após aproximadamente 2 s de fala útil. Repetir em cadência aproximada de 1 s, se houver capacidade.
5. Usar janela de contexto móvel adaptativa de 6–20 s como faixa inicial, com sobreposição, VAD e timestamps. Nunca perder trecho instável ao deslizar a janela nem misturar turnos.
6. Publicar TRANSCRIPT\_PARTIAL com segment\_id e revision crescente. APK substitui hipótese anterior em vez de concatenar.
7. Consolidar TRANSCRIPT\_FINAL por estabilidade entre decodificações sucessivas (por exemplo, LocalAgreement) ou dreno do turno. Persistir uma única vez; deduplicar por segmento e offsets.
8. Em silêncio, evitar inferências desnecessárias. Em sobrecarga, preservar frames admitidos e reduzir frequência das parciais, indicando atraso; nunca ocultar perda.

### 6.2 Parâmetros vigentes e metas

| Indicador | Parâmetro / meta inicial |
| --- | --- |
| Transmissão | Frames de 500 ms, 2 mensagens/s por orador. |
| Primeira janela útil | Aproximadamente 2 s. |
| Cadência da inferência | Aproximadamente 1 s. |
| Contexto adaptativo | 6–20 s, ajustar por benchmark. |
| Primeira parcial | Até 3 s após início da fala (avaliar p95). |
| Latência contínua | p95 até 3 s para parciais. |
| Transporte via broker | p95 até 100 ms na LAN, medir com TLS e confirms. |
| Handoff | p95 até 2 s após intenção validada; medir tempo desde a fala separadamente. |
| Integridade | Nenhuma perda silenciosa; contabilizar gaps. |

Áudio PCM mono 16 kHz/16 bits: 32 KB/s ou 256 kbps; 115,2 MB/h sem overhead. Base64 aumentaria o volume aproximadamente em um terço. Manter conexões persistentes, publicar com confirmações assíncronas, sem abrir conexão a cada frame.

A latência de transporte é apenas uma parcela do tempo total: captura + broker + validação/persistência + espera de janela + inferência + publicação do resultado. O custo de reprocessar janelas sobrepostas pode superar o custo de inferir uma vez por trecho; medir tempo por decodificação e atraso acumulado. Se necessário ajustar cadência, janela, precisão e concorrência. A meta é tempo real percebido, não garantia de tempo real rígido.

### 6.3 Protocolo de exclusão mútua

[Diagrama · Protocolo de turnos](diagramas/tower-ai-token-v2-2.html)

**Invariante:** no máximo uma concessão vigente por sala. Intervalos sem orador são permitidos. O token vincula sala, dispositivo, turno, versão monotônica e lease; não é a chave de acesso.

- START/RESUME: validar presença do coordenador e emitir GRANT\_TOKEN em novo turno; demais entram em MODE\_PASSIVE\_SENSING.
- Handoff: serializar solicitações concorrentes, enviar REVOKE\_TOKEN ao titular, aguardar ACK\_REVOKED com último frame publicado/confirmado. O titular para captura ativa e passa a passivo.
- Fixar corte de sequência e nova versão em transação. GRANT\_TOKEN ao destinatário disponível; ACK\_ACTIVE automático confirma captura efetivamente pronta e concessão válida. APK sinaliza autorização de fala somente após essa condição, sem exigir botão de aceitação humana. Se ativação falhar, não emitir ACK nem alerta de prontidão; recuperar conforme protocolo. Ver UC05 e seção 15.3.
- Na ausência de ACK, invalidar a concessão para novos eventos ativos no backend e manter bloqueada a próxima concessão até confirmação de parada ou reconciliação segura. Expirar o lease aciona a revogação. Um lease expirado por si só mantém o bloqueio.
- A bancada utiliza heartbeat de 2 s e lease de 6 s. O APK ancora o prazo no relógio monotônico ao enviar o heartbeat e confere o nonce e a sessão no GRANT ou RENEW. Um retorno atrasado de outra sessão preserva o microfone parado. O APK para a captura ao perder conexão ou atingir o limite.
- Destinatário indisponível. Revalidar antes de revogar. Se a indisponibilidade surgir após a revogação, manter a sala sem um novo titular até uma decisão autorizada. Na devolução voluntária, o único destino automático é o coordenador elegível.

O backend garante admissões autorizadas, não controle físico de microfones de dispositivos comprometidos. Captura fora do aplicativo não é governável pelo token.

### 6.3.1 Ações na interface e autorização

- **Passar a palavra.** Na sala ACTIVE, o coordenador pode escolher o próximo orador mesmo enquanto outra pessoa fala. O titular vigente também pode escolher o próximo orador pelo seu APK. O painel sobreposto apresenta uma lista rolável de integrantes da sala, com disponibilidade e identificação suficiente para distinguir homônimos. O usuário marca um destino elegível e confirma. A escolha usa o identificador do dispositivo exibido e passa pelas mesmas validações e pelo mesmo protocolo da troca por voz.
- **Ninguém / voltar.** Abrir o painel, navegar na lista, marcar um nome ou sair sem confirmar são ações locais. “Ninguém / voltar” fecha o painel e preserva o turno. Voltar pelo sistema ou fechar o painel tem o mesmo efeito. A interface envia o comando somente ao confirmar um destinatário.
- **Encerrar minha fala.** O participante titular pode encerrar o próprio turno pela interface ou pedir explicitamente por voz. Nos dois casos, o APK pergunta “Encerrar sua fala?” e explica a devolução ao coordenador. Fechar o aviso mantém o turno. A confirmação vale para o turno exibido e perde efeito se a concessão mudar. O orquestrador resolve o coordenador da sala como destino, encerra o turno anterior e, quando o coordenador estiver elegível, concede a palavra com novo token. A ação preserva o vínculo do participante à sala e o conteúdo admitido. O ex-titular segue no modo passivo se a reunião continuar ACTIVE.
- **Conflitos e disponibilidade.** O servidor revalida o estado, o turno e os papéis no momento da ação. Se o destino de uma transferência escolhida estiver indisponível antes da revogação, preservar o turno atual e devolver o estado à interface. Se a indisponibilidade ocorrer após a revogação, informar a transição e evitar concessão a uma pessoa diferente por conta própria. Em PAUSE ou END, qualquer resposta tardia fica restrita à reconciliação do turno. Duplicatas correlacionadas não voltam a operar sobre um turno posterior.
- **Devolução excepcional.** Se o coordenador estiver indisponível, encerrar o turno confirmado, manter a sala ACTIVE sem orador, avisar o coordenador pelo canal autorizado ou ao recuperar o estado e aguardar nova ação autorizada. A reconexão por si só não concede a palavra. O coordenador, como administrador, tem os controles “Passar a palavra” e “Finalizar a reunião”; o fim voluntário do próprio turno é uma ação de participante.

O controle “Encerrar minha fala” trata o turno individual. “Encerrar reunião” é uma ação administrativa com efeitos próprios sobre pausa da captura, dreno de todos os turnos e geração da ata.

### 6.4 Comandos verbais

O classificador retorna NONE, HANDOFF, RETURN\_TO\_COORDINATOR, RELEASE\_TURN ou END. O STT sinaliza uma fronteira de fala quando tem texto estável e pelo menos 1 s de silêncio no áudio admitido após o último termo. As regras reconhecem a ativação no início da fala, com as variantes escritas `Tower` e `Tauer`. O worker usa finais recentes e envia o candidato com os segmentos de evidência. O orquestrador valida papel, turno, versões, elegibilidade e nome no cadastro antes de agir. O Qwen local pode complementar formulações de transferência explícita preservando o nome ouvido.

Exemplos: "Tower, passe a palavra para Maria Costa", "Tower, devolva a palavra ao coordenador", "Tower, encerre a reunião". Nomes ambíguos, negações e citações preservam o turno até uma ação válida. END requer coordenador titular e confirmação no APK. O pedido tem prazo de 8 s para classificação e a confirmação ou seleção tem validade de 20 s. A autoridade do turno e do estado permanece no orquestrador.

“Tower, encerrar minha fala”, dito por participante titular, gera RELEASE\_TURN e abre a confirmação do RF21. A devolução explícita “Tower, devolva a palavra ao coordenador” aciona RETURN\_TO\_COORDINATOR. Para o coordenador, um pedido explícito de finalizar a reunião abre a confirmação de END. Expressões como “estou encerrando” preservam o turno. Um pedido inequívoco para passar a palavra a alguém segue o fluxo HANDOFF. A confirmação do APK vincula escolha, versão e titular ao pedido.

#### 6.4.1 Identificação nominal e resolução de destinatários — decisão aprovada

[Diagrama · Cadastro e resolução nominal](diagramas/tower-ai-resolucao-nominal-v2-3.html)

Na primeira abertura do APK, todos os usuários, inclusive o futuro coordenador, informam Nome e Sobrenome em campos obrigatórios. O usuário indica a separação entre os campos. Nome recebe todo o prenome, inclusive se composto. Sobrenome pode conter um ou mais sobrenomes. Preservar ambos como digitados no perfil local e no servidor, descartando espaços nas bordas na validação. Um campo vazio ou só com espaços deixa o perfil incompleto e impede pareamento, criação ou ingresso. Vincular os campos a participant\_id e device\_id autenticados. Derivar full\_name dos dois campos para exibir na sala e na ata. Nomes são autodeclarados e identidades autenticadas controlam o acesso.

A passagem automática exige todas as palavras do campo Nome, na ordem cadastrada, seguidas por pelo menos um sobrenome informado no campo Sobrenome. O orquestrador avalia a expressão de um trecho completo e estável da transcrição. Compara palavras inteiras após normalizar Unicode, caixa, acentos e espaços e pode omitir sobrenomes intermediários na comparação. Partículas como de, da e dos podem integrar um sobrenome. Uma partícula isolada é insuficiente. Os limites entre Nome e Sobrenome vêm do perfil, inclusive quando o primeiro campo é composto. A busca considera todos os perfis da sala, e a disponibilidade é verificada separadamente.

- **Uma correspondência com Nome inteiro e pelo menos um sobrenome.** Resolver participant\_id e dispositivo elegível. Validar turno, token e disponibilidade e confirmar que o destino é diferente do titular. Revalidar em transação antes de conceder.
- **Uma correspondência com informação incompleta.** Pedir ao titular a parte faltante. Se o comando mencionar só parte do campo Nome, pedir o Nome cadastrado completo. Se faltar sobrenome, pedir um sobrenome. O aviso fica no mesmo celular e preserva o turno.
- **Nenhuma correspondência.** Informar o titular que deu o comando, pedir um nome mais específico e preservar o turno.
- **Duas ou mais correspondências.** O servidor envia os nomes compatíveis exclusivamente ao celular do titular que fez a solicitação. O próprio titular seleciona e confirma um candidato elegível. Para homônimos completos, mostrar identificação suficiente para distinguir os IDs da sala. Outros aparelhos, inclusive o coordenador quando ele não é o solicitante, ficam fora desse aviso. Preservar o turno até o servidor validar o candidato e confirmar que o dispositivo solicitante ainda é o titular. Fechar a lista, perder o turno ou deixar a seleção vencer encerra o esclarecimento. O controle manual independente do coordenador segue o RF09.
- Nome encontrado, mas alvo indisponível: avisar e manter token; não escolher outro automaticamente. Erros de STT podem gerar sugestões aproximadas, nunca uma transferência automática por similaridade. Após nova tentativa, revalidar turno, versão e estado. Coordenador e titular podem resolver o próximo destino na lista manual conforme RF09.

A tabela usa dois perfis. Nome **Maria Eduarda**, Sobrenome **Oliveira Costa** e Nome **Maria Fernanda**, Sobrenome **Oliveira Lima**.

| Expressão verbal | Resolução esperada |
| --- | --- |
| Maria Eduarda Costa | Pode passar automaticamente à Maria Eduarda Oliveira Costa se ela for a única candidata compatível e estiver elegível. |
| Maria Fernanda Lima | Pode passar automaticamente à Maria Fernanda Oliveira Lima no mesmo critério. |
| Maria Costa | Para o perfil Maria Eduarda, falta parte de Nome. Se ela for a única candidata, pedir o Nome cadastrado completo e preservar o turno. |
| Maria Eduarda | Falta um sobrenome. Pedir o sobrenome no celular do titular. |
| Maria ou Maria Oliveira, com os dois perfis do exemplo | Mostrar os nomes compatíveis apenas no celular que solicitou a troca. O titular escolhe e confirma. |
| Dois nomes completos idênticos | Mostrar candidatos distinguíveis por identidade no celular do titular e exigir seleção confirmada. |

O resolvedor é módulo lógico do orquestrador, não novo microsserviço. Classificador não tem autoridade para inventar ID; a resolução determinística consulta o cadastro oficial. A correspondência inequívoca não garante que o Whisper transcreveu corretamente; medir erros que coincidam com outro nome válido e considerar confirmação adicional se os testes exigirem.

### 6.5 Sensoriamento acústico passivo

A cada segundo, os nós passivos publicam RMS dBFS e VAD booleano calculados localmente. O VAD combina energia com cruzamentos de zero em blocos de 20 ms. O APK recebe autorização passiva renovável de 4,5 s e para a leitura ao sair de ACTIVE ou assumir o turno. O orquestrador usa sinais de até 4 s e exige dois nós passivos saudáveis com atividade vocal e RMS de pelo menos −42 dBFS. O padrão só aciona o aviso quando quatro frames ativos consecutivos e recentes ficam em até −46 dBFS.

Somente o coordenador recebe o aviso de possível falha de captação e decide a intervenção. Dados vencidos ou insuficientes produzem estado desconhecido. A sala em ACTIVE sem concessão indica que aguarda orador. Indicadores e estado do aviso ficam em memória no processamento e usam mensagens efêmeras. A calibração dos limiares com quatro aparelhos fica no ensaio da sala.

dBFS é nível digital relativo, não pressão sonora dB SPL; comparação entre dispositivos depende de calibração/ganho. VAD detecta provável presença de voz, não identidade do falante. Múltiplos VADs ativos não comprovam sobreposição de falas. Avaliar experimentalmente utilidade e consumo energético. Fora de ACTIVE parar toda captura acústica.

### 6.6 Android

Iniciar serviço de primeiro plano microphone quando APK está visível, solicitar RECORD\_AUDIO e permissões exigidas pela versão. Notificação e indicador de modo ativo/passivo. Em MODE\_OFF parar leitura, mantendo serviço/conexão durante sessão se permitido. Caso Android impeça retomada remota, exigir ação do usuário. Testar tela bloqueada, chamadas, revogação de permissão, Wi-Fi e bateria.

## 7. Topologia RabbitMQ e contratos de mensagens

### 7.1 Exchanges e filas

Adotar AMQP 0-9-1 sobre TLS; não tratar MQTT como intercambiável. MVP com vhost por sala, provisionado pelo backend, e exchange de entrada exclusiva por dispositivo. ACL de escrita apenas na própria exchange; fila/rota de entrada vincula publicador à identidade autenticada, não ao campo declarado no JSON. Clientes não administram recursos.

| Exchange / tipo | Fila | Routing key | Fluxo |
| --- | --- | --- | --- |
| tower.ingress.\{device\_id\} / direct | q.ingress.\{device\_id\} | audio.frame, room.command, device.ack | APK → validador. Identidade por recurso exclusivo, com entrega durável. |
| tower.ingress.\{device\_id\} / direct | q.ingress.ephemeral.\{device\_id\} | sensing.ambient, device.heartbeat | APK → validador, com expiração. |
| tower.audio.ex / direct | q.audio.chunks | audio.frame | Validador → STT; frames admitidos. |
| tower.telemetry.ex / direct | q.sensing.telemetry | sensing.ambient | Validador → monitoramento. |
| tower.lifecycle.ex / direct | q.room.commands | room.command, device.ack | Validador → orquestrador. |
| tower.lifecycle.ex / direct | q.room.heartbeats | device.heartbeat | Validador → orquestrador, com expiração. |
| tower.control.ex / topic | q.device.ctrl.\{device\_id\} | room.\{id\}.device.\{dev\}, room.\{id\}.all | Orquestrador → APK. |
| tower.stt.ex / topic | q.stt.results | transcript.final, stt.drained | STT → orquestrador, com entrega durável. |
| tower.stt.ex / topic | q.stt.partials | transcript.partial | STT → orquestrador, com expiração. |
| tower.intent.ex / direct | q.intent.requests | intent.classify | Orquestrador → classificador. |
| tower.intent.results.ex / direct | q.intent.results | intent.detected | Classificador → orquestrador. |
| tower.live.ex / topic | q.device.live.\{device\_id\} | room.\{id\}.transcript | Orquestrador → APKs autorizados. |
| tower.minutes.ex / direct | q.minutes.generate | minutes.build | Orquestrador → worker de ata/PDF. |
| tower.minutes.results.ex / direct | q.minutes.results | minutes.completed, minutes.failed | Worker de ata → orquestrador. |
| tower.dlx / fanout | q.dead.letter | irrelevante (fanout) | Falhas permanentes → monitoramento. |

Filas e mensagens críticas são duráveis. Use publisher confirms, ACK manual após processamento durável e filas separadas com TTL para tráfego efêmero. O TF-03 mantém filas de controle duráveis e filas live com TTL. A reconexão recupera estado e texto final persistido. Áudio admitido e resultados finais têm filas duráveis. Separe canais de áudio e controle e limite o prefetch para preservar o consumo ordenado por sala e turno. O consumidor deduplica as reentregas. O cliente de testes usa confirms síncronos e as medições de fluxo ficam no TF-14. [Configuração e execução](../../broker/README.md)

### 7.2 Contratos JSON/AMQP

Campos comuns: schema\_version=2, message\_id único, room\_id, timestamp\_utc e correlation\_id quando aplicável. Exemplos abaixo usam identificadores ilustrativos. Identidade sempre validada pela rota autenticada. Nunca transportar chave de ingresso ou chave privada em eventos.

**Áudio (metadados AMQP; body binário application/octet-stream):**

```json
{
  "schema_version": 2,
  "message_id": "msg-audio-42",
  "room_id": "twr_8f92a1",
  "device_id": "dev_coord_01",
  "turn_id": "turn_07",
  "token_version": 12,
  "session_id": "capture-session-01",
  "chunk_seq": 42,
  "sample_offset": 336000,
  "duration_ms": 500,
  "sample_rate": 16000,
  "channels": 1,
  "format": "pcm_s16le",
  "final": false,
  "timestamp_utc": "2026-11-29T14:04:12Z"
}
```

A sequência começa em zero por turno e `sample_offset` avança 8.000 amostras por frame. O validador resolve a autoria pela fila autenticada e verifica o vínculo com a sessão da concessão. O frame curto usa `final: true` e é admitido na posição do corte. `duration_ms` arredonda para cima a duração das amostras. Na fila do STT, `message_id` passa a ser o ID estável da outbox, `correlation_id` referencia o frame publicado pelo APK e `sha256` identifica o PCM persistido.

**Telemetria passiva:**

```json
{
  "schema_version": 2,
  "message_id": "msg-sensor-01",
  "room_id": "twr_8f92a1",
  "device_id": "dev_part_02",
  "sensor_mode": "PASSIVE_SENSING",
  "rms_dbfs": -36.4,
  "voice_activity_detected": true,
  "used_in_minutes": false,
  "timestamp_utc": "2026-11-29T14:04:14Z"
}
```

**Comando de ciclo de vida:**

```json
{
  "schema_version": 2,
  "message_id": "msg-command-01",
  "room_id": "twr_8f92a1",
  "actor_id": "usr_coord_01",
  "expected_room_version": 8,
  "action": "PAUSE",
  "timestamp_utc": "2026-11-29T14:15:00Z"
}
```

Ações START, PAUSE, RESUME, END, HANDOFF, RECLAIM\_TOKEN, RELEASE\_TURN e GET\_STATE. JOIN é HTTPS, antes da conexão autenticada ao broker.

- HANDOFF exige target\_device\_id. Quando vem de participante, exige titularidade e vínculo ao turno por expected\_turn\_id e expected\_token\_version. O coordenador pode direcionar a palavra fora do seu turno em ACTIVE, usando expected\_room\_version.
- RELEASE\_TURN exige participante titular, expected\_turn\_id e expected\_token\_version. É aplicado após confirmação no APK, inclusive para pedido explícito de “encerrar minha fala” por voz. O orquestrador resolve o coordenador como destino pela sala. O comando não admite target\_device\_id.
- END é privativo do coordenador. O APK só envia após confirmação. O pedido verbal fica associado ao turno e à decisão confirmada.
- Respostas ao comando são correlacionadas a message\_id. A proposta de room.command.result informa aceitação, conflito de estado, rejeição ou alvo indisponível. O APK repõe o estado oficial quando a escolha estiver obsoleta. Aceitação do comando ainda depende dos ACKs de atuação para sinalizar novo titular.

**Concessão:**

```json
{
  "schema_version": 2,
  "message_id": "msg-grant-13",
  "room_id": "twr_8f92a1",
  "room_version": 9,
  "command": "GRANT_TOKEN",
  "device_id": "dev_part_04",
  "turn_id": "turn_08",
  "token_version": 13,
  "lease_duration_ms": 6000,
  "timestamp_utc": "2026-11-29T14:04:19Z"
}
```

Outros comandos incluem REVOKE\_TOKEN, RENEW\_TOKEN, MODE\_PASSIVE\_SENSING, MODE\_OFF, ROOM\_STATE e TURN\_RECEIPT. ACK\_ACTIVE confirma prontidão da captação e ACK\_REVOKED confirma parada, vinculados ao turno, à versão e à correlação. O APK informa o último frame tentado, o último frame produzido e a última sequência contígua que recebeu como admitida. O processamento calcula a sequência contígua oficial a partir do banco e fixa o corte. TURN\_RECEIPT inclui `gaps` para reenvio, `irrecoverable_gaps` para perdas conhecidas e `capture_tail_unknown` quando o progresso final do aparelho é desconhecido. A renovação usa o nonce e a identidade da sessão do heartbeat, preservando a versão da concessão.

**Transcrição:**

```json
{
  "schema_version": 2,
  "message_id": "msg-stt-001",
  "room_id": "twr_8f92a1",
  "turn_id": "turn_08",
  "token_version": 13,
  "segment_id": "seg_001",
  "revision": 3,
  "status": "PARTIAL",
  "start_ms": 0,
  "end_ms": 2200,
  "text": "Precisamos definir os requisitos.",
  "timestamp_utc": "2026-11-29T14:04:22Z"
}
```

O APK substitui PARTIAL pela maior revisão do segmento. FINAL permanece imutável no PostgreSQL. O worker grava o cursor do turno e os finais com as referências de publicação na mesma transação. O orquestrador resolve o orador e encaminha os eventos de transcrição para a fila ao vivo. Na reconexão, `GET_TRANSCRIPT` recupera páginas privadas de finais, ordenadas por `final_sequence`. A parcial informa `source_end_ms`, posição do último áudio usado, para medir o atraso até a tela.

`stt.drained` informa a última sequência contígua admitida, os intervalos de perda conhecidos, a situação da cauda e a confirmação de que os finais estão persistidos. O dreno de um turno só atravessa um intervalo sem áudio após a perda ter sido registrada pelo validador. Os finais persistidos e seus offsets são a fonte de texto estável para o TF-10.

**Intenção candidata:**

```json
{
  "schema_version": 2,
  "message_id": "msg-intent-001",
  "room_id": "twr_8f92a1",
  "turn_id": "turn_08",
  "token_version": 13,
  "intent": "HANDOFF",
  "mentioned_name": "Maria Costa",
  "evidence_segment_ids": ["seg_002"],
  "requires_confirmation": false,
  "timestamp_utc": "2026-11-29T14:04:28Z"
}
```

HANDOFF inclui mentioned\_name como expressão do trecho estável. O orquestrador resolve participant\_id e device\_id pelo cadastro e identifica o resultado como UNIQUE, AMBIGUOUS, GIVEN\_NAME\_REQUIRED, SURNAME\_REQUIRED, NOT\_FOUND ou UNAVAILABLE. Para ambiguidade ou parte faltante do nome, enviar aviso apenas à fila e à rota de controle do dispositivo titular que fez o pedido. No esclarecimento, o APK confirma a identidade escolhida da lista compatível, com referência ao pedido anterior, turno e versão. O servidor revalida solicitante, destino e estado antes de revogar. O controle manual segue o RF09. No ingresso, given\_name e family\_name são os campos de entrada. A sala usa full\_name derivado para exibição. Nomes servem à resolução nominal e IDs servem ao roteamento e à autorização.

**Construção da ata:**

```json
{
  "schema_version": 2,
  "message_id": "msg-minutes-001",
  "room_id": "twr_8f92a1",
  "job_id": "job_001",
  "snapshot_id": "snap_001",
  "expected_turns": [
    {"turn_id": "turn_07", "last_chunk_seq": 118},
    {"turn_id": "turn_08", "last_chunk_seq": 40}
  ],
  "completeness": "COMPLETE",
  "ended_by": "VERBAL_COMMAND_CONFIRMED",
  "timestamp_utc": "2026-11-29T15:00:08Z"
}
```

minutes.completed/failed informa job\_id, snapshot\_id, versão de ata, status e erro sanitizado. Unicidade: message\_id, (room\_id, turn\_id, chunk\_seq), (turn\_id, segment\_id) para finais e (snapshot\_id, versão) para ata.

## 8. Encerramento e estrutura da ata

### 8.1 Barreira de dreno

END manual do coordenador com confirmação, ou END verbal explícito do coordenador titular com confirmação no APK. O encerramento individual RF21 afeta somente o turno e sua reconciliação. Em FINALIZING, bloquear novas concessões, revogar token, fixar cortes de sequência de todos os turnos, inclusive frame final curto e turnos anteriores a pausas. Aguardar confirmações, frames admitidos duráveis e STT\_DRAINED com resultados finais persistidos.

A espera de 12 s gera um aviso privado ao coordenador. O orquestrador preserva a barreira enquanto aguarda a parada, as lacunas recuperáveis e os recibos de dreno. Uma perda irrecuperável leva a FINALIZATION\_FAILED. O coordenador revisa as lacunas e pode autorizar uma ata parcial no APK. O snapshot registra a autorização. Uma falha do modelo ou do PDF permite nova tentativa com a mesma versão e o mesmo snapshot. O estado CLOSED exige a versão e o PDF persistidos.

### 8.2 Estrutura do PDF

1. Cabeçalho: Tower AI, sala, data, horários, duração líquida, coordenador e participantes autenticados.
2. Resumo executivo.
3. Tópicos discutidos.
4. Decisões tomadas, com referências a segmentos.
5. Plano de ação: ação, responsável e prazo quando citados; caso ausente, "não informado".
6. Estado de completude, lacunas relevantes e versão/revisão.

O worker usa texto final do snapshot e agrupa segmentos contíguos do mesmo turno respeitando lacunas. O Qwen recebe cada bloco como dado e devolve citações literais com identificadores de evidência. O processamento valida a estrutura, a presença de cada citação e as menções a responsáveis e prazos. As evidências permitem conferir a interpretação no PDF. O ReportLab renderiza com fontes locais. O processamento grava o PDF e confirma o hash SHA-256 na versão. O aplicativo local oferece o salvamento no computador gerador. Aos APKs são enviados estado e completude conforme o papel. A chave de ingresso expira no fechamento.

## 9. Acervo de estudo — modelos e runtimes de IA

| Função | Modelo | Implementação/runtime | Precisão |
| --- | --- | --- | --- |
| STT | **Whisper large-v3-turbo — obrigatório** | faster-whisper / CTranslate2 | FP16 GPU; comparar int8\_float16 se necessário. |
| Intenção | Regras + Qwen2.5-7B-Instruct fallback | Ollama ou llama.cpp | Q4\_K\_M GGUF. |
| Ata | Qwen2.5-7B-Instruct | Ollama ou llama.cpp | Q4\_K\_M GGUF. |

**Modelo** é a rede neural treinada e seus pesos. **faster-whisper** é uma implementação otimizada do Whisper, que utiliza **CTranslate2** como motor de inferência. **Runtime** é o ambiente/motor responsável por executar o modelo. CUDA é a plataforma de GPU NVIDIA; FP16 é a precisão numérica. O modelo escolhido permanece large-v3-turbo; não confundir com large-v3 não turbo ou distil-whisper.

```py
from faster_whisper import WhisperModel

model = WhisperModel(
    "large-v3-turbo",
    device="cuda",
    compute_type="float16"
)
# Produção offline: usar checkpoint convertido local e versionado.
```

O alias está disponível no faster-whisper; o checkpoint convertido deve ter proveniência verificada e ser comparado com o modelo original já testado pelo responsável do projeto. Preparar pesos e dependências previamente, fixar versões/hashes e executar sem rede externa. Testar WER/CER em português antes de adotar a implementação otimizada.

O Whisper usa contexto de áudio para decodificar texto; a estratégia de janelas móveis da seção 6 é uma camada adicional, não uma característica automática de faster-whisper. VAD ajuda a delimitar fala, estabilidade entre decodificações reduz revisão, e timestamps ajudam na deduplicação.

A estimativa antiga de \~8 GB de VRAM para ambos os modelos não é garantia: pesos, buffers, cache KV, contexto e concorrência variam. Testar 8 GB com contexto limitado/quantização; 12–16 GB oferecem margem, sem garantia. Alternativas: separar STT e LLM em máquinas LAN, priorizar STT, carregar LLM de ata após reunião. A qualidade obtida nos testes anteriores do usuário deve ser preservada como baseline; seus resultados numéricos ainda não foram fornecidos.

## 10. Acervo de estudo — segurança e ingresso certificado

[Diagrama · Segurança e ingresso](diagramas/tower-ai-seguranca.html)

### 10.1 Separação das credenciais

| Elemento | Função |
| --- | --- |
| Chave da sala | Segredo temporário que autoriza solicitação de ingresso. |
| Nome completo | Composição dos campos autodeclarados Nome e Sobrenome, obrigatórios na primeira abertura. Usado para exibição e ata. Os campos de origem orientam os comandos de fala, e a identidade individual controla autenticação e autorização. |
| Identidade individual | Dispositivo e papel associados à sessão; distingue coordenador de participante. |
| Certificado X.509 | Vincula identidade à chave pública e cadeia confiável. |
| TLS/mTLS | Criptografa e autentica comunicação; mTLS autentica ambas as pontas. |
| Token de fala | Concessão operacional versionada, não credencial de ingresso. |
| Código de pareamento do coordenador | Código temporário e de uso único exibido localmente pela aplicação de processamento para habilitar a identidade administrativa do coordenador. |

A chave de sala não é a chave criptográfica do TLS nem senha compartilhada do broker. A comunicação de ingresso deve ser segura ANTES de enviar a chave.

### 10.2 Bootstrap e sequência de ingresso

1. Criar CA privada local. Raiz pública confiável provisionada no APK/configuração administrada; proteger chave privada da CA fora do aplicativo, preferencialmente usar CA intermediária para emissão. Certificado do servidor com SAN do hostname/IP realmente utilizado.
2. A aplicação de processamento exibe presencialmente um código de pareamento temporário, de uso único. O APK do coordenador valida o certificado do serviço HTTPS, usa o código e associa a autorização à sua identidade e chave do dispositivo. O servidor valida expiração e limite de tentativas, consome o código atomicamente e registra o resultado sem gravar o valor do código. O coordenador autenticado então cria a sala por HTTPS. O servidor gera room\_id público e uma chave de ingresso separada, preferencialmente um segredo de 128 bits em QR/link local. Aplicar expiração e limite de tentativas aos códigos digitáveis. Código de pareamento e chave de ingresso têm finalidades e escopos distintos, com verificadores protegidos e sem valores em logs.
3. Todos os usuários completam o perfil local com Nome e Sobrenome em campos separados antes de criar ou ingressar. Participante verifica certificado/hostname do serviço HTTPS, informa chave e envia given\_name e family\_name; APK gera par de chaves no Android Keystore e envia CSR (pedido de certificado contendo chave pública), sem exportar chave privada. Servidor associa os campos ao participant\_id/device\_id, não aceita nome como prova de papel nem exige unicidade nominal.
4. Serviço valida chave, estado da sala, validade, limite de participantes e papel. Coordenador pode aprovar entrada quando exigido. Emite certificado cliente de curta validade ligado a identificador único de dispositivo/sessão; provisiona usuário/ACL do RabbitMQ. Papel de coordenador não é concedido apenas por conhecer chave.
5. APK recebe certificado/cadeia e parâmetros AMQPS. Conecta ao broker com verificação de certificado do servidor e apresentação do certificado próprio. RabbitMQ valida cadeia e identidade; usar plugin rabbitmq\_auth\_mechanism\_ssl com SASL EXTERNAL e mapeamento inequívoco de identidade para usuário autorizado. Validar compatibilidade do cliente AMQP Java/Android e Keystore em protótipo.
6. Cliente recebe snapshot de sala e modo. Eventos posteriores não contêm a chave compartilhada; identidade vem da conexão/recurso provisionado.

HTTPS inicial autentica o computador de processamento, que hospeda ingresso e pareamento. AMQPS/mTLS protege o acesso dos APKs e do processamento ao computador RabbitMQ. Provisionar endereços locais e SANs para os dois serviços. PostgreSQL e runtimes de IA ficam em interfaces internas do computador de processamento. As portas de administração dos serviços ficam restritas ao operador autorizado.

O TF-05 fixa cinco minutos e até cinco erros para o código presencial. Uma resposta perdida no pareamento exige novo código exibido no processamento, que invalida credenciais de pareamento ainda sem sala. O certificado HTTPS pareado comprova a posse da chave do APK para criar uma sala. A sala e seus dispositivos usam certificados AMQPS individuais de até 12 horas. O ingresso direto exige a chave de 128 bits da sala em estado WAITING, o perfil e a ciência de captação. A chave vence em até 12 horas e deixa de autorizar ingresso quando a sala sai desse estado.

O processamento sincroniza o vhost e as ACLs por HTTPS interno com mTLS no computador RabbitMQ. A porta inicial é 8444 e o broker aceita somente o certificado administrativo dedicado do processamento. A revogação é persistida no PostgreSQL e a sincronização remove o usuário de conexão no RabbitMQ. Falhas de administração são tentadas novamente pelo processamento. [Processamento e ingresso](../../processamento/README.md) · [Administração no broker](../../broker/README.md)

### 10.3 Autorização, revogação e privacidade

- Privilégio mínimo: participante escreve apenas na sua exchange de ingresso e lê próprias filas de controle/live. Serviços internos usam identidades distintas. Orquestrador valida papel e estado antes de aceitar comandos; não confia em actor\_id, speaker\_id ou room\_id autodeclarados. O participante titular pode solicitar HANDOFF ou RELEASE\_TURN para o próprio turno. Um participante sem o token mantém os controles de acompanhamento. A confirmação de END pertence ao coordenador.
- Chave de sala expira no encerramento ou rotação. Certificados têm validade limitada; remover usuário/ACL e encerrar conexões existentes em expulsão/revogação, não presumir que expiração encerre uma conexão já estabelecida. Renovação exige identidade válida.
- Não desativar hostname verification, não aceitar qualquer certificado e não distribuir chave privada da CA. Proteger armazenamento do servidor e backups por controles de acesso e criptografia adequada.
- Transparência: informar captação ativa/passiva e finalidade, indicar microfone, registrar ciência, definir base legal quando aplicável; restringir o salvamento do PDF à aplicação de processamento no computador gerador e atender às políticas de retenção.
- Áudio bruto ativo é temporário para recuperação; não conservar indefinidamente por padrão. Áudio passivo jamais sai do dispositivo. Logs não contêm segredos ou áudio. Definir prazos concretos de retenção antes de uso real; política de LGPD depende do contexto institucional.

### 10.4 Referências técnicas para estudar

- [RabbitMQ TLS e mTLS](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ autenticação, autorização e ACL](https://www.rabbitmq.com/docs/access-control)
- [Plugin de autenticação por certificado X.509](https://github.com/rabbitmq/rabbitmq-server/tree/main/deps/rabbitmq_auth_mechanism_ssl)
- [Android Keystore](https://developer.android.com/privacy-and-security/keystore)

## 11. Persistência, confiabilidade e recuperação

PostgreSQL é fonte de verdade do estado da sala. RabbitMQ transporta eventos, não substitui armazenamento definitivo.

| Entidade | Dados essenciais |
| --- | --- |
| Room | id, coordenador, estado, room\_version, horários, completude |
| Participant/Device | id individual, sala, given\_name e family\_name originais, full\_name derivado para exibição, chave de busca nominal normalizada com homônimos permitidos, papel, certificado, autorização e vínculo ao dispositivo elegível. |
| SpeakingTurn | id, sala, titular, token\_version, lease, corte de sequência |
| AudioFrame | turno, chunk\_seq, offset, tamanho, hash e PCM temporário |
| Transcript | turno, segment\_id, timestamps, texto final e versão |
| Minutes | snapshot\_id, versão, status, caminho/ID, hash e completude |
| Inbox/Outbox | message\_id, payload, processamento e publicação |

O validador grava na mesma transação o frame admitido, a referência de encaminhamento ao STT e o recibo privado `AUDIO_ADMISSION`. A unicidade por turno e sequência conserva um único PCM e uma única referência de áudio, mesmo em reentregas. O confirm do RabbitMQ indica que o broker aceitou a publicação. O recibo de aplicação indica que o processamento gravou o frame e informa o prefixo contíguo admitido. STT reconstitui o buffer pelos frames duráveis via interface interna autorizada ou replay pelo orquestrador.

O APK mantém até 32 frames pendentes em memória e reenvia somente as lacunas autorizadas no corte. A janela inicial de recuperação dura 30 s após o corte. Ao expirar, o processamento preserva os intervalos ainda ausentes como `IRRECOVERABLE` para o fluxo de fechamento parcial. Se o app perder o histórico em memória, o servidor usa o último progresso conhecido e sinaliza a extensão desconhecida da cauda do turno. A aferição desses limites na LAN fica no TF-14. [Áudio durável](../tickets/TF-08-audio-duravel.md)

Após reinício do orquestrador, reconstituir sessão, invalidar concessões anteriores, entrar RECOVERING e reconciliar filas/turnos. Após reconexão, APK solicita estado e texto final, rejeita comandos obsoletos. STT/PDF têm retries idempotentes limitados e fila de falha. Broker/banco únicos são pontos de falha do MVP; backup e recuperação são obrigatórios, alta disponibilidade é evolução.

## 12. Validação experimental e plano de implementação

### 12.1 Métricas e testes

| Métrica | Como validar / meta |
| --- | --- |
| Primeira parcial | Tempo início da fala → primeira hipótese, meta p95 até 3 s. |
| Latência contínua | Tempo do fim do trecho de áudio → exibição parcial, p95 até 3 s. |
| Texto final | Medir p50/p95 e estabilidade; definir SLA após baseline. |
| Broker | Medir envio → recebimento, p95 até 100 ms, com TLS/confirm; clocks sincronizados ou teste round-trip separado. |
| Handoff | Intenção validada → ACK\_ACTIVE, p95 até 2 s em LAN saudável. Medir desde a fala para comandos de voz e desde a seleção confirmada para o fluxo manual. Exercitar “Ninguém / voltar”, desistência da confirmação, troca concorrente, escolha obsoleta e devolução com coordenador indisponível. Emitir o alerta de prontidão somente após captura pronta e token vigente. |
| WER/CER | Comparar português com baseline do Whisper original, ruído e sotaques; tolerância definida após testes. |
| Intenção | Precisão/recall/F1 por classe, casos de negação, falso END. |
| Resolução nominal | Testar dois campos obrigatórios, preenchimento com espaços, Nome composto, múltiplos sobrenomes, comando completo, parte de Nome omitida, sobrenome omitido, partículas e homônimos. Validar aviso privado ao titular, seleção no turno vigente e rejeição após troca de turno. Medir falso alvo e tempo de esclarecimento. |
| Exclusão mútua | Zero admissões de dois titulares simultâneos; injetar reordenação, atraso, duplicata e desconexão. |
| Integridade | Zero lacunas silenciosas; reconciliar sequências e PDF parcial. |
| Segurança | Testar uso válido, expirado, incorreto e repetido do código de pareamento. Em resgate concorrente, somente uma identidade pode ser habilitada. Chave inválida, certificado expirado/incorreto, ACL cruzada, papel indevido e revogação. Verificar salvamento local do PDF e ausência de acesso ao arquivo por APK ou serviço da LAN. |
| Desempenho | CPU/GPU/VRAM, backlog, tempo por decodificação, consumo de bateria, até 10 dispositivos. |
| Multissensoriamento | Comparar silêncio normal e falha de captação simulada com e sem sinais passivos. Verificar aviso visível ao coordenador, tratamento de sinal vencido/ausente, falsos avisos com ruído e segregação de PCM passivo. |
| Fidelidade da ata | Verificar decisões, ações, responsáveis e prazos sustentados por evidência, taxa de omissões e invenções. Recuperar o resultado após reinício e salvar o PDF pela aplicação de processamento. |

O teste de aceite em equipamentos reais ocorre após a implementação do fluxo. Executar com quatro Androids e os dois computadores ligados à LAN e com a saída para a internet desligada. Verificar pareamento, ingresso, troca de fala, persistência e PDF nesse cenário. Também medir atraso/perda induzida, carga da GPU, tela bloqueada, pausa e retomada, reinício dos serviços e fechamento com lacunas. As metas são parâmetros de engenharia a verificar no ensaio.

### 12.2 Ordem de implementação

1. Preparar a LAN e a CA/TLS. Configurar RabbitMQ no computador do broker e ingresso HTTPS, PostgreSQL e persistência no computador de processamento.
2. Estados, controle de turno manual, ACKs, lease, reconexão e isolamento.
3. Captura e frames de 500 ms, buffer e Whisper large-v3-turbo em janelas móveis; transcrição parcial/final no APK.
4. Sensoriamento passivo, painel e monitoramento.
5. Intenções explícitas, validação e comandos verbais.
6. Dreno, snapshot, LLM, revisão e PDF.
7. Após o fluxo implementado, executar teste de aceite na LAN sem internet, benchmarks e testes de segurança e recuperação. Registrar resultados e ajustar parâmetros.

## 13. Referências de estudo e decisões vigentes

- [faster-whisper — implementação e suporte ao modelo turbo](https://github.com/SYSTRAN/faster-whisper)
- [CTranslate2 — motor de inferência](https://opennmt.net/CTranslate2/)
- [Whisper-Streaming — referência de estratégia incremental LocalAgreement](https://github.com/ufal/whisper_streaming)
- [RabbitMQ — confirmações e acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — confiabilidade](https://www.rabbitmq.com/docs/reliability)
- [Android — tipos de foreground service](https://developer.android.com/develop/background-work/services/fgs/service-types)
- [Android — restrições de inicialização em segundo plano](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start)

| Decisão revisada | Versão vigente |
| --- | --- |
| Transmissão fixa de 6 s | Substituída por frames binários de 500 ms, inferência incremental e parciais/finais (6.1–6.2). |
| Exatamente um transmissor | No máximo uma concessão vigente, ACK e fencing/lease (6.3). |
| Diarização determinística | Atribuição de autoria baseada no token (1). |
| Chave compartilhada | Chave temporária de ingresso + credencial individual + TLS/mTLS (10). |
| WAITING/PAUSED agrupados | Estados separados e recuperação/falha explícitas (5). |
| Confiança 0,85 | Calibração experimental e confirmação de END (6.4). |
| Timeout como garantia | Barreira de dreno, retry e declaração de incompletude (8). |
| Persistência implícita | PostgreSQL, inbox/outbox, áudio temporário e snapshots (11). |
| Whisper | Mantido large-v3-turbo; faster-whisper/CTranslate2 como implementação a validar (9). |
| Telemetria sem aplicação | Monitoramento acústico e aviso ao coordenador sobre possível falha de captação, isolados da ata (6.5). |
| Mermaid | Diagramas visuais HTML/SVG incorporados nas seções pertinentes. |

**Pontos a validar ou decidir antes da implantação.** Confirmar versões e compatibilidade do Android AMQPS/Keystore, expiração, limites e vinculação da credencial do pareamento do coordenador, aprovação de entrada, retenção, parâmetros de VAD e estabilidade, capacidade e recuperação. A seção 14 contém apenas pendências e evidências. A seção 16 descreve os modelos candidatos.

---

## 14. Parecer, avaliação arquitetural e pauta de melhorias

> Esta revisão incorpora o parecer sobre a transição do Marco 4 e o escopo da apresentação. As decisões aprovadas já constam dos requisitos, dos contratos e do ciclo de uso. A pauta abaixo reúne as questões restantes e as provas de aceite.

### 14.1 Avaliação documental vigente — v2.3

[Diagrama · Avaliação documental](diagramas/tower-ai-avaliacao-dears-v2-3.html)

**Avaliação documental da v2.3 — 9,30/10.** Média simples de nove critérios, com 83,7 pontos divididos por 9. Referências documentais anteriores de 9,11, 9,16 e 9,26. A revisão reflete os controles de fala incorporados, a divisão entre os dois computadores na LAN e a regra nominal verificável por campos. Viabilidade, segurança, desempenho e recuperação dependem de evidências do software em execução. A rubrica oficial tem seis critérios com pesos próprios e usa apresentação e artefatos.

| Critério | Nota (0–10) | Parecer resumido |
| --- | --- | --- |
| Coerência conceitual | 9,7 | O fluxo liga cadastro, controle de turno, sinais acústicos e resposta do coordenador. O aviso de ambiguidade fica com o titular que iniciou a troca. |
| Viabilidade técnica | 9,0 | A suíte do Marco 4 passou e há medidas isoladas da inferência. O ingresso mTLS Android, o equipamento da apresentação e o fluxo novo de ponta a ponta precisam de ensaio físico. |
| Arquitetura de software | 9,7 | Dois computadores têm responsabilidades explícitas. O processamento é autoridade sobre o turno e resolve nomes a partir dos campos de ingresso. Contratos e testes refletem a divisão. |
| Requisitos funcionais | 9,9 | Os 21 RF cobrem controle manual e verbal, confirmação de encerramento, Nome e Sobrenome obrigatórios e desambiguação privada. A matriz distingue comando completo, informação faltante e homonímia. |
| Requisitos não funcionais | 9,0 | Os 16 RNF registram metas de latência, integridade e cenário de capacidade. Medições e política de retenção estão na pauta. |
| Caracterização como multissensoriamento | 9,0 | O cruzamento de sinais de dispositivos diferentes fundamenta uma resposta visível ao coordenador. A utilidade e os falsos avisos dependem de validação. |
| Segurança e privacidade | 9,0 | O desenho define CA, pareamento presencial, identidade individual, privilégio mínimo e aviso nominal privado. A revogação, o ingresso mTLS e a proteção de dados ainda exigem ensaio. |
| Tolerância a falhas | 8,5 | Falhas têm estados e modelos candidatos de reconciliação. O protocolo, o comportamento sob desconexões e a recuperação precisam ser exercitados. |
| Completude da documentação | 9,9 | A especificação, a matriz, a interface conceitual e os contratos descrevem os dois campos e seu uso no turno. Resultados de ponta a ponta serão registrados depois da implementação. |

**Veredito.** A arquitetura é adequada para uma sala de reunião ubíqua e conecta a trajetória da disciplina ao novo funcionamento. A apresentação exige um ensaio integrado com quatro celulares, ingresso certificado, troca nominal por voz, aviso acústico e salvamento local do PDF.

### 14.2 Pauta de melhorias ainda em aberto

| Prioridade | Pendência | Decisão ou evidência esperada |
| --- | --- | --- |
| Antes do ensaio integrado | Pareamento, ingresso e Android | Implementar e ensaiar o código presencial de uso único, incluindo expiração e tentativa repetida. Confirmar a política de aprovação de entrada. Demonstrar CA, CSR/Keystore, AMQPS/mTLS e ACL em telefone real. Preparar dois computadores, nomes/IPs locais e SANs, LAN de sala e dependências disponíveis offline. |
| Antes do ensaio integrado | Exclusão mútua, recibos e corte | Fixar lease, recibo durável, corte e prioridade por ordem transacional. Testar revogação sem ACK, concorrência tela/voz/PAUSE/END, permissões e duplicatas. Verificar no máximo uma concessão vigente e lacunas explícitas. |
| Antes da demonstração | Controles de fala e primeira abertura | Implementar e testar os dois campos obrigatórios e o painel rolável, confirmação da seleção, saída sem comando, confirmação do fim da fala por tela/voz, indisponibilidade do coordenador e confirmação exclusiva de finalização. |
| Antes do ensaio integrado | Captura incremental e voz | Implementar a validação de Nome inteiro e pelo menos um sobrenome a partir do cadastro. Exercitar nomes compostos, informação faltante e ambiguidade privada. Ajustar VAD, estabilidade e palavra de ativação. Medir falso alvo, primeira parcial e latência de handoff. |
| Antes da demonstração | Calibração do aviso de captação | Fixar janela, idade máxima, condição desconhecida e limiares. Comparar com e sem sinais passivos. Medir ruído, falsos avisos e consumo nos quatro aparelhos. |
| Antes da demonstração | Dreno, recuperação e fidelidade da ata | Testar rede interrompida, duplicata e reinício do broker, orquestrador, STT e banco em cenários selecionados. Medir lacunas, recuperação, fidelidade e salvamento local do PDF em ensaio. |
| Para a versão consolidada | Dados, retenção e permissões de revisão | Aprovar o DER, migrações e índices. Definir descarte, acesso ao histórico estruturado, papéis de revisão/publicação, proteção da CA, backups e ciência dos participantes. |
| Para a versão consolidada | Desempenho e capacidade | Medir WER/CER, revisões, backlog, hardware, VRAM, bateria, operação em LAN e cenário de até dez dispositivos. Fixar limites com dados medidos. |
| Após consolidar o MVP | Continuidade | Priorizar as opções da seção 14.6 com base nas medições e nos problemas observados. |

### 14.3 Modelos para revisão

A seção 16 propõe módulos e interfaces, domínio e DER, contratos, sequências de exceção, arquitetura interna do Android e da IA, implantação, ameaças, permissões e rastreabilidade. Cada proposta deve ser revisada no critério de aceite correspondente antes de virar contrato vigente.

### 14.4 Evidências disponíveis

- **Marco 4.** Revisão 3164501. A suíte Python foi reexecutada com HTTPS local e passou nos 20 testes em 9,442 s. O histórico do Marco 4 inclui testes Android e ensaios da ata com modelos locais. O fluxo usa Android e webcam, blocos de PCM de 1 s por HTTPS, SQLite e transcrição após a captura.
- **Inferência do Whisper Turbo.** Uma fala sintética pt-BR de 16,226 s, faster-whisper 1.2.1, CTranslate2 4.9.0, FP16 e RTX 5060 Ti. A mediana aquecida foi de 185 ms em janelas de 2 s (n=6), 217 ms em 6 s (n=18) e 283 ms em 12 s (n=18). Preparação local em 4,161 s. A primeira decodificação da fala completa levou 9,992 s. Esses tempos descrevem a estação e a inferência isolada.
- **Risco no comando por voz.** Em três frases sintéticas, o prefixo de 3 s cortou um sobrenome e transcreveu “Maria Lima” como “Maria Lívia” em outra fala. Janelas a partir de 4 s recuperaram os sobrenomes no ensaio. A grafia de “Tower” variou. O aceite exige testar comandos completos, vozes do grupo e latência até a prontidão do destinatário no APK.
- **Teste de aceite futuro da v2.3.** O roteiro está definido na seção 14.5. Executá-lo após implementar o fluxo, com quatro Androids e dois computadores na mesma LAN e acesso à internet desligado. Ingresso, latências p95, exclusão mútua, interface e recuperação do PDF serão avaliados com evidência de execução.

### 14.5 Transição do Marco 4 e critérios da disciplina

Segundo o responsável pelo projeto, o professor avaliou o Marco 4 como próximo da nota máxima e sinalizou uma avaliação baixa da versão final naquele momento devido à distância entre a proposta construída durante a disciplina e o fluxo entregue. A reunião indicou que a nova condução da reunião torna a proposta mais coerente. O parecer adota esse relato como registro do feedback e vincula a resposta aos testes da apresentação.

No Marco 4, webcam e áudio afetam a abertura automática da captura. O DEARS reaproveita a captura Android, os modelos locais e a geração de PDF. Ele introduz coordenação de fala entre quatro Androids, entrada certificada no RabbitMQ, transcrição incremental e cooperação acústica com resposta no aplicativo. A transição mantém o foco em eventos, estado, contexto e processamento na borda.

| Critério oficial | Peso | Evidência esperada |
| --- | --- | --- |
| Funcionalidade, integração e persistência | 25% | Reunião completa, geração e salvamento local do PDF. Histórico recuperado após reinício. |
| Aplicativo móvel e contribuição | 20% | Quatro APKs instalados com ingresso real, mudança de modo e transferência nominal por voz. |
| Contexto, estado e eventos | 15% | Observar o cruzamento de dois ou mais nós, o aviso ao coordenador e o efeito de um sinal vencido. |
| Arquitetura e segurança | 15% | Mostrar identidade do canal e permissões, rejeição de ingresso inválido e ação fora do papel. |
| Testes, falhas e recuperação | 15% | Mostrar desconexão, volta sem retomar token antigo e evidências dos testes afetados. |
| Implantação, artigo e reprodução | 10% | Identificar a versão, atualizar contratos, comandos, evidências e artigo de 10–15 páginas. Vincular feedback a alteração, evidência e situação. |

O roteiro de aceite será executado após a implementação. Preparar quatro Androids e dois computadores, um com RabbitMQ e outro com a aplicação de processamento, ingresso e PostgreSQL. Desligar a conexão do roteador com a internet antes de iniciar o fluxo e manter a comunicação local. Preparar certificados, dependências e modelos previamente.

| Passo | Ação | Resultado esperado |
| --- | --- | --- |
| 1 · Ingressar e falar | Na primeira abertura, testar campo vazio e cadastrar Nome e Sobrenome. Parear o coordenador com o código exibido no computador. Verificar rejeição de reutilização. Ingressar os quatro APKs na sessão por HTTPS/CSR e AMQPS/mTLS. O coordenador inicia e passa a palavra por voz a um participante identificado de forma inequívoca por Nome inteiro e um sobrenome. | Um único dispositivo envia PCM ativo. O próximo recebe indicação de fala somente após prontidão e token vigente. |
| 2 · Nome composto e ambiguidade | Com Nome Maria Eduarda e Sobrenome Oliveira Costa, testar “Maria Costa”, “Maria Eduarda” e “Maria Eduarda Costa”. Depois usar um nome compartilhado, verificar as quatro telas e confirmar a escolha no celular do titular. | Parte de Nome ou sobrenome faltante preserva o turno e gera pedido privado. Nome inteiro e um sobrenome permitem a passagem automática quando inequívocos e elegíveis. Na ambiguidade, somente o titular recebe candidatos. |
| 3 · Passagem na tela do titular | O titular abre o painel rolável, escolhe um integrante elegível e confirma. | O servidor revalida o destino e conclui a troca pelo mesmo protocolo usado por voz. |
| 4 · Encerramento voluntário e ação do coordenador | O novo titular abre “Encerrar minha fala”, desiste uma vez e depois confirma. Repetir em outro turno com o comando verbal explícito. Depois, exercitar a seleção manual pelo coordenador enquanto outro integrante fala. | O primeiro comando devolve a fala ao coordenador disponível, sem encerrar a sala nem apagar texto. O coordenador consegue dirigir a palavra fora do próprio turno. |
| 5 · Contexto e falha | Induzir atividade passiva recente com silêncio no microfone ativo. Desconectar e reconectar um aparelho e tentar reutilizar uma escolha aberta antes da troca. | Aviso visível ao coordenador, novo snapshot ao reconectar e rejeição de solicitação obsoleta. |
| 6 · Persistência | Encerrar a reunião, salvar o PDF na aplicação de processamento do computador gerador e consultar o resultado após reinício. | PDF e histórico íntegros ou lacunas explícitas. |

Executar também em testes direcionados as corridas entre tela, voz e PAUSE/END, a indisponibilidade de destino antes e depois do corte, a devolução sem coordenador disponível, a reconexão do coordenador sem concessão automática, a fala genérica “estou encerrando” e a confirmação exclusiva de END, a falta de ACK, a duplicata de encerramento de fala e a tentativa de atuação por participante sem o turno. Registrar versão, aparelho, Wi-Fi, ação, ACK, transição observada e resultado.

### 14.6 Evolução proposta após o MVP

| Possibilidade | Quando vale evoluir | Primeira hipótese a testar |
| --- | --- | --- |
| Pedido de palavra e fila visível | Se vários participantes quiserem a palavra ao mesmo tempo nas sessões reais | Pedido entra em lista gerida pelo coordenador. Medir tempo de espera e se a fila reduz interrupções. |
| Aceitar ou recusar uma concessão | Se o destinatário frequentemente não estiver pronto apesar do ACK técnico | Validar um modo opcional com expiração e decisão explícita. Medir o efeito sobre a latência e sobre o tempo sem orador. |
| Alertas acessíveis e vibração | Se a indicação visual passar despercebida, sobretudo com atenção dividida ou tela bloqueada | Testar vibração optativa e acessibilidade do seletor sem acrescentar sinais sonoros ao ambiente captado. |
| Capacidade e resiliência | Após medir o cenário de dez aparelhos e a recuperação independente do broker e do processamento | Limites por sala, carga concorrente e restauração reproduzível antes de avaliar redundância. |
| Monitoramento acústico mais preciso | Se a primeira versão der avisos falsos com frequência ou pouca cobertura | Calibrar por aparelho e sala, medir ganho sobre o aviso simples e custo energético. |

---

## 15. Casos de uso e ciclo de vida da reunião

Esta seção complementa a arquitetura computacional das seções 4–11 com a perspectiva dos atores humanos. O fluxo está alinhado aos RF existentes (seção 3), sem substituir os contratos e protocolos de segurança. Diagramas conceituais, não telas de um aplicativo implementado.

### 15.1 Atores e responsabilidades

[Diagrama · Casos de uso](diagramas/tower-ai-casos-v2-2.html)

| Caso de uso | Coordenador | Participante | Requisitos |
| --- | --- | --- | --- |
| UC01 — Criar sala e compartilhar chave | Completa o perfil, faz o pareamento presencial e cria a sala autorizada. | — | RF01, RF19, RNF06 |
| UC02 — Ingressar com segurança | Identidade administrativa autorizada | Informa chave, nome do perfil e ciência; APK estabelece canal | RF01, RF18, RF19, RNF06, RNF09 |
| UC03 — Iniciar reunião | START manual | Aguarda autorização de captura | RF02, RF04 |
| UC04 — Falar e acompanhar transcrição | Quando titular do token | Quando titular do token; acompanha texto conforme autorização | RF04, RF13 |
| UC05 — Passar a palavra por voz ou pela interface | Pode usar voz quando titular. Pode escolher o próximo orador no painel ou recuperar a palavra mesmo fora do turno. | Quando titular, pode usar voz ou abrir o painel e confirmar um próximo integrante. Pode fechar em “Ninguém / voltar”. | RF05, RF09, RF10, RF20 |
| UC06 — Pausar/retomar | PAUSE/RESUME manual | Recebe modo e estado | RF02, RF03 |
| UC07 — Encerrar reunião | Confirma END manual em qualquer turno, ou END verbal explícito quando titular. | Recebe MODE\_OFF | RF07, RF08 |
| UC08 — Consultar resultados | Acompanha o estado conforme autorização. O operador autorizado acessa o PDF pela aplicação no computador de processamento. | Acompanha estado e transcrição autorizados no APK. O PDF é salvo pela aplicação de processamento no computador gerador. | RF14, RF16 |
| UC09 — Revisar/publicar ata | Perfil autorizado; coordenador como referência | Conforme política futura de acesso | RF15 |
| UC10 — Reconectar e monitorar | Acompanha saúde dos nós, avisos de qualidade da captação e recuperação. | Reconecta e recupera estado oficial | RF11, RF12, RF17 |
| UC11 — Configurar perfil nominal | Preenche Nome e Sobrenome na primeira abertura, antes do pareamento. | Preenche Nome e Sobrenome na primeira abertura, antes de ingressar. | RF19 |
| UC12 — Encerrar a própria fala | Recebe a devolução quando disponível; se indisponível, recebe aviso e o estado aguarda nova ação. | O titular pede pela tela ou por voz. Confirma para encerrar só o próprio turno ou fecha o aviso para seguir falando. | RF04, RF10, RF21 |

O papel administrativo do coordenador independe do token de fala. O direito de falar não concede autorização administrativa. Geração de ata e processamento de telemetria são atividades automáticas internas, não atores humanos externos.

### 15.2 Fluxo principal de ponta a ponta

[Diagrama · Ciclo da reunião](diagramas/tower-ai-ciclo-v2-2.html)

**Pré-condições:** serviço local, broker, orquestrador e persistência disponíveis; APK instalado e configurado com confiança na CA; todos os usuários com perfil nominal completo; aplicação do computador apta a exibir um código de pareamento do coordenador. Permissões de captura devem ser concedidas antes da atuação.

1. Na primeira abertura, cada usuário (inclusive coordenador) salva Nome e Sobrenome em campos separados no perfil. O coordenador faz o pareamento com um código de uso único exibido no computador de processamento. Após obter a autorização individual, cria a sala por HTTPS. O servidor inicia WAITING e gera a chave de ingresso. O coordenador compartilha essa chave com os participantes. Nenhuma captura acústica ocorre em WAITING.
2. Participantes informam chave e enviam os campos Nome e Sobrenome do perfil, recebem informações sobre captura e finalidade, concedem permissões necessárias. APK valida certificado do servidor antes de enviar segredo, gera par de chaves no Keystore e solicita certificado individual por CSR. Servidor valida ingresso, associa nome à identidade individual e provisiona ACL. APK estabelece AMQPS/mTLS e recebe snapshot e lista de integrantes autorizados. Coordenador permanece com seu papel administrativo. Consultar seção 10.
3. Quando decidir iniciar, coordenador aciona START. Orquestrador valida estado e disponibilidade, altera sala para ACTIVE e concede novo token ao coordenador. Demais dispositivos entram em MODE\_PASSIVE\_SENSING. Microfone ativo transmite PCM em frames de 500 ms; STT em janelas incrementais fornece texto provisório e final. Consultar seções 5 e 6.
4. O titular pode usar um comando verbal com todo o campo Nome e ao menos um sobrenome cadastrado ou escolher manualmente um destino. O coordenador também pode abrir o seletor e confirmar um nome enquanto outro titular fala. A seleção é local até confirmar. Se o nome for ambíguo, somente o celular de quem deu o comando mostra os candidatos. Até esse titular confirmar um candidato elegível, a fala continua no mesmo turno.
5. Orquestrador revoga concessão anterior, recebe ACK\_REVOKED automático e determina corte de frames; atualiza versão do token e concede ao próximo dispositivo. Este ativa captura e envia ACK\_ACTIVE automático, sinalizando autorização. O antigo orador passa a passivo. O ciclo é repetível. O participante titular pode confirmar o fim da própria fala por meio do UC12. A palavra volta ao coordenador disponível, ou a sala fica sem orador e aguarda nova ação autorizada.
6. Coordenador pode pausar (PAUSED), suspender captura e telemetria e preservar conteúdo. RESUME após reconciliação concede novo token inicialmente ao coordenador. WAITING representa sala criada antes do início; PAUSED representa reunião iniciada e suspensa.
7. Coordenador confirma END na interface independentemente do titular, ou confirma um pedido verbal explícito quando estiver falando. Servidor entra em FINALIZING, interrompe captura/telemetria, bloqueia novas concessões e drena todos os turnos conforme seção 8.
8. Com a transcrição final reconciliada, o orquestrador congela um snapshot. Qwen2.5-7B-Instruct gera a ata e o renderizador persiste o PDF. Após a persistência, a sala entra em CLOSED e a chave de ingresso é invalidada. O estado de conclusão pode ser publicado aos APKs autorizados. O operador abre a aplicação de processamento no computador gerador e salva o PDF localmente.

**Pós-condições.** A reunião encerra a captura, preserva transcrições conforme retenção e registra completude. A aplicação no computador gerador disponibiliza o PDF persistido. A telemetria permanece no monitoramento.

### 15.3 Confirmação de fala e experiência do usuário

[Diagrama · Interface Android](diagramas/tower-ai-interface-v2-2.html)

A transferência é automática na especificação vigente: o novo titular não precisa pressionar botão para aceitar. ACK\_ACTIVE é uma confirmação computacional obrigatória, emitida pelo APK somente quando a captura está efetivamente pronta e o token ainda é válido; o alerta de “pode falar” não deve preceder essa condição. ACK\_REVOKED confirma interrupção de captura ativa e informa corte de sequência. A autorização de fala é distinta da permissão Android e da confirmação humana para encerramento verbal.

O aplicativo deve apresentar o modo atual e aviso visual de concessão. Vibração é uma sugestão de UX a discutir, evitando ruído acústico; aceitar/recusar manualmente a palavra é uma possível evolução, não requisito atual. Se o sistema operacional exigir ação do usuário para habilitar microfone, não emitir ACK\_ACTIVE nem sinalizar captura pronta até a condição ser satisfeita. Consultar seção 6.3, 6.6 e RF10.

O coordenador vê “Passar a palavra” na reunião ativa e “Finalizar a reunião” nos estados em que END é permitido. O titular vê o seletor manual. O participante titular também vê “Encerrar minha fala”, com confirmação própria. A mesma confirmação é exibida para pedido verbal explícito de encerrar a própria fala. Se mudar o titular ou a versão antes da confirmação, o aplicativo invalida a solicitação e mostra o estado mais recente.

### 15.4 Fluxos alternativos e resultados

| Situação | Comportamento esperado |
| --- | --- |
| Chave inválida, expirada ou certificado não confiável | Negar ingresso; não conectar ao broker nem ativar captura. |
| Microfone indisponível, ausência de ACK ou destinatário desconectado | Não sinalizar autorização de fala; reconciliar/expirar concessão com segurança; manter sem orador ou devolver ao coordenador. |
| Comando verbal ambíguo, negado ou fora do papel | Não alterar estado/token; permitir ação manual autorizada. |
| Nome ambíguo, homônimo, ausente ou indisponível | Manter o turno. Se houver uma única correspondência incompleta, pedir o Nome cadastrado inteiro ou o sobrenome faltante. Ambiguidade mostra os candidatos exclusivamente no celular do titular que deu o comando, para seleção e confirmação. A ausência ou indisponibilidade gera orientação no mesmo aparelho. Ver 6.4.1. |
| Pausa e retomada | Preservar transcrições e drenar frames admitidos; retornar token ao coordenador na retomada. |
| Desconexão ou reinício | Suspender atuação inválida, entrar em RECOVERING quando aplicável, obter snapshot e reconciliar. |
| Lacuna irrecuperável ou falha na geração | FINALIZATION\_FAILED; retry ou fechamento parcial explicitamente autorizado, com lacunas identificadas. |
| Seletor fechado, “Ninguém / voltar” ou confirmação desistida | Preservar o turno e o estado. A interface fecha sem publicar comando de troca ou encerramento. |
| Escolha que ficou obsoleta ou alvo que perdeu disponibilidade | Receber estado atualizado, preservar a fala se a revogação ainda não ocorreu e pedir nova decisão. |
| Participante confirma fim da fala e coordenador está indisponível | Encerrar o turno individual. Sala permanece ACTIVE sem orador, com aviso ao coordenador e nova ação autorizada para uma concessão. |
| Coordenador diz “estou encerrando” sem pedido explícito de finalizar a reunião | Preservar o turno e a sala. O pedido reconhecido para passar a palavra a um integrante ou o pedido explícito de finalizar seguem os seus fluxos próprios. |

Os diagramas detalhados de ingresso certificado (10), estados (5), token (6.3) e transcrição incremental (6.1) permanecem como referências técnicas complementares. Resultados da reunião: transcrição final atribuída por turno, metadados, resumo, tópicos, decisões, plano de ação, PDF com completude/rastreabilidade; informações acústicas passivas ficam restritas ao monitoramento.

### 15.5 Pontos para discussão posterior

O pareamento presencial do coordenador está decidido. Os parâmetros de expiração, a aprovação de entrada, as permissões de revisão/publicação e os detalhes do alerta de fala continuam na pauta. A troca automática e a resolução nominal são decisões vigentes. O download do PDF ocorre somente pela aplicação de processamento no computador gerador. A abertura, o cancelamento do seletor e as confirmações do novo fluxo entram no ensaio de usabilidade e concorrência da seção 14.5.

Registro de contexto desta discussão: [Tower AI — Documento de Contexto da Interação 01](historico-de-decisoes.md).

---

## 16. Modelos de arquitetura propostos

> Modelos candidatos para revisão do grupo. As decisões vigentes estão nas seções 3 a 15. Os nomes e campos novos desta seção servem de base para revisar os contratos e os testes antes da implementação.

[Diagrama · Modelos de arquitetura](diagramas/tower-ai-modelos-propostos-v2-2-lan.html)

### 16.1 Módulos e interfaces

| Módulo | Interface proposta | Responsabilidade e teste pelo contrato |
| --- | --- | --- |
| Ingresso e identidade | Resgatar código de pareamento presencial e criar sala com identidade administrativa individual. Ingressar com chave temporária, perfil e CSR. Prover snapshot após AMQPS. | Emissão e vínculo do certificado a sala, dispositivo e papel. Recusar código vencido ou já consumido, chave vencida, solicitação repetida incompatível e papel autodeclarado. |
| Sessão e controle de turno | Aplicar comando com versão esperada. Adotar resultado de revogação/ativação correlacionado. Obter estado oficial. Autorizar HANDOFF para coordenador ou titular, RELEASE\_TURN para participante titular e END para coordenador. | Uma autoridade serializa a sala. O domínio decide concessão, expiração e corte. Adaptadores PostgreSQL e AMQP persistem e entregam o resultado. |
| Admissão de áudio | Receber frame autenticado e devolver resultado de admissão durável ou rejeição. | Conferir titular, turno, versão, prazo e sequência. Repetição com o mesmo hash é idempotente. Uma sequência repetida com bytes divergentes gera conflito observável. |
| STT incremental | Receber frame admitido, emitir parcial/final e drenar até o corte. | Ordenar offsets por turno, aplicar janela adaptativa e recompor a partir do registro durável. Uma parcial nova substitui a revisão anterior. |
| Intenção e resolução | Classificar trecho estável como candidato. Resolver Nome e Sobrenome contra os campos do cadastro da sala. | O classificador retorna evidência e expressão nominal. O resolvedor do orquestrador retorna resultado inequívoco, incompleto, ambíguo, ausente ou indisponível. Somente o orquestrador altera concessões. |
| Monitoramento acústico | Receber RMS/VAD, heartbeat e condição do áudio ativo. Expor aviso ao coordenador. | Aplicar validade temporal e distinguir silêncio, provável falha de captação e sinal insuficiente. Testar mudança de estado com e sem eventos passivos. |
| Ata, revisão e exportação | Gerar versão a partir de um snapshot congelado. Aplicação de processamento consulta e salva o artefato local. | A intenção e a telemetria ficam fora do corpus. Cada versão guarda evidência, estado de completude e hash. O PDF é servido ao operador somente dentro da aplicação no computador de geração. |

### 16.2 Modelo de domínio e DER lógico

| Entidade | Chave e relações propostas | Regras e índices iniciais |
| --- | --- | --- |
| Room | room\_id PK, coordinator\_participant\_id FK, state, room\_version, current\_turn\_id FK opcional | Lock transacional da linha da sala na mudança de estado. A referência ao turno atual aponta para turno da própria sala. room\_version cresce a cada mudança publicada. |
| Participant | participant\_id PK, room\_id FK, given\_name, family\_name, nome de exibição derivado, normalized\_name, role | Exigir os dois campos de origem. Room 1:N Participant. Índice (room\_id, normalized\_name) com homônimos permitidos. Na hipótese de perfis antigos com apenas o nome de exibição, pedir o preenchimento dos dois campos antes de novo pareamento ou ingresso. |
| Device e ClientCertificate | device\_id PK e participant\_id FK. Certificado com serial PK, device\_id FK, fingerprint, validity e revoked\_at | Participant 1:N Device. Device 1:N ClientCertificate, com rotação auditável. Uma identidade de conexão mapeia um único dispositivo autorizado. |
| SpeakingTurn | turn\_id PK, room\_id e device\_id FKs, token\_version, phase, lease\_deadline, cut\_seq opcional | Room 1:N SpeakingTurn. UNIQUE (room\_id, token\_version). Garantir apenas um turno vigente por sala. Padronizar lock e transação para que a concessão e a publicação sejam recuperáveis. |
| AudioFrame e CaptureGap | AudioFrame PK (turn\_id, chunk\_seq), sample\_offset, tamanho, hash e PCM temporário. CaptureGap com turno, intervalo de seq/offset, causa e situação | SpeakingTurn 1:N AudioFrame e CaptureGap. Validar continuidade por offset, acomodar último frame curto e registrar resolução ou aceitação explícita de lacuna. |
| TranscriptSegment e TranscriptSnapshot | Segmento final PK (turn\_id, segment\_id), offsets, texto. Snapshot com snapshot\_id PK, room\_id FK e completude. SnapshotSegment liga segmentos a snapshots e registra ordem | O snapshot aponta somente para segmentos finais, em ordem explícita. Snapshot iniciado após a barreira de dreno. |
| MinutesVersion e PdfArtifact | MinutesVersion UNIQUE (snapshot\_id, version), decisão de completude, origem e evidências. PdfArtifact com referência de versão, caminho sob diretório controlado e sha256 | Versão de ata tem até um PDF vigente. Publicação por arquivos temporários e finalização atômica proposta, com caminho registrado após validação. Retry da chave da versão é idempotente. |
| Inbox e Outbox | Inbox UNIQUE (consumer, message\_id). Outbox event\_id PK, aggregate\_id, status e tentativa | Gravar o efeito e a outbox na mesma transação. Índice por status e next\_attempt\_at. Consumidor confirma depois da persistência e tolera nova entrega. |

O TF-02 implementou as migrações por ordem de dependência. Primeiro sala, participação e certificados. Depois turnos, frames e lacunas. Em seguida snapshots, versões de ata, inbox e outbox. O PCM admitido fica temporariamente em `bytea` para acompanhar os metadados na mesma transação. Retenção e verificação de capacidade seguem nos TF-13 e TF-14. [Persistência e operação](../../processamento/README.md)

### 16.3 Contratos e versionamento

| Fronteira | Contrato candidato | Resultado e falhas |
| --- | --- | --- |
| HTTPS de pareamento e ingresso | POST /v2/coordinator/pairing/redeem habilita uma identidade administrativa via código presencial de uso único. POST /v2/rooms exige identidade pareada. POST /v2/rooms/\{room\_id\}/join exige chave da sala, given\_name, family\_name e CSR. | Pareamento e criação também validam os dois campos. Vínculo do pareamento ao dispositivo, consumo em transação, expiração e limite de tentativas. A chave de ingresso dos participantes tem escopo próprio. O rascunho OpenAPI propõe certificado HTTPS temporário como credencial do pareamento. |
| AMQP · eventos de sala | Envelope com schema\_version, message\_id, room\_id, timestamp\_utc e correlation\_id quando aplicável. Mutação de sala usa expected\_room\_version. HANDOFF ou RELEASE\_TURN de participante usa também expected\_turn\_id e expected\_token\_version. | ACK do consumidor após efeito durável. room.command.result correlaciona o resultado. Versão obsoleta gera resposta de conflito e sincronização do snapshot. Eventos repetidos devolvem o mesmo resultado quando aplicável. |
| AMQP · áudio | Corpo binário PCM S16LE mono a 16 kHz. Metadados incluem turn\_id, token\_version, chunk\_seq e sample\_offset. Frame regular tem 16.000 bytes, com exceção do final curto. | Separar confirm do broker e recibo de admissão durável da aplicação. Recibo cumulativo proposto com maior sequência contígua e lacunas conhecidas do turno. |
| AMQP · controle | Revogação, concessão, solicitação/renovação, ACKs e estado. Correlacionar ID de comando, sala, dispositivo, versão e turno. | Rejeitar concessão ou renovação obsoleta. APK só sinaliza fala quando novo modo estiver pronto e concessão vigente. |
| AMQP · aviso de captação | Proposta de evento capture.quality com room\_id, turn\_id, condition, observed\_at, validade e contagem de nós recentes por condição. | Entrega ao coordenador pela fila de controle. Expiração ou perda de fonte muda o cartão para condição desconhecida. Registro contém indicadores, sem PCM passivo. |
| Resultado da ata | Evento de conclusão contém status e metadados de versão permitidos. Aplicação de processamento usa interface local para salvar o PDF persistido. | Sem conteúdo binário do PDF no AMQP e sem rota LAN para baixar o arquivo. Quanto ao APK, a conclusão pode ser informada conforme a autorização. |

Proposta de formalização. Manter OpenAPI para ingresso HTTPS e AsyncAPI com JSON Schema para mensagens AMQP. Documentar limites de payload, códigos de erro e política de compatibilidade. Alteração aditiva usa valores opcionais com padrão documentado. Consumidor rejeita de modo observável versão incompatível. A revisão v2.3 explicita os dois campos obrigatórios no rascunho HTTPS. O envelope AMQP mantém schema\_version 2.

**Rascunhos de contrato para revisão.** O arquivo OpenAPI descreve o ingresso HTTPS. O arquivo AsyncAPI descreve os eventos críticos do orquestrador e os esquemas dos payloads. Os dois usam nomes candidatos e devem passar por validação de contrato antes da integração. [OpenAPI 3.1.1](https://spec.openapis.org/oas/v3.1.1.html) · [AsyncAPI 3.0.0](https://www.asyncapi.com/docs/reference/specification/v3.0.0)

[Contrato OpenAPI · JSON](contratos/tower-ai-ingresso-openapi-v2-3-proposta.json)

[Contrato AsyncAPI · JSON](contratos/tower-ai-eventos-asyncapi-v2-3-proposta.json)

### 16.4 Sequências excepcionais e invariantes

1. **Revogação confirmada.** Orquestrador envia REVOKE\_TOKEN. APK para captura ativa e reporta último índice produzido/tentado e maior sequência com recibo de admissão. Orquestrador fixa o corte e a nova versão em transação. Pode iniciar próximo turno após confirmar o encerramento ativo, enquanto o turno anterior reconcilia lacunas dentro do corte.
2. **Revogação sem ACK ou concessão atrasada.** Orquestrador invalida a concessão para novas operações ativas e espera confirmação de parada ou reconciliação segura. O prazo monotônico é ancorado no heartbeat local do APK. A expiração mantém a próxima concessão bloqueada, e versões ou sessões anteriores preservam a captura parada.
3. **PAUSE ou END durante transferência.** Serializar pela sala. O estado de encerramento ou de pausa bloqueia novas concessões. Respostas tardias só conciliam o turno correspondente. O novo titular depende de estado ACTIVE, versão atual e disponibilidade do destino no momento da concessão.

Se uma ação de tela, voz ou devolução usar a versão anterior enquanto outra transição já começou, devolver conflito de estado. Um encerramento voluntário confirmado com coordenador indisponível deixa a sala ativa sem titular até nova ação autorizada.
4. **Queda depois do commit.** Recibo da aplicação depende da gravação. Outbox reapresenta evento e inbox deduplica. O replay recupera STT a partir do último limite durável e publica finais de forma idempotente.
5. **Volta do dispositivo.** Consultar snapshot, trancar modo ativo por padrão e liberar captura após nova concessão válida. Frame tardio só pode ocupar lacuna reconhecida e dentro do corte permitido do turno.
6. **Falha de dreno ou PDF.** Classificar lacuna e preservar texto final. Repetir a geração pelo mesmo snapshot ou pedir autorização de versão parcial. Marcar a versão incompleta e não usar marca CLOSED enquanto faltar o artefato final persistido.

Invariantes de aceite. No máximo uma concessão vigente por sala. Nenhum frame admitido acima do corte do turno. Nenhuma lacuna silenciosa. O PDF é derivado de snapshot imutável e a operação de salvar ocorre no host gerador.

### 16.5 Android, STT e geração de ata

- **Android.** Perfil e credenciais persistidos separadamente. AudioRecord encapsulado em serviço de primeiro plano de microfone iniciado com atividade visível, com estado observável pela tela. A conexão AMQPS preserva controle e publicação em canais distintos. Fila temporária limitada por turno e sequência. Modo ativo só após prontidão do áudio e autorização vigente. Tela bloqueada, chamada, perda de serviço, Wi-Fi e bateria fazem parte do aceite.
- **STT e intenção.** Um buffer ordenado por turno preserva área estável e hipótese revisável. O agendador mede backlog e evita que inferências de janelas velhas acumulem, preservando frames admitidos. A validação da intenção usa trecho completo e estável, evidências, papel e destinatário do cadastro. Afinar a palavra de ativação com vozes reais e medir falso alvo, rejeições e latência de ponta a ponta.
- **Ata.** Primeiro congelar texto final e lacunas. Depois gerar JSON estruturado e verificar evidências, idioma e referências. Durante a reunião, carga de texto opcional deve preservar a cadência de STT. Depois de END, Qwen produz a versão de ata local. Exportação no computador de processamento, com caminho controlado e hash do artefato.

### 16.6 Implantação física e modelo de ameaças

| Área | Modelo de implantação e controle |
| --- | --- |
| Rede da sala | Quatro Androids e dois computadores na mesma LAN, com operação independente da internet. Validar endereços locais, SANs, firewall e comunicação com a saída WAN desligada. |
| Computador do broker | Somente RabbitMQ para mensageria. AMQPS entre APKs e processamento na LAN. Administração restrita a operador autorizado. |
| Computador de processamento | Serviço HTTPS de ingresso, orquestrador, PostgreSQL, IA e aplicação de ata. PostgreSQL, CA, volumes e runtimes usam interfaces e permissões locais dos serviços. O salvamento do PDF ocorre nesse computador. |
| Origem de identidade e permissões | Coordenador administra a própria sala. Titular solicita troca por voz ou pela interface. O encerramento da própria fala exige participante titular e confirmação. A finalização da reunião pertence ao coordenador. Participante publica na exchange do dispositivo e lê canais autorizados. Orquestrador, workers e aplicação local têm credenciais ou permissões próprias no seu escopo. |
| Ingresso indevido ou falsificação de papel | Validar confiança e SAN do serviço, chave temporária, certificado individual, vínculo do transporte a dispositivo/sala e autorização por papel. Verificar revogação em conexão existente. |
| Reentrega, atraso e pressão de fila | Validar versão, turno e idempotência, limitar filas e taxa por fluxo e instrumentar rejeições, atraso e lacunas. |
| Dados e PDF | Proteger raiz/intermediária e volumes, configurar acesso ao histórico e retenção e exercitar restauração. Publicar aos APKs somente estado autorizado. PDF fica disponível apenas para salvamento local na aplicação de processamento. |
| Voz ambígua, áudio ambiente e máquinas únicas | Nome autodeclarado permanece distinto de identidade. Um microfone ativo pode captar terceiros próximos. O aviso acústico sinaliza possibilidade e mantém decisão humana. Banco e broker únicos têm recuperação planejada e capacidade/tempo de recuperação a medir. |

O pareamento presencial de uso único é a decisão vigente. Como proposta de implementação, a aplicação de processamento emite o código e o APK envia código e CSR por HTTPS com identidade do serviço validada. O servidor vincula a autorização de criação à chave do APK e devolve um certificado temporário para HTTPS. Validar expiração, recuperação após resposta perdida, proteção da CA e revogação. Um novo pareamento exige um novo código exibido localmente.

Para retenção e recuperação, a proposta inicial mantém áudio ativo até concluir a recuperação e a geração da ata, respeitando uma janela configurável aprovada pelo grupo. Metadados, finais de transcrição e versões de ata seguem prazos próprios. O PDF é persistido por escrita temporária e promoção local, com verificação de hash e reconciliação de artefatos/registro após falha. Testar backup e restauração do computador de processamento e recuperação do broker separadamente para dimensionar redundância e objetivos de recuperação.

### 16.7 Matriz inicial de rastreabilidade

| Requisitos | Contrato ou módulo | Aceite e evidência a registrar |
| --- | --- | --- |
| RF01, RF18, RF19 · RNF01, RNF06, RNF09 | Ingresso HTTPS, CA, CSR, AMQPS/mTLS e perfis | Quatro Androids reais, código de pareamento consumido uma vez, chave de ingresso válida e vencida, identidade/papel rejeitados, indicador de captura, fluxo completo e reinício com os dois computadores na LAN sem internet. |
| RF02, RF03, RF04, RF09, RF10, RF11 · RNF02, RNF07, RNF12, RNF15 | Estado, token, leases e ACKs | START/PAUSE/RESUME, troca, reconexão, atraso de concessão, ausência de ACK e disparo após captura pronta. Medir troca saudável separadamente da recuperação. |
| RF07, RF09, RF21 · RNF06, RNF07, RNF12 | Seletor, autorização, HANDOFF, RELEASE\_TURN e END | Validar duas origens manuais, cancelamento sem comando, fim de fala por tela/voz com confirmação, turno obsoleto, coordenador indisponível e finalização explícita restrita ao coordenador. |
| RF05, RF07, RF20 | Texto estável, intenção e resolução nominal | Nome composto completo e incompleto, sobrenome ausente e uso de um sobrenome dentre vários, escolha privada de homônimos pelo titular, tentativa obsoleta, falsa palavra de ativação e falso encerramento. Medir desde início de fala até ACK\_ACTIVE. |
| RF06, RF12 · RNF05, RNF10, RNF13 | Telemetria e aviso de captação | Comparar silêncio real com atividade passiva recente e ativo silencioso. Vencer amostras e remover nó. Medir falsos avisos, energia e capacidade até o cenário de dez. |
| RF13 · RNF03, RNF04 | Áudio, STT e revisões | Checar frame de 500 ms, primeira parcial, atualização no APK, WER/CER e backlog em LAN. |
| RF08, RF17 · RNF08, RNF16 | Dreno, inbox/outbox, snapshot | Reiniciar processo entre commit e publicação. Recuperar e fechar com e sem lacuna, conferir integridade e autorização de versão parcial. |
| RF14, RF15, RF16 · RNF11, RNF14 | Ata, revisão, histórico e aplicação local | Conferir PDF com evidência, histórico após reinício, revisão versionada e salvamento no computador gerador. Validar que o APK recebe somente status permitido e que configuração de retenção funciona. |

## 17. Aplicação local e qualidade

O [Acervo](../ACERVO.md) identifica as decisões que os tickets devem preservar. A [estratégia automatizada](../testes-automatizados.md) define níveis de teste, relatórios e critérios de encerramento. O [índice dos tickets](../tickets/README.md) liga esses testes aos RF, RNF e cenários de aceite.

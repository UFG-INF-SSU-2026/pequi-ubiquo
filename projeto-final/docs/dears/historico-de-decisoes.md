# Histórico de decisões do Tower AI

Histórico da elaboração e das decisões até a consolidação da v2.3. A [especificação local](DEARS-v2.3.md) orienta a implementação.

**Registro de continuidade — Interação 01 · 29/11/2026**

**Documento de referência:** [Documento de Especificação Arquitetural e Requisitos de Sistema (DEARS) — Tower AI](DEARS-v2.3.md)

## 1. Finalidade

Este documento sintetiza a primeira interação de trabalho sobre a arquitetura do Tower AI, registrando as solicitações do responsável pelo projeto, os resultados da análise e as decisões consolidadas. Destina-se a contextualizar uma próxima conversa, sem substituir o acervo arquitetural principal.

## 2. Contexto do projeto

O Tower AI é um sistema distribuído para reuniões presenciais, integralmente operado em rede local (LAN). Utiliza smartphones Android como nós sensores, RabbitMQ para mensageria, controle de turnos por exclusão mútua, inteligência artificial local para transcrição e geração automatizada de atas em PDF. A implementação com ESP32 e microfones dedicados permanece fora do escopo atual, como referência de evolução futura.

## 3. Desenvolvimento da primeira interação

| Etapa | Solicitação | Resultado |
| --- | --- | --- |
| 1 — Registro inicial | Incorporar ao Notion a especificação arquitetural elaborada anteriormente com auxílio de outra IA. | Criação do DEARS, preservando os requisitos, a arquitetura, os protocolos e os contratos originais. |
| 2 — Análise crítica | Avaliar coerência, completude e viabilidade da proposta. | Identificação de fragilidades no controle distribuído de turnos, latência de transcrição, segurança, persistência, recuperação de falhas e finalidade da telemetria passiva. |
| 3 — Revisão arquitetural | Resolver inconsistências, estudar ingresso seguro por chave e certificados, viabilizar transcrição em quase tempo real e esclarecer modelo versus runtime. | Proposta de janelas incrementais, autenticação individual e mTLS, protocolo de token versionado e demais aprimoramentos; manutenção do Whisper large-v3-turbo. |
| 4 — Consolidação | Incorporar as propostas aceitas de forma coerente, substituindo decisões antigas e ampliando o acervo de estudo. | Atualização do DEARS para a versão 2.0, com 18 RF, 16 RNF, contratos revisados, referências, plano experimental e cinco diagramas visuais HTML/SVG em substituição ao Mermaid. |
| 5 — Reavaliação e pauta | Reavaliar a versão 2.0 pelos mesmos critérios e registrar futuras melhorias, sem implementá-las imediatamente. | Avaliação documental de 9,11/10 e inclusão da seção 14, com prioridades, natureza das pendências, artefatos arquiteturais e questões para discussão. |
| 6 — Casos de uso e ciclo de vida | Representar a jornada do coordenador e dos participantes, da criação da sala ao acesso à ata, esclarecendo ingresso seguro e confirmação de fala. | Inclusão da seção 15 no acervo, com matriz de casos de uso, fluxo em raias, representação conceitual da interface, pré/pós-condições e fluxos alternativos. Alinhamento das seções de requisitos, estados, token, segurança e testes. |
| 7 — Identificação nominal | Esclarecer que todo usuário informa nome completo na primeira abertura e que o próximo orador é indicado por nome e componentes adicionais. Aprovar tratamento determinístico de ambiguidades. | Inclusão de RF19/RF20, resolvedor nominal no orquestrador, cadastro, contratos, casos de uso, testes e diagrama de resolução. Avaliação vigente revisada para 9,16/10; decisão conceitual concluída, implementação e testes pendentes. |

## 4. Decisões ao fim da Interação 01

| Aspecto | Diretriz consolidada |
| --- | --- |
| Transcrição | Whisper large-v3-turbo, mantido por preferência expressa do responsável após testes anteriores. faster-whisper/CTranslate2 é a implementação proposta do mesmo modelo, a validar. |
| Streaming | PCM mono 16 kHz/16 bits, frames binários de 500 ms, primeira janela útil de aproximadamente 2 s, inferência a cada aproximadamente 1 s, contexto adaptativo e resultados parciais/finais. |
| Metas de desempenho | Primeira parcial e latência contínua p95 de até 3 s; broker p95 de até 100 ms; handoff p95 de até 2 s após intenção validada. São metas, não resultados medidos. |
| Segurança | Chave temporária de ingresso via HTTPS, CA local, certificados individuais, Android Keystore, AMQPS/mTLS e autorização por papel. |
| Controle distribuído | Orquestrador como autoridade do token; no máximo um titular autorizado, ACKs automáticos, versionamento, lease e validação. Novo falante não precisa aceitar manualmente: o APK confirma captura pronta e token válido antes de sinalizar autorização. |
| Identificação nominal | Nome completo obrigatório no perfil de todos os usuários; lista de integrantes; comando verbal por nome completo ou combinação inequívoca de componentes. Orquestrador resolve ID antes da revogação; em ambiguidade, ausência ou indisponibilidade mantém token e solicita esclarecimento. Nome não autentica; homônimos admitidos; aproximação apenas sugere. |
| Persistência | PostgreSQL como fonte de verdade, deduplicação, inbox/outbox, áudio temporário e snapshots de transcrições finais. |
| Sensoriamento | RMS em dBFS e VAD dos dispositivos passivos para monitoramento; áudio passivo não transmitido, telemetria excluída da ata. |
| Inteligência e ata | Classificação de intenções por regras com LLM como fallback; Qwen2.5-7B-Instruct para síntese local, evidências rastreáveis, revisão humana e PDF. |

## 5. Conclusão da interação

O DEARS v2.0 foi considerado uma especificação arquitetural consolidada, adequada para orientar a construção de um protótipo. A avaliação documental inicial de 9,11/10 foi revisada para 9,16/10 após aprovação da identificação nominal (requisitos funcionais e completude: 9,7; demais notas mantidas). São nove critérios qualitativos de pesos iguais, não prova de desempenho, segurança ou disponibilidade reais. O acervo passou a conter 20 RF e 16 RNF.

A evolução desta interação foi documental. O responsável relatou testes anteriores com Whisper large-v3-turbo, mas não apresentou métricas quantitativas. Não foram realizados novos benchmarks nem implementações durante a revisão.

## 6. Pauta registrada ao fim da Interação 01

O próximo passo previsto pelo responsável é estudar o acervo, confrontar a proposta com seu próprio entendimento e discutir possíveis ajustes. Não há cronograma definido nem autorização para executar antecipadamente todas as melhorias.

A seção 14 do DEARS registra a pauta: benchmark de transcrição incremental, formalização do controle de turno, protótipo de segurança, recuperação de falhas, qualidade das atas, modelagem de dados, políticas de retenção, contribuição do multissensoriamento, capacidade e alta disponibilidade. Também registra os artefatos de design ainda a elaborar, como diagramas de componentes e classes, DER, contratos formais, modelo de ameaças e matriz de rastreabilidade.

A seção 15 complementa essa pauta com a perspectiva de uso: WAITING antes do início, ingresso certificado, START pelo coordenador, concessão inicial de fala, handoff automático com ACK obrigatório, pausa/retomada, encerramento autorizado, dreno e PDF. A autoridade administrativa do coordenador independe da posse do token. A autenticação inicial do coordenador, aprovação de ingresso, perfis de acesso à ata, vibração e eventual opção de aceitar/recusar a palavra manualmente permanecem em discussão; a confirmação humana não é requisito vigente para handoff.

A identificação nominal está resolvida no nível da especificação (seção 6.4.1, RF19/RF20, UC11); resta implementar e validar nomes compostos, sobrenomes não consecutivos, homônimos, acentos, erros de STT, disponibilidade e experiência de esclarecimento. Não realizar transferências automáticas ambíguas. Preservar a arquitetura de segurança e demais pendências da seção 14.

**Orientação para continuidade:** utilizar o DEARS como fonte central da arquitetura vigente; este registro serve apenas como contexto da evolução. Distinguir decisões aceitas de propostas em aberto e resultados experimentais. Quando houver nova decisão, atualizar as seções afetadas, evitando duplicidades e contradições. Manter os diagramas visuais sem Mermaid, conforme preferência estabelecida.

---

## 7. Continuidade — parecer do projeto final

O parecer da v2.1 está registrado no [Documento de Especificação Arquitetural e Requisitos de Sistema (DEARS) — Tower AI](DEARS-v2.3.md). Este documento registra a trajetória da Interação 01 e as decisões daquela revisão.

- **Apresentação em 04/12/2026.** Evoluir a base testada do Marco 4 e demonstrar o novo modo de conduzir a reunião com quatro Androids físicos, RabbitMQ, ingresso certificado e passagem nominal da palavra por voz. Dimensionar o ingresso para mais aparelhos e testar o cenário de até dez dispositivos.
- **Sensor passivo.** A atividade vocal recente em um aparelho passivo, combinada com silêncio persistente no microfone ativo, pode gerar um aviso de qualidade de captação. O coordenador decide a intervenção. A telemetria permanece fora da ata.
- **Ata em PDF.** O arquivo só pode ser baixado ou salvo pela aplicação de processamento no computador que o gerou. O APK acompanha o estado de conclusão conforme as permissões da sala.
- **Avaliação.** A avaliação documental do parecer v2.1 foi **9,26/10**, com cálculo registrado como referência histórica no DEARS. O registro anterior de 9,16 descreve o encerramento da Interação 01. A rubrica oficial da disciplina é apresentada separadamente.
- **Desenho em revisão.** A seção 16 concentra modelos de arquitetura, contratos candidatos e critérios de aceite. A seção 14.2 concentra as pendências de decisão e validação.

---

## 8. Continuidade — controles de fala do DEARS v2.2

O [Documento de Especificação Arquitetural e Requisitos de Sistema (DEARS) — Tower AI](DEARS-v2.3.md) incorpora as decisões sobre fala, finalização e recuperação de erros na interface.

- **Pareamento do coordenador.** A aplicação de processamento exibe presencialmente um código de uso único para habilitar a criação da sala. A chave fornecida aos participantes é uma credencial separada.
- **Passar a palavra.** Coordenador e titular podem abrir o painel rolável, selecionar um próximo integrante elegível e confirmar. “Ninguém / voltar” fecha o painel sem afetar o turno.
- **Encerrar a própria fala.** Ação de participante titular, disponível na tela e por pedido verbal explícito. Após confirmação no APK, o turno termina e devolve a palavra apenas ao coordenador disponível. Se ele estiver indisponível, a sala fica sem orador, o coordenador é avisado e a fala depende de nova ação autorizada.
- **Finalizar a reunião.** Ação exclusiva do coordenador, com confirmação. Na voz, o aviso aparece após comando explícito de finalizar a reunião. Uma expressão genérica de encerramento preserva o turno.
- **Passagem nominal por voz.** A transferência automática exige primeiro nome e pelo menos um sobrenome. Primeiro nome isolado único pede sobrenome. Em ambiguidade, somente o celular do titular que fez o comando exibe os nomes compatíveis e permite confirmar a escolha.
- **Implantação e persistência.** O RabbitMQ fica em um computador dedicado. O segundo hospeda ingresso, PostgreSQL, orquestração, processamento local e exportação da ata. Celulares e computadores usam a mesma LAN, inclusive sem acesso à internet.
- **Ensaio e evolução.** Após a implementação, executar o teste de aceite com quatro Androids e os dois computadores, com a saída para a internet desligada. O roteiro está na seção 14.5 e as propostas pós-MVP na seção 14.6.

---

## 9. Consolidação da v2.3 — Nome e Sobrenome

Na primeira abertura do APK, todo usuário preenche **Nome** e **Sobrenome** em campos separados. Nome admite prenomes compostos. Sobrenome admite um ou mais sobrenomes. Os limites entre os dois vêm do que o usuário preencheu.

A passagem automática por voz exige todo o campo Nome e ao menos um sobrenome do campo Sobrenome. Por exemplo, para Nome Maria Eduarda e Sobrenome Oliveira Costa, “Maria Eduarda Costa” atende à regra. Uma correspondência incompleta pede a parte faltante. Em ambiguidade, o celular do titular que iniciou a troca mostra os candidatos para seleção confirmada.

A nota documental do [Documento de Especificação Arquitetural e Requisitos de Sistema (DEARS) — Tower AI](DEARS-v2.3.md) é **9,30/10**, calculada na seção 14.1. O teste físico em LAN sem internet integra o aceite após a implementação.

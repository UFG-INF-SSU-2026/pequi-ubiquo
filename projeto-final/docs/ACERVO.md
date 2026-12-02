# Acervo de engenharia do projeto final

Este acervo registra a passagem da engenharia de produto para a engenharia de software do Tower AI. A primeira etapa reuniu necessidades, comparou a trajetória dos marcos com o feedback da disciplina, definiu o novo funcionamento e rastreou requisitos e critérios de aceite no DEARS v2.3. A etapa atual organiza a execução em tickets locais, com dependências, critérios de conclusão e espaço para registrar alterações e evidências. A implementação começa pela execução desses tickets.

A [rede de sensores v3](rede-sensores-v3.md) e o [contrato multicanal](transcricao-multicanal.md) descrevem a arquitetura definitiva adotada na Beta 1.0. A [instalação da Beta](../release/README.md) vincula os aparelhos Android, o Processamento e o Broker por meio do ingresso da sala e dos certificados. As seções abaixo registram a elaboração do DEARS v2.3, consolidado em 29 de novembro de 2026 e mantido integralmente no repositório. A avaliação documental de 9,30/10 corresponde a 83,7 pontos em nove critérios de peso igual. A rubrica oficial avalia apresentação e artefatos. [DEARS completo](dears/DEARS-v2.3.md) · [Histórico de decisões](dears/historico-de-decisoes.md)

## Por que chegou a este desenho

| Etapa | Contribuição para o projeto final |
| --- | --- |
| Marco 1 | Modelou a sala conectada, os sensores e o processamento no ambiente. [Análise inicial](../../README.md) · [Processamento e distribuição](../../atividade-02.md) |
| Marco 2 | Exercitou eventos, sequências, confirmação e tolerância a reenvios. [Marco 2](../../marco-2/README.md) |
| Marco 3 | Introduziu broker local, credenciais, canal protegido e indicadores. [Marco 3](../../marco-3/README.md) |
| Marco 4 | Entregou APK, áudio e webcam, decisão de contexto, IA local, persistência e PDF. A captura por HTTPS, o SQLite e a abertura influenciada pela webcam são referências da versão entregue. [Marco 4](../../marco-4/README.md) · [Evidências](../../marco-4/docs/verificacao.md) |
| Projeto final | Segundo o relato do grupo, o professor avaliou bem o Marco 4 e apontou distância entre a proposta construída na disciplina e a entrega final. O novo fluxo torna visível a coordenação entre celulares, o efeito dos sinais passivos e a resposta no APK. Integra broker, autoridade de fala, processamento de borda e ata mantendo a LAN como ambiente de operação. |

O reuso avaliado inclui Kotlin/Compose, AudioRecord, validação HTTPS, carregamento local do Whisper, contrato de ata, renderização de PDF e ensaios do Marco 4. RabbitMQ, PostgreSQL e os controles de turno da versão final têm contratos próprios. A validação do reuso acontece em cada ticket que tocar esses componentes.

## Rastreabilidade das necessidades

| Necessidade de produto | Requisitos que a concretizam | Evidência futura |
| --- | --- | --- |
| Reunir o grupo presencialmente mesmo em uma sala sem internet | RF01, RF18, RF19, RNF01, RNF03, RNF06, RNF09 | AC01 e AC11 |
| Dirigir a palavra com o telefone e corrigir devoluções ou ambiguidades | RF02, RF03, RF04, RF05, RF07, RF09, RF10, RF20, RF21, RNF02, RNF12 | AC02, AC03 e AC04 |
| Perceber problema na captação com observações de vários aparelhos | RF06, RF12, RNF05, RNF10, RNF13 | AC06 e AC10 |
| Acompanhar a fala durante a reunião | RF13, RNF04, RNF15 | AC05 e AC10 |
| Preservar o que foi admitido quando houver falha | RF11, RF17, RNF07, RNF08, RNF16 | AC09 |
| Produzir, recuperar e revisar uma ata em PDF no computador de processamento | RF08, RF14, RF15, RF16, RNF11, RNF14 | AC07 e AC08 |

O índice dos tickets liga cada requisito ao passo de construção e aos cenários de aceite. [Matriz de rastreabilidade](tickets/README.md#rastreabilidade-inicial)

## Documentos de referência

| Documento | Uso |
| --- | --- |
| [Especificação](especificacao.md) | Desenho vigente, interfaces, ciclo de vida e limites. |
| [Requisitos funcionais](requisitos-funcionais.md) | Comportamentos esperados, identificados de RF01 a RF21. |
| [Requisitos não funcionais](requisitos-nao-funcionais.md) | Segurança, operação local, confiabilidade, métricas e metas de RNF01 a RNF16. |
| [Testes e evidências](testes-e-evidencias.md) | Resultados já observados e roteiro de aceite a executar após a implementação. |
| [Testes automatizados](testes-automatizados.md) | Estratégia, executores, dados de teste, relatório e critérios de qualidade por ticket. |
| [Protocolo de execução](protocolo-de-execucao.md) | Checklists de início, construção e encerramento, com registro de Q0 e dos testes de cada ticket. |
| [Compilado dos tickets](tickets/README.md) | Origem, dependências, sequência e matriz de rastreabilidade dos passos de construção. |
| [Auditoria para a próxima sessão](auditoria-proxima-sessao.md) | Oito pendências da última utilização da versão gerada. |
| [Proposta de rede de sensores acústicos](proposta-rede-sensores-acusticos.md) | Criação e ingresso sem cadastro nominal, seleção de microfone e revisão dos oito pontos da auditoria. |
| [Plano de implementação da rede de sensores acústicos](plano-implementacao-rede-sensores-acusticos.md) | Etapas de arquitetura, implementação, verificação e empacotamento da nova build. |
| [Arquitetura da rede de sensores v3](rede-sensores-v3.md) | Contratos de ingresso, medição de qualidade, ciclo da sala e rastreabilidade da migração. |
| [Relatório de implementação e ensaio v3](relatorio-ensaio-auditoria.md) | Resultados dos oito pontos, quatro Androids, cobertura da troca de microfone e pacotes 0.2.0-alpha.1. |

## Cobertura da especificação no repositório

O DEARS completo foi incorporado em Markdown, com seu histórico, tabelas e exemplos de mensagens. Os diagramas são HTML locais e os contratos candidatos são JSON locais. Esta tabela mostra o produto de cada parte do acervo e onde continua o trabalho.

| Seção do DEARS | O que existe no repositório | Etapa relacionada |
| --- | --- | --- |
| § 1 · Visão geral | Apresentação do projeto e escopo no README e na especificação resumida | TF-01 e TF-15 |
| § 2 · Hardware | Escopo de uma sala, quatro Androids e dois computadores. Evoluções de sensores constam no DEARS e na pauta pós-MVP | TF-01 e TF-14 |
| § 3 · Requisitos | Catálogos com 21 RF e 16 RNF e matriz requisito → ticket → aceite | TF-01 a TF-15 |
| § 4 · Arquitetura | Diretórios dos três módulos, responsabilidades e diagrama local da LAN | TF-01 a TF-05 |
| § 5 · Estados da sala | Tabela WAITING a CLOSED e diagrama de estados | TF-06 e TF-12 |
| § 6 · Captura, voz e contexto | Diagramas da transcrição, turnos e resolução nominal. Especificação de frames, perfil e telemetria | TF-06 a TF-11 |
| § 7 · Mensageria | Topologia e exemplos no DEARS, contrato AsyncAPI local | TF-03, TF-08 e TF-10 |
| § 8 · Ata | Dreno, snapshot, conteúdo e salvamento local do PDF | TF-12 e TF-13 |
| § 9 · Modelos locais | Runtimes e parâmetros, preparação offline e evidências de inferência | TF-01, TF-09 e TF-12 |
| § 10 · Ingresso e segurança | Fluxo certificado, diagrama e proposta OpenAPI local | TF-03 e TF-05 |
| § 11 · Persistência e recuperação | Modelo de dados, inbox/outbox, exportação e política de falhas por esclarecer | TF-02, TF-08, TF-13 e TF-14 |
| § 12 · Validação | Cenários AC01–AC11, resultados anteriores e critérios de desempenho | TF-14 e TF-15 |
| § 13 · Referências e decisões | Histórico local e referências técnicas complementares | TF-01 e tickets afetados |
| § 14 · Parecer e melhorias | Quadro de nota, pauta, fronteiras da avaliação e plano de ensaio. Evoluções ficam associadas às evidências | TF-14 e TF-15 |
| § 15 · Casos de uso | Diagrama de atores, ciclo e interface Android, com cenários ligados ao aceite | TF-04, TF-06, TF-07 e TF-10 |
| § 16 · Modelos candidatos | DER proposto, sequências excepcionais, contratos, implantação e rastreabilidade | TF-01, TF-02, TF-03, TF-06 e TF-14 |

A separação entre decisão, proposta e resultado está preservada. O DEARS e a matriz orientam o desenvolvimento. Os testes e as evidências registram o que funciona quando os tickets forem executados.

## Decisões de referência das salas v2.3

- Dois computadores e os Androids na mesma LAN. O RabbitMQ roda em um computador dedicado. O computador de processamento hospeda ingresso, PostgreSQL, orquestrador, IA e exportação do PDF. O fluxo deve funcionar com a saída para a internet desligada.
- Na primeira abertura, Nome e Sobrenome ficam em campos obrigatórios distintos. O comando automático exige o Nome inteiro e ao menos um sobrenome cadastrado. Só o celular do titular que originou a ambiguidade recebe candidatos para seleção.
- O coordenador se habilita por código de pareamento presencial de uso único e emite chave de ingresso distinta para participantes. Identidades individuais e AMQPS/mTLS separam ingresso, permissões e autoridade da fala.
- O coordenador e o titular podem passar a palavra pela tela. O participante titular pode encerrar a própria fala com confirmação. A devolução vai ao coordenador disponível. Somente o coordenador confirma o encerramento da reunião.
- Um único titular envia PCM. Aparelhos passivos produzem RMS/VAD local. A comparação com silêncio persistente no ativo gera um aviso de possível falha de captação ao coordenador.
- Whisper large-v3-turbo executa localmente. A ata usa texto final de snapshot reconciliado. O PDF é salvo pela aplicação de processamento no computador gerador.

## Como executar e manter os tickets

O protocolo de execução vale para trabalho no acervo e nos tickets. Ele encadeia dependências, requisitos, contratos, cenários e evidências, com Q0 antes e depois das alterações. Ajustes de escopo são registrados na própria ficha. Quando uma descoberta exigir um novo passo, mantenha o ID original e vincule o novo ticket com a justificativa e o impacto. [Checklist de execução](protocolo-de-execucao.md)

Use os estados **A fazer**, **Em andamento**, **Bloqueado** e **Concluído**. O índice inicial registra a rastreabilidade preparada nesta etapa. As fichas começam em **A fazer**.

## Como a qualidade entra na execução

Cada ficha tem uma seção **Testes automatizados**, com um controle TA e os níveis que a verificam. Quando o ticket introduzir um executor ou uma fixture, a mesma ficha deve registrar como repetir a execução. O pacote de entrega inclui o comportamento e a verificação correspondente.

1. Executar a checagem local do acervo no início e após as alterações. Ela verifica instruções, protocolo, arquivos, anexos, contratos JSON e vínculos de trabalho sem precisar de acesso a serviços externos.
2. Executar testes de regra e interface com entradas controladas. Para alterações de protocolo, persistência ou identidade, somar testes de contrato e integração com dados e credenciais descartáveis.
3. Rodar regressões nos pontos tocados e registrar comando, ambiente, revisão e relatório. Medir desempenho e observar comportamentos dependentes de microfone nos equipamentos representativos.
4. Antes da entrega, repetir o fluxo com a WAN desligada e reunir evidência da admissão de fala, do aviso de captação, do histórico após reinício e do salvamento local de PDF. Relacionar cada resultado ao critério da disciplina correspondente.

O Q0 verifica o acervo e os estados dos tickets. TA02 e TA03 cobriram PostgreSQL e RabbitMQ reais na bancada. TA04 verificou perfil e identidade no APK. TA05 encerrou o ingresso com dois Androids emulados. TA06 e TA07 verificaram exclusão mútua, mensagens de controle e AudioRecord. As fichas registram os resultados e o que precisa passar nos equipamentos da sala. [Estratégia automatizada](testes-automatizados.md) · [Resultados e cenários de aceite](testes-e-evidencias.md)

## Planejamento assistido por IA

| Prática proposta | Aplicação no repositório |
| --- | --- |
| Dar ao Codex um recorte de trabalho | Fornecer o ID do ticket, os requisitos citados, os caminhos de escrita, o cenário de aceite e as decisões vigentes. Ler a implementação do Marco 4 apenas nos pontos reaproveitados. |
| Definir testes antes das interfaces de integração | Escrever exemplos de entrada/resultado para casos normais, duplicata, atraso e perda de conexão. Usar fixture sintética identificada para áudio e ata. |
| Automatizar verificações repetíveis | À medida que os módulos existirem, registrar comandos de compilação Android, validação de configuração do broker, testes do processamento e integração com banco e broker. Colocar os comandos estáveis na CI do repositório quando o grupo aprovar. |
| Revisar contrato, diff e evidência | Um integrante confere IDs, permissões, concorrência, dados de reunião e o resultado dos testes. O registro distingue o que a IA sugeriu, o que o grupo adotou e como foi verificado. |

O plano é suficiente para iniciar a fundação. Antes dos respectivos passos de integração, fechar as pendências abaixo. Elas já estão ligadas aos tickets e podem ser refinadas durante o desenvolvimento.

| Decisão ou informação a fechar | Quando usar |
| --- | --- |
| Inventário dos dois computadores, quatro Androids, nomes ou IPs locais, SANs e caminho offline para dependências e pesos | TF-01 e TF-03 |
| Versões do broker, banco, ferramentas Android e runtimes, procedimento de emissão e revogação de CA/certificados | TF-01, TF-03 e TF-05 |
| Duração e tentativas do código de pareamento, política de aprovação de entrada e mapeamento para identidade individual | TF-05 |
| Lease inicial e renovação, recibo durável, corte do turno e política de reconciliação | TF-06, TF-08 e TF-14 |
| Estabilidade de texto, regras de voz e VAD, limiares e validade do aviso de captação | TF-09, TF-10 e TF-11, com valores aferidos no ambiente real |
| Prazos de retenção, papéis de revisão/publicação e restauração de dados locais | TF-13 e TF-14 |

Fila de pedido de palavra, confirmação opcional do destinatário, vibração, calibração acústica ampliada e redundância são propostas pós-MVP. A seção 14.6 do DEARS as vincula aos problemas observados no ensaio.

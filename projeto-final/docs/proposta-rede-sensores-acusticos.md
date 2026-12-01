# Proposta de arquitetura para a rede de sensores acústicos do Tower AI

**Em avaliação · 30/11/2026**

O Tower AI passa a tratar os celulares de uma reunião presencial como uma rede de sensores acústicos sem fio. Os aparelhos medem a qualidade da captação, o processador seleciona uma fonte de áudio por vez e a transcrição alimenta a ata em PDF. Esta proposta incorpora os oito pontos da [auditoria de 30/11/2026](auditoria-proxima-sessao.md) e identifica as revisões necessárias no [DEARS v2.3](dears/DEARS-v2.3.md).

As tarefas, verificações e artefatos da entrega estão no [plano de implementação da rede de sensores acústicos](plano-implementacao-rede-sensores-acusticos.md).

## Criação, ingresso e controle da reunião

- A primeira tela do Android tem duas opções, **Criar** e **Conectar**. O celular que cria a sala fica responsável pela reunião e recebe o código que os demais usam para ingressar. O código tem até seis dígitos numéricos. A proposta prevê validade do código e limite de tentativas.
- O fluxo dispensa nome, sobrenome e escolha de papel. O processador associa cada aparelho à sala por um identificador técnico e vincula a autorização de controle à credencial do celular criador. O serviço de processamento roda no computador. A seleção de microfone pode escolher qualquer aparelho elegível, inclusive o criador.
- O celular criador pode pausar, retomar ou finalizar manualmente. Pausar interrompe a captação e preserva o que já foi transcrito. Finalizar corta novas admissões de áudio, drena o conteúdo recebido, gera a ata, invalida o ingresso e libera a sala ativa. O processador também pode finalizar quando o temporizador configurado expirar. Os dois caminhos convergem para a mesma finalização, que precisa tolerar pedidos simultâneos ou repetidos.
- A fala entra na transcrição como conteúdo da reunião. Os fluxos de comando por voz, passagem manual da palavra e resolução nominal saem do desenho. O identificador do microfone selecionado informa a origem técnica do áudio. A ata pode registrar nomes citados no conteúdo quando o texto sustentar a atribuição.

## Seleção e troca de microfone

Cada celular com microfone pronto estima, em janelas curtas, a presença de fala, a relação entre fala e ruído e a saturação. O RMS e a detecção de atividade de voz existentes são a base para estimar o nível da fala e o piso de ruído. O microfone atual também reporta qualidade. O RabbitMQ transporta as medições, as mensagens de concessão e o áudio. O processador compara leituras recentes da mesma janela e concede a uma fonte por vez o envio de PCM para a transcrição. Os demais aparelhos enviam apenas as medições. [Sensoriamento atual no TF-11](tickets/TF-11-sensoriamento-passivo.md) · [Estudo de seleção de microfones por relação sinal-ruído](https://www.isca-archive.org/interspeech_2011/cossalter11_interspeech.pdf)

| Parâmetro de histerese | Valor inicial para bancada |
| --- | --- |
| Janela de comparação | 1 segundo |
| Vantagem mínima sobre o microfone ativo | 3 dB na estimativa da relação entre fala e ruído, entre fontes com leitura válida |
| Vantagem sustentada | 3 janelas consecutivas |
| Intervalo mínimo entre trocas | 5 segundos desde a última troca |

Os valores são ajustáveis. Em empate ou oscilação curta, o processador mantém a fonte atual. Prefere uma pausa na fala para efetuar a troca. Se o captador atual ficar indisponível, pode conceder o envio a um reserva elegível assim que a revogação ou a expiração da concessão anterior tornar a troca segura. A versão da concessão permite rejeitar áudio atrasado da fonte anterior. O ensaio deve registrar lacunas, trechos repetidos e o atraso introduzido pela troca. [Controle atual no TF-06](tickets/TF-06-controle-de-turno.md) · [Áudio durável no TF-08](tickets/TF-08-audio-duravel.md)

## Incorporação dos oito pontos da auditoria

| Ponto | Requisito na proposta | Evidência esperada |
| --- | --- | --- |
| 1. Termo de ciência | Exibir o termo no primeiro uso aplicável e persistir a ciência no aparelho. Manter visível o estado do microfone durante a sessão. | Reabrir o app, criar e entrar em outra sala com a ciência já registrada. RF18, AC01, TA04. |
| 2. Chave de ingresso curta | Exibir ao criador um código numérico de até seis dígitos que permita entrar como membro. | Completar o ingresso de outro aparelho com o código exibido. RF01, AC01, TA05. |
| 3. Prontidão do microfone | Solicitar ativação ou permissão do Android em **Criar** e **Conectar** e informar a prontidão antes da reunião. Só aparelhos prontos ficam elegíveis para seleção. | Exercitar os dois caminhos e verificar a reação à negativa de permissão. RF10, RF18, RNF02, AC01, AC02, TA07. |
| 4. Retorno de conexão | Estabelecer a conexão com o RabbitMQ em segundo plano e mostrar confirmação ou falha em linguagem de uso do app. | Exercitar conexão disponível e indisponível e conferir a mensagem em cada caso. RF01, RNF03, AC01, TA05. |
| 5. Aplicação web de atas | Oferecer uma interface que liste os PDFs disponíveis, abra cada arquivo no navegador e permita baixá-lo. O processador disponibiliza os documentos após concluir a geração. | Gerar uma ata de teste e verificar o vínculo do item listado com o PDF exibido e baixado. RF14, RF16, RNF03, AC07, AC08, TA13. |
| 6. Fechamento e retorno à espera | Concluir a ata, retirar a sala encerrada das sessões ativas e aceitar nova reunião. Investigar o possível travamento no caminho de finalização. | Encerrar a primeira reunião e ingressar na segunda sem reiniciar o processador. RF07, RF08, RF17, AC07, AC09, TA12, TA14. |
| 7. Configuração por terminal | Solicitar separadamente os endereços de processamento e da aplicação web no assistente usado pelo operador para a configuração. | Conferir os prompts, a destinação dos valores e o diagnóstico de um endereço indisponível. RNF01, RNF03, AC01, AC11, TA16. |
| 8. PDFs sem autenticação | Permitir listar, abrir e baixar os PDFs no catálogo web sem login, credencial ou regra de acesso por usuário. A proposta considera o ambiente da LAN da sala. | Abrir o catálogo em uma sessão limpa e visualizar e baixar o PDF sintético. RF14, RF16, AC07, AC08, TA13. |

## Conflitos com a especificação atual

| Regra atual | Revisão a propor |
| --- | --- |
| RF01 e RF19 exigem perfil completo. A OpenAPI requer `given_name` e `family_name` em criação e ingresso. | Revisar o contrato HTTPS, o armazenamento de identidades e AC01/TA04–TA05 para aceitar aparelhos sem cadastro nominal e atribuir o controle ao criador. O pareamento técnico do aparelho com o serviço pode usar a credencial do APK. [OpenAPI vigente como referência](dears/contratos/tower-ai-ingresso-openapi-v2-3-proposta.json) |
| RF02, RF04, RF05, RF07, RF09, RF20 e RF21 vinculam o controle ao coordenador, ao titular da fala e a comandos por voz ou pela tela. | Revisar o ciclo da reunião, a transcrição e o contrato de eventos. Reaproveitar a exclusividade e a versão da concessão de áudio. Substituir os cenários de passagem e desambiguação de AC03/AC04 por testes de seleção automática e da fala transcrita sem efeito de controle. Adaptar AC02 e AC09 para encerramento manual e por tempo. [AsyncAPI vigente como referência](dears/contratos/tower-ai-eventos-asyncapi-v2-3-proposta.json) |
| RF06 e RF12 usam RMS e atividade de voz de sensores passivos para avisar sobre falha de captação. RNF12 mede a troca a partir de uma intenção validada. | Ampliar a telemetria de qualidade para as fontes ativa e passivas e manter as métricas fora da ata. Medir a troca automática desde a vantagem sustentada e informar separadamente o tempo de recuperação após falha do captador. Rever AC05, AC06, AC10 e TA06/TA08/TA11. [Especificação v2.3](especificacao.md) |
| RF18 e a especificação atual associam o termo ao ingresso na sala. | Registrar a ciência uma única vez antes da primeira captação aplicável. Usar o indicador de microfone durante o uso da sala. [Requisitos funcionais](requisitos-funcionais.md) |
| RF14, RF16 e RNF03 descrevem exportação local e histórico autorizado. | Acrescentar o catálogo anônimo de PDFs à arquitetura, aos requisitos e a AC07/AC08. Todo aparelho que alcançar a interface poderá obter os PDFs disponíveis. Delimitar o catálogo à consulta de PDFs e manter as operações de administração no processamento. [Histórico e retenção no TF-13](tickets/TF-13-historico-e-retencao.md) |
| TF-16 prevê que o operador informe no computador de processamento os endereços AMQPS e HTTPS administrativo do broker. | Revisar o roteiro de configuração para incluir os endereços do processamento e da aplicação web como entradas distintas. Especificar onde o assistente roda e quais serviços consomem cada endereço. O diagnóstico do operador e a mensagem de conexão no Android atendem a fluxos diferentes. [Configuração no TF-16](tickets/TF-16-configuracao-local.md) |

Após a avaliação, sincronizar as seções afetadas do DEARS e da especificação resumida, os requisitos RF/RNF, os contratos OpenAPI e AsyncAPI, os diagramas de arquitetura, interface e ciclo da sala e os cenários AC/TA correspondentes. [Matriz de rastreabilidade](tickets/README.md#rastreabilidade-inicial)

## Decisões e verificações de bancada

- **Temporizador.** A proposta inicial conta tempo ativo e suspende a contagem durante a pausa. Definir a forma de configurar a duração e confirmar essa regra antes de implementá-la.
- **Queda do celular criador.** Um captador reserva pode assumir o áudio enquanto o criador reconecta. A proposta preserva o controle com a credencial original. Falta decidir como lidar com a perda definitiva do aparelho em uma sala sem temporizador.
- **Quatro aparelhos e áudio sintético.** Verificar quatro emuladores simultâneos junto dos serviços locais e tentar injetar em cada microfone versões da mesma fala, com ruído e saturação diferentes. Comparar fonte fixa e seleção automática em empate, vantagem sustentada e queda da fonte. Quando houver transcrição, comparar contra o texto de referência. Registrar se o áudio entrou pelo microfone Android, por arquivo em prova isolada ou diretamente no processamento.
- **Capacidade e integração.** Confirmar acesso ao Docker, recursos da bancada, disponibilidade dos modelos de IA e geração do PDF. Testar cinco e dez aparelhos se houver capacidade, identificando emuladores e clientes de simulação. O ensaio com dispositivos físicos continua necessário para avaliar ruído, reverberação e comportamento em Wi-Fi real. [Cenários de aceite e evidências](testes-e-evidencias.md)

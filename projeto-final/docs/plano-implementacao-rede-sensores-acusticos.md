# Plano de implementação da rede de sensores acústicos do Tower AI

**Sequência de execução da nova build · 30/11/2026**

O objetivo é entregar um APK com criação e ingresso sem cadastro nominal, um processador que selecione automaticamente o microfone com melhor captação, a consulta web das atas e a configuração guiada da bancada. O empacotamento do broker depende do impacto do novo contrato na configuração, nas permissões ou nas rotas instaladas. Os oito pontos da auditoria são critérios do plano. [Proposta de arquitetura](proposta-rede-sensores-acusticos.md) · [Auditoria](auditoria-proxima-sessao.md)

## Tarefas em ordem de execução

| Etapa | Entrega | Verificação para avançar |
| --- | --- | --- |
| 1. Reestruturar a arquitetura | Revisar DEARS, especificação, RF/RNF, diagramas, contratos HTTPS/AMQP e AC/TA afetados. Definir a transição dos dados existentes, a identidade técnica do aparelho, a concessão de áudio, o ciclo da reunião e as interfaces da web e do terminal. | Q0 aprovado. Fluxos e contratos coerentes com a proposta, com decisões provisórias e critérios dos oito pontos registrados. |
| 2. Implementar criação e ingresso | Adaptar processamento, persistência e APK para **Criar** e **Conectar**, com código de até seis dígitos e autorização de controle pelo aparelho criador. Persistir a ciência de captação, solicitar permissão de microfone nos dois caminhos e estabelecer a conexão ao broker em segundo plano. | Criador e membro entram sem nome nem sobrenome. Outro aparelho ingressa com o código exibido. A ciência persiste ao reabrir o app. Negativa do microfone e falha de conexão têm retorno claro. TA04/TA05/TA07, AC01. |
| 3. Implementar a rede de sensores | Publicar medições de fala, ruído e saturação dos aparelhos prontos. Selecionar uma fonte no processador, aplicar histerese configurável e reaproveitar concessões versionadas para admitir um fluxo de PCM. Remover controles de passagem e acionadores por voz do fluxo distribuído. | Exercitar empate, vantagem sustentada, queda da fonte, medição vencida e áudio atrasado da concessão anterior. Conferir que frases transcritas não alteram estado. TA06/TA08/TA09/TA11, AC03–AC06 e AC10 revistos. |
| 4. Implementar pausa, finalização e liberação da sala | Permitir pausa, retomada e finalização manual ao criador. Fazer o processador encerrar por tempo quando o limite configurado expirar. Reconciliar áudio admitido, gerar o PDF, invalidar o ingresso e liberar a vaga para outra sala. | Conferir autoridade em cada ação, temporizador e corrida entre finalização manual e por tempo. Executar duas reuniões seguidas sem reinício e verificar o PDF da primeira. TA06/TA12/TA14, AC02/AC07/AC09. |
| 5. Implementar o catálogo web | Servir na rede local a lista de atas em PDF, com visualização e download sem login. Ligar os arquivos disponíveis à geração e retenção do processamento. | Gerar um PDF sintético, abrir a lista em sessão de navegador limpa e conferir que visualização e download correspondem ao documento gerado. TA13, AC07/AC08. |
| 6. Atualizar a configuração e o broker | Adaptar o assistente de terminal para pedir separadamente o endereço do processamento e o da web. Conferir o diagnóstico e alinhar AMQPS, rotas e permissões ao contrato da rede de sensores. | Exercitar endereços válidos e falhas de conexão. Conferir publicação e autorização dos novos eventos. Registrar se a distribuição do broker precisa mudar. TA03/TA16, AC01/AC11. |
| 7. Ensaiar, empacotar e entregar | Compilar e ensaiar o APK e o processamento com áudio sintético. Tentar quatro emuladores simultâneos com microfones virtuais e comparar fonte fixa com seleção automática. Gerar o APK, o instalador ou artefato executável do processador e, se aplicável, o pacote do broker. | Registrar a cobertura efetiva de cada ponto, quantos dispositivos rodaram, o percurso do áudio e os resultados de transcrição e PDF. Registrar versão, caminho e SHA-256 dos pacotes gerados. TA15, regressões afetadas e Q0 final. |

## Decisões provisórias para a execução

- O temporizador opcional conta tempo de reunião ativa e suspende a contagem durante a pausa. O mesmo caminho de finalização processa o pedido do criador e a expiração, de forma idempotente.
- A reconexão recupera a autorização do criador pela credencial do aparelho. A troca do microfone é independente dessa autoridade. A perda definitiva do criador em uma sala sem temporizador permanece uma decisão de produto a registrar no relatório.
- A histerese começa com margem de 3 dB na estimativa da relação fala-ruído, três janelas de 1 segundo e intervalo mínimo de 5 segundos entre trocas. Usar parâmetros configuráveis e registrar o equilíbrio observado entre estabilidade e atraso.
- Manter os dados e artefatos das reuniões anteriores. Criar uma versão identificável para a nova build e empacotá-la em uma pasta própria em `projeto-final/dados/releases/`. O [guia de release](../release/README.md) e o [empacotador](../release/empacotar.py) orientam a geração local.

## Continuidade entre etapas

Antes de passar à próxima tarefa, gravar um resumo curto de retomada no diretório de execução sob `projeto-final/dados/ensaios/`. Atualizá-lo também quando houver bloqueio ou antes de uma interrupção. Registrar a tarefa e seu estado, as decisões aplicadas, arquivos alterados, comandos e resultados de testes, evidências e artefatos, o próximo passo executável e a cota informada pelo Codex, quando disponível. Na retomada, usar o resumo e os arquivos da etapa relevante. Usar a compactação da conversa quando o recurso estiver exposto na sessão.

Consultar a cota no início e entre etapas. Em caso de acesso negado a um serviço, registrar o motivo, tentar uma alternativa autorizada e avançar nas tarefas independentes. O ensaio pode usar WAVs isolados ou clientes simulados para obter evidência parcial. O relatório deve distinguir esses caminhos do áudio captado pelo microfone virtual de um APK real e identificar os critérios ainda sem teste.

Consolidar a execução em `projeto-final/docs/relatorio-ensaio-auditoria.md`, com a cobertura dos oito pontos, o estado das etapas, resultados observados, limitações e artefatos da nova build. A execução local usa os guias de [Android](../mobile/README.md), [processamento](../processamento/README.md) e [testes automatizados](testes-automatizados.md).

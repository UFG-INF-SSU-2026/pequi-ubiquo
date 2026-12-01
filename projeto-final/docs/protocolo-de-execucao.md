# Protocolo de execução · Tower AI

Este é o checklist de construção do projeto final. O acionamento é um pedido de trabalho no projeto. Para um pedido de preparação, aplique o fluxo ao acervo. Para iniciar a implementação, use o ticket indicado ou o primeiro ticket elegível pela ordem do índice. O campo de estado registra execução real. [Acervo](ACERVO.md) · [Índice de tickets](tickets/README.md)

As instruções da raiz Git encaminham o agente ao arquivo do projeto final. Em uma sessão iniciada dentro de projeto-final/, o Codex pode carregar as instruções dos dois diretórios pela cadeia de descoberta. O checklist orienta o trabalho quando uma tarefa é solicitada. Q0 é o verificador executável. [Descoberta de AGENTS.md no Codex](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

## Checklist de início

- [ ] Identificar se o pedido é preparação, revisão, alteração do acervo ou execução de um ticket. Confirmar a raiz Git, ler o estado dos arquivos com `git status --short` e preservar as alterações do grupo.
- [ ] Abrir o Acervo, a ficha selecionada e as seções citadas do DEARS local. Para trabalho documental sem ticket, identificar os documentos, contratos e requisitos tocados.
- [ ] Registrar o caminho **pedido → ticket ou documento → RF/RNF → contrato ou módulo → AC/TA → evidência esperada**. Conferir dependências pelo resultado registrado, selecionar as interfaces afetadas e distinguir decisões vigentes de propostas.
- [ ] Executar Q0 na raiz Git e registrar a linha de base. Se houver falha prévia, identificar sua origem e o efeito sobre o trabalho. Prosseguir com as partes independentes e tratar o problema no escopo autorizado.
- [ ] Ao iniciar implementação, registrar **Em andamento** no ticket e no índice. Se uma definição de produto ou arquitetura impedir a parte dependente, consultar o responsável e registrar o que pode avançar.

Execute Q0 a partir da raiz Git.

```powershell
python -B projeto-final/docs/verificar_acervo.py
```

## Checklist de construção

- [ ] Trabalhar em uma entrega pequena e conferível. Reaproveitar a implementação existente somente onde o contrato e o comportamento continuarem adequados.
- [ ] Traduzir o critério de aceite em verificações antes de mudar a implementação. Para regressão, concorrência ou perda de estado, tentar reproduzir o comportamento com fixture controlada. Em código novo, executar o teste do novo comportamento junto à primeira entrega que o implementa.
- [ ] Usar os níveis Q e os casos TA da ficha. Exercitar o ponto de entrada real sempre que o critério depender de Android, certificado, RabbitMQ, PostgreSQL ou persistência em arquivo. Usar dublês para regras puras e para saídas de modelos pesados nos testes de unidade.
- [ ] Registrar ajustes de escopo e hipóteses importantes na ficha. Ao alterar uma decisão aprovada, atualizar DEARS local, contrato, matriz ou cenário correspondente conforme o impacto.
- [ ] Ao usar IA, oferecer ticket, requisitos, interfaces e verificações. Conferir o diff e as fontes locais. Validar permissões, mudanças de estado, reentrega, retenção e limites offline nos tickets que os afetem.

## Checklist de encerramento

- [ ] Conferir o conjunto de arquivos alterados e os requisitos tocados. Relacionar os testes e evidências ao ticket ou, em alteração de acervo, às seções afetadas.
- [ ] Executar as verificações TA e as regressões afetadas quando houver implementação. Registrar como pendente o que depender de executor, serviço ou hardware ainda indisponível, com a causa e o critério que falta comprovar.
- [ ] Executar Q0 novamente depois das alterações. Para trabalho documental, essa é a verificação mecânica de encerramento. Se houver correção após a checagem, repetir a execução na versão final dos arquivos.
- [ ] Registrar revisão ou estado do workspace, comando, ambiente, resultado e caminho da evidência. Registrar o uso de IA quando tiver influenciado decisão, código ou documentação.
- [ ] Marcar **Concluído** na ficha e no índice quando todos os critérios exigidos para aquele ticket estiverem verificados. Em elaboração de acervo, registrar o resultado documental em [testes e evidências](testes-e-evidencias.md). O ensaio físico completo tem seu próprio critério no TF-15.

## Registro mínimo

| Campo | Informação esperada |
| --- | --- |
| Recorte | ID do ticket ou documentos afetados, revisão base e objetivo observável |
| Rastreabilidade | RF/RNF, contrato ou módulo, cenários AC e verificações TA relevantes |
| Linha de base | Comando e resultado de Q0 no início |
| Encerramento | Q0 final, comandos TA/regressões executados, ambiente, resultado e caminho das evidências |
| Lacunas | Teste pendente, motivo concreto, efeito na conclusão e responsável pela decisão quando aplicável |
| Uso de IA | Ferramenta, finalidade, contribuição adotada ou ajustada e forma de verificação |

## Compactação de contexto por tarefa

1. Antes de trocar de tarefa, atualize o resumo de retomada da rodada em `projeto-final/dados/ensaios/`. Registre o objetivo, o estado, as decisões, os arquivos alterados, a evidência ou o bloqueio e a próxima ação executável.
2. Use a compactação nativa da conversa quando estiver disponível na sessão. Retome pelo resumo e pelas instruções do projeto, reabrindo os arquivos relevantes para a próxima tarefa.
3. Atualize a mesma entrada se a tarefa for retomada ou corrigida. Preserve o caminho dos logs, versões e artefatos que comprovam o estado registrado.

## Práticas de engenharia e uso de IA

| Prática | Aplicação no Tower AI |
| --- | --- |
| Mudanças pequenas e verificáveis | Entregar uma fronteira por vez quando possível. Se um ticket abranger várias partes, dividir em mudanças que possam ser revisadas e testadas separadamente, preservando a rastreabilidade. [Google Engineering Practices — Mudanças pequenas](https://google.github.io/eng-practices/review/developer/small-cls.html) |
| Feedback rápido | Rodar casos de regra com relógio, áudio e resultados controlados. Acionar cedo as integrações que protegem mTLS, outbox e recuperação. Usar equipamento real para o que depende de microfone, conectividade e desempenho. [DORA — Test automation](https://dora.dev/capabilities/test-automation/) |
| Revisão pelo comportamento | Conferir design, concorrência, casos de falha e o que os testes realmente verificam. Para transferência de fala, revisar exemplos que provam a rejeição de turno obsoleto e o limite de um titular. [Google Engineering Practices — Revisão de código](https://google.github.io/eng-practices/review/reviewer/looking-for.html) |
| Contexto curto para o agente | Dar à IA um ticket, as fontes locais, os caminhos de trabalho e uma condição de sucesso com comando ou evidência. Manter instruções duráveis nos arquivos AGENTS.md e detalhes verificáveis no ticket. [OpenAI — Instruções de projeto](https://learn.chatgpt.com/docs/agent-configuration/agents-md) · [OpenAI — Escopo e verificação em tarefas](https://developers.openai.com/cookbook/examples/codex/using_goals_in_codex) |
| Validação independente das sugestões | Usar a saída da IA como proposta de alteração. A equipe verifica o diff, os testes e o risco. Preferir checagem mecânica em scripts e, quando houver executor estável, em CI. [OpenAI — Regras de revisão no Codex](https://developers.openai.com/blog/custom-code-review-rules-for-codex) |

A lista aplica essas práticas à arquitetura do Tower AI. Para decidir quais testes usar, consulte a [estratégia Q0–Q5](testes-automatizados.md) e a seção TA da ficha.

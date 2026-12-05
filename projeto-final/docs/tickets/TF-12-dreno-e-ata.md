# TF-12 · Drenar turnos, gerar a ata e salvar o PDF no computador

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | processamento |
| Depende de | [TF-06](TF-06-controle-de-turno.md), [TF-08](TF-08-audio-duravel.md), [TF-09](TF-09-transcricao-incremental.md) |
| Rastreabilidade | RF03, RF07, RF08, RF14, RF17, RNF01, RNF05, RNF08, RNF14, RNF16 |
| Cenários de aceite | AC07, AC09, AC11 |

## Motivação

A qualidade da ata depende de fechar todos os turnos e congelar um conjunto de segmentos finais com completude conhecida.

## Entrega

- Implementar FINALIZING, revogação, corte e dreno de todos os turnos. Persistir snapshot imutável somente após reconciliação ou autorização explícita de versão parcial.
- Integrar Qwen2.5-7B-Instruct local ao contrato de ata. Conferir fatos, decisões, ações, responsáveis e prazos contra evidências do texto final. Renderizar PDF e guardar versão, hash e completude.
- Exibir conclusão autorizada no APK. Permitir salvamento exclusivamente pela aplicação no computador de processamento. Tratar falhas de renderização e novas tentativas idempotentes.

## Critérios de conclusão

- Pauta conhecida produz ata conferível e PDF local após dreno. Uma falha de geração preserva dados e permite retomar pelo mesmo snapshot.
- Uma lacuna irrecuperável fica explícita antes do PDF parcial. O encerramento completo exige snapshot e artefato persistidos. Verificar a fronteira de acesso ao PDF.

## Testes automatizados · TA12

- **Níveis.** Q1 e Q3. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Simular o dreno com frames em ordem, finais atrasados e lacunas. Usar snapshot conhecido e resposta fixa do modelo para conferir evidências e PDF. Forçar falha na geração e repetir pelo mesmo snapshot.
- **O que conferir.** Texto e hash ficam vinculados à versão. Falha preserva material conciliado, lacuna é explicitada e o arquivo é salvo na aplicação local.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Executado em bancada em 30/11/2026 sobre o TF-11 local, na base Git `b8dd87a`. O Q0 de abertura identificou 11 tickets concluídos. O orquestrador espera o ACK de parada, a reconciliação do áudio até o corte e o recibo durável do STT de todos os turnos. A autorização de ata parcial é explícita e fica registrada com as lacunas. O processo gera o PDF local com ReportLab e permite salvar uma cópia pela aplicação no computador de processamento.

TA12 verificou o fechamento completo e parcial, a preservação do snapshot após falha de renderização, a relação entre PDF e SHA-256 e a restrição de acesso ao arquivo. A pauta fictícia passou com o Qwen local e os três PDFs de teste foram inspecionados. Os comandos, o ambiente e os resultados estão no registro de evidência. O ensaio com os quatro aparelhos físicos permanece no TF-15. [Evidência do TA12](../testes-e-evidencias.md#verificação-do-tf-12) · [Acervo](../ACERVO.md) · [Índice de tickets](README.md)

### Regressão de síntese em CPU · 04/12/2026

Na Beta 1.0.1, a síntese de uma reunião longa foi cancelada após 120 s enquanto o Qwen ainda gerava texto em CPU. O PostgreSQL registrou `MODEL_ERROR` e preservou a transcrição. O prazo de resposta agora é de 600 s por lote. O limite de 1.400 tokens no modo multicanal requer cerca de cinco minutos de geração à taxa observada de 4,9 tokens/s, além do tempo de processamento da entrada. Um aviso no log identifica quando o prazo é excedido.

Na base `44bd6d0`, o teste `test_minutes_allow_slow_multichannel_generation_on_cpu` falhou com o prazo antigo e passou com o novo. No runtime Windows do projeto, `python -B -m unittest discover -s tests -p 'test_minutes*.py' -v` aprovou sete testes. O caso opcional `test_qwen_locally_builds_a_grounded_minutes_pdf` passou em execução separada com uma pauta fictícia no Qwen local. `python -B -m unittest discover -s tests -p test_multichannel.py -v` aprovou 11 testes. Em `test_ingress_transport.py`, os casos `test_minutes_wait_for_all_drains_and_retry_the_same_snapshot` e `test_multichannel_capture_deduplicates_per_device_and_builds_minutes_after_drain` passaram com PostgreSQL e RabbitMQ de teste. O Q0 passou antes e depois da alteração. O Codex reproduziu o cancelamento, implementou a alteração e executou as verificações.

Após atualizar e reiniciar a instalação Windows, a operação local reenfileirou somente a ata com `MODEL_ERROR` pelo fluxo de finalização e reaproveitou a transcrição persistida. O PostgreSQL registrou `READY` e o catálogo listou e serviu o PDF com HTTP 200 e assinatura `%PDF-`. A recuperação levou 160 s do reenfileiramento à persistência do artefato.

### Aviso padrão no PDF · 04/12/2026

Para RF08, RF14 e RNF14, os PDFs novos exibem em vermelho um único aviso fixo. **Versão beta.** O registro pode estar incompleto, com intervalos sem áudio ou trechos inaudíveis. A renderização usa a mesma mensagem para atas completas e incompletas. A autorização de ata parcial, as lacunas, os diagnósticos acústicos e o resultado da validação permanecem disponíveis para auditoria.

O Codex confirmou a regressão nas quatro combinações de modo e completude antes de alterar o renderizador. Depois da alteração, passaram as suítes `test_multichannel.py` e `test_minutes*.py` e três integrações de `test_ingress_transport.py`, cobrindo ata completa, autorização parcial e captura multicanal. As duas amostras sintéticas dos testes TA12 foram renderizadas e conferidas em `dados/ensaios/aviso-beta-ata/`. A atualização do renderizador foi conferida na instalação Windows com o Processamento encerrado. Os PDFs já publicados preservam suas versões e hashes.

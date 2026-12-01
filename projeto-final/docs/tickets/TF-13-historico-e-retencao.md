# TF-13 · Implementar histórico local, revisão e retenção

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | processamento |
| Depende de | [TF-12](TF-12-dreno-e-ata.md) |
| Rastreabilidade | RF14, RF15, RF16, RF18, RNF08, RNF09, RNF11, RNF14 |
| Cenários de aceite | AC08 |

## Motivação

O produto precisa preservar a versão efetivamente publicada, aplicar permissões e dar destino definido aos dados coletados.

## Entrega

- Definir com o responsável papéis de consulta, revisão e publicação e prazos de retenção de áudio, texto, telemetria e PDF.
- Implementar consulta local e nova versão da ata com vínculo ao snapshot e registro de autoria e alterações. Preservar rastro entre versões e hashes.
- Implementar descarte configurável e preparar backup/restauração. Exercitar expiração, consulta após reinício e coerência entre banco e arquivos.

## Critérios de conclusão

- Reiniciar e abrir a mesma reunião permite encontrar versão e hash originais. Revisar cria uma versão rastreável com acesso autorizado.
- Política de descarte aprovada funciona em teste controlado e o histórico apresenta estado compatível com a retenção.

## Testes automatizados · TA13

- **Níveis.** Q1 e Q3. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Criar histórico de teste com duas versões e perfis de permissão. Reiniciar serviço e servidor de banco de teste. Acelerar relógio para validar retenção e restaurar backup com arquivos de teste.
- **O que conferir.** Histórico e hashes são recuperáveis. Revisão gera versão rastreável. Descarte e consulta seguem as regras aprovadas.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Em 30/11/2026, sobre a revisão `d975e41`, o responsável aprovou que o coordenador possa consultar, revisar e publicar apenas atas de reuniões que coordenou. Após o encerramento, o prazo é de 1 dia para áudio e telemetria, 7 dias para transcrição armazenada separadamente e 90 dias para atas e PDFs. A transcrição incorporada no PDF segue os 90 dias, preservando o PDF original e o hash publicado.

- A chave de histórico é privada por sala e segue na resposta HTTPS autenticada de criação. O APK da coordenação pode exibi-la sob demanda. A aplicação local usa a chave para abrir o histórico, exportar com verificação de SHA-256 e publicar uma correção vinculada ao PDF anterior. A aplicação registra a autoria do coordenador e preserva o snapshot e as versões publicadas.
- O worker remove o PCM e a transcrição separada nos prazos configurados. A aplicação exibe o estado do PDF e impede exportação e publicação após o vencimento. O descarte grava o vencimento antes de remover o arquivo para permitir nova tentativa em caso de interrupção. Telemetria passiva permanece temporária.
- Os três testes do TA13 passaram com relógio controlado e PostgreSQL descartável com arquivos em pasta temporária. A execução verificou isolamento entre salas, versão anterior, reinício, backup e restauração em banco e pasta separados, expiração e preservação do hash. Use `python -B -m unittest discover -s tests -p test_history.py -v` no módulo de processamento com suas dependências e Docker preparado.
- A política do worker cobre salas em `CLOSED`. A operação precisa reconciliar reuniões que permanecerem em finalização bem como descartar cópias exportadas, backups e eventuais cópias nas filas de falha do broker. O aceite integrado no ambiente da sala segue no TF-15.

O Codex implementou a mudança e executou a verificação em bancada Windows x64. [Código e operação](../../processamento/README.md) · [Evidências](../testes-e-evidencias.md) · [Índice de tickets](README.md)

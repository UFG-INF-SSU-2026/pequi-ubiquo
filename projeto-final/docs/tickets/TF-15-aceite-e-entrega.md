# TF-15 · Executar o aceite sem internet e consolidar a entrega

| Metadado | Valor |
| --- | --- |
| Estado | Em andamento |
| Área | docs e todos os módulos |
| Depende de | [TF-14](TF-14-recuperacao-e-medicao.md) |
| Rastreabilidade | RF01, RF02, RF04, RF05, RF06, RF07, RF08, RF09, RF12, RF13, RF14, RF16, RF17, RF19, RF20, RF21, RNF01, RNF03, RNF04, RNF05, RNF09, RNF12, RNF13, RNF14, RNF16 |
| Cenários de aceite | AC01, AC02, AC03, AC04, AC05, AC06, AC07, AC08, AC09, AC10, AC11 |

## Motivação

O fluxo completo e reproduzível é a evidência de que o projeto final realiza as decisões da engenharia de produto.

## Entrega

- Identificar revisão candidata, versões de APK, modelos e infraestrutura. Preparar quatro Androids, computador do broker e processamento na mesma LAN. Desligar WAN antes de iniciar.
- Executar o roteiro de aceite, registrar as evidências do ingresso, transferência por voz/tela, aviso, recuperação, dreno e PDF local e repetir testes afetados.
- Atualizar implantação, diagrama, contratos, testes, artigo e registro de uso de IA. Relacionar o feedback do professor a alteração, evidência e situação. Preparar demonstração a partir da versão testada.

## Critérios de conclusão

- Fluxo integrado sem internet tem resultado por cenário, com revisão, equipamentos e links. Artefatos, comandos e artigo descrevem a mesma versão.
- O grupo consegue repetir o roteiro e recuperar o PDF local e o histórico após reinício. Pendências observadas ficam registradas com impacto e ticket relacionado.

## Testes automatizados · TA15

- **Níveis.** Q0, Q3, Q4 e Q5. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Rodar Q0 e regressões afetadas na revisão candidata. Executar o roteiro ponta a ponta com a WAN desligada e gravar evidências automatizadas e observações dos quatro celulares. Relacionar os resultados aos AC.
- **O que conferir.** Revisão, comandos, relatórios e artefatos descrevem a mesma versão. Cada cenário tem resultado, evidência e pendência com impacto registrado.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

A preparação local começou em 30/11/2026 sobre `d975e41` com as mudanças do TF-13. A compilação offline do APK debug e do APK instrumentado passou. Após iniciar dois emuladores Android 15, a instrumentação passou oito testes. Nenhum celular físico apareceu no ADB. A revisão candidata definitiva, a implantação nos computadores da sala e o aceite físico aguardavam os resultados do TF-14. A compilação da fonte inicial do artigo ficou pendente naquela rodada.

Em 02/12/2026, o artigo técnico da Beta `v1.0.1` foi recompilado com o estilo SBC usado no Marco 04 e conferido em 10 páginas. A apresentação usa o tema Beamer UFGTeX do mesmo marco e tem sete slides, com roteiro de cinco minutos. Os materiais descrevem a captura multicanal, a inferência no encerramento e as evidências de bancada. O aceite físico segue pendente. Os comandos de compilação estão no roteiro. O Codex auxiliou na redação, na diagramação e na verificação dos PDFs. [Artigo técnico](../artigo.pdf) · [Apresentação](../apresentacao.pdf) · [Roteiro e compilação](../roteiro-apresentacao.md)

Antes do ensaio, registre o commit candidato e o SHA-256 dos APKs e dos pesos locais. Anote modelo, versão do Android, IP e papel dos quatro aparelhos, além dos endereços e SANs do broker e do processamento. Instale dependências, modelos e certificados antes de desligar a WAN. Com a WAN desativada, verifique que o HTTPS e o AMQPS continuam acessíveis pela LAN e execute os casos abaixo com a mesma versão.

| Cenário | Evidência a coletar | Resultado físico |
| --- | --- | --- |
| AC01 | Pareamento, ciência de captação, entrada de três participantes e teste de credencial recusada. | Pendente |
| AC02 | Início, pausa, retomada e exclusão mútua de captura. | Pendente |
| AC03 | Passagem pela tela, confirmação de fim de fala e retorno ao coordenador. | Pendente |
| AC04 | Comando por voz, nome incompleto, homônimo e seleção privada. | Pendente |
| AC05 | Primeira parcial, p95 de exibição, final e recuperação após reconexão. | Pendente |
| AC06 | Aviso de possível falha de captação e intervenção do coordenador. | Pendente |
| AC07 | Dreno, completude, PDF salvo localmente e conferência do conteúdo. | Pendente |
| AC08 | Reabrir depois do reinício. Comparar hash original, publicar correção e verificar histórico e retenção. | Pendente |
| AC09 | Queda de Wi-Fi ou reinício, outbox, lacunas e ausência de duplicação de titulares. | Pendente |
| AC10 | Séries de latência, fila, CPU, GPU, VRAM e bateria com o inventário da execução. | Pendente |
| AC11 | Registro da WAN desligada desde antes do ingresso até o PDF, com tráfego local em operação. | Pendente |

Use dados de ensaio, omita chaves das gravações e vincule arquivos de evidência por cenário. Feche o artigo e o material da demonstração com os resultados efetivamente observados e relacione o feedback da disciplina a mudança, evidência e situação. [Roteiro de aceite](../testes-e-evidencias.md) · [Rubrica e fio da demonstração](../dears/DEARS-v2.3.md)

O aceite pode ser automatizado nos quatro celulares físicos e nos dois computadores da sala. Reaproveite a instrumentação nos aparelhos e as verificações de estado, permissões, dreno, versões, hash e desempenho. O roteiro pode pausar para desligar a WAN, confirmar a configuração da LAN, induzir as condições acústicas e avaliar o conteúdo da ata contra uma pauta conhecida. Use os endereços LAN durante todo o fluxo AC11. Um ensaio de bancada por loopback continua como evidência Q3–Q5 dos casos exercitados, com o resultado da LAN registrado na tabela de aceite.

O executor `ensaiar.py sala tf15` registra evidência por cenário, pede confirmação da WAN desligada antes do ingresso e ao aprovar AC11 e compara os hashes dos PDFs exportados em AC07 e AC08. Em bancada, o executor interrompeu a abertura do modo sala quando o ADB não listou os quatro celulares. Uma simulação com entradas controladas verificou a gravação dos onze resultados e os dois registros de confirmação da WAN. O aceite físico continua pendente. [Comandos e formato das evidências](../testes-e-evidencias.md#preparação-e-ordem-do-ensaio-integrado)

A bancada com quatro clientes Python passou no ingresso com identidades distintas, na recuperação após falha de renderização, na confirmação individual de ata completa e na exportação pelo histórico com o SHA-256 original. O resultado acrescenta cobertura para AC01, AC07 e AC08 com áudio sintético e comunicação local. A disponibilidade atual de equipamentos permite somente simulações. [Ensaio e comando para repetição](../testes-e-evidencias.md#ensaio-com-quatro-clientes-simulados)

### Distribuição Beta 1.0.2 · 04/12/2026

A revisão local sobre `44bd6d0` reúne a alternância de GPU do TF-14, o prazo de síntese do TF-12 e o APK com código 9. O recorte do TA15 verifica a consistência dos artefatos e a preparação dos serviços em bancada, com vínculos a AC01, AC07, AC09 e AC11. O empacotamento gerou os cinco arquivos em `dados/releases/1.0.2/`. A execução real em sala e a aceleração Ubuntu permanecem pendentes. [Verificação da distribuição](../testes-e-evidencias.md#verificação-da-beta-102) · [Relatório técnico](../relatorio-tecnico-beta-1.0.2.pdf)

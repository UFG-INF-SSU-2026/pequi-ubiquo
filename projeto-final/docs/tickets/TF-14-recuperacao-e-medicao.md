# TF-14 · Validar recuperação, segurança e métricas de integração

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
| Área | mobile, broker e processamento |
| Depende de | [TF-05](TF-05-ingresso-certificado.md), [TF-10](TF-10-intencao-e-nomes.md), [TF-11](TF-11-sensoriamento-passivo.md), [TF-13](TF-13-historico-e-retencao.md) |
| Rastreabilidade | RF04, RF10, RF11, RF12, RF17, RNF02, RNF04, RNF06, RNF07, RNF08, RNF09, RNF10, RNF12, RNF13, RNF15, RNF16 |
| Cenários de aceite | AC05, AC06, AC09, AC10 |

## Motivação

A arquitetura declara limites de desempenho e integridade que precisam ser medidos com reentrega, reinício e dispositivos reais.

## Entrega

- Exercitar perda de Wi-Fi, reinício do broker e processamento, interrupção entre commit e publicação, falta de ACK e conflito PAUSE/END. Verificar reconciliação, recuperação de outbox, latência e lacunas.
- Rever autorização e certificados dos fluxos completos, incluindo revogação e acesso fora do papel. Verificar logs e dados temporários com entradas controladas.
- Registrar metodologia, relógios e amostras para p95, fila, CPU/GPU/VRAM, bateria e limites de capacidade. Medir LAN saudável e recuperação separadamente.
- Executar os cenários compatíveis com quatro aparelhos. Preparar e reportar o ensaio adicional de até dez conforme disponibilidade e condições.

## Critérios de conclusão

- Cada falha selecionada tem entrada, resultado esperado, resultado observado e evidência. Estados antigos e lacunas são identificáveis após reconexão.
- Medições acompanham hardware, duração, condição de rede e tamanho da amostra. Metas atingidas e limites observados ficam rastreados no acervo.

## Testes automatizados · TA14

- **Níveis.** Q3, Q4 e Q5. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Automatizar em ambiente isolado interrupções de broker, processo e rede. Coletar IDs de correlação, lacunas, convergência, p95 e backlog. Complementar nos aparelhos reais com falhas que dependam de microfone ou Wi-Fi.
- **O que conferir.** Os relatórios separam condições normais e sob falha, registram amostras e mostram o efeito de cada interrupção no turno e na persistência.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

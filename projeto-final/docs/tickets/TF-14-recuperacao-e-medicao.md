# TF-14 · Validar recuperação, segurança e métricas de integração

| Metadado | Valor |
| --- | --- |
| Estado | Em andamento |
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

A bancada de 30/11/2026 usou PostgreSQL 18.7 e RabbitMQ 4.4.1 em contêineres descartáveis. O ensaio do broker verificou a reentrega de uma mensagem sem ACK após reinício e a persistência após confirmação de publicação. A suíte de processamento exercita falha de publicação após commit, reenvio de áudio com lacunas, reinício da transcrição, mTLS, revogação e conflito entre PAUSE e END na mesma versão da sala.

O ensaio de regressão com Whisper local e Android 15 emulado mediu p95 de 2,454 s até a primeira parcial (3 repetições da mesma amostra sintética), p95 contínuo de 381 ms (36 parciais) e pico de uma mensagem de backlog (48 observações). A incerteza de relógio estimada foi de 11,7 ms. O ensaio com dois emuladores confirmou transferência, retomada e PCM entregue à fila de transcrição. As métricas da bancada usam comunicação por loopback e ainda precisam ser aferidas na LAN física.

| Condição na sala | O que registrar |
| --- | --- |
| LAN saudável com quatro Androids | Registrar o tempo desde o início da fala até a primeira parcial no APK, do fim do áudio de cada segmento até sua exibição e da intenção validada até o ACK de microfone pronto. Comparar p95 contínuo com 3 s e p95 de handoff com 2 s. |
| Perda temporária de Wi-Fi do titular | Anotar início e fim da interrupção. Registrar perda da concessão, reconexão, nova autorização, prefixo admitido e lacunas recuperáveis e irrecuperáveis. |
| Reinício individual do broker e do processamento | Repetir com PCM em trânsito, registrar profundidade da fila e mensagens sem ACK, correlacionar reentregas e verificar se há um único titular e um único segmento para cada ID final. |
| Captação passiva e capacidade | Levantar alertas corretos, falsos alertas, disponibilidade dos sensores, bateria inicial e final por aparelho e séries de CPU, GPU, VRAM e fila nos hosts. Repetir com até dez aparelhos se houver disponibilidade e registrar o total usado. |

Completar os campos de cada execução com revisão, identificação do hardware, versões, condição de rede, duração e número de amostras. Medir em relógio monotônico dentro de cada processo. Para diferenças entre Android e processamento, registrar desvio, ida e volta e incerteza da amostra usada na sincronização. Reportar LAN saudável e recuperação separadamente e calcular p95 pelo posto `ceil(0,95 × n)` em cada amostra ordenada. Os relatórios da bancada anterior podem apoiar a comparação. [Instrumentação de transcrição](../../processamento/tests/ta09_metrics.py) · [Cenários de teste](../testes-e-evidencias.md)

Para automatizar o ensaio, reaproveite os testes de integração de falhas, o corpus de voz e o coletor de métricas. Os testes existentes de ingresso e exibição usam `adb reverse` para comunicar com serviços de loopback. Para medir na LAN da sala, execute o aplicativo com os endereços reais do broker e do processamento. O ADB pode acionar o APK e coletar evidências. O roteiro pode programar os reinícios dos serviços de ensaio e pausar para a preparação dos aparelhos, corte de Wi-Fi e reprodução da fala no ambiente. Registre o instante de cada intervenção junto com a origem das métricas. [Integração Android e transcrição](../../processamento/tests/test_ingress_transport.py)

O executor `ensaiar.py sala tf14` guia a LAN saudável, a queda de Wi-Fi, os reinícios e o ensaio de captação. Ele coleta inventário e bateria pelo ADB, testa as portas TCP a partir do computador de ensaio e calcula p95 a partir do CSV coletado na sala, agrupando as amostras por condição. O operador realiza os reinícios e demais intervenções físicas. O Codex implementou o executor e os sete testes controlados, que passaram em `python -B -m unittest discover -s tests -p test_acceptance_runner.py -v` no diretório de processamento. [Comandos e formato das evidências](../testes-e-evidencias.md#preparação-e-ordem-do-ensaio-integrado)

### Ciclo de inferência na GPU · 04/12/2026

Na base `44bd6d0`, a revisão implementa o uso sequencial da GPU no encerramento multicanal. O escopo cobre RF08, RF14, RF17, RNF05, RNF11 e RNF14. AC07 e AC09 vinculam o ciclo à publicação e à recuperação com TA12 e TA14. O launcher provisiona os runtimes opcionais. O pipeline encerra os subprocessos do GPU-GSS e do Whisper em ordem, persiste a transcrição e inicia o Qwen Vulkan por ata. O servidor encerra após o último lote. Os testes de regra cobrem a repetição da síntese em CPU após falha do Qwen e a repetição da transcrição em CPU quando o subprocesso CUDA falha. [Contrato multicanal](../transcricao-multicanal.md) · [TA12](TF-12-dreno-e-ata.md)

O Codex implementou e verificou o ciclo na RTX 5060 Ti de 16 GB em Windows. `test_multichannel_real_models_publish_the_minutes_pdf` passou duas vezes em sequência com o corpus sintético `dados/alpha6-bancada/gss-real-3/corpus.json`, cinco canais e 18,1 s úteis. Os ciclos usaram PostgreSQL e RabbitMQ descartáveis e publicaram o PDF após Whisper em CUDA e Qwen em Vulkan. Na segunda execução, a transcrição levou 4,565 s. O Qwen gerou a 65,70 e 59,21 tokens/s, respectivamente, com 343 tokens de saída em cada execução. O log e os artefatos ficaram em `dados/gpu-bancada/integracao-gpu.log` e `dados/gpu-bancada/integracao/`. A mesma pauta passou com Whisper e Qwen em CPU, mantendo a separação em GPU. A transcrição levou 47,520 s e o Qwen gerou 282 tokens a 6,62 tokens/s. As evidências estão em `dados/gpu-bancada/integracao-cpu.log` e `dados/gpu-bancada/integracao-cpu/`. O TA12 também confirmou a nova tentativa sobre o mesmo snapshot e o acesso ao PDF pelo catálogo.

As suítes `test_minutes*.py`, `test_multichannel.py` e `release/test*.py` passaram no runtime Windows. O Q0 passou no início e no encerramento. O teste físico com Androids e a aceleração no Ubuntu seguem pendentes. Os materiais de apresentação descrevem o ciclo, preservando os resultados já registrados com os runtimes anteriores.

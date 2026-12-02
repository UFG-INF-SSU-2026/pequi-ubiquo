# Compilado dos tickets de implementação

As fichas traduzem o [DEARS v2.3 local](../dears/DEARS-v2.3.md) em passos de implementação e validação. A divisão acompanha as interfaces do sistema e a ordem em que cada dependência pode ser demonstrada. Este índice registra a primeira rastreabilidade da engenharia de produto para a construção. As fichas podem mudar conforme o trabalho avançar. Registre motivo, impacto, atualização da rastreabilidade e evidência junto ao ticket afetado.

Use o [protocolo de execução](../protocolo-de-execucao.md) ao iniciar, retomar ou concluir uma ficha. O [Acervo](../ACERVO.md) registra a história das decisões. As referências do catálogo são os [RF](../requisitos-funcionais.md), os [RNF](../requisitos-nao-funcionais.md), os [cenários de aceite](../testes-e-evidencias.md) e os [controles de qualidade TA](../testes-automatizados.md#catálogo-de-verificações). Cada ficha descreve como automatizar o controle correspondente e o que conferir.

A evolução para captura simultânea segue a [ficha de implementação multicanal](../transcricao-multicanal.md), com execução experimental ligada ao TF-14.

## Sequência de construção

1. **Fundação.** Registrar o ambiente e os contratos no TF-01. PostgreSQL, RabbitMQ e APK base podem avançar em paralelo nos TF-02, TF-03 e TF-04.
2. **Primeiro fluxo certificado.** Juntar os três módulos no TF-05. Demonstrar pareamento do coordenador, ingresso de participante e AMQPS/mTLS na LAN.
3. **Controle e captura.** Implementar a autoridade da sala, o APK de controle e a admissão durável nos TF-06 a TF-08.
4. **Voz, contexto e ata.** A partir da captura, avançar com transcrição e sensoriamento. Intenção por voz e dreno usam os resultados do STT. O histórico depende da versão local da ata.
5. **Recuperação, medições e entrega.** Exercitar falhas e capacidade no TF-14. Executar o aceite final, consolidar artefatos e revisar o feedback no TF-15.

## Catálogo e motivação

| Ticket | Depende de | Estado | Qualidade | Por que existe |
| --- | --- | --- | --- | --- |
| [TF-01 · Preparar o ambiente e a base de contratos](TF-01-fundacao.md) | Entrada | Concluído | TA01 | Os módulos serão desenvolvidos em paralelo e precisam usar os mesmos endereços, identidades, versões de contrato e procedimento offline. |
| [TF-02 · Criar persistência transacional no computador de processamento](TF-02-postgresql.md) | TF-01 | Concluído | TA02 | A sala, os turnos e o trabalho durável precisam de uma fonte de verdade comum antes de serem expostos ao broker. |
| [TF-03 · Configurar RabbitMQ, TLS e isolamento do tráfego](TF-03-broker.md) | TF-01 | Concluído | TA03 | A fronteira da mensageria é independente do processamento e deve encaminhar eventos locais com identidade e privilégios testáveis. |
| [TF-04 · Criar o APK base e o perfil nominal](TF-04-perfil-android.md) | TF-01 | Concluído | TA04 | Coordenador e participantes precisam de um perfil válido e de uma identidade de dispositivo antes do pareamento ou do ingresso. |
| [TF-05 · Integrar pareamento, ingresso HTTPS e AMQPS/mTLS](TF-05-ingresso-certificado.md) | TF-02, TF-03, TF-04 | Concluído | TA05 | O primeiro fluxo integrado deve provar que cada APK e o coordenador entram pela identidade certa antes de receber permissões de sala. |
| [TF-06 · Implementar o ciclo da sala e o protocolo de turnos](TF-06-controle-de-turno.md) | TF-02, TF-05 | Concluído | TA06 | Uma autoridade serializada precisa proteger o turno antes de aceitar voz e áudio real. |
| [TF-07 · Implementar controles de fala e serviço de microfone no APK](TF-07-controles-android.md) | TF-04, TF-06 | Concluído | TA07 | Os papéis de coordenação e fala precisam virar ações visíveis com prevenção de toque acidental e confirmação de prontidão real. |
| [TF-08 · Transportar e admitir áudio ativo com recibo durável](TF-08-audio-duravel.md) | TF-06, TF-07 | Concluído | TA08 | Transcrição e dreno dependem de PCM associado a um turno e de uma regra para perda, reenvio e corte. |
| [TF-09 · Produzir parciais e finais de transcrição ao vivo](TF-09-transcricao-incremental.md) | TF-08 | Concluído | TA09 | O fluxo incremental e a rodada de transcrição em blocos após o encerramento têm evidências de bancada. |
| [TF-10 · Validar comandos de voz e esclarecer nomes no celular do titular](TF-10-intencao-e-nomes.md) | TF-07, TF-09 | Concluído | TA10 | A captura local pode gerar hipóteses incompletas ou transcrever outro nome. A voz só deve operar sobre a sala após validação do trecho e da identidade. |
| [TF-11 · Transformar RMS/VAD passivos em aviso de captação](TF-11-sensoriamento-passivo.md) | TF-07, TF-08 | Concluído | TA11 | O aviso torna visível como observações de celulares diferentes influenciam a coordenação da reunião. |
| [TF-12 · Drenar turnos, gerar a ata e salvar o PDF no computador](TF-12-dreno-e-ata.md) | TF-06, TF-08, TF-09 | Concluído | TA12 | A qualidade da ata depende de fechar todos os turnos e congelar um conjunto de segmentos finais com completude conhecida. |
| [TF-13 · Implementar histórico local, revisão e retenção](TF-13-historico-e-retencao.md) | TF-12 | Concluído | TA13 | O produto precisa preservar a versão efetivamente publicada, aplicar permissões e dar destino definido aos dados coletados. |
| [TF-14 · Validar recuperação, segurança e métricas de integração](TF-14-recuperacao-e-medicao.md) | TF-05, TF-10, TF-11, TF-13 | Em andamento | TA14 | A arquitetura declara limites de desempenho e integridade que precisam ser medidos com reentrega, reinício e dispositivos reais. |
| [TF-15 · Executar o aceite sem internet e consolidar a entrega](TF-15-aceite-e-entrega.md) | TF-14 | Em andamento | TA15 | O fluxo completo e reproduzível é a evidência de que o projeto final realiza as decisões da engenharia de produto. |
| [TF-16 · Avaliar uma interface local para configurar conexões](TF-16-configuracao-local.md) | TF-03, TF-05 | Concluído | TA16 | O responsável aprovou o desenho de configuração guiada por terminal. |

## Rastreabilidade inicial

Os tickets técnicos têm critérios de conclusão próprios. Esta matriz liga requisitos aos passos que os constroem ou verificam e aos cenários de produto que demonstram o resultado integrado.

| Requisito | Tickets relacionados | Cenários de aceite |
| --- | --- | --- |
| RF01 | TF-02, TF-03, TF-05, TF-15 | AC01, AC11 |
| RF02 | TF-06, TF-07, TF-15 | AC02 |
| RF03 | TF-02, TF-06, TF-07, TF-08, TF-12 | AC02, AC07 |
| RF04 | TF-06, TF-08, TF-14, TF-15 | AC02, AC05, AC09 |
| RF05 | TF-10, TF-15 | AC04 |
| RF06 | TF-11, TF-15 | AC06 |
| RF07 | TF-06, TF-07, TF-10, TF-12, TF-15 | AC02, AC04, AC07 |
| RF08 | TF-12, TF-15 | AC07 |
| RF09 | TF-06, TF-07, TF-15 | AC03 |
| RF10 | TF-06, TF-07, TF-08, TF-14 | AC02, AC03, AC09 |
| RF11 | TF-03, TF-06, TF-07, TF-08, TF-14 | AC09 |
| RF12 | TF-11, TF-14, TF-15 | AC06 |
| RF13 | TF-02, TF-08, TF-09, TF-15 | AC05 |
| RF14 | TF-12, TF-13, TF-15 | AC07 |
| RF15 | TF-13 | AC08 |
| RF16 | TF-02, TF-13, TF-15 | AC08 |
| RF17 | TF-02, TF-03, TF-06, TF-08, TF-09, TF-12, TF-14, TF-15 | AC09 |
| RF18 | TF-04, TF-05, TF-07, TF-13 | AC01, AC02 |
| RF19 | TF-02, TF-04, TF-05, TF-15 | AC01 |
| RF20 | TF-10, TF-15 | AC04 |
| RF21 | TF-06, TF-07, TF-10, TF-15 | AC03, AC04 |
| RNF01 | TF-01, TF-03, TF-05, TF-09, TF-12, TF-15, TF-16 | AC11 |
| RNF02 | TF-04, TF-07, TF-11, TF-14 | AC02, AC05, AC06, AC09 |
| RNF03 | TF-01, TF-03, TF-05, TF-08, TF-15, TF-16 | AC01, AC05, AC07, AC11 |
| RNF04 | TF-08, TF-09, TF-14, TF-15 | AC05, AC10 |
| RNF05 | TF-11, TF-12, TF-15 | AC06, AC07 |
| RNF06 | TF-03, TF-05, TF-06, TF-07, TF-10, TF-14, TF-16 | AC01, AC02, AC04 |
| RNF07 | TF-02, TF-03, TF-06, TF-08, TF-09, TF-14 | AC05, AC09 |
| RNF08 | TF-02, TF-06, TF-08, TF-09, TF-12, TF-13, TF-14 | AC05, AC08, AC09 |
| RNF09 | TF-01, TF-02, TF-03, TF-05, TF-13, TF-14, TF-15, TF-16 | AC01, AC08, AC11 |
| RNF10 | TF-01, TF-03, TF-09, TF-10, TF-11, TF-14 | AC09, AC10 |
| RNF11 | TF-02, TF-13 | AC08 |
| RNF12 | TF-06, TF-07, TF-10, TF-14, TF-15 | AC03, AC04, AC10 |
| RNF13 | TF-01, TF-11, TF-14, TF-15 | AC10, AC11 |
| RNF14 | TF-09, TF-12, TF-13, TF-15 | AC07 |
| RNF15 | TF-01, TF-04, TF-05, TF-07, TF-14 | AC01, AC02, AC09 |
| RNF16 | TF-02, TF-06, TF-08, TF-09, TF-12, TF-14, TF-15 | AC07, AC09 |

Ao retomar, confira os estados e evidências das fichas e execute Q0. O verificador compara a tabela com as fichas e informa quantos tickets estão em cada estado. Na ordem do índice, retome o primeiro ticket elegível com as dependências concluídas. O TF-16 registra a avaliação do guia de terminal.

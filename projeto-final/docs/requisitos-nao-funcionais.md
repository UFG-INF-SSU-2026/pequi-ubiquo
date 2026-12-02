# Requisitos não funcionais

RNF01–RNF16 do [DEARS v2.3 local, § 3.2](dears/DEARS-v2.3.md). Metas de desempenho serão medidas no [aceite](testes-e-evidencias.md) depois da implementação.

A [arquitetura da Beta 1.0](rede-sensores-v3.md) vincula a captura simultânea e a consulta web aos requisitos de capacidade, privacidade e operação local. Os critérios de pós-processamento local e medição de fidelidade constam na [transcrição multicanal](transcricao-multicanal.md#requisitos-do-modo-multicanal).

| ID | Categoria | Especificação e forma de verificar |
| --- | --- | --- |
| RNF01 | Operação local | Pareamento, ingresso, tráfego, persistência, IA e exportação funcionam com WAN desligada e LAN disponível. Preparar modelos, dependências e certificados antes do ensaio. |
| RNF02 | Android | APK nativo, AudioRecord, foreground service de microfone e permissões explícitas. Verificar modo, tela bloqueada, interrupção e retomada. |
| RNF03 | Mensageria e interfaces | Eventos por AMQP 0-9-1/TLS. HTTPS para ingresso e credenciais. PDF salvo por interface local no computador gerador. |
| RNF04 | Transcrição incremental | Frames de 500 ms. Meta experimental de primeira parcial até 3 s e latência contínua p95 até 3 s. Medir no APK. |
| RNF05 | Isolamento de telemetria | Inspecionar tráfego, fluxo de armazenamento, snapshot e entrada da ata. Telemetria fica fora do corpus, prompt e evidências. |
| RNF06 | Identidade e privilégio | Identidade individual, associação a sala e permissões por papel/dispositivo. Ensaiar cruzamento de sala e comando fora da autorização. |
| RNF07 | Confiabilidade de mensagens | Deduplicação, idempotência, ordenação por turno, publisher confirms e ACK de consumidor após persistência. Exercitar reenvio, reordenação e reconexão. |
| RNF08 | Persistência | Estado transacional, finais duráveis, recuperação e outbox. Testar interrupção entre commit e publicação. |
| RNF09 | Canal protegido | TLS 1.2/1.3, validação de cadeia e hostname/SAN, mTLS no broker e proteção em repouso. Exercitar certificados e papéis válidos e inválidos. |
| RNF10 | Observabilidade | Métricas de latência, filas, falhas e GPU. Logs estruturados com IDs de correlação, excluindo segredos e áudio. |
| RNF11 | Retenção | Descarte configurável de áudio, texto, telemetria e PDF. Executar política aprovada em ambiente de teste e conferir o efeito no histórico. |
| RNF12 | Tempo de troca | Handoff p95 até 2 s após intenção validada em LAN saudável. Medir também desde a fala e distinguir recuperação sob falha. |
| RNF13 | Capacidade | Uma sala no MVP, limite configurável, quatro Androids reais na apresentação e cenário experimental de até dez aparelhos. |
| RNF14 | Fidelidade da ata | Usar segmentos finais, informações sustentadas pelo texto e referências rastreáveis. Comparar ações, decisões, responsáveis e prazos com uma pauta de referência. |
| RNF15 | Compatibilidade | Android 10+ é o alvo inicial proposto. Validar as versões e restrições nos aparelhos reais. |
| RNF16 | Integridade | Registrar lacunas e reconciliação. Fechamento com trecho irrecuperável exige identificação explícita e autoridade para uma versão parcial. |

# Requisitos funcionais

RF01–RF21 do [DEARS v2.3 local, § 3.1](dears/DEARS-v2.3.md). Os identificadores ligam [implementação](tickets/README.md) e [aceite](testes-e-evidencias.md).

As tabelas abaixo preservam os critérios das salas v2.3. Consulte os critérios vigentes e sua relação com estes identificadores na [arquitetura da rede de sensores v3](rede-sensores-v3.md) e na [transcrição multicanal](transcricao-multicanal.md#requisitos-do-modo-multicanal).

| ID | Requisito | Critério observável |
| --- | --- | --- |
| RF01 | Criação da sala e ingresso | Coordenador com perfil completo obtém autorização por código presencial de uso único. A sala gera chave distinta para participantes com identidade individual. |
| RF02 | Controle da reunião | Coordenador inicia, pausa, retoma e confirma o encerramento pelo APK. |
| RF03 | Preservação em pausa | Interromper áudio e telemetria, conciliar frames admitidos e preservar texto. A geração de ata acontece em finalização. |
| RF04 | Exclusão mútua da fala | Uma sala tem no máximo um token vigente. Admissão de PCM exige o turno autorizado. Início e retomada partem da autoridade do coordenador. |
| RF05 | Passagem e retorno por voz | Titular usa comando explícito. Passagem automática exige Nome inteiro e pelo menos um sobrenome cadastrado, com um destino elegível. Resolver o destino antes de revogar. Titular pode pedir retorno explícito ao coordenador. |
| RF06 | Sensoriamento passivo | Nós sem token publicam RMS/VAD por aparelho. PCM passivo fica local e a telemetria fica fora da ata. |
| RF07 | Encerramento da reunião | Somente coordenador confirma pelo APK. Por voz, precisa estar no turno e usar pedido explícito de finalizar. |
| RF08 | Ata em PDF | Após o dreno, gerar resumo, tópicos, decisões e ações com responsáveis e prazos citados. |
| RF09 | Transferência manual | Coordenador escolhe/recupera a palavra. Titular também pode escolher um destino elegível. Painel rolável exige confirmação. Fechar ou escolher “Ninguém / voltar” preserva o turno. |
| RF10 | Confirmação de atuação | ACKs automáticos de revogação e ativação. Aviso de nova fala somente após captura pronta e token válido. |
| RF11 | Reconexão | Recuperar estado oficial sem reativar concessão anterior. |
| RF12 | Monitoramento | Exibir presença, heartbeat e atividade agregada. Avisar o coordenador sobre possível problema quando passivos recentes detectarem fala e houver silêncio persistente na captação ativa. |
| RF13 | Transcrição ao vivo | Exibir parcial revisável e segmento final vinculados ao turno. |
| RF14 | Disponibilidade do PDF | Informar conclusão conforme autorização. Salvar o PDF pela aplicação de processamento do computador que o gerou. |
| RF15 | Revisão humana | Corrigir ou publicar nova versão de ata preservando rastreabilidade. |
| RF16 | Histórico | Consultar reuniões e atas conforme acesso e retenção, com exportação local prevista em RF14. |
| RF17 | Recuperação | Recuperar sessão interrompida, reconciliar frames e informar lacunas. |
| RF18 | Transparência de captura | Informar captação, finalidade e retenção no ingresso. Indicar estado do microfone na sessão. |
| RF19 | Perfil nominal obrigatório | Na primeira abertura, todos preenchem Nome e Sobrenome em campos distintos. Nome admite composto, e Sobrenome um ou vários. Campos completos precedem pareamento, criação e ingresso. |
| RF20 | Resolução e ambiguidade | Uma correspondência incompleta pede a parte faltante. Vários candidatos são exibidos somente no celular do titular que solicitou. A seleção confirmada exige identidade elegível e turno vigente. Ausência ou indisponibilidade preserva o turno com orientação privada. |
| RF21 | Encerrar a própria fala | Participante titular pede pela interface ou por comando explícito de voz, confirma no APK e devolve a palavra ao coordenador disponível. Com coordenador indisponível, avisá-lo e aguardar sem titular. Preservar sessão e conteúdo já admitido. |

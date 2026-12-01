# Relatório de implementação e ensaio do Tower AI v3

**Build 0.2.0-alpha.1 · Bancada de 30/11 a 01/12/2026**

A execução manual reestruturou a arquitetura, implementou os sete passos do plano e gerou o APK e o instalador Windows do processamento. Quatro emuladores Android 15 ingressaram, receberam controle de reunião e concluíram uma ata. A lógica de troca automática passou com medições controladas enviadas pelo RabbitMQ. A troca ainda precisa ser comprovada com quatro microfones recebendo fala utilizável ao mesmo tempo. [Arquitetura e contratos v3](rede-sensores-v3.md) · [Plano de implementação](plano-implementacao-rede-sensores-acusticos.md)

## Oito pontos da auditoria

| Ponto | Resultado na build 0.2 |
| --- | --- |
| 1. Termo de ciência | A tela inicial mostra **Criar** e **Conectar**. O teste instrumentado aceitou o termo, reabriu o app e entrou pelo segundo fluxo com a ciência preservada. |
| 2. Código curto | A criação emitiu seis dígitos. Três membros ingressaram na mesma sala, sem enviar nome ou sobrenome. A regressão conferiu a ausência de nomes no banco e a autorização TLS dos aparelhos. |
| 3. Preparação do microfone | O APK solicita a permissão nos dois fluxos e informa quando concedida. Na reunião de bancada, os quatro serviços de microfone ficaram disponíveis. A prova integrada usou permissão concedida pela instrumentação. |
| 4. Conexão em segundo plano | A integração abriu HTTPS e AMQPS automaticamente para os quatro aparelhos. A tela usa confirmação da conexão e mensagens de falha em linguagem de usuário. A corrida entre admissão e provisionamento da fila foi reproduzida e corrigida. O texto da falha de conexão ficou verificado por inspeção da interface. |
| 5. Aplicação web das atas | O catálogo listou um PDF gerado na suíte, abriu o arquivo por uma rota de visualização e entregou o mesmo conteúdo para download. |
| 6. Finalização e nova reunião | Quatro APKs acompanharam a sala até `CLOSED`. O processador gerou a ata e aceitou criação e ingresso de uma segunda sala no mesmo ambiente. Outra regressão confirmou pausa, contagem em tempo ativo e finalização pelo temporizador. |
| 7. Assistente de terminal | O comando `configurar` solicitou três entradas. A configuração persistiu separadamente o processamento em `127.0.0.1`, a web em `http://127.0.0.1:8782` e o broker em `127.0.0.1`. |
| 8. Consulta sem autenticação | Os três pedidos HTTP de listagem, visualização e download retornaram 200 sem credencial. Os dois PDFs recebidos coincidiram com o SHA-256 da versão gerada. |

## Quatro Androids e seleção de fonte

A máquina de bancada tem 16 processadores lógicos e cerca de 31,8 GiB de RAM física. Quatro instâncias Android 15/API 35 concluíram o boot com WHPX. Duas usaram diretórios AVD separados após um conflito de disco ao compartilhar um perfil. As quatro receberam o APK 0.2 e o APK de instrumentação. As quatro instrumentações da reunião passaram na rodada concluída.

O ensaio derivou quatro WAVs da mesma fala sintética em português, com ruído aplicado por aparelho e inversão da fonte mais clara depois dos primeiros oito segundos. Usou `injectAudio` em cada porta local. Em PCM a 16 kHz, as quatro chamadas gRPC aceitaram os dados e a energia registrada variou de quase silêncio a sinal saturado entre rodadas. Na rodada bloqueante de 48 kHz, o criador entregou 53 frames que somaram 26,272 s. Os três aparelhos passivos enviaram 24 a 25 medições cada, sem atividade de fala detectada, e os três fluxos de áudio virtual passivo excederam o prazo da chamada. O processador manteve a fonte do criador. A geração da ata integrada usou transcrição e síntese controladas para testar a finalização e a integridade do arquivo. [Interface gRPC do Android Emulator](https://developer.android.com/studio/run/emulator-console)

Na prova separada, dois clientes mTLS publicaram medições no RabbitMQ. O processador preservou a fonte inicial nas duas primeiras janelas com vantagem e iniciou a revogação na terceira. Após confirmar a parada, concedeu áudio ao outro aparelho. Os testes de regra também cobriram oscilações em torno da margem, saturação, medições vencidas, janela pulada, intervalo mínimo e substituição de fonte indisponível. A prova de bancada cobre quatro AVDs. Cinco e dez aparelhos e a qualidade acústica em Wi-Fi físico permanecem sem medição.

O Whisper local em CPU transcreveu a entrada sintética fixa e o PCM efetivamente captado pelo APK. As duas transcrições tiveram 14 erros em 28 palavras de referência, com WER de 50%, e reconheceram o mesmo trecho inicial. Como a fonte se manteve no criador, essa comparação aferiu o último caminho de captação. A melhoria de transcrição e as perdas ou repetições durante uma troca real continuam em aberto. A comparação foi executada após liberar os emuladores, pois uma tentativa anterior esgotou a memória disponível ao carregar o modelo. Os textos e tempos de inferência estão em `comparacao-whisper.json`.

## Verificações e evidências

- **Acervo.** Q0 e a checagem de referências dos contratos JSON passaram durante a reestruturação. A versão final foi conferida novamente pelo Q0.
- **Processamento.** A suíte executou 57 casos, com 52 aprovados e cinco pulados por requisitos de bancada opcional. O teste dedicado de troca pelo RabbitMQ passou em execução separada. A regressão de provisionamento foi observada falhando antes da correção e passando depois.
- **Android.** Gradle compilou o APK e o APK instrumentado e executou os testes JVM. Sete testes de interface e transcrição passaram. A tela inicial foi conferida por captura do emulador. A prova de reunião executou uma instrumentação em cada um dos quatro aparelhos.
- **Arquivos de bancada.** `projeto-final/dados/ensaios/rede-sensores-v3/` contém `retomada.md`, os logs Gradle e Python, `resultado-quatro-androids.json`, `medicoes-quatro-androids.json`, `comparacao-whisper.json`, os WAVs, o PDF de ensaio e a captura Android. Os quatro emuladores descartáveis foram encerrados.

## Pacotes

Os arquivos estão em `projeto-final/dados/releases/0.2.0-alpha.1/`. O empacotador verificou o SHA-256 do APK e do instalador Windows. O instalador inclui o código do processador, o catálogo, as migrações de banco e um broker compatível com a rota AMQP de medição já usada pelo projeto. [Guia da alpha](../release/README.md)

| Arquivo | SHA-256 |
| --- | --- |
| `tower-ai-android-0.2.0-alpha.1.apk` | `d0ffeb5d6e471529416ed102a5ad0a42ba9009cdf4a63fd36f3277146f39ab29` |
| `tower-ai-processamento-windows-0.2.0-alpha.1-setup.exe` | `becd2b6b2596ccc0df86ff1d3705231b02241aca0b12447f1e473b9b17f07c53` |

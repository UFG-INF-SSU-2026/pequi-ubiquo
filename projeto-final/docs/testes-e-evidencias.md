# Testes, evidências e aceite

O histórico abaixo sustenta decisões de reuso e aponta riscos. O aceite do Tower AI v2.3 será executado após a implementação, na LAN e nos equipamentos do grupo.

O plano de automação especifica o que cada ticket deve testar, como reproduzir e como registrar o resultado. [Testes automatizados](testes-automatizados.md)

## Resultados já observados

| Evidência | Resultado | Alcance |
| --- | --- | --- |
| Marco 4, revisão 3164501 | Suíte Python reexecutada na preparação do projeto final com 20 testes aprovados em 9,442 s. Comando a partir de marco-4/servidor exibido abaixo. | Abrange a API HTTPS, fluxos, autorização, persistência e PDF do Marco 4. [Verificação](../../marco-4/docs/verificacao.md) · [Log original](../../marco-4/docs/evidencias/testes-servidor-4.1.4.txt) |
| Android 4.0.1 do Marco 4 | Histórico registra três testes JVM e dois instrumentados, com instalação e interação em Android emulado. | Evidência registrada no marco. [Execução Android](../../marco-4/docs/evidencias/android.txt) |
| Pipeline local do Marco 4 | Ensaio padrão com 17 s de fala sintética, Whisper Turbo em CUDA e Qwen2.5-7B em CPU. Registrou uma decisão e duas ações e recuperou a reunião após reinício. Tempo de 29,86 s para o fluxo completo. | Pauta curta e sintética nas fronteiras do Marco 4. [Resultado](../../marco-4/docs/evidencias/ensaio-padrao.json) |
| Sondagem do Whisper Turbo | Fala sintética pt-BR de 16,226 s. RTX 5060 Ti, faster-whisper 1.2.1, CTranslate2 4.9.0 e FP16. Preparação do modelo em 4,161 s e primeira decodificação do áudio completo em 9,992 s. As medições com o modelo aquecido estão descritas abaixo. | Inferência isolada na estação de trabalho. Latência até a parcial no APK depende também de captura, janela, rede e aplicação. [DEARS, § 14.4](dears/DEARS-v2.3.md#144-evidências-disponíveis) |
| Comando nominal sintético | Em três frases dirigidas a Maria Costa, Maria Lima e Maria, as duas primeiras perderam ou trocaram o sobrenome no prefixo de 3 s. Os sobrenomes esperados apareceram a partir de 4 s nessas amostras. A ativação foi transcrita como “Tower”, “Tauer” e “Trauer”. | Justifica avaliar trecho completo e estável e medir falso alvo com as vozes do grupo. [DEARS, § 14.4](dears/DEARS-v2.3.md#144-evidências-disponíveis) |

```powershell
# Em marco-4/servidor, com a .venv do Marco 4 e HTTPS de loopback disponível
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

### Método da sondagem do Whisper Turbo

A sondagem usou o checkpoint local do Marco 4. A fala de teste foi sintetizada com uma voz pt-BR e normalizada para PCM mono a 16 kHz. Cada medição consumiu todos os segmentos retornados pelo modelo, com `language=pt`, `beam_size=3`, `vad_filter=True` e `condition_on_previous_text=False`. [Script de síntese](../../marco-4/servidor/tests/voz-de-teste.ps1) · [Normalização em `ensaio.load_pcm`](../../marco-4/servidor/ensaio.py)

| Janela | Medições | Posições iniciais distintas | Mediana | Máximo |
| --- | --- | --- | --- | --- |
| 2 s | 6 | 1 | 185 ms | 197 ms |
| 6 s | 18 | 3 | 217 ms | 239 ms |
| 12 s | 18 | 3 | 283 ms | 348 ms |

Todas as janelas retornaram texto e reutilizaram a mesma gravação. A sondagem de comandos usou prefixos de 2 a 6 s, conforme a duração da frase, com silêncio ao final das amostras. A taxa de erro de palavras e o p95 de latência até o APK ficam para testes com amostras e equipamentos representativos.

### Checagem inicial do acervo local

Na etapa de importação, `python -B projeto-final/docs/verificar_acervo.py` passou na raiz do repositório. A checagem confirmou os links e a cobertura dos 37 requisitos, 15 tickets, 11 cenários de aceite, 15 controles de qualidade, 11 diagramas e dois contratos. Em amostras alteradas em memória, também detectou um link inexistente e um ticket sem a seção de testes exigida.

### Checagem do protocolo de execução

Na preparação do protocolo, Q0 passou antes e depois da alteração, executado na raiz Git do Pequi Ubíquo. A versão revisada também confere o encaminhamento entre os dois arquivos AGENTS.md e os checklists de início, construção e encerramento. Amostras em memória confirmaram a detecção da falta de encaminhamento, de checklist de construção e da indicação de Q0 no encerramento. O Codex auxiliou na revisão dos documentos, na preparação do protocolo e na execução dessas verificações. [Protocolo](protocolo-de-execucao.md)

### Verificação do TF-01

Q0 passou no início e no encerramento. A verificação estática de ambiente passou. Os quatro testes TA01 passaram em 0,608 s na bancada autorizada, com dois simuladores TLS em endereços de loopback diferentes e recusa do certificado do broker quando sua CA estava ausente. O responsável deixou a prova na LAN da sala com a WAN desligada para o TF-15. [Condições e comandos](ambiente-e-contratos.md) · [Registro do TF-01](tickets/TF-01-fundacao.md)

## Cenários de aceite do projeto final

Os cenários estão **planejados**. Cada ticket pode exercitar uma parte com testes de domínio, contrato ou integração antes do ensaio completo. Registrar versão, host, versões do Android, relógio de medição, parâmetros, ações, resultados e links de evidência.

| ID | Cenário | Aceite |
| --- | --- | --- |
| AC01 | Primeira abertura e ingresso local | Validar Nome e Sobrenome com campo vazio ou só espaços e com nome composto. Parear coordenador por código de uso único. Criar sessão, ingressar participantes por chave distinta e estabelecer AMQPS/mTLS. Rejeitar código vencido ou reutilizado, certificado sem confiança e ação fora do papel. |
| AC02 | Ciclo e autoridade | Coordenador inicia, pausa, retoma e confirma fechamento. Captura e telemetria param na pausa e texto é preservado. Exercitar conta, sala e papéis e verificar que o aviso de falar segue captura pronta e concessão válida. |
| AC03 | Passagem manual e fim da própria fala | Coordenador passa a palavra fora do turno e titular escolhe outro participante. Fechar seletor preserva o turno. Participante titular confirma fim da fala pela tela e por voz em repetições separadas. Coordenador disponível recebe a devolução. Se indisponível, a sala aguarda ação autorizada sem orador. |
| AC04 | Voz e desambiguação | Testar “Maria Eduarda Costa” para Nome Maria Eduarda e Sobrenome Oliveira Costa, além de Nome ou sobrenome omitido. Homônimos mostram candidatos só no celular do titular solicitante. Testar negação, palavra de ativação, escolha obsoleta e confirmação do END explícito apenas pelo coordenador. |
| AC05 | Captura e transcrição | PCM ativo em frames de 500 ms, incluindo final curto. Admitir só turno válido, deduplicar reenvio e preservar offsets. Revisão de parcial substitui texto e finais sobrevivem à reconexão. Medir primeira parcial, latência contínua, revisão, backlog e erros em português. |
| AC06 | Contexto e segregação | Induzir atividade passiva recente e silêncio do microfone ativo. Comparar com silêncio normal, amostra vencida e sala sem titular. Mostrar aviso ao coordenador quando aplicável. Verificar tráfego, snapshot e ata para confirmar que PCM passivo permanece no aparelho e telemetria está segregada. |
| AC07 | Dreno, ata e exportação | Encerrar, confirmar cortes e conciliar todos os finais. Comparar decisões, ações, responsáveis e prazos com pauta conhecida. Tratar lacuna de forma explícita. Salvar o PDF pela aplicação no computador gerador e verificar o limite de acesso do APK. |
| AC08 | Histórico, versões e retenção | Reabrir reunião após reinício e conferir versão e hash do PDF. Revisar o conteúdo criando versão rastreável. Ensaiar descarte configurado, restauração e permissões de consulta. |
| AC09 | Falhas e recuperação | Exercitar perda de Wi-Fi, entrada tardia/duplicada, falta de ACK, expiração, PAUSE/END concorrentes e reinícios dos serviços. Recuperar estado oficial, impedir token antigo, reconciliar lacunas e conferir que o estado persistido continua recuperável. |
| AC10 | Desempenho e capacidade | Medir no ambiente da apresentação com quatro Androids e, em ensaio próprio, até dez. Registrar p95 de primeira parcial e parcial contínua, handoff após intenção validada e desde a fala, trânsito no broker, uso de CPU/GPU/VRAM, filas e carga/energia dos aparelhos. |
| AC11 | Fluxo integrado sem internet | Usar quatro Androids, computador RabbitMQ e computador de processamento na mesma LAN. Desligar WAN antes do início. Com modelos e certificados preparados, executar do pareamento até leitura do histórico e salvamento local do PDF. |

### Preparação e ordem do ensaio integrado

1. Registrar a revisão candidata, os equipamentos, a origem e a versão dos modelos e a configuração da LAN. Validar os SANs dos dois computadores. Desligar a saída para a internet.
2. Ingressar quatro aparelhos, iniciar e passar a palavra por voz. Executar a ambiguidade e a escolha no celular correto. Mostrar cancelamento do seletor e troca manual.
3. Confirmar fim voluntário do turno, induzir aviso de captação e desconectar um aparelho. Reconectar, conferir o estado e tentar uma seleção antiga.
4. Encerrar pelo coordenador, conferir o dreno, a ata e o PDF local. Reiniciar o componente de persistência e consultar o histórico.
5. Anexar resultado por cenário com estado aprovado, reprovado ou pendente. Relacionar cada apontamento do professor a alteração, evidência e situação. Atualizar instruções, diagrama, documentação e artigo da versão demonstrada.

O DEARS propõe p95 de 100 ms de trânsito no broker em LAN saudável, metas de 3 s para transcrição parcial e handoff p95 de 2 s após intenção validada. Fixar a forma de medir cada intervalo, incluindo sincronização ou estimativa quando os eventos são registrados por máquinas diferentes. Reportar quantidade de amostras, condições e limites junto dos números.

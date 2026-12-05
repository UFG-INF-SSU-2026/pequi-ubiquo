# Transcrição multicanal

A captura simultânea com transcrição no encerramento é a arquitetura definitiva da Beta 1.0. Esta ficha rastreia TF-05, TF-08, TF-09, TF-12, TF-13 e TF-14, os requisitos RF06, RF08, RF11, RF13, RF14, RF17, RNF01, RNF03, RNF07, RNF08, RNF10, RNF11, RNF15 e RNF16, os cenários AC05–AC10 e os testes TA08, TA09, TA12, TA13 e TA14.

## Sequência de implementação

1. Manter o transporte AMQPS já operacional para PCM e o ingresso HTTPS. Acrescentar um modo persistido por sala, captura simultânea e admissão idempotente por dispositivo, fluxo e sequência.
2. Fechar a janela de admissão no encerramento após um prazo de drenagem. Usar a outbox e a fila de atas já provisionadas para iniciar o processamento em lote. Conservar as amostras originais pelo prazo de retenção do projeto.
3. Reconstruir os canais, executar diarização global com atividades simultâneas, separar com GPU-GSS e transcrever com Whisper. Persistir a transcrição consolidada antes de gerar a ata. Reusar validação de evidências e PDF.
4. Rodar regressões de contratos e de finalização, medir melhoria em comparação com o canal de referência e validar a operação com celulares independentes e WAN desligada.

A linha de base em 46ae7b6, com alterações prévias no workspace, passou em `python -B docs/verificar_acervo.py` (41 documentos, 37 requisitos e 16 controles). O ambiente contém uma RTX 5060 Ti de 16 GiB e Python 3.14. O Docker estava instalado com o daemon indisponível na primeira checagem.

## Requisitos do modo multicanal

| Área | Critério observável |
| --- | --- |
| Captura e identidade · RF02, RF04, RF06 e RNF06 | Iniciar, pausar, retomar e encerrar continuam sob a autoridade do aparelho criador. Durante o período ativo, todos os aparelhos com permissão e conexão podem enviar PCM. Os identificadores de falantes são atribuídos pela diarização. |
| Persistência · RF03, RF11, RF17 e RNF07, RNF08 | Admitir cada bloco uma vez por sala, período, dispositivo, fluxo e sequência. Detectar ausências, atraso e término sem marcador. Retomar com os canais disponíveis. Conservar o PCM original por até um dia após o fechamento e o texto por até sete dias, conforme a política local. |
| Fidelidade · RF13 e RNF04, RNF10, RNF15 | Depois do encerramento, sincronizar os canais e transcrever falas separadas. Preservar os intervalos sobrepostos, a confiança por segmento e o tempo relativo à reunião. Medir qualidade e custo no ensaio, incluindo o caso de interrupções. |
| Ata · RF08, RF14 e RNF11, RNF14 | Congelar o aceite de áudio após uma drenagem de até 12 s e usar a transcrição consolidada como fonte da síntese local e do PDF. Registrar lacunas, baixa confiança e operação em canal único para auditoria. Exibir o aviso de versão beta em todas as atas. |
| Operação · RNF01, RNF03, RNF09, RNF16 | Executar modelos e mensageria na LAN com a WAN desligada. Usar cinco canais por padrão e permitir aumento configurado após medir capacidade. |

## Arquitetura e contrato

O ingresso HTTPS e o isolamento AMQPS/mTLS por sala e dispositivo são os mesmos da v3. Preservamos o transporte de PCM por AMQPS por já existir no APK e ter confirmações e fila durável. WebRTC fica como evolução de transporte de mídia. O caminho AMQPS usa o relógio monotônico e o timestamp de captura do AudioRecord, com estimativa local se o hardware ainda não fornecer timestamp. O APK prefere a fonte `UNPROCESSED` quando disponível e usa `VOICE_RECOGNITION` nos demais aparelhos.

- O servidor anuncia `multichannel` e `capture_block_samples` no snapshot da sala. `CAPTURE_CLOCK` correlaciona o heartbeat com horários do servidor no recebimento e no envio. O APK estima o tempo UTC pelo ponto médio da viagem e guarda a amostra de menor latência recente.
- O evento `audio.frame` de esquema 4 usa corpo binário PCM mono S16LE a 16 kHz e headers `room_id`, `device_id`, `room_version`, `stream_id`, `chunk_seq`, `timestamp_utc`, `capture_end_utc`, `final` e `message_id`. Um fluxo começa na sequência zero. Cada bloco regular contém a quantidade anunciada de amostras. O bloco final pode ser menor ou vazio. START e RESUME criam períodos novos. PAUSE e END fecham o período. A janela de 12 s admite a cauda com os limites da captura. A confirmação ao broker segue o commit no PostgreSQL. [Schema dos headers](contratos-rede-sensores/audio-frame-multicanal-v4.json)
- A migração 013 cria os buffers lógicos e mantém separados os áudios originais. Depois da drenagem, a outbox encaminha `minutes.build` à fila existente `q.minutes.generate`. O worker guarda a transcrição consolidada no snapshot antes de invocar o modelo da ata. Falhas transitórias de banco reentregam o job e nova tentativa após falha de síntese ou PDF reutiliza o resultado acústico persistido.
- A reconstrução corrige deriva por duração observada e contagem de amostras. GCC-PHAT estima a variação de atraso em trechos estáveis. A correção acústica usa a inclinação temporal da estimativa e conserva o atraso constante, que pode conter o tempo físico de propagação. A precisão absoluta ainda depende do relógio, tráfego e hardware de cada aparelho.
- O Pyannote recebe um canal de referência escolhido por cobertura e qualidade em cada região, com identidade global e atividade simultânea. O GPU-GSS recebe WAV multicanal e RTTM por região com cobertura comum. O adaptador converte as atividades em supervisões Lhotse. Quando falta separação, o melhor canal disponível alimenta o Whisper e as sobreposições que ficaram sem áudio isolado recebem um marcador de trecho inaudível.
- O resultado acústico persiste `MONO_FALLBACK` para indicar se a sala recebeu um único microfone, se faltou captura simultânea ou se a saída do GSS ficou incompleta. Esses dados compõem o registro de auditoria e a apuração de completude.
- O Whisper usa segmentação por falante e janelas padrão de 24 s com 6 s de sobreposição. A consolidação usa as regiões centrais das janelas, associa contexto recente ao mesmo falante e preserva timestamps absolutos. A síntese do Qwen usa as evidências confiáveis dessa transcrição. O PDF conserva as evidências identificadas e sempre exibe o aviso vermelho de versão beta sobre intervalos sem áudio ou trechos inaudíveis. A síntese pode incluir propostas, pendências e conclusões com citações verificadas, além de assuntos, decisões e encaminhamentos.

## Execução local

Na Beta 1.0, o atalho do Processamento e o comando `tower-processador subir` habilitam a captura simultânea e preparam o ambiente, o Community-1, o Faster-Whisper e o Qwen. Os pesos locais são reutilizados depois do primeiro download. Configure ambos os computadores e o acesso ao Community-1 pelo [guia da Beta](../release/README.md#configuração-manual-para-dois-computadores-ou-ubuntu).

Para reproduzir a preparação manual dos runtimes e usar checkpoints próprios na árvore de desenvolvimento, siga os passos abaixo.

1. Aceite as condições do Community-1 no Hugging Face e clone o modelo autorizado com Git LFS. Copie o checkpoint convertido do Whisper large-v3-turbo para outro diretório, incluindo `model.bin` e `tokenizer.json`. Para testar um servidor Qwen externo ao ciclo, obtenha o GGUF oficial do Qwen2.5-7B-Instruct e inicie o llama.cpp com a API em loopback. Os áudios e textos da reunião ficam nos serviços locais. [Community-1 e modo offline](https://huggingface.co/pyannote/speaker-diarization-community-1) · [Whisper large-v3-turbo convertido](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo) · [Qwen2.5-7B-Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct-GGUF)
2. Separe os runtimes. Uma matriz de partida para Python 3.12 é PyTorch/torchaudio 2.8, torchcodec 0.7 e `pyannote.audio==4.0.4` para diarização, conforme [requirements-diarization.txt](../processamento/requirements-diarization.txt). Use PyTorch CPU para começar, ou as rodas cu128 para GPU compatível. Para GSS, instale PyTorch e os pacotes de [requirements-gss.txt](../processamento/requirements-gss.txt) em outro ambiente. Faça clone do GSS 0.6.1, registre o commit e use `pip install --no-build-isolation .` depois de instalar CuPy e setuptools no ambiente. Execute `pip check` e um teste de importação e alocação na GPU. Faster-Whisper mantém as versões do projeto e requer cuBLAS para CUDA 12 e cuDNN 9 quando roda em GPU. A matriz é uma configuração candidata até o teste local de inferência. [Pyannote 4.0.4](https://github.com/pyannote/pyannote-audio/blob/4.0.4/pyproject.toml) · [PyTorch](https://pytorch.org/get-started/previous-versions/) · [TorchCodec](https://github.com/pytorch/torchcodec#compatibility-with-torch-versions) · [CuPy](https://docs.cupy.dev/en/stable/install.html) · [GPU-GSS](https://github.com/desh2608/gss) · [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper#requirements)
3. Configure as variáveis abaixo, suba o broker e use `tower-processador subir --multicanal --whisper <checkpoint> --qwen http://127.0.0.1:8080`. Na árvore de trabalho, o equivalente é `python -B release/alpha.py subir --multicanal --whisper <checkpoint> --qwen http://127.0.0.1:8080` a partir de `projeto-final/`, usando o Python que contém as dependências. O launcher aplica a migração e habilita o modo para salas criadas depois da subida. Em execução manual de cada serviço, configure também `TOWER_MULTICHANNEL=1`, `TOWER_STT_MODEL_PATH` e `TOWER_MINUTES_MODEL_URL` e aplique as migrações antes de subir os workers.
4. Execute o pareamento, crie a sala, conecte os dispositivos e inicie a captação. Ao encerrar, aguarde a finalização e baixe a ata pelo catálogo web. Para validar offline, desligue a saída WAN depois da preparação de imagens, dependências, certificados e modelos.

| Variável | Valor inicial ou esperado |
| --- | --- |
| `TOWER_PYANNOTE_MODEL_PATH` | Caminho local do Community-1 com `config.yaml` |
| `TOWER_PYANNOTE_PYTHON`, `TOWER_GSS_PYTHON` | Caminhos dos interpretadores locais. Sem configuração, usam o Python do processamento |
| `TOWER_PYANNOTE_DEVICE`, `TOWER_STT_DEVICE` | Pyannote gerenciado em CPU. O launcher configura o Whisper para CUDA com uma GPU NVIDIA detectada e síntese gerenciada, ou quando solicitado por `--dispositivo cuda`. O GPU-GSS exige CUDA |
| `TOWER_MINUTES_GGUF`, `TOWER_MINUTES_CPU_SERVER`, `TOWER_MINUTES_GPU_SERVER` | O launcher informa os pesos e os binários do Qwen gerenciado. O binário Vulkan é opcional. Com servidor externo, usa `TOWER_MINUTES_MODEL_URL` |
| `TOWER_CAPTURE_BLOCK_SECONDS` | 6, configurável de 1 a 6 por instalação, gravado para cada nova sala |
| `TOWER_MAX_CHANNELS` | 5, configurável de 1 a 32 no processamento |
| `TOWER_TRANSCRIPT_WINDOW`, `TOWER_TRANSCRIPT_OVERLAP` | 24 s e 6 s |
| `TOWER_TRANSCRIPT_LANGUAGE`, `TOWER_TRANSCRIPT_CONFIDENCE` | `pt` e 0,5 |
| `TOWER_ACOUSTIC_TIMEOUT` | 7.200 s por subprocesso acústico |

O Pyannote e o GSS rodam em subprocessos sequenciais. Com GPU compatível, o Whisper roda em um subprocesso CUDA que encerra antes da síntese. Depois de persistir a transcrição, o worker inicia o Qwen local via Vulkan e o mantém ativo por todos os lotes da ata. Ao liberar o processo do Qwen, a GPU fica disponível para a próxima reunião. Uma falha no Whisper CUDA repete a transcrição na CPU a partir das pistas já preparadas. Uma falha no Qwen Vulkan repete a síntese na CPU a partir da transcrição salva. A preparação da GPU exige internet no primeiro uso. Instalações manuais podem preparar [cuBLAS, cuDNN e NVRTC](../processamento/requirements-stt-cuda.txt) no ambiente do processamento. Os binários do Qwen são do [llama.cpp b12894](https://github.com/ggml-org/llama.cpp/releases/tag/b12894).

Termine salas antigas de fonte única antes de trocar o modo do launcher. O spool multicanal do Android retém blocos pendentes em memória durante a reconexão da mesma tela. O encerramento do app ou uma interrupção maior que o buffer pode perder a cauda ainda local. O serviço de microfone aplica as mesmas permissões e interrupções do Android já previstas no APK.

## Verificação experimental

Partindo de `processamento/`, adicione essa pasta ao `PYTHONPATH` e execute `python -B tests/avaliar_multicanal.py corpus.json resultados`. Use WAV PCM16 mono a 16 kHz por dispositivo. O manifesto aceita `duration_ms`, `channels` com `wav` e os opcionais `offset_ms`, `drift_ppm`, `omit_sequences` e `disconnected`; e `reference` com `speaker_id`, `start_ms`, `end_ms` e `text`. A ferramenta gera WER cronológico e mono, transcrição, diarização, contagem de segmentos sobrepostos, trechos não resolvidos, tempo e pico amostrado de VRAM por GPU, incluindo outros processos ativos na máquina. A taxa cronológica depende da ordem escolhida para falas simultâneas.

Com o [MeetEval](https://github.com/fgnt/meeteval), use os arquivos gerados para as métricas complementares:

```text
meeteval-wer cpwer -r resultados/reference.seglst.json -h resultados/transcription.seglst.json
meeteval-wer tcpwer --collar 5 -r resultados/reference.seglst.json -h resultados/transcription.seglst.json
meeteval-der dscore --collar 0 -r resultados/reference.seglst.json -h resultados/diarization.seglst.json
```

Use um caso de uma pessoa, alternância de falantes, interrupção, duas e três falas sobrepostas, a mesma fala captada por todos os canais, frases que cruzam o limite de um bloco, relógios divergentes, aparelho que sai da sala e reunião longa. Inclua a geração da ata e um ensaio com cinco celulares na LAN e WAN desligada. Compare a cobertura das falas sobrepostas e as inserções do Whisper com o canal único de referência. Registre versão dos modelos, distribuição dos aparelhos, métricas e avisos de fallback na ficha de evidências.

## Evidência da implementação

O teste de integração usa ingresso HTTPS, RabbitMQ com mTLS e PostgreSQL reais. Dois canais publicam pela rota de áudio, são deduplicados por dispositivo e aparecem na entrada da inferência após o dreno. A ata e o PDF são gerados pelo worker real com saídas controladas de inferência. Os casos de regra verificam deriva, reordenação, perda de blocos, canal único, sobreposição, fronteira das janelas, confiança e reconstrução sintética de cinco minutos. O APK inclui um teste JVM da sequência PCM, do relógio e da cauda de captura.

Use `python -B -m unittest discover -s tests -v` em `processamento/` com dependências e Docker. No Android, use `gradlew.bat :app:testDebugUnitTest :app:assembleDebug :app:assembleDebugAndroidTest --offline`. Em 01/12/2026, a suíte de processamento registrou 70 aprovados e cinco opcionais omitidos. O teste multicanal com o broker e o banco também passou em execução isolada. Passaram 10 testes JVM e a montagem dos dois APKs. Os logs ficam em `dados/ensaios/multicanal-*.log`. O Q0 passa na raiz Git com `python -B projeto-final/docs/verificar_acervo.py`. As alterações foram produzidas com apoio do Codex e confrontadas com fontes dos runtimes, testes locais e integração.

## Aceite de bancada da alpha.6

Em Windows, a bancada usou cinco WAVs mono sintéticos derivados de dois trechos de fala com sobreposição, ganhos e atrasos distintos por canal. A inferência foi real com Pyannote Community-1, GPU-GSS na RTX 5060 Ti, Whisper large-v3-turbo e Qwen2.5-7B local. No teste opcional de integração, os arquivos foram publicados como PCM com HTTPS, AMQPS/mTLS e PostgreSQL reais. O worker persistiu a transcrição e publicou o PDF depois do dreno. O ADB não encontrou aparelhos conectados. A captura física e o aceite com WAN desligada seguem pendentes.

| Medida | Resultado desta amostra |
| --- | --- |
| Canais e falantes | Cinco canais. Dois identificadores de falante. Quatro segmentos sobrepostos. |
| WER cronológico | 45,95% multicanal e 24,32% mono. A métrica penaliza a ordem de falas intercaladas. O ensaio não demonstrou redução de WER. |
| Métricas por falante | cpWER e tcpWER de 2,70% (um erro em 37 palavras), com colar de 5 s no tcpWER. DER de 19,81%, sem margem temporal e incluindo sobreposição. |
| Tempo e VRAM | 170,09 s incluindo o baseline mono. Pico amostrado de 6.667 MiB na GPU, incluindo outros processos da bancada. |
| Duplicatas e fallback | Zero duplicatas exatas e nenhum fallback nesta amostra. |

A suíte de processamento registrou 70 testes aprovados e seis opcionais omitidos. O teste opcional com os modelos reais passou em sua própria execução, junto com a regressão de admissão. Passaram também os 10 testes JVM e os três testes do launcher. As taxas por permutação desta amostra foram calculadas localmente com distância de edição e tempos estimados por caractere. O código usado está em `dados/alpha6-bancada/calcular-permutacao.py`.

Os arquivos ficam em `dados/alpha6-bancada/avaliacao-real/` e `dados/alpha6-bancada/integracao-real/`, com logs `dados/ensaios/alpha6-*.log`. O teste `test_multichannel_real_models_publish_the_minutes_pdf` usa `TOWER_MULTICHANNEL_TEST_CORPUS`, `TOWER_MINUTES_TEST_URL` e os caminhos locais de inferência desta ficha. `TOWER_MULTICHANNEL_TEST_EVIDENCE` exporta a ata e o JSON do ensaio.

Os instaladores alpha.6 usam multicanal por padrão. O provisionamento foi verificado com PyTorch 2.8 CPU isolado, Pyannote.audio 4.0.4 e CuPy CUDA 12. A entrada em memória do Pyannote dispensa a decodificação de WAV por TorchCodec/FFmpeg. A preparação do GPU-GSS e a serialização de confiança foram corrigidas após o teste com modelos reais.

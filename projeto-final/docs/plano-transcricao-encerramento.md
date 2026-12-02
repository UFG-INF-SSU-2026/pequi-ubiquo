# Rodadas de transcrição após o encerramento

Este plano registra as rodadas históricas de fonte única. A revisão definitiva é a [arquitetura da Beta 1.0](rede-sensores-v3.md), com [captura simultânea e inferência no encerramento](transcricao-multicanal.md).

O ensaio de fonte única usou a geração local da ata, medições da escolha de microfone em janelas de 1 s e envio de PCM em pacotes de 500 ms.

| Rodada | Trabalho | Como verificar |
| --- | --- | --- |
| 1 · Validada em bancada | Trocar o transcritor para **Qwen3-ASR-1.7B**, executar o ASR somente após encerrar a sala e consolidar o PCM de cada turno em blocos de 6 s. A ata segue com o Qwen2.5-7B. Os horários das evidências representam o intervalo real de cada bloco. | A integração confirmou ausência de inferência durante a reunião e a pausa, blocos de 6 s e caudas, lacunas, ordem dos turnos e publicação da ata. O corpus sintético em GPU registrou 7,14% de erro de palavras. [Evidências](testes-e-evidencias.md) |
| 2 · A fazer | Comparar as bordas dos blocos e os efeitos da captura. A primeira amostra repetiu “feira” na borda e interpretou “Bruno vai” como “não vai”. Avaliar sobreposição curta e verificar a fidelidade de nomes e negações. Considerar um pré-buffer se a troca perder o início da fala. | Repetir com o mesmo áudio de referência e com dois celulares físicos. Contar palavras omitidas, repetições, inversões de sentido e latência. |
| 3 · A fazer | Comparar os modelos de ata Qwen2.5-7B e Qwen2.5-1.5B do Marco 4. Avaliar a seleção de citações por ID quando houver omissões recorrentes. | Gerar atas a partir do mesmo texto e medir cobertura de decisões, tarefas, responsáveis, prazos, precisão das evidências e tempo. Trocar o modelo se a qualidade observada justificar a mudança. |

O último fragmento contíguo de cada turno ou um fragmento antes de lacuna pode ter menos de 6 s. A inferência mantém a autoria técnica da fonte e os limites de áudio persistidos. As verificações da primeira rodada cobrem RF13, RF17, RNF04, RNF08, RNF14 e os cenários AC05, AC07 e AC10. [TF-09](tickets/TF-09-transcricao-incremental.md) · [TF-12](tickets/TF-12-dreno-e-ata.md) · [Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR)

A distribuição da rodada 1 passou a instalar os ambientes e baixar o Qwen3-ASR-1.7B e o Qwen2.5-7B-Instruct na conta do operador. O Qwen3-ASR usa CUDA quando disponível e CPU com RAM nos demais casos. O Qwen2.5 recebe os segmentos finais e roda em CPU. [Instalação da alpha.5](../release/README.md)

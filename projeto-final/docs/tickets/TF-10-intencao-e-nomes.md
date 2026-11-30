# TF-10 · Validar comandos de voz e esclarecer nomes no celular do titular

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | processamento e mobile |
| Depende de | [TF-07](TF-07-controles-android.md), [TF-09](TF-09-transcricao-incremental.md) |
| Rastreabilidade | RF05, RF07, RF20, RF21, RNF06, RNF10, RNF12 |
| Cenários de aceite | AC03, AC04, AC10 |

## Motivação

A captura local pode gerar hipóteses incompletas ou transcrever outro nome. A voz só deve operar sobre a sala após validação do trecho e da identidade.

## Entrega

- Consumir trecho completo e estável, classificar menções explícitas e vincular a intenção ao turno. Separar passagem, devolução, confirmação de fim da própria fala e finalização exclusiva do coordenador.
- Resolver com o Nome inteiro e ao menos um sobrenome. Avaliar todos os perfis compatíveis antes da disponibilidade. Para uma correspondência incompleta, pedir a parte faltante.
- Entregar candidatos apenas ao controlador do dispositivo que originou o pedido enquanto titular. Confirmar a escolha por ID no servidor com turno, versão e elegibilidade atuais.
- Ajustar palavra de ativação e limiares com os falantes do ensaio. Medir falsos alvos e tempo até confirmação e captura pronta.

## Critérios de conclusão

- “Maria Eduarda Costa” passa quando elegível e única. “Maria Costa” para Maria Eduarda solicita o campo faltante. Homônimos geram seleção privada e escolha antiga é recusada.
- Frase genérica preserva estado. Encerrar própria fala pede confirmação ao titular participante. END por voz exige pedido explícito do coordenador titular e confirmação.

## Testes automatizados · TA10

- **Níveis.** Q1, Q2, Q3 e Q5. Usar os executores previstos na [estratégia de testes](../testes-automatizados.md).
- **Como automatizar.** Parametrizar Nome composto, sobrenome faltante, nomes compartilhados e expressão genérica. Conferir destinatário do aviso privado e revalidar escolha após mudança de turno. Medir falsos alvos com falas de teste.
- **O que conferir.** Comando nominal completo e único pode transferir. Correspondência parcial preserva o turno. Só o titular recebe candidatos e o encerramento pede a confirmação prevista.

Registrar o comando executado, a configuração do ambiente de teste e o relatório no registro abaixo. As verificações do software são entregáveis deste ticket.

## Registro de execução

Implementado em 30/11/2026 sobre o TF-09 local, com base Git `b8dd87a`. O Codex implementou o fluxo de voz, conferiu as regras de papel, executou a instrumentação e registrou os parâmetros da bancada. Q0 inicial indicou nove tickets concluídos.

| Controle | Resultado |
| --- | --- |
| Requisitos exercitados | RF05, RF07, RF20, RF21, RNF06, RNF10 e RNF12. O ensaio cobre parte de AC03, AC04 e AC10. |
| Q0 final | Ficha e índice atualizados. |
| TA10 · Q1 | Casos parametrizados de ativação, comando completo, nomes compostos, sobrenome ausente, homônimos, negação e citação. Uma resposta do modelo complementar com outro nome é descartada. |
| TA10 · Q2 | O diálogo Android distingue homônimos pelo identificador curto, exige seleção e permite cancelar a confirmação. |
| TA10 · Q3 | RabbitMQ e PostgreSQL validaram pedido ligado a texto final e a uma fronteira de fala, resolução nominal, exclusividade do destinatário, escolha obsoleta e confirmação por papel. |
| TA10 · Q5 | Sete WAVs pt-BR. A troca nominal passou da entrada PCM ao orquestrador com o Whisper local. A bancada mediu os dois tempos com ACKs simulados. O Qwen2.5-7B Q4_K_M em CPU confirmou a formulação complementar em 4,89 s. |

O fim da fala usa pelo menos 1 s de silêncio sobre o texto estável. O classificador recebe pedidos válidos por 8 s, e o diálogo privado vence em 20 s. A aferição com os falantes do grupo, métricas de falso alvo e latência até ACK de microfone físico continua no TF-14 e no TF-15. [Ensaios e comandos](../testes-e-evidencias.md#ensaios-dos-tf-10-e-tf-11) · [Índice de tickets](README.md)

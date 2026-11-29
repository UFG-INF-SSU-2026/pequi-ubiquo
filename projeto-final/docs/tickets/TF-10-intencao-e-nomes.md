# TF-10 · Validar comandos de voz e esclarecer nomes no celular do titular

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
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

Registrar ajustes aprovados, revisão, comando ou procedimento, ambiente, resultado e link da evidência quando o trabalho for executado. [Acervo](../ACERVO.md) · [Cenários de teste](../testes-e-evidencias.md) · [Índice de tickets](README.md)

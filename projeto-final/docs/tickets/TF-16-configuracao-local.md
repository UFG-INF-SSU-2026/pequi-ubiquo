# TF-16 · Avaliar uma interface local para configurar conexões

| Metadado | Valor |
| --- | --- |
| Estado | A fazer |
| Área | processamento e broker |
| Depende de | [TF-03](TF-03-broker.md), [TF-05](TF-05-ingresso-certificado.md) |
| Rastreabilidade | RNF01, RNF03, RNF06, RNF09 |
| Cenários de aceite | AC01, AC11 |

## Motivação

A troca de computador ou de rede pode exigir que o operador configure novamente como o processamento localiza e autentica o RabbitMQ. O grupo pediu avaliar uma interface rápida no computador de processamento.

## Entrega

Investigar uma configuração local para localizar o broker, conferir a comunicação e orientar o vínculo entre conexões e identidades. Validar a experiência com o responsável antes de fixar interface, campos, armazenamento ou ativação. Este ticket registra a pauta da conversa. O desenho detalhado será aprovado quando a ficha for executada.

## Critérios de conclusão

O responsável aprova a descrição de quem configura, como verifica a conexão e como recupera a última configuração válida. A decisão registra limites de acesso, impactos e o que será implementado.

## Testes automatizados · TA16

- **Níveis.** Q0 na formalização e Q3 para validar as interfaces se houver implementação autorizada. [Estratégia de testes](../testes-automatizados.md)
- **Como automatizar.** Validar a documentação da decisão. Depois de definir o desenho, exercitar configuração válida e falha de conexão em ambiente descartável e conferir o comportamento quando o certificado do serviço não é confiável.
- **O que conferir.** O teste observa o diagnóstico apresentado ao operador e a política aprovada para manter ou trocar a configuração aplicada.

## Registro de execução

Pauta registrada durante TF-01. Implementação e formalização detalhada aguardam validação do grupo. [Índice de tickets](README.md)

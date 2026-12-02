# TF-16 · Avaliar uma interface local para configurar conexões

| Metadado | Valor |
| --- | --- |
| Estado | Concluído |
| Área | processamento e broker |
| Depende de | [TF-03](TF-03-broker.md), [TF-05](TF-05-ingresso-certificado.md) |
| Rastreabilidade | RNF01, RNF03, RNF06, RNF09 |
| Cenários de aceite | AC01, AC11 |

## Motivação

A troca de computador ou de rede pode exigir que o operador configure novamente como o processamento localiza e autentica o RabbitMQ. O grupo pediu avaliar uma interface rápida no computador de processamento.

## Entrega

Avaliar uma forma de o operador localizar o broker, conferir a comunicação e orientar o vínculo entre conexões e identidades no computador de processamento.

## Critérios de conclusão

O responsável aprova a descrição de quem configura, como verifica a conexão e como recupera a última configuração válida. A decisão registra limites de acesso, impactos e o que será implementado.

## Testes automatizados · TA16

Na alpha.6, o atalho e o comando `subir` usam captura multicanal. O teste `python -B release/test_alpha_multichannel.py` cobre a abertura comum, a abertura de diagnóstico e a seleção explícita de fonte única. [Execução local e evidência](../transcricao-multicanal.md)

A atualização Windows alpha.7 executa o Python diretamente da pasta da versão completa quando o uv falha ao criar a junção da versão menor. O inicializador alpha.6 falhou ao abrir `--help` com a junção bloqueada em uma pasta de teste. Com o mesmo bloqueio, foram criados ambientes com Python 3.14.10 e 3.12.16, e o inicializador corrigido abriu `--help`. Os logs desta reprodução ficam em `dados/ensaios/uv-448-512d0686/`.

Na alpha.8, o Processamento espera o registro de provisionamento antes de abrir as filas da sala. O teste de ingresso com RabbitMQ e PostgreSQL reais observa a sala antes e depois da importação e da confirmação no banco. A [verificação da alpha.8](../testes-e-evidencias.md#verificação-do-processamento-alpha8) registra o resultado. A instalação sobre a alpha.7 abriu `--help` e `sala-local --help` no Windows.

A Beta 1.0 prepara o runtime e as imagens dos dois componentes na primeira execução. O operador gera o ZIP no Processamento e importa-o no Broker. Os endereços HTTPS, AMQPS e administrativo ficam vinculados às identidades da mesma instalação. [Roteiro para dois computadores](../../release/README.md#configuração-manual-para-dois-computadores-ou-ubuntu) · [Evidências da Beta](../testes-e-evidencias.md#verificação-da-beta-10)

A Beta 1.0.1 reconcilia as credenciais quando uma nova configuração reutiliza um volume PostgreSQL da instalação. Após uma recusa de senha, o inicializador confirma a porta publicada pelo Compose, atualiza a conta pelo socket local do contêiner e verifica novamente a autenticação antes das migrações. O teste `python -B release/test_database_startup.py -v` usa um volume descartável e verifica que os dados anteriores permanecem acessíveis. Use `processamento` no `PYTHONPATH`. [Verificação da Beta 1.0.1](../testes-e-evidencias.md#verificação-da-beta-101)

- **Níveis.** Q0 na formalização e Q3 para validar as interfaces se houver implementação autorizada. [Estratégia de testes](../testes-automatizados.md)
- **Como automatizar.** Validar a documentação da decisão. Depois de definir o desenho, exercitar configuração válida e falha de conexão em ambiente descartável e conferir o comportamento quando o certificado do serviço não é confiável.
- **O que conferir.** O teste observa o diagnóstico apresentado ao operador e a política aprovada para manter ou trocar a configuração aplicada.

## Registro de execução

Em 30/11/2026, a avaliação identificou dois endereços distintos no computador de processamento. O AMQPS é usado por workers e informado aos APKs durante o ingresso. O HTTPS administrativo usa mTLS próprio e confere a identidade autorizada do processamento. A configuração atual é feita antes da inicialização pelos procedimentos dos módulos.

Em 30/11/2026, o responsável aprovou a configuração guiada por terminal. O RabbitMQ continua a subir pelo terminal no computador dedicado. O guia será executado pelo operador no computador de processamento.

- O guia solicita a origem AMQPS, a origem HTTPS administrativa e os caminhos dos arquivos de confiança e identidade já emitidos para cada canal. As chaves privadas permanecem nos arquivos com acesso do operador.
- O teste confere cadeia, SAN e validade em ambos os canais. Usa um vhost de diagnóstico e uma verificação administrativa sem alterar salas. Mostra separadamente problemas de rede, confiança e credencial. A troca de rede pode exigir nova emissão de certificado quando o SAN não cobre o nome ou IP escolhido.
- Uma configuração candidata só é aplicada após os dois testes e confirmação explícita. O guia mantém a última configuração válida e oferece a restauração pelo terminal. A aplicação da mudança precisa reiniciar os serviços afetados e verificar se novos ingressos recebem o endereço aprovado.

O desenho prevê um vhost de diagnóstico e uma operação administrativa de leitura. Esses recursos e o guia de terminal ficam no escopo da implementação. O Codex registrou a decisão e verificou o acervo com Q0. Na implementação, Q3 deve cobrir candidato válido, hostname divergente, CA não confiável, credencial de papel inadequado, falha de conectividade e restauração. [Variáveis atuais do processamento](../../processamento/README.md) · [Administração do broker](../../broker/README.md) · [Índice de tickets](README.md)

Em 01/12/2026, a consolidação da alpha.5 tornou o pacote de Processamento independente da cópia de desenvolvimento. O lançador prepara os ambientes Python, instala as dependências, verifica os pesos dos dois modelos e reutiliza os arquivos da conta do operador. A preparação preserva a configuração e o histórico das instalações anteriores. O ensaio de distribuição verificou a preparação a partir de dados vazios e a reutilização com internet indisponível. [Instalação da alpha.5](../../release/README.md) · [Evidências](../testes-e-evidencias.md)

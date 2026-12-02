# Instruções do projeto final · Tower AI

1. **Início.** Para planejamento, revisão, alteração de acervo ou implementação, leia e aplique o [protocolo de execução](docs/protocolo-de-execucao.md). Confira o estado do Git e execute Q0 antes de editar.
2. **Escopo.** Um pedido de preparação define o processo. Um pedido de implementação autoriza executar o ticket indicado. Se o pedido for iniciar o projeto sem indicar um ticket, selecione o primeiro elegível no [índice](docs/tickets/README.md). Verifique as dependências pelo registro de execução.
3. **Rastreio.** Consulte o [Acervo](docs/ACERVO.md) e ligue pedido, ticket, RF/RNF, contrato afetado e AC/TA. Para mudança de arquitetura ou regra de produto em aberto, leve ao responsável a decisão material e os seus efeitos.
4. **Encerramento.** Execute Q0 após toda alteração no projeto final. Para um ticket de software, rode também as verificações TA e as regressões afetadas. Registre comando, resultado, evidência e pendências antes de atualizar o estado. Use a [estratégia de testes](docs/testes-automatizados.md) para identificar os executores aplicáveis.

5. **Multicanal.** Ao alterar captura simultânea, sincronização ou ata de salas multicanal, consulte o [contrato e as verificações](docs/transcricao-multicanal.md).

Na raiz Git, o comando Q0 é `python -B projeto-final/docs/verificar_acervo.py`.

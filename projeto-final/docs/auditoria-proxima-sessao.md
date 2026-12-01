# Auditoria do Tower AI para a próxima sessão

**Registro de 30/11/2026 · A fazer**

Na última utilização da versão gerada, o responsável pelo projeto relatou dificuldades no fluxo do aplicativo Android e na configuração do broker, além de um possível travamento do processador ao encerrar uma reunião. Os oito itens abaixo formam a pauta de trabalho da próxima sessão.

A [proposta de rede de sensores acústicos](proposta-rede-sensores-acusticos.md) incorpora estes oito pontos ao novo fluxo de sala e define as verificações de bancada.

## Pendências

1. **Exibir o termo de ciência de captação uma única vez.** A presença recorrente do termo prejudica o uso do aplicativo. Exibir o termo no primeiro uso aplicável e persistir a confirmação de ciência para que ele deixe de aparecer nas próximas aberturas do aplicativo, criações de sala e entradas como membro. RF18, AC01 e TA04. [TF-04](tickets/TF-04-perfil-android.md)

2. **Encurtar o código de ingresso dos membros.** Substituir a chave longa entregue aos participantes por um código exclusivamente numérico de até seis dígitos. Conferir que o código exibido pelo coordenador permite o ingresso de um membro. RF01, AC01 e TA05. [TF-05](tickets/TF-05-ingresso-certificado.md)

3. **Solicitar a ativação do microfone durante a entrada na sala.** No fluxo do coordenador, apresentar essa solicitação ao criar a sala. No fluxo do membro, apresentá-la ao ingressar. Em ambos os casos, pedir a permissão do Android quando necessário e sinalizar claramente se o microfone está pronto antes do início da reunião. RF10, RF18, RNF02, AC01, AC02 e TA07. [TF-07](tickets/TF-07-controles-android.md)

4. **Simplificar o retorno de conexão no app.** Ao avançar no fluxo, estabelecer a conexão com o RabbitMQ em segundo plano. Exibir ao usuário apenas a confirmação de sucesso ou uma mensagem clara de falha, em linguagem que dispense detalhes da mensageria. RF01, RNF03, AC01 e TA05. [TF-05](tickets/TF-05-ingresso-certificado.md)

5. **Conceber uma aplicação web para as atas.** Definir uma interface simples que liste as atas já geradas em PDF e permita abrir cada arquivo no navegador e baixá-lo. O desenho deve indicar como a aplicação web obtém do processamento os PDFs gerados. RF14, RF16, RNF03, AC07, AC08 e TA13. [TF-12](tickets/TF-12-dreno-e-ata.md) · [TF-13](tickets/TF-13-historico-e-retencao.md)

6. **Investigar o possível travamento após o encerramento.** Reproduzir o encerramento da chamada e verificar em que ponto o processamento para, caso o comportamento se confirme. O fluxo deve concluir a geração da ata, remover a sala encerrada da lista de sessões ativas e deixar o processador pronto para aceitar novas conexões. Validar com duas reuniões consecutivas, conferindo o PDF da primeira e o ingresso na segunda sem reiniciar o processador. RF07, RF08, AC07, AC09, TA12 e TA14. [TF-12](tickets/TF-12-dreno-e-ata.md) · [TF-14](tickets/TF-14-recuperacao-e-medicao.md)

7. **Guiar a configuração do broker pelo terminal.** A tentativa relatada de configurar o broker não foi concluída. Prever um assistente interativo que solicite separadamente o endereço do host onde roda o processador e o endereço do host onde será executada a aplicação web. RNF01, RNF03, AC01, AC11 e TA16. [TF-16](tickets/TF-16-configuracao-local.md)

8. **Permitir consulta e download das atas sem autenticação.** A interface web deve listar, exibir e entregar os PDFs para download sem login, credenciais ou regras de controle de acesso. Validar a consulta e o download em uma sessão de navegador sem autenticação. Rever RF14, RF16, AC07 e AC08 para incorporar esse fluxo web. [TF-13](tickets/TF-13-historico-e-retencao.md)

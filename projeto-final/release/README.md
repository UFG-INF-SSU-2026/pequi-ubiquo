# Tower AI 0.2.0-alpha.3

No Windows, o instalador do Processamento traz um assistente para rodar a sala inteira no mesmo PC. Para usar computadores separados, instale cada componente no seu próprio computador na mesma rede. As duas aplicações são operadas pelo terminal.

## Instalar

**Windows 10 ou superior.** Execute o instalador `-setup.exe` de cada componente que for usar. Ele cria o atalho **Tower AI Broker** ou **Tower AI Processamento** na área de trabalho da sua conta. Na tela final, deixe marcada a opção **Abrir terminal do Tower AI** e clique em **Concluir**. O terminal mostra a lista de comandos para configurar e iniciar o serviço. Para adicionar o atalho a uma instalação existente, execute o instalador atualizado e selecione a mesma pasta. O instalador é local e sem assinatura Authenticode. Tenha Python 3.14 e Docker Desktop configurado para contêineres Linux.

**Ubuntu 26.04.** Em um terminal na pasta dos instaladores que você baixou, use o comando correspondente. Tenha Docker Engine com o plugin Compose e acesso ao daemon com a sua conta.

```bash
sudo apt install ./tower-ai-broker-ubuntu-0.2.0-alpha.3.deb
sudo apt install ./tower-ai-processamento-ubuntu-0.2.0-alpha.3.deb
```

O `apt` resolve as dependências declaradas do Python. Os comandos instalados são `tower-broker` e `tower-processador`. Os dados e o ambiente Python ficam na conta do operador, em `%LOCALAPPDATA%\TowerAI\dados` no Windows e em `${XDG_DATA_HOME:-$HOME/.local/share}/tower-ai` no Ubuntu.

**Android 10 ou superior.** Use o APK de bancada 0.2.0-alpha.3, assinado com a chave de debug do build local.

## Primeiro teste no mesmo PC Windows

1. Abra o Docker Desktop e clique no atalho **Tower AI Processamento** na área de trabalho. O pacote inclui o broker. O atalho inicia Whisper, Qwen e a geração de PDFs usando os modelos locais. Em outro PC, se o instalador não trouxer os caminhos preenchidos, indique uma vez a pasta do Whisper large-v3-turbo, o primeiro GGUF do Qwen2.5-7B-Instruct e o `llama-server.exe` para Windows. Na primeira preparação, deixe a internet disponível para baixar imagens do Docker e dependências Python que faltarem.
2. Aguarde **Sala pronta para parear**. O assistente escolhe o IPv4 da rede quando há um único endereço adequado, reaproveita uma configuração local compatível e verifica o carregamento dos modelos antes de gerar o código. Mantenha a janela aberta.
3. Pressione **A** no assistente e copie o `ca.crt` para os celulares na mesma rede. No celular responsável, toque em **Criar**, confirme a ciência, permita o microfone, importe o arquivo e informe o endereço e o código de pareamento exibidos. Pressione **N** no assistente se precisar de outro código.
4. Toque em **Criar sala**. Nos demais celulares, toque em **Conectar**, informe o mesmo endereço e certificado e use o código da sala mostrado no celular criador. Conceda a permissão de microfone. Inicie e finalize pelo aparelho criador. Após a geração, abra no navegador o endereço do catálogo exibido no terminal e baixe o PDF. Para parar os serviços, pressione **S**. Os volumes são preservados.

Se o celular estiver na mesma rede e a conexão expirar, confira se o firewall permite TCP 8443 e 5671 na rede privada. O atalho **Tower AI Processamento (terminal)** no Menu Iniciar continua disponível para executar os comandos manuais.

## Configuração manual para dois computadores ou Ubuntu

- No broker, disponibilize a imagem com `docker pull rabbitmq:4.4.1`. No processamento, use `docker pull postgres:18.7`. Pule o download se as imagens já estiverem no Docker.
- Use o IPv4 que o Android alcança. Se ambos os componentes estiverem no mesmo computador, informe o mesmo IPv4 local para os dois. Libere TCP 5671 no broker para o processamento e o Android, 8444 no broker para o processamento e 8443 no processamento para o Android. O PostgreSQL usa a porta local 55432 por padrão.
- Prepare as dependências Python com o comando `preparar` do processamento. O comando cria o ambiente virtual do operador e instala os requisitos do fluxo básico.

No Windows, abra o terminal do componente pelo atalho da área de trabalho ou pelo Menu Iniciar. Troque os IPs pelos endereços reais.

| Ação | Windows | Ubuntu |
| --- | --- | --- |
| Preparar dependências do processamento | `tower-processador.cmd preparar` | `tower-processador preparar` |
| Gerar configuração guiada no processamento | `tower-processador.cmd configurar` | `tower-processador configurar` |
| Importar configuração no broker | `tower-broker.cmd configurar "caminho/config-broker.zip"` | `tower-broker configurar caminho/config-broker.zip` |
| Subir o broker | `tower-broker.cmd subir` | `tower-broker subir` |
| Subir o processamento | `tower-processador.cmd subir` | `tower-processador subir` |
| Gerar código em outro terminal do processamento | `tower-processador.cmd parear` | `tower-processador parear` |

A etapa de configuração mostra os caminhos gerados. Leve `config-broker.zip` somente ao broker por um meio confiável. Ele contém a chave privada do servidor do broker. Leve apenas o certificado público `ca.crt` ao Android. Os certificados de infraestrutura gerados pela alpha valem 90 dias.

O assistente pede os endereços do processamento, do catálogo web e do broker em campos separados. Para repetir a configuração por script, use `configurar --processamento 192.168.1.20 --web http://192.168.1.20:8780 --broker 192.168.1.21`. Use **Criar** no celular responsável e **Conectar** nos demais. O endereço informado no APK é o do processamento com HTTPS, por exemplo `https://192.168.1.20:8443`.

Para parar, pressione Ctrl+C nos dois terminais de subida e execute `parar` com o comando de cada componente. O PostgreSQL e o RabbitMQ preservam seus volumes.

## Transcrição e PDF

Execute `preparar --ia` no processamento. Separe um checkpoint local do Whisper large-v3-turbo convertido para CTranslate2. Carregue o Qwen2.5-7B-Instruct em um servidor local compatível com a API do llama.cpp, com contexto de pelo menos 4096 e HTTP em loopback. Os pesos e o servidor do Qwen são preparados à parte.

No Ubuntu x64, use a edição CPU do [llama.cpp para Ubuntu](https://github.com/ggml-org/llama.cpp/releases). Se faltar `libgomp.so.1`, instale `libgomp1` com o apt. Mantenha juntas as partes do GGUF, se o modelo for dividido, e passe o caminho da primeira parte ao servidor. No primeiro terminal, suba o Qwen. No segundo, suba o processamento depois que o broker estiver disponível.

```bash
./llama-server -m /caminho/qwen2.5-7b-instruct.gguf --host 127.0.0.1 --port 8080 -c 4096 --alias qwen2.5-7b-instruct
tower-processador subir --whisper /caminho/do/checkpoint --dispositivo cpu --qwen http://127.0.0.1:8080
```

No Windows, use `tower-processador.cmd subir` com os mesmos argumentos e os caminhos locais do checkpoint. Em CUDA, use `--dispositivo cuda` com as bibliotecas compatíveis já instaladas. No Ubuntu, o Tk do Python é necessário apenas para a janela local aberta pelo comando `atas`.

Após encerrar, abra o catálogo no endereço anunciado pelo processamento. Quando hospedado no mesmo computador, ele usa por padrão a porta TCP 8780. A página lista os PDFs disponíveis para visualização e download. O comando `web` inicia o catálogo separadamente quando necessário.

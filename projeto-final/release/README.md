# Tower AI · Beta 1.0.2

A distribuição `1.0.2` usa a mesma versão no APK, no Processamento e no Broker. A instalação prepara as dependências e os modelos durante a primeira configuração e subida. Reserve acesso à internet e espaço persistente no disco para os downloads iniciais. Para preparar o Processamento, recomenda-se ter pelo menos 20 GB livres para runtimes, imagens, pesos e arquivos temporários. Depois disso, a reunião, a transcrição e a ata funcionam na LAN.

Na subida, o Processamento sincroniza as credenciais quando uma configuração nova reutiliza um volume PostgreSQL da própria instalação. A recuperação preserva os registros e ocorre antes das migrações, em Windows e Ubuntu.

## Instalar

- **Windows x64.** Execute `tower-ai-processamento-windows-1.0.2-setup.exe` no PC do Processamento e `tower-ai-broker-windows-1.0.2-setup.exe` no PC do Broker. Na tela final, abra o terminal do componente. Para voltar a ele, use **Tower AI Processamento (terminal)** ou **Tower AI Broker (terminal)** no Menu Iniciar. O atalho **Tower AI Processamento** da área de trabalho é para a sala inteira num só PC.
- **Ubuntu 26.04 x64.** Execute `sudo apt install ./tower-ai-processamento-ubuntu-1.0.2.deb` no PC do Processamento e `sudo apt install ./tower-ai-broker-ubuntu-1.0.2.deb` no PC do Broker. Atualize os índices do `apt` com `sudo apt update` em uma instalação nova. Use a conta do operador para os comandos Tower AI. Confira `docker info` e `docker compose version` nessa conta. Se o Docker Engine estiver parado, execute `sudo systemctl enable --now docker`. Para usar o grupo `docker`, conceda acesso à conta autorizada com `sudo usermod -aG docker "$USER"` e inicie uma nova sessão. A participação nesse grupo dá privilégios equivalentes a root. [Acesso do Docker no Linux](https://docs.docker.com/engine/install/linux-postinstall/)
- **Android 10 ou superior.** Instale `tower-ai-android-1.0.2.apk` em cada celular. O APK usa a assinatura de debug do build local.

Os dois componentes gerenciam seu próprio Python. O Windows usa Docker Desktop no modo de contêineres Linux. Se ele faltar, o Tower AI chama o WinGet. Conclua os avisos de instalação e reinicie se solicitado. O Processamento também prepara o Microsoft Visual C++ Redistributable se faltar. No Ubuntu, o `apt` instala o Docker e o Compose v2 quando faltarem. [Docker Desktop no Windows](https://docs.docker.com/desktop/setup/install/windows-install/) · [Docker Engine no Ubuntu](https://docs.docker.com/engine/install/ubuntu/)

## Configuração manual para dois computadores ou Ubuntu

Use uma LAN de confiança com comunicação entre os dispositivos. Os dois PCs podem usar sistemas diferentes. Neste exemplo, o **Processamento** está em `192.168.1.20` e o **Broker** em `192.168.1.21`. Confira o IPv4 da interface LAN com `ipconfig` no Windows ou `ip -br -4 address` no Ubuntu. Use os endereços reais e, se possível, reserve-os no DHCP. Os IPs entram nos certificados.

| Destino | TCP | Origem permitida na LAN |
| --- | --- | --- |
| Processamento | `8443` | Celulares, para pareamento e ingresso HTTPS |
| Processamento | `8780` | Navegadores da LAN que consultam o catálogo HTTP |
| Broker | `5671` | Celulares e Processamento, para AMQPS |
| Broker | `8444` | IP do Processamento, para a administração mTLS |

O PostgreSQL fica no loopback do Processamento, na porta `55432` por padrão. O Qwen também atende apenas no loopback. Autorize as quatro portas da tabela no firewall dos respectivos PCs. O catálogo HTTP pode ser acessado por quem já alcança a porta `8780`, então limite-a à rede de confiança.

No Windows, se o firewall bloquear o acesso, crie as regras de entrada em PowerShell como administrador. Use **Private** para a rede marcada como privada e substitua os IPs pelos seus. [Regras de firewall do Windows](https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallrule)

```powershell
# No Processamento
New-NetFirewallRule -DisplayName "Tower AI Processamento LAN" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8443,8780 -Profile Private -RemoteAddress LocalSubnet

# No Broker
New-NetFirewallRule -DisplayName "Tower AI AMQPS LAN" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5671 -Profile Private -RemoteAddress LocalSubnet
New-NetFirewallRule -DisplayName "Tower AI administração mTLS" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8444 -Profile Private -RemoteAddress 192.168.1.20
```

No Ubuntu, se o UFW estiver ativo, permita TCP `8443` e `8780` da sub-rede da sala no Processamento e TCP `8444` do IP do Processamento no Broker. Para a porta `5671` publicada pelo Docker, faça a restrição na rede ou nas regras do Docker. [Docker e UFW](https://docs.docker.com/engine/network/packet-filtering-firewalls/#docker-and-ufw)

1. **Configure no Processamento.** Use `tower-processador.cmd configurar` no Windows ou `tower-processador configurar` no Ubuntu. Informe `192.168.1.20` como Processamento, aceite `http://192.168.1.20:8780` como catálogo e informe `192.168.1.21` como Broker. Os mesmos valores podem ser passados por flags.

   ```powershell
   tower-processador.cmd configurar --processamento 192.168.1.20 --web http://192.168.1.20:8780 --broker 192.168.1.21
   ```

   No Ubuntu, use `tower-processador` com os mesmos argumentos. O terminal mostra onde foram gravados `config-broker.zip` e `ca.crt`.

2. **Vincule o Broker.** Copie **somente para o PC do Broker** o `config-broker.zip` gerado no Processamento. Use um meio confiável, pois o ZIP contém a chave privada do servidor. Importe o próprio ZIP pelo terminal do Broker e suba o serviço.

   ```powershell
   tower-broker.cmd configurar "C:\caminho\config-broker.zip"
   tower-broker.cmd subir
   ```

   ```bash
   tower-broker configurar /caminho/config-broker.zip
   tower-broker subir
   ```

   Aguarde **Broker pronto** e mantenha esse terminal aberto. A importação aplica o endereço e o certificado do Broker, a CA da instalação e a impressão digital do certificado administrativo do Processamento.

3. **Suba o Processamento.** No primeiro PC, execute `tower-processador.cmd subir` no Windows ou `tower-processador subir` no Ubuntu. A primeira subida baixa a imagem do PostgreSQL, prepara os modelos e pode pedir o token do Community-1. Aguarde **Ingresso em https://192.168.1.20:8443**. Deixe esse terminal aberto.

4. **Pareie o primeiro celular.** Em outro terminal no Processamento, execute `tower-processador.cmd parear` ou `tower-processador parear`. Copie **apenas o certificado público** `ca.crt` para os celulares. No APK do responsável, toque em **Criar**, conceda a permissão de microfone, importe `ca.crt` e use a origem `https://192.168.1.20:8443` e o código de pareamento impresso no terminal. O código vale cinco minutos.

5. **Conecte os demais celulares.** Toque em **Conectar**, use a mesma origem HTTPS e CA, permita o microfone e informe o **código da sala** exibido no aparelho criador. O APK recebe o endereço AMQPS do Broker no ingresso. Inicie e finalize pelo aparelho criador. Abra `http://192.168.1.20:8780/` para ver e baixar o PDF publicado.

Para verificar portas a partir de outro PC Windows, use `Test-NetConnection 192.168.1.21 -Port 5671` e `Test-NetConnection 192.168.1.21 -Port 8444` a partir do Processamento. Verifique `8443` e `8780` no IP do Processamento a partir de um cliente da LAN. No Ubuntu, use `nc -vz IP PORTA` se tiver o Netcat. Se `configurar` informar que já existe uma configuração, ela foi preservada. Reuse os IPs e arquivos originais. Ao mover a instalação para uma LAN com outros IPs, planeje a substituição das identidades dos dois PCs e a importação da nova CA nos celulares. Os certificados gerados pelo instalador têm validade de 90 dias.

Os comandos de vínculo são os mesmos para o Processamento Windows alpha.8 e o Broker Windows alpha.6. Ao usar esses instaladores em PCs limpos, execute antes `docker pull postgres:18.7` no Processamento e `docker pull rabbitmq:4.4.1` no Broker. O Broker alpha.6 usa o Python 3.14 do sistema. Confirme a subida dele testando a porta `8444` a partir do Processamento. A Beta prepara o Python dos dois serviços e baixa as imagens automaticamente.

## Primeira preparação do Pyannote Community-1

1. Entre no Hugging Face na conta que vai baixar o modelo. Abra a página do **Speaker Diarization Community-1**, preencha o formulário de acesso e aceite as condições exibidas ali. [Página do Community-1](https://huggingface.co/pyannote/speaker-diarization-community-1)
2. Na mesma conta, crie um token **Fine-grained** com o preset **Read-Only**. Confira a permissão de leitura dos repositórios restritos aos quais a conta tem acesso. O download pelo Tower AI usa leitura. [Tokens de acesso](https://huggingface.co/settings/tokens) · [Permissões do Hugging Face](https://huggingface.co/docs/hub/security-tokens)
3. Quando `subir` pedir **Token de leitura do Hugging Face**, cole-o no terminal do Processamento e pressione Enter. A entrada é oculta. O Tower AI salva os pesos no disco e reutiliza a pasta nas próximas subidas. Em automação, `HF_TOKEN` pode ser fornecido ao processo pelo ambiente local. O token é usado no download. O áudio da reunião é processado no computador local.

## Operação e encerramento

- `subir` usa captura simultânea por padrão. Com GPU NVIDIA detectada, o Processamento prepara GPU-GSS e Faster-Whisper para CUDA e o servidor local do Qwen para Vulkan. Ao encerrar a reunião, a fila usa a GPU por etapa. O Whisper encerra e a transcrição é salva antes de carregar o Qwen, que libera a VRAM ao fim da síntese. Whisper e Qwen voltam para CPU se a aceleração ficar indisponível. Onde o GSS não puder separar as vozes, o Processamento usa o melhor canal disponível e registra a limitação na ata.
- A primeira preparação da GPU requer internet para baixar os runtimes. `subir --dispositivo cpu` executa o modo multicanal em CPU com o melhor canal disponível. Com `subir --qwen http://127.0.0.1:8080`, o servidor do Qwen é externo ao ciclo e mantém seu próprio ciclo de vida. Nesse caso, o Whisper usa CPU por padrão e pode ser configurado com `--dispositivo cuda`.
- A transcrição começa depois de finalizar a sala e drenar os blocos de áudio. A ata pode levar minutos em CPU. Aguarde o estado de conclusão no APK e atualize o catálogo.
- Em um único PC Windows, o atalho da área de trabalho inicia o assistente de sala local. Ele gera a configuração local e sobe os dois serviços. Use **A** para abrir a pasta de `ca.crt`, **N** para gerar outro código e **S** para parar. No Ubuntu, o mesmo vínculo manual funciona com o mesmo IPv4 LAN nos dois papéis.
- No modo manual, pressione Ctrl+C nos terminais de subida e execute `parar` no terminal de cada componente quando terminar. Os volumes do RabbitMQ e do PostgreSQL são preservados.
- Os arquivos do operador ficam em `%LOCALAPPDATA%\TowerAI\dados` no Windows e em `${XDG_DATA_HOME:-$HOME/.local/share}/tower-ai` no Ubuntu. Atualizações sobre a mesma instalação reutilizam a configuração, os certificados, os modelos e os volumes existentes.

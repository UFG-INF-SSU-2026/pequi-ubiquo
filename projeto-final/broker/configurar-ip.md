# Configurar o IP do broker

Use o IPv4 da interface conectada à mesma rede do processamento e dos celulares. Se o roteador oferecer reserva DHCP, reserve esse endereço para o computador do broker.

**Windows (PowerShell)**

```powershell
Get-NetIPConfiguration |
  Where-Object { $_.IPv4DefaultGateway } |
  Select-Object InterfaceAlias, @{Name='IPv4'; Expression={$_.IPv4Address.IPAddress}}
```

**Linux**

```bash
ip -br -4 addr
ip -4 route show default
```

Nas duas plataformas, identifique a interface de Wi-Fi ou Ethernet usada pelos celulares. Em uma instalação para a sala, descarte endereços de loopback, VPN, Docker e interfaces virtuais.

## Gerar e aplicar a configuração

1. No computador de processamento, rode `tower-processador preparar` e `tower-processador configurar`. No Windows, use `tower-processador.cmd`. O terminal pede o IPv4 do processamento, o endereço do catálogo web e o IPv4 do broker. Para repetir a configuração por script, use os endereços da sua rede no lugar dos exemplos.

   ```bash
   tower-processador configurar --processamento 192.168.1.20 --web http://192.168.1.20:8780 --broker 192.168.1.21
   ```

2. Transfira `config-broker.zip` para o computador do broker. O arquivo contém a chave privada do servidor e deve ficar sob controle do operador. Execute `tower-broker configurar /caminho/config-broker.zip` ou, no terminal Windows, `tower-broker.cmd configurar "C:\caminho\config-broker.zip"`.
3. Inicie o Docker em modo de contêineres Linux. Se a imagem do RabbitMQ ainda não estiver disponível, execute `docker pull rabbitmq:4.4.1`. No Linux, execute `tower-broker subir`. No Windows, execute `tower-broker.cmd subir`. Mantenha o terminal aberto.
4. A partir do processamento, confira TCP 5671 (AMQPS, também usado pelos celulares) e TCP 8444 (administração mTLS, usada pelo processamento). Restrinja as entradas no firewall à rede da sala e, para 8444, ao computador de processamento.

   ```powershell
   Test-NetConnection 192.168.1.21 -Port 5671
   Test-NetConnection 192.168.1.21 -Port 8444
   ```

   ```bash
   nc -vz 192.168.1.21 5671
   nc -vz 192.168.1.21 8444
   ```

   Esses comandos conferem conectividade TCP. Conclua o teste criando uma sala pelo APK e verificando o pareamento com o certificado público `ca.crt` gerado pelo processamento.

## Instalação com configuração existente

O IPv4 publicado precisa constar no SAN do certificado TLS do broker. Se o roteador atribuiu outro IP, reserve o endereço original para recuperar a configuração existente. Uma migração permanente de IP precisa reemitir os certificados dos serviços e preservar a configuração e as credenciais do PostgreSQL. O comando `configurar` destina-se à primeira configuração de uma instalação com volumes novos e protege a configuração existente contra sobrescrita.

Por padrão, o diretório da configuração do broker é `%LOCALAPPDATA%\TowerAI\dados\broker` no Windows e `${XDG_DATA_HOME:-$HOME/.local/share}/tower-ai/broker` no Linux. O volume do RabbitMQ fica no Docker.

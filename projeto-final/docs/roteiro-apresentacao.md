# Roteiro de apresentação do Tower AI

**Duração prevista de 5 minutos.** A contagem do roteiro inclui a capa. O tema numera os seis slides de conteúdo. Apresente a Beta `v1.0.1`, com captura simultânea e processamento após o encerramento. Os resultados de bancada usam uma amostra sintética. O aceite físico integrado ainda está pendente.

| Slide | Tempo | Ponto principal |
| --- | ---: | --- |
| 1. Tower AI | 0:20 | Objetivo do projeto e arquitetura vigente |
| 2. Arquitetura da sala | 0:50 | Celulares, Broker, Processamento e catálogo |
| 3. Captura e entrega dos blocos | 0:45 | Controle da sala, relógios e duas confirmações |
| 4. Inferência após o encerramento | 0:50 | Dreno, diarização, separação, transcrição e ata |
| 5. Testes realizados | 0:45 | Unidade, integração, recuperação e bancada acústica |
| 6. Resultados e limites da bancada | 0:50 | Evidência da amostra e limites da comparação |
| 7. Demonstração e aceite | 0:40 | Demonstração curta e teste físico planejado |

## Fala por slide

### 1. Tower AI

“Somos a equipe Pequi Ubíquo. O Tower AI ajuda a recuperar decisões de reuniões presenciais. Os celulares captam ao mesmo tempo. Ao encerrar, o Processamento usa o áudio dos aparelhos para gerar uma ata consultável na rede local.”

### 2. Arquitetura da sala

Aponte os três blocos principais do diagrama. “O APK usa HTTPS para criar ou entrar na sala. O áudio segue por AMQPS ao RabbitMQ. O Processamento coordena a sala, grava os blocos no PostgreSQL e roda os modelos. Para vincular dois computadores, o Processamento gera o `config-broker.zip`, que o operador importa no Broker. O certificado público da autoridade local vai aos celulares.”

### 3. Captura e entrega dos blocos

“O aparelho criador controla início, pausa, retomada e fim. Cada celular autorizado produz seu próprio canal, com blocos de seis segundos por padrão. O Android retira o bloco da fila local quando o RabbitMQ confirma a publicação. Depois de gravar no PostgreSQL, o Processamento dá o ACK de consumo ao Broker. A identidade do fluxo e a sequência ajudam a reconhecer reenvios. Os tempos de captura ajudam a alinhar os canais.”

### 4. Inferência após o encerramento

“Quando a reunião fecha, o Processamento recebe a cauda dos fluxos por 12 segundos. O Pyannote estima quem falou e quando. Nas regiões com pelo menos dois microfones e GPU compatível, o GSS tenta separar as falas. O Whisper transcreve por falante e o Qwen usa os trechos validados para gerar a ata. Quando falta sinal suficiente para separar, o PDF informa o uso de canal único.”

### 5. Testes realizados

“Nos testes de unidade, verificamos relógios, sequência, lacunas e deriva com entradas controladas. Na integração, usamos HTTPS, RabbitMQ e PostgreSQL reais e conferimos o PDF depois do dreno. Nos testes de recuperação, simulamos reentrega e a troca de senha em um volume PostgreSQL já existente. O pacote Ubuntu passou nessa regressão. Na bancada acústica, cinco WAVs sintéticos alimentaram os modelos reais.”

### 6. Resultados e limites da bancada

“A bancada de cinco canais produziu dois rótulos de falante e quatro segmentos sobrepostos. O WER cronológico foi de 45,95% com cinco canais e 24,32% no canal mono de referência. Essa métrica depende da ordem das palavras simultâneas e o resultado da amostra não indica redução de erro. A evidência mostra que o fluxo processou a sobreposição e publicou o PDF em condições controladas.”

### 7. Demonstração e aceite

“No primeiro celular, abro **Criar**. No segundo, uso **Conectar** com o código da sala. Mostro a captação simultânea e o estado depois de encerrar. Para caber no tempo, abro a ata já produzida pela bancada e mostro um falante com seu intervalo e uma evidência da síntese. O próximo ensaio usa dois PCs e quatro aparelhos com a WAN desligada, depois da preparação.”

## Demonstração curta

- Antes do início, suba Broker e Processamento com o vínculo já configurado. Deixe `ca.crt` nos aparelhos e o catálogo aberto no navegador.
- Prepare um código de pareamento recente e identifique o código da sala no celular criador. Confirme a permissão de microfone em ambos.
- Combine duas frases curtas, com um trecho simultâneo. Mostre o indicador de captação nos dois celulares. Encerre no aparelho responsável.
- Use uma ata de bancada que já esteja disponível para ilustrar o PDF durante a espera. Identifique a origem dessa ata para a banca.

## Pontos técnicos para perguntas

| Pergunta | Resposta curta |
| --- | --- |
| O que sai da LAN? | A primeira preparação usa internet para dependências e pesos. Durante a operação prevista, o áudio e a inferência permanecem nos computadores e aparelhos da sala. |
| A confirmação do APK prova gravação no banco? | O APK recebe confirmação de publicação do RabbitMQ. A gravação no PostgreSQL é a condição do ACK de consumo enviado pelo Processamento ao Broker. |
| A identificação do falante é nominal? | O rótulo acústico, como `SPEAKER_00`, representa um falante inferido. O certificado identifica o aparelho para o transporte. |
| O que ocorre com um celular ou sem GPU? | O Processamento usa o melhor canal disponível e indica as limitações acústicas na ata. O GSS depende de cobertura simultânea e GPU compatível. |
| Qual é a principal medida de latência? | Tempo entre o encerramento e o PDF, com medições separadas para dreno, reconstrução, diarização, separação, transcrição e síntese. A versão anterior tinha uma métrica de primeira parcial ao vivo. |

## Fontes e recompilação

- [Artigo técnico em PDF](artigo.pdf), [fonte LaTeX](artigo.tex) e [referências bibliográficas](artigo.bib).
- [Arquitetura vigente](rede-sensores-v3.md) e [contrato multicanal](transcricao-multicanal.md).
- [Evidências e limites dos ensaios](testes-e-evidencias.md) e [instalação da Beta](../release/README.md).
- [Apresentação em PDF](apresentacao.pdf), [fonte Beamer](apresentacao.tex) e [tema do Marco 04](../../marco-4/docs/templates%20latex/template_slide/beamerthemeUfg.sty).

Execute os comandos abaixo a partir da raiz Git, com o Tectonic instalado. A primeira compilação pode buscar pacotes LaTeX.

```powershell
$temaArtigo = (Resolve-Path 'marco-4/docs/templates latex/template_artigo').Path
$temaSlides = (Resolve-Path 'marco-4/docs/templates latex/template_slide').Path
tectonic -Z "search-path=$temaArtigo" projeto-final/docs/artigo.tex
tectonic -Z "search-path=$temaSlides" projeto-final/docs/apresentacao.tex
```

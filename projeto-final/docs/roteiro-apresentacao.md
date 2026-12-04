# Roteiro de apresentação

**Tower AI · Pequi Ubíquo · Beta v1.0.1**

**Duração planejada de 15 minutos**, incluindo 2 min 40 s de demonstração. A orientação da disciplina prevê de 10 a 15 minutos e participação de todos os integrantes.

## Divisão sugerida da fala

| Pessoa | Slides | Janela no cronômetro | Responsabilidade na apresentação |
| --- | --- | --- | --- |
| 1 | 1 a 4 | 0:00 a 2:50 | Problema, evolução e arquitetura |
| 2 | 5 a 9 | 2:50 a 6:55 | APK, áudio, segurança e inferência |
| 3 | 10 a 14 | 6:55 a 11:05 | Ata, engenharia, testes e resultados |
| 4 | 15 a 17 | 11:05 a 15:00 | Implantação, demonstração e fechamento |

Cada integrante inclui uma frase sobre uma contribuição que possa explicar e defender. Marquem as trocas pelo cronômetro geral e mantenham a demonstração dentro do tempo reservado.

## Preparação da demonstração

- Confiram o APK v1.0.1, o microfone dos dois celulares, a rede local, os modelos baixados, o Processamento e o Broker já vinculados.
- Deixem o certificado público **ca.crt** nos aparelhos, o endereço HTTPS à mão e um código de pareamento recente. O código de pareamento vale cinco minutos. O código da sala é exibido após a criação.
- Deixem o catálogo, uma **ata já publicada** e o resultado do teste de reentrega à mão. Escolham com antecedência um item com evidência textual e um intervalo de fala. Identifiquem o PDF como material de bancada.
- Combinem duas falas de teste e um instante de sobreposição. Uma fala pode propor a revisão do APK e a outra indicar um prazo. Usem conteúdo fictício e avisem sobre a captação.
- Se um componente falhar, digam em qual etapa parou. Mostrem as telas disponíveis e passem para o PDF pré-gerado. Registrem depois o resultado observado da sessão ao vivo.

## Referência de leitura

Os números deste roteiro correspondem às páginas do PDF de apresentação, incluindo a capa. Entre aspas está a sugestão de fala. As indicações de tela e de transição são para quem apresenta.

<!-- pagebreak -->

## Slides 1 a 3 · Problema e evolução

### 1. Tower AI · 0:25

**Mostre** a capa e apresente a equipe.

“Somos a equipe Pequi Ubíquo. O Tower AI registra reuniões presenciais com os próprios celulares da sala. Na Beta 1.0.1, os aparelhos captam ao mesmo tempo e um computador da rede local transforma o material em uma ata consultável depois do encerramento.”

### 2. Problema e proposta · 0:45

**Mostre** as três partes do slide e use um exemplo cotidiano.

“Imaginem uma reunião em que alguém propõe uma ação e outra pessoa confirma o prazo enquanto a primeira ainda está falando. Um único microfone pode captar melhor quem está perto e perder parte da outra fala. Nossa proposta usa os celulares como sensores em pontos diferentes da sala. Ao terminar, o sistema organiza esse material e produz uma ata que indica onde procurar a fala que sustentou uma decisão.”

### 3. Evolução do projeto · 0:50

**Mostre** a contribuição de cada marco. Dê ênfase ao feedback e à mudança visível no APK.

“No primeiro marco, modelamos a sala e seus sensores. No segundo, trabalhamos com eventos, sequência e reenvio. No terceiro, entrou a mensageria local com credenciais e proteção do canal. O quarto integrou o APK, áudio, webcam, processamento local, armazenamento e PDF. O feedback sobre a coordenação entre aparelhos nos levou a tornar essa participação visível na entrega final. Hoje cada celular autorizado fornece seu canal e mostra a própria captação, enquanto o aparelho criador coordena o ciclo da reunião.”

**Transição** Aponte como cada papel aparece no diagrama do próximo slide.

<!-- pagebreak -->

## Slides 4 a 6 · Sala e captação

### 4. Arquitetura da sala · 0:50

**Mostre** a seta de ingresso no topo e siga o caminho do áudio até o PDF.

“Organizamos a sala em três partes. Os celulares executam o APK e captam o áudio. O primeiro computador roda o RabbitMQ, o intermediário que recebe e encaminha mensagens. O segundo roda o Processamento, com controle da reunião, PostgreSQL e modelos locais. Criar ou entrar usa HTTPS diretamente com o Processamento. Já os blocos de áudio seguem por AMQPS até o Broker e dali ao Processamento. O documento final aparece no catálogo acessado pelo navegador na LAN. Assim, captação, entrega e inferência têm componentes próprios.”

**Passagem** Pessoa 2 assume no slide 5.

### 5. Ingresso e controle da reunião · 0:40

**Mostre** a diferença entre os códigos e a mudança de estado.

“O celular responsável usa o pareamento emitido no computador para criar a sala e registra a ciência de captação. Os demais entram pelo código curto da sala. O criador pode iniciar, pausar, retomar e encerrar. A pausa suspende a captura e a retomada abre outro período. Quando o criador define uma duração, o sistema conta o tempo ativo e pode finalizar ao expirar.”

### 6. Captação e sincronização · 0:55

**Mostre** a relação entre aparelho, sequência e tempo de captura.

“Cada telefone captura um canal em PCM, que é o áudio representado por amostras, a 16 mil amostras por segundo. O tamanho padrão do bloco é de seis segundos. O bloco carrega a identidade do fluxo, a sequência e os horários de início e de fim da captura. Os relógios dos aparelhos podem divergir, então correlacionamos o relógio do celular com o horário do servidor e ajustamos a deriva durante a reconstrução. Se faltou o bloco nove entre o oito e o dez, sabemos onde registrar a lacuna. Depois, a reunião continua com o áudio que chegou dos outros aparelhos.”

**Se perguntarem** O alinhamento acústico estima a variação do atraso em regiões estáveis, preservando a componente constante que pode representar a propagação do som.

<!-- pagebreak -->

## Slides 7 a 9 · Transporte e inferência

### 7. Entrega e persistência do áudio · 0:50

**Mostre** as duas confirmações na ordem do caminho do áudio.

“Há duas confirmações. O RabbitMQ confirma ao Android que publicou o bloco. Em seguida, o Processamento grava o bloco no PostgreSQL e só depois confirma o consumo ao RabbitMQ. Se a mensagem voltar a ser entregue, a combinação de sala, período, celular, fluxo e sequência reconhece aquele bloco. O Android pode reenviar o que ainda está no buffer em memória durante uma reconexão. Se o aplicativo fechar ou a interrupção ultrapassar o buffer, parte do áudio pode faltar.”

### 8. Identidade e proteção na LAN · 0:45

**Mostre** o certificado público da CA sem exibir configurações privadas ou códigos válidos durante a explicação.

“O ingresso HTTPS usa a autoridade certificadora local para o celular verificar o serviço. Na mensageria, usamos AMQPS com TLS mútuo, que permite aos dois lados se autenticarem. A identidade técnica do aparelho e as permissões da sala controlam o acesso. Para consulta, o catálogo de PDFs usa HTTP sem login e deve ficar numa rede de confiança. Por isso, o acesso ao PDF depende também de quem pode alcançar essa rede.”

### 9. Inferência após o encerramento · 0:55

**Mostre** as etapas da esquerda para a direita.

“Ao encerrar, aguardamos até doze segundos pelos blocos finais. O Processamento alinha o áudio recebido. O Pyannote estima quem falou e em que intervalos, atribuindo rótulos como ‘falante zero’. Com cobertura simultânea e GPU compatível, o GSS tenta separar sinais sobrepostos. O Whisper converte os trechos em texto e o Qwen usa a transcrição consolidada para redigir a ata. Quando a separação fica indisponível, usamos o melhor canal e registramos a limitação.”

**Passagem** Pessoa 3 assume no slide 10.

<!-- pagebreak -->

## Slides 10 a 12 · Ata e engenharia

### 10. Ata e evidências · 0:50

**Mostre** no slide como uma decisão se relaciona com a transcrição. Reserve a abertura do PDF para a demonstração.

“A síntese organiza assuntos, decisões e encaminhamentos. Para conferir uma decisão, procure o trecho e o intervalo de tempo que a sustentam. O sistema verifica as referências à transcrição e pode omitir itens que falhem nessa validação. Também indica lacunas, baixa confiança e uso de canal único quando detectados. A etapa acústica já consolidada fica no banco, o que permite reaproveitá-la se for preciso repetir a geração da ata.”

### 11. Engenharia de software no projeto · 0:55

**Mostre** os artefatos efetivamente usados e explique a sigla DEARS como o documento de requisitos e arquitetura do projeto.

“Os requisitos e critérios começaram a ser organizados no DEARS. O projeto ganhou fichas de trabalho, contratos de integração e verificações ligadas aos requisitos. O desenho mudou durante a implementação. Quando passamos de uma fonte por vez para a captação simultânea, atualizamos o contrato do áudio e o roteiro de validação. Um exemplo é o requisito de gerar e recuperar a ata. Ele aparece nos tickets TF-12 e TF-13, que cobrem fechamento, exportação e histórico. O TF-15 acompanha o aceite físico. A trilha permite localizar um requisito, a verificação correspondente e o que falta comprovar.”

### 12. Processo ideal de engenharia · 0:50

**Mostre** a proposta de formalização. Use o condicional ao descrever as etapas propostas.

“Numa execução ideal, começaríamos com o cenário, o risco e o critério de aceite escritos juntos. Em seguida, faríamos um fluxo mínimo com dois aparelhos, do ingresso até o PDF, antes de incorporar os modelos mais caros. Cada mudança passaria por revisão, teste de contrato e integração, com casos de queda e reenvio. Por fim, repetiríamos o aceite com os aparelhos físicos e arquivaríamos revisão, ambiente, dados, métricas e evidência, inclusive a situação do feedback.”

**Exemplo de critério** Após reconectar na mesma sessão, cada bloco reenviado aparece uma vez no banco. O relatório registra as lacunas quando o buffer é insuficiente.

<!-- pagebreak -->

## Slides 13 a 15 · Evidências e implantação

### 13. Testes realizados · 0:40

**Mostre** o que varia entre os quatro tipos de verificação.

“Os testes de unidade usam entradas controladas para relógios, sequência e lacunas. Na integração, exercitamos HTTPS, RabbitMQ e PostgreSQL reais até a publicação do PDF. As verificações de recuperação cobrem reentrega e renovação de credenciais com o volume do banco preservado. No ensaio acústico, usamos sinais sintéticos com os modelos reais para observar o comportamento com sobreposição.”

### 14. Resultados e limites da bancada · 0:55

**Mostre** os números e identifique o ensaio como amostra sintética da alpha.6, da mesma linha de captura multicanal.

“A amostra criou cinco canais sintéticos com ganhos e atrasos diferentes. O fluxo produziu dois rótulos de falante, quatro segmentos sobrepostos e uma ata. O WER cronológico, uma taxa de erro medida comparando o texto com a referência, ficou em 45,95% no multicanal e 24,32% no mono de referência. A métrica é sensível à ordem em que falas simultâneas aparecem. Nessa amostra, o erro medido foi maior no multicanal. A evidência confirma a execução do fluxo completo em bancada e ainda resta medir a qualidade em sala física.”

**Se perguntarem** WER conta substituições, omissões e inserções de palavras. A ficha multicanal documenta também cpWER, tcpWER e DER, com seus recortes e condições.

### 15. Implantação da Beta · 0:40

**Passagem** Pessoa 4 assume e deixa os dois aparelhos preparados.

“O APK e os instaladores são da Beta 1.0.1. Os computadores recebem os serviços e o vínculo gerado no Processamento. Na preparação inicial, baixamos dependências, imagens e modelos. Para operar, os celulares e os serviços usam a mesma LAN. A geração pode levar minutos, principalmente em CPU. Vamos mostrar a captura ao vivo e consultar uma ata de bancada já publicada enquanto o processamento desta sessão segue.”

<!-- pagebreak -->

## Slides 16 e 17 · Demonstração e fechamento

### 16. Demonstração do fluxo · 2:40

**0:00 a 0:30 · Criar e conectar.** No aparelho responsável, mostre **Criar** e o código de sala. No segundo, use **Conectar**. Se a sala já estiver aberta para reduzir espera, mostre como os dois aparelhos ficaram vinculados. “Este celular controla a reunião. O outro entrou como mais uma fonte de áudio.”

**0:30 a 1:10 · Iniciar, pausar e retomar.** Mostre os indicadores de captação nos dois aparelhos. Pause para tornar a mudança de estado visível. Retome e use duas frases de teste com um pequeno trecho simultâneo. “Os dois celulares captam no período ativo. Na pausa, os canais param. Ao retomar, começa outro período.”

**1:10 a 1:35 · Mostrar recuperação.** Se o grupo já tiver ensaiado essa etapa, interrompa por alguns segundos o Wi-Fi do segundo celular durante a captura e reconecte. Mostre o estado observado. “O aparelho pode reenviar os blocos ainda em memória. Quando faltam blocos, a ata pode indicar uma lacuna.” Como alternativa, mostre o registro do TA14 em que o RabbitMQ, após reiniciar, reentregou uma mensagem persistente sem confirmação de consumo. [Resultado de bancada](testes-e-evidencias.md#verificação-dos-tf-13-e-tf-14)

**1:35 a 1:55 · Encerrar.** No criador, confirme o fim. Mostre o estado de finalização. “O sistema fecha o ingresso, recebe a cauda dos fluxos dentro da janela de dreno e dispara o processamento.”

**1:55 a 2:40 · Consultar a ata.** Abra o catálogo e um PDF já publicado. Aponte uma decisão ou encaminhamento e o trecho que o sustenta, com rótulo de falante, intervalo e eventual aviso. “Esta ata é de uma execução de bancada anterior. Aqui está a evidência textual que podemos consultar.” Se a ata da sessão ao vivo já estiver disponível, abra-a e identifique a origem de cada PDF.

### 17. Aceite físico e conclusão · 0:35

**Mostre** o que falta comprovar e volte à contribuição do projeto.

“O Tower AI reuniu sensores, mensageria, persistência e IA local em um fluxo verificável até a ata em PDF. O próximo aceite integrado usa dois PCs e quatro celulares, com a saída para internet desligada depois da preparação. Nele, precisamos registrar a captação simultânea, as lacunas, a recuperação e o tempo entre encerrar a reunião e publicar a ata.”

<!-- pagebreak -->

## Perguntas para o ensaio

**O que acontece se a internet cair?**

Depois da preparação, os componentes trabalham na LAN. Precisamos manter o Wi-Fi local funcionando, porque é por ele que chegam os blocos. O ensaio físico completo com a WAN desligada continua pendente.

**O que ocorre se a conexão de um celular cair?**

O fluxo pode seguir com os outros canais. Durante a reconexão, o APK pode reenviar os blocos que ainda mantém em memória. Um intervalo sem dados suficientes aparece como lacuna ou limitação do canal.

**Por que processar após encerrar?**

A reconstrução pode usar os blocos de toda a reunião e combinar observações de vários microfones. A contrapartida é o tempo de espera entre o encerramento e o PDF.

**Sem GPU ainda sai ata?**

Sim, com o canal disponível de melhor qualidade quando a separação estiver indisponível. O PDF avisa sobre o uso de canal único e pode indicar perda de fala sobreposta.

**O rótulo de falante é o nome da pessoa?**

O rótulo representa um agrupamento acústico, como SPEAKER_00. O certificado do celular identifica o aparelho para o transporte. A mesma pessoa pode ser captada por vários aparelhos.

**Onde a equipe verifica implantação e recuperação?**

O guia da Beta descreve a preparação, o vínculo e o catálogo. Há regressão da troca de credenciais com volume preservado no Windows e no pacote Ubuntu. O acervo descreve cenários de reentrega, persistência e aceite físico.

## Fontes e recompilação

- [Apresentação em PDF](apresentacao.pdf), [fonte Beamer](apresentacao.tex), [artigo técnico](artigo.pdf) e [guia rápido](guia-rapido-tower-ai.pdf).
- [Arquitetura v3](rede-sensores-v3.md), [contrato multicanal](transcricao-multicanal.md) e [guia da Beta](../release/README.md).
- [Protocolo de execução](protocolo-de-execucao.md), [testes e evidências](testes-e-evidencias.md) e [TF-15](tickets/TF-15-aceite-e-entrega.md).

<!-- O bloco abaixo é para manutenção do acervo. -->

Para recompilar os slides, execute a partir da raiz Git com o Tectonic instalado. A primeira compilação pode buscar pacotes LaTeX.

```powershell
$temaSlides = (Resolve-Path 'marco-4/docs/templates latex/template_slide').Path
tectonic -Z "search-path=$temaSlides" projeto-final/docs/apresentacao.tex
```

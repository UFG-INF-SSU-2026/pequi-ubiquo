# Processamento

Aplicação que roda no segundo computador da LAN. Concentrará serviço HTTPS de pareamento e ingresso, orquestrador, PostgreSQL, transcrição e síntese locais. A aplicação desse computador consulta o histórico, revisa e salva as versões da ata em PDF.

O orquestrador é a autoridade da sala e do token. Valida a origem autenticada, decide admissões e transições, persiste efeitos e publica os eventos de saída. Whisper, o classificador de intenções e o gerador de atas devolvem resultados para validação. O PDF deriva de segmentos finais reconciliados.

Trilha inicial [persistência](../docs/tickets/TF-02-postgresql.md), [ingresso](../docs/tickets/TF-05-ingresso-certificado.md), [orquestração](../docs/tickets/TF-06-controle-de-turno.md), [dreno e PDF](../docs/tickets/TF-12-dreno-e-ata.md).

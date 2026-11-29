# Mobile Android

APK nativo em Kotlin e Jetpack Compose. O módulo vai concentrar o perfil com Nome e Sobrenome, pareamento e ingresso HTTPS, chave privada no Android Keystore e conexão AMQPS/mTLS. Também abriga a captação AudioRecord em primeiro plano, os modos de captura, o seletor de fala e a visualização de estado e transcrição.

O APK age conforme o estado oficial e confirma atuação após o microfone estar pronto para o token vigente. No modo passivo, calcula RMS/VAD no aparelho e envia apenas os indicadores. Na ambiguidade, recebe candidatos em sua fila de controle somente se originou o pedido como titular.

Trilha inicial [perfil Android](../docs/tickets/TF-04-perfil-android.md), [ingresso integrado](../docs/tickets/TF-05-ingresso-certificado.md), [controles e microfone](../docs/tickets/TF-07-controles-android.md), [captura e transporte](../docs/tickets/TF-08-audio-duravel.md).

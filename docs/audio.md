# Áudio dos ambientes

Implementação da Versão Alfa 0.6 na ramificação `codex/teste-nova-implementacao`. Duas músicas, quatro efeitos de porta, dois sons de motor e uma buzina originais, compostos e sintetizados para o projeto, sem gravações ou serviços externos. Os dois sons ambientes foram removidos a pedido do autor.

| Ambiente | Música |
| --- | --- |
| Escritório | [Piano suave, acordes abertos e baixo discreto](../assets/audio/escritorio-musica.mp3) · 48 s · 80 BPM |
| Galpões | [Marimba, baixo pulsante e percussão leve](../assets/audio/galpao-musica.mp3) · 38,4 s · 100 BPM |

Cada ambiente mantém sua música em repetição contínua. Os dois galpões compartilham a música logística. As músicas usam uma paleta harmônica compatível em Dó maior / Lá menor. Reverb e caudas de notas foram renderizados circularmente, sem um final seguido por silêncio.

## Portas

| Porta | Abrir | Fechar |
| --- | --- | --- |
| Vidro deslizante | [Motor e guia suaves](../assets/audio/vidro-abrir.mp3) | [Deslizamento mais grave](../assets/audio/vidro-fechar.mp3) |
| Metálica de enrolar | [Roldanas e lâminas subindo](../assets/audio/metal-subir.mp3) | [Lâminas e roldanas descendo](../assets/audio/metal-descer.mp3) |

Os efeitos são controlados pelo movimento real da física. Começam quando a porta se move, param se o personagem ou a empilhadeira obstruir o fechamento e retomam quando o movimento é liberado. Também param em pausas de diálogo e ao concluir a abertura ou o fechamento. Inverter o comando troca o efeito para o sentido correto. Não há reprodução contínua de porta parada.

Entradas e saídas de 35 ms evitam estalos; retomar o mesmo sentido preserva a fase do mecanismo. O volume diminui com a distância e a posição estéreo acompanha a câmera. Os ruídos usam frequências arredondadas e impactos curtos, sem alarmes ou chiados agudos. Apenas um efeito fica ativo por porta, com liberação das fontes após parar.

## Motor da empilhadeira

- [Marcha lenta](../assets/audio/motor-marcha-lenta.mp3): começa no quadro em que termina a animação de entrar e o controle passa para direção. Permanece ligada com o carrinho parado.
- [Aceleração](../assets/audio/motor-aceleracao.mp3): só cria uma fonte quando há velocidade real. O volume cresce proporcionalmente até o máximo do sentido atual (10 unidades/s à frente e 5,2 em ré), com mudança gradual de rotação. Desacelerar reduz o volume; parar encerra a fonte de aceleração.
- No início da animação de sair, as fontes de marcha lenta e aceleração recebem comando de parada e são desconectadas. Uma saída de até 9 ms evita estalos; não ficam loops de motor executando com ganho zero.
- Silenciar também encerra as fontes de motor; reativar recria somente as necessárias ao estado atual. Aproximação e subida não tocam motor. Uma saída bloqueada mantém a marcha lenta, pois o auditor continua no veículo.
- Eventos da física controlam início, velocidade e encerramento, independentemente da taxa de desenho da interface. Colisões que param o veículo também encerram a aceleração.

### Buzina

Segure **C** para tocar a [buzina](../assets/audio/motor-buzina.mp3) enquanto dirige, parado ou em movimento. No celular/tablet, o mesmo botão C à esquerda de F assume essa função. Um único loop permanece ativo durante o pressionamento; soltar encerra a fonte, com suavização curta para evitar estalos. Sair, silenciar, cancelar o toque ou perder o foco também encerra a buzina. Fora do carrinho, C continua controlando a corrida. Aproximação, subida e desembarque não buzinarão.

## Reprodução

- O áudio começa no primeiro clique, toque ou uso do teclado dentro da fase, respeitando a ativação de áudio do navegador.
- Ao atravessar entre escritório e galpão, a mistura troca gradualmente durante 3,2 segundos. Uma pequena tolerância junto à porta evita trocas repetidas ao encostar na divisória. Voltar no meio da transição inverte a mistura a partir do volume atual.
- A música fica mais baixa durante conversas. O botão **♫** do topo silencia ou reativa músicas e efeitos, guardando a preferência neste navegador.
- O volume das duas músicas foi reduzido em 50% a pedido do autor: ganho musical de 0,24, ou 0,12 durante conversas. Volumes do motor e das portas mantidos.
- Ao ocultar a página, a reprodução pausa. Voltar ao menu encerra as fontes e o contexto de áudio.
- As fontes usam o relógio do Web Audio, independente do FPS e do modo Eco. Não há síntese de som por quadro do jogo.
- Os MP3 estéreo a 24 kHz somam aproximadamente 1,18 MB. A versão incorporada em `assets/audio/faixas.js` permite abrir `SCAI.html` diretamente e jogar offline. O mesmo pacote funciona por servidor estático.

## Arquivos e conferência

- `assets/audio.js`: reprodução, transição, volumes, preferência e liberação de recursos.
- `assets/audio/manifesto.json`: duração, tamanho, RMS, pico e SHA-256 das nove faixas.
- `tools/gerar_audio.py`: composição, síntese, MP3 e pacote incorporado reproduzíveis; requer NumPy, SciPy e FFmpeg.
- `python tools/gerar_audio.py --doors-only`: gera os efeitos e atualiza o pacote sem modificar as músicas existentes.
- `python tools/gerar_audio.py --motor-only`: gera apenas os dois sons de motor, preservando músicas e efeitos de portas.
- `python tools/gerar_audio.py --horn-only`: gera apenas a buzina, preservando os outros sons.

Validação executada:

```text
node --test tests/audio.test.cjs
node --test tests/audio-portas.test.cjs
python tests/audio-arquivos.py
python tests/audio-runtime.py
python tests/audio-portas-runtime.py
python tests/audio-motor-runtime.py
python tests/audio-buzina-runtime.py
```

Os testes conferem faixas incorporadas idênticas aos MP3, duração exata, ausência de clipping e silêncio nas junções, carregamento único, loop, inversão da transição, tolerância na porta, redução de volume durante conversa, preferência de silêncio e encerramento ao sair. Conferência com áudio nativo no Edge em computador/celular/tablet emulados, por arquivo e HTTP, sem erros JavaScript. A conferência de repetição no navegador acelera temporariamente as fontes para atravessar todos os loops; no jogo elas tocam na velocidade original.

Os testes específicos das portas isolam a saída de efeitos para conferir som presente durante movimento e silêncio após obstrução ou conclusão. Cobrem abertura, fechamento, retomada, inversão, muting e descarte em computador/celular emulados. Os testes da física também verificam empilhadeira obstruindo a porta metálica.

Os testes de motor conferem o início no fim do embarque, volume proporcional à velocidade, máximo em frente e ré, ausência de loop de aceleração parado, encerramento no início da saída, muting e novo embarque. A saída de efeitos é isolada das músicas para medir sinal e silêncio no áudio nativo do Edge em computador/celular emulados; contadores e referências verificam que as fontes são efetivamente paradas e liberadas.

A buzina foi conferida por teclado e toque, inclusive segurando movimento e C juntos: loop prolongado, identidade da fonte sem reinícios, soltura imediata, perda de foco, saída e preservação da corrida a pé.

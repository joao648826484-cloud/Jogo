# Meteoro na Terra (Blender)

Vídeo de 7 segundos (960x540, 24 fps, com som) de um meteoro caindo na Terra, renderizado no Blender 4.2 e montado com ffmpeg.

- `meteoro_terra.mp4` — vídeo final (H.264 + AAC)
- `cena_meteoro.py` — script da cena no Blender: Terra procedural (oceanos, continentes, nuvens, calotas polares, atmostera), campo de estrelas, meteoro com cauda de plasma, impacto com flash, bola de fogo, fumaça e tremor de câmera
- `audio_meteoro.py` — síntese do áudio (whoosh do meteoro, crepitar de fogo, boom do impacto com ecoes), gerado com numpy

## Regerar

```bash
# 1. frames (requer Blender 4.2 e OpenGL; usa EEVEE)
blender -b --python cena_meteoro.py

# 2. audio (requer numpy)
python3 audio_meteoro.py

# 3. montage
ffmpeg -framerate 24 -i frames/f_%04d.png -i audio_meteoro.wav \
  -vf "fade=t=in:st=0:d=0.3,fade=t=out:st=6.1:d=0.9,format=yuv420p" \
  -c:v libx264 -crf 20 -c:a aac -b:a 192k -shortest -movflags +faststart meteoro_terra.mp4
```

O impacto acontece no frame 120 (t = 4.96 s), sincronizado com o boom no áudio.

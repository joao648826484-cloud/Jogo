# Meteoro na Terra (Blender)

Dois videos de 7 segundos (960x540, 24 fps, com som) renderizados no Blender 4.2 e montados com ffmpeg.

- `meteoro_terra.mp4` — meteoro caindo na Terra vista do espaco
- `meteoro_rua.mp4` — meteoro caindo em uma rua da cidade a noite (predios com janelas acesas, postes de luz, carros) e impactando no asfalto
- `cena_meteoro.py` — script da cena do espaco no Blender
- `cena_rua.py` — script da cena da rua no Blender
- `audio_meteoro.py` — sintese do audio (whoosh, fogo, boom do impacto com ecoes), gerado com numpy; usado nos dois videos

## Regerar

```bash
# 1. frames (requer Blender 4.2 e OpenGL; usa EEVEE)
blender -b --python cena_meteoro.py   # ou cena_rua.py

# 2. audio (requer numpy)
python3 audio_meteoro.py

# 3. montage
ffmpeg -framerate 24 -i frames/f_%04d.png -i audio_meteoro.wav \
  -vf "fade=t=in:st=0:d=0.3,fade=t=out:st=6.1:d=0.9,format=yuv420p" \
  -c:v libx264 -crf 20 -c:a aac -b:a 192k -shortest -movflags +faststart saida.mp4
```

O impacto acontece no frame 120 (t = 4.96 s), sincronizado com o boom no audio.

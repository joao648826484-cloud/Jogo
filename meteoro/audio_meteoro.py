import numpy as np
import wave

SR = 44100
DUR = 7.0
N = int(SR * DUR)
t = np.arange(N) / SR
T_IMPACT = 119.0 / 24.0  # frame 120 a 24fps

rng = np.random.default_rng(7)


def env_adsr(n, attack, decay, sustain_level=0.0):
    e = np.ones(n)
    a = int(attack * SR)
    d = int(decay * SR)
    e[:a] = np.linspace(0, 1, a)
    e[a:a + d] = np.linspace(1, sustain_level, d)
    e[a + d:] = sustain_level
    return e


def lowpass(x, cutoff):
    # filtro one-pole
    alpha = 1 - np.exp(-2 * np.pi * cutoff / SR)
    y = np.zeros_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += alpha * (x[i] - acc)
        y[i] = acc
    return y


def lowpass_fft(x, cutoff, order=2):
    X = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1 / SR)
    H = 1.0 / np.sqrt(1 + (freqs / cutoff) ** (2 * order))
    return np.fft.irfft(X * H, len(x))


def bandpass_fft(x, lo, hi, order=2):
    X = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1 / SR)
    H = 1.0 / np.sqrt(1 + (freqs / hi) ** (2 * order))
    H *= 1.0 / np.sqrt(1 + (lo / np.maximum(freqs, 1e-6)) ** (2 * order))
    return np.fft.irfft(X * H, len(x))


def sweep_band_noise(dur, f_start, f_end, seed=1):
    # ruido com banda que varre de f_start para f_end (STFT-like por blocos)
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    x = r.standard_normal(n)
    blocks = 64
    out = np.zeros(n)
    blk = n // blocks
    window = np.hanning(blk * 2)
    for b in range(blocks):
        frac = b / max(1, blocks - 1)
        fc = f_start * (f_end / f_start) ** frac
        bw = fc * 0.9
        lo, hi = max(30, fc - bw / 2), fc + bw / 2
        seg = x[b * blk:(b + 1) * blk]
        if len(seg) < 64:
            continue
        y = bandpass_fft(seg, lo, hi)
        out[b * blk:(b + 1) * blk] += y
    return out


L = np.zeros(N)
R = np.zeros(N)

# ---------- 1. whoosh do meteoro (1.0s -> impacto) ----------
whoosh_start = 1.0
wn = int((T_IMPACT - whoosh_start) * SR)
noise = sweep_band_noise(T_IMPACT - whoosh_start, 1900, 240, seed=3)
u = np.linspace(0, 1, wn)
amp = 0.03 + 0.42 * u ** 2.2
whoosh = noise * amp
# estereofonia: Meteoro vem da direita -> mais intenso no canal direito no inicio
pan = np.linspace(0.85, 0.5, wn)
L[ int(whoosh_start*SR): int(whoosh_start*SR)+wn ] += whoosh * (1 - pan * 0.6)
R[ int(whoosh_start*SR): int(whoosh_start*SR)+wn ] += whoosh * (0.6 + pan * 0.6)

# ---------- 2. fogo crepitando (cresce ate o impacto) ----------
fn = int((T_IMPACT - 1.8) * SR)
crackle = rng.standard_normal(fn)
# modulacao irregular: picos aleatorios
mod = np.abs(rng.standard_normal(fn))
mod = lowpass_fft(mod, 28)
mod = mod / (np.max(mod) + 1e-9)
crackle = bandpass_fft(crackle, 900, 6500) * (0.25 + 0.75 * mod)
u = np.linspace(0, 1, fn)
crackle *= 0.02 + 0.16 * u ** 2
L[int(1.8*SR):int(1.8*SR)+fn] += crackle * 0.9
R[int(1.8*SR):int(1.8*SR)+fn] += crackle * 1.0

# ---------- 3. rumble baixo crescente ----------
rn = int((T_IMPACT - 0.5) * SR)
rumble = lowpass_fft(rng.standard_normal(rn), 90, order=3)
u = np.linspace(0, 1, rn)
rumble *= 0.02 + 0.30 * u ** 3
rumble /= np.max(np.abs(rumble)) + 1e-9
rumble *= 0.35
L[int(0.5*SR):int(0.5*SR)+rn] += rumble
R[int(0.5*SR):int(0.5*SR)+rn] += rumble

# ---------- 4. impacto ----------
i0 = int(T_IMPACT * SR)

# crack inicial (transiente)
cn = int(0.09 * SR)
crack = rng.standard_normal(cn) * np.exp(-np.linspace(0, 8, cn))
crack = bandpass_fft(crack, 700, 9000)
crack *= 0.85 / (np.max(np.abs(crack)) + 1e-9)
L[i0:i0+cn] += crack
R[i0:i0+cn] += crack

# boom: sine sweep 95 -> 30 Hz com decay
bn = int(2.6 * SR)
tb = np.arange(bn) / SR
freq = 95 * (30 / 95) ** (tb / 1.1)
freq = np.clip(freq, 28, 100)
phase = 2 * np.pi * np.cumsum(freq) / SR
boom = np.sin(phase) * np.exp(-tb * 1.6)
boom *= 0.95 / (np.max(np.abs(boom)) + 1e-9)
end = min(N, i0 + bn)
L[i0:end] += boom[:end-i0]
R[i0:end] += boom[:end-i0]

# ruido grave do impacto
nn = int(2.2 * SR)
tn = np.arange(nn) / SR
nbo = lowpass_fft(rng.standard_normal(nn), 170, order=3)
nbo *= np.exp(-tn * 1.9)
nbo *= 0.75 / (np.max(np.abs(nbo)) + 1e-9)
end = min(N, i0 + nn)
L[i0:end] += nbo[:end-i0]
R[i0:end] += nbo[:end-i0]

# ecoes (sensacao de onda de choque no espaco/atmosfera)
for delay, gain in [(0.34, 0.38), (0.79, 0.20), (1.25, 0.10)]:
    d = int(delay * SR)
    src_end = min(N - d, i0 + bn)
    if src_end > i0:
        L[i0+d:src_end+d] += boom[:src_end-i0] * gain
        R[i0+d:src_end+d] += boom[:src_end-i0] * gain * 0.92

# ---------- 5. cauda pos-impacto: fumaca/rumble decrescente ----------
tn2 = int(1.6 * SR)
tail = lowpass_fft(rng.standard_normal(tn2), 120, order=2)
tt = np.arange(tn2) / SR
tail *= np.exp(-tt * 1.4) * 0.22
start = i0 + int(0.4 * SR)
end = min(N, start + tn2)
L[start:end] += tail[:end-start]
R[start:end] += tail[:end-start]

# ---------- master: fade in/out, normalizacao ----------
fade_in = int(0.25 * SR)
L[:fade_in] *= np.linspace(0, 1, fade_in)
R[:fade_in] *= np.linspace(0, 1, fade_in)
fade_out = int(0.9 * SR)
L[-fade_out:] *= np.linspace(1, 0, fade_out)
R[-fade_out:] *= np.linspace(1, 0, fade_out)

peak = max(np.max(np.abs(L)), np.max(np.abs(R)))
L = L / peak * 0.94
R = R / peak * 0.94

stereo = np.stack([L, R], axis=1)
pcm = (stereo * 32767).astype(np.int16)
with wave.open('/workspace/meteor/audio_meteoro.wav', 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("AUDIO_OK", DUR, "s, impacto em", round(T_IMPACT, 3), "s, peak", round(float(peak), 3))

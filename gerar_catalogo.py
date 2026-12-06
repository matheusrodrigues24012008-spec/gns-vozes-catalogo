#!/usr/bin/env python3
"""
GNS Mesa RPG — gerador do catálogo de 2.200 vozes (gns-vozes-catalogo).
Rode no seu PC ou no Google Colab (célula !python). Requer internet.

    pip install edge-tts kokoro soundfile numpy imageio-ffmpeg datasets
    python gerar_catalogo.py

Saída: ./mp3/<categoria>/<id>.mp3 + ./catalogo.json
Depois suba: git add . && git commit -m "catalogo 2200 vozes" && git push

Fontes 100% gratuitas, sem API key:
  Edge-TTS (endpoint público Microsoft) + Kokoro-82M (aberto) +
  VCTK (110 locutores) + LibriTTS-R (amostras reais).
Falhas por clipe são puladas com aviso; no fim imprime o total real.
"""
import asyncio, json, os, subprocess, sys

TOTAL_POR_CATEGORIA = {
    "anime": 800,    # Anime & Vocaloid
    "jogos": 600,    # Jogos & Fantasia RPG
    "realista": 500, # Séries, Filmes & Realista
    "viloes": 300,   # Vilões, Sci-Fi & Desenhos
}

FRASES = {
    "anime": ["O poder da amizade supera qualquer escuridão!",
              "Não vou desistir! Minha jornada está só começando!",
              "Sinta a energia fluindo pela minha espada!",
              "Prometo proteger todos que amo, custe o que custar!"],
    "jogos": ["Missão aceita. Reúna seu grupo na entrada da masmorra.",
              "Você encontrou uma poção rara! HP restaurado.",
              "O chefe final despertou. Preparem suas armas!",
              "Nível completo! Escolha sua recompensa, herói."],
    "realista": ["Boa noite. O resumo de hoje já está disponível.",
                 "O trânsito na avenida está fluindo bem agora.",
                 "Sua encomenda chegou à central de distribuição.",
                 "Lembrete: consulta marcada para amanhã de manhã."],
    "viloes": ["Este mundo vai ruir diante do meu poder sombrio.",
               "Vocês ousam desafiar o senhor do abismo?",
               "A escuridão consome tudo. Não há escapatória.",
               "Ajoelhem-se. A nova era começa agora!"],
}

NOMES = {
    "anime": ["Herói Shonen", "Guerreira Mística", "Idol Estelar", "Ninja Veloz",
              "Maga Arcana", "Piloto Mecha", "Espadachim", "Guardiã Kawaii"],
    "jogos": ["Paladino", "Arqueira Élfica", "Necromante", "Bárbaro",
              "Bardo", "Assassino", "Clériga", "Mago de Batalha"],
    "realista": ["Narrador Neutro", "Repórter", "Atendente", "Professor",
                 "Motorista", "Médica", "Vendedor", "Guia Turístico"],
    "viloes": ["Lorde Sombrio", "Bruxa", "Ciborgue", "Demônio",
               "Tirano", "Espectro", "Cientista Louco", "Rainha Má"],
}

PITCHS = ["-10Hz", "-5Hz", "+0Hz", "+5Hz", "+10Hz"]
RATES = ["-10%", "+0%", "+10%"]


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def wav_para_mp3(wav, mp3):
    subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", wav,
                    "-ac", "1", "-ar", "22050", "-b:a", "48k", mp3],
                   check=True)


def cortar_wav_6s(wav):
    import soundfile as sf
    data, sr = sf.read(wav)
    limite = int(sr * 6)
    if len(data) > limite:
        sf.write(wav, data[:limite], sr)


async def gerar_edge(saida_mp3, voz, texto, pitch, rate):
    import edge_tts
    com = edge_tts.Communicate(texto, voz, pitch=pitch, rate=rate)
    tmp = saida_mp3 + ".edge.mp3"
    await com.save(tmp)
    subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", tmp,
                    "-ac", "1", "-ar", "22050", "-b:a", "48k",
                    "-t", "6", saida_mp3], check=True)
    try:
        os.remove(tmp)
    except OSError:
        pass


def gerar_kokoro(saida_mp3, voz_id, texto):
    from kokoro import KPipeline
    import soundfile as sf
    pipe = KPipeline(lang_code="a")
    tmp = saida_mp3 + ".kok.wav"
    for _, _, audio in pipe(texto, voice=voz_id):
        sf.write(tmp, audio.numpy(), 24000)
        break
    cortar_wav_6s(tmp)
    wav_para_mp3(tmp, saida_mp3)
    os.remove(tmp)


def baixar_vctk(dest_dir, max_clipes):
    """VCTK via Hugging Face (microfone, 110 locutores)."""
    from datasets import load_dataset
    ds = load_dataset("CSTR-Edinburgh/vctk", split="test",
                      streaming=True)
    import soundfile as sf
    feitos = []
    for i, ex in enumerate(ds):
        if len(feitos) >= max_clipes:
            break
        if i % 7:
            continue  # espalha locutores
        wav = os.path.join(dest_dir, "tmp_vctk.wav")
        sf.write(wav, ex["audio"]["array"], ex["audio"]["sampling_rate"])
        cortar_wav_6s(wav)
        feitos.append(wav)
    return feitos


def baixar_libritts(dest_dir, max_clipes):
    from datasets import load_dataset
    ds = load_dataset("mythicinfinity/libritts_r", "clean",
                      split="test", streaming=True)
    import soundfile as sf
    feitos = []
    for i, ex in enumerate(ds):
        if len(feitos) >= max_clipes:
            break
        if i % 11:
            continue
        wav = os.path.join(dest_dir, "tmp_libri.wav")
        sf.write(wav, ex["audio"]["array"], ex["audio"]["sampling_rate"])
        cortar_wav_6s(wav)
        feitos.append(wav)
    return feitos


async def main():
    os.makedirs("mp3", exist_ok=True)
    catalogo = []
    for cat, total in TOTAL_POR_CATEGORIA.items():
        os.makedirs(f"mp3/{cat}", exist_ok=True)

    # --- ANIME 800: edge ja-JP/en + kokoro japonesas ---
    import edge_tts
    todas = await edge_tts.list_voices()
    ja = [v["Name"] for v in todas if v["Locale"].startswith("ja")]
    en = [v["Name"] for v in todas if v["Locale"].startswith("en-US")]
    pt = [v["Name"] for v in todas if v["Locale"].startswith("pt-BR")]
    kokoro_jp = ["jf_alpha", "jf_gongitsune", "jf_nezumi",
                 "jf_tebukuro", "jm_ebony", "jm_kumo"]
    n = 0
    combo = [(v, p, r) for v in (ja + pt[:4]) for p in PITCHS
             for r in RATES]
    i = 0
    while n < 600 and combo:
        voz, p, r = combo[i % len(combo)]
        i += 1
        cid = f"anime_{n+1:03d}"
        mp3 = f"mp3/anime/{cid}.mp3"
        try:
            await gerar_edge(mp3, voz,
                             FRASES["anime"][n % len(FRASES["anime"])],
                             p, r)
            catalogo.append({"id": cid, "nome":
                             f"{NOMES['anime'][n % 8]} {n+1:03d}",
                             "categoria": "anime", "arquivo": mp3,
                             "fonte": f"edge:{voz} {p} {r}"})
            n += 1
        except Exception as e:
            print("pula", cid, str(e)[:100], file=sys.stderr)
    for k, voz_id in enumerate(kokoro_jp):
        for v in range(34):
            if n >= 800:
                break
            cid = f"anime_{n+1:03d}"
            mp3 = f"mp3/anime/{cid}.mp3"
            try:
                gerar_kokoro(mp3, voz_id,
                             FRASES["anime"][(n + k) % 4])
                catalogo.append({"id": cid, "nome":
                                 f"{NOMES['anime'][n % 8]} {n+1:03d}",
                                 "categoria": "anime",
                                 "arquivo": mp3,
                                 "fonte": f"kokoro:{voz_id}"})
                n += 1
            except Exception as e:
                print("pula", cid, str(e)[:100], file=sys.stderr)
    print("anime:", n)

    # --- JOGOS 600: edge en-US/pt-BR variando pitch/rate ---
    n = 0
    bases = (en[:24] + pt) or en
    i = 0
    while n < 600:
        voz = bases[i % len(bases)]
        p = PITCHS[(i // len(bases)) % len(PITCHS)]
        r = RATES[(i // (len(bases) * len(PITCHS))) % len(RATES)]
        i += 1
        cid = f"jogos_{n+1:03d}"
        mp3 = f"mp3/jogos/{cid}.mp3"
        try:
            await gerar_edge(mp3, voz,
                             FRASES["jogos"][n % len(FRASES["jogos"])],
                             p, r)
            catalogo.append({"id": cid, "nome":
                             f"{NOMES['jogos'][n % 8]} {n+1:03d}",
                             "categoria": "jogos", "arquivo": mp3,
                             "fonte": f"edge:{voz} {p} {r}"})
            n += 1
        except Exception as e:
            print("pula", cid, str(e)[:100], file=sys.stderr)
        if i > 4000:
            break
    print("jogos:", n)

    # --- REALISTA 500: VCTK (220) + LibriTTS-R (280) ---
    n = 0
    try:
        for wav in baixar_vctk("mp3/realista", 220):
            n += 1
            cid = f"realista_{n:03d}"
            mp3 = f"mp3/realista/{cid}.mp3"
            wav_para_mp3(wav, mp3)
            os.remove(wav)
            catalogo.append({"id": cid, "nome": f"Voz Real {n:03d}",
                             "categoria": "realista", "arquivo": mp3,
                             "fonte": "vctk"})
    except Exception as e:
        print("vctk falhou:", str(e)[:200], file=sys.stderr)
    try:
        for wav in baixar_libritts("mp3/realista", 500 - n):
            n += 1
            cid = f"realista_{n:03d}"
            mp3 = f"mp3/realista/{cid}.mp3"
            wav_para_mp3(wav, mp3)
            os.remove(wav)
            catalogo.append({"id": cid, "nome": f"Voz Real {n:03d}",
                             "categoria": "realista",
                             "arquivo": mp3, "fonte": "libritts-r"})
    except Exception as e:
        print("libritts falhou:", str(e)[:200], file=sys.stderr)
    print("realista:", n)

    # --- VILÕES 300: edge graves + kokoro escuras ---
    n = 0
    graves = [v for v in (en + pt) if "Guy" in v or "Antonio" in v
              or "Davis" in v or "Thal" in v] or (en[:8] + pt[:2])
    i = 0
    kokoro_dark = ["af_heart", "am_adam", "am_michael", "af_bella"]
    while n < 220:
        voz = graves[i % len(graves)]
        p = "-15Hz" if (i % 2 == 0) else "-10Hz"
        i += 1
        cid = f"viloes_{n+1:03d}"
        mp3 = f"mp3/viloes/{cid}.mp3"
        try:
            await gerar_edge(mp3, voz,
                             FRASES["viloes"][n % len(FRASES["viloes"])],
                             p, "+0%")
            catalogo.append({"id": cid, "nome":
                             f"{NOMES['viloes'][n % 8]} {n+1:03d}",
                             "categoria": "viloes", "arquivo": mp3,
                             "fonte": f"edge:{voz} {p}"})
            n += 1
        except Exception as e:
            print("pula", cid, str(e)[:100], file=sys.stderr)
        if i > 2000:
            break
    for k, voz_id in enumerate(kokoro_dark):
        for v in range(20):
            if n >= 300:
                break
            cid = f"viloes_{n+1:03d}"
            mp3 = f"mp3/viloes/{cid}.mp3"
            try:
                gerar_kokoro(mp3, voz_id,
                             FRASES["viloes"][(n + k) % 4])
                catalogo.append({"id": cid, "nome":
                                 f"{NOMES['viloes'][n % 8]} {n+1:03d}",
                                 "categoria": "viloes",
                                 "arquivo": mp3,
                                 "fonte": f"kokoro:{voz_id}"})
                n += 1
            except Exception as e:
                print("pula", cid, str(e)[:100], file=sys.stderr)
    print("viloes:", n)

    with open("catalogo.json", "w", encoding="utf-8") as f:
        json.dump({"categorias": ["anime", "jogos", "realista",
                                  "viloes"],
                   "total": len(catalogo), "vozes": catalogo},
                  f, ensure_ascii=False, indent=1)
    print("TOTAL:", len(catalogo))
    print("Pronto! Suba com: git add . && "
          "git commit -m \"catalogo vozes\" && git push")


if __name__ == "__main__":
    asyncio.run(main())

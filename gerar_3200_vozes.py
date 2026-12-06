import os, re, json, shutil, asyncio
from huggingface_hub import HfApi, hf_hub_download
import soundfile as sf
import librosa
import edge_tts

api = HfApi()

METAS_REAIS = {
    "anime": 1200,
    "jogos": 700,
    "realista": 600,
    "viloes": 500
}

ANIMES_PRIORITARIOS = [
    "One Piece", "Naruto", "Naruto Shippuden", "Boruto",
    "Dragon Ball", "Dragon Ball Z", "Dragon Ball Super",
    "Bleach", "Detective Conan", "Inuyasha", "Sailor Moon",
    "Saint Seiya", "Cavaleiros do Zodiaco", "Yu-Gi-Oh",
    "Rurouni Kenshin", "Samurai X", "Neon Genesis Evangelion",
    "Cowboy Bebop", "Lupin III", "Astro Boy",
    "Pokemon trainer", "Ash Ketchum", "Digimon",
    "Yu Yu Hakusho", "Fullmetal Alchemist", "Hunter x Hunter",
    "Death Note", "Attack on Titan", "Shingeki no Kyojin",
    "Tokyo Ghoul", "Demon Slayer", "Kimetsu no Yaiba",
    "Jujutsu Kaisen", "Chainsaw Man", "My Hero Academia", "Boku no Hero",
    "Black Clover", "Fairy Tail", "Code Geass", "Steins Gate",
    "Elfen Lied", "Mirai Nikki", "Future Diary", "Gantz",
    "Devilman Crybaby", "Vinland Saga", "One Punch Man",
    "Mob Psycho 100", "JoJo Bizarre Adventure", "Berserk",
    "Sword Art Online", "Re Zero", "KonoSuba", "Overlord",
    "Tensei Shitara Slime", "That Time I Got Reincarnated as a Slime",
    "Mushoku Tensei", "Made in Abyss", "Gurren Lagann",
    "Frieren", "Dr Stone", "Spy x Family", "Haikyuu",
    "Kaguya-sama Love is War", "Your Lie in April", "Shigatsu wa Kimi no Uso",
    "Toradora", "Anohana", "Clannad", "Saiki K",
    "Ouran High School Host Club", "Spirited Away", "Howl Moving Castle",
    "Princess Mononoke", "Kiki Delivery Service", "Blue Lock",
    "Solo Leveling", "Fire Force", "Kaiju No 8", "Dandadan", "Your Name",
    "Nanatsu no Taizai", "Seven Deadly Sins", "Tokyo Revengers",
    "Akame ga Kill", "Soul Eater", "Fate stay night", "Violet Evergarden",
    "No Game No Life", "Darling in the FranXX", "Hellsing",
    "Parasyte", "Psycho-Pass", "Kill la Kill", "Bungo Stray Dogs",
    "Oshi no Ko", "Vocaloid", "Hatsune Miku", "Kagamine Rin", "Megurine Luka"
]

BUSCAS = {
    "anime": [f"{a} voice" for a in ANIMES_PRIORITARIOS] + [
        "anime character voice", "rvc anime voice", "japanese anime voice dataset"
    ],
    "jogos": [
        "genshin impact voice", "honkai star rail voice", "zenless zone zero voice",
        "league of legends voice", "valorant voice", "overwatch voice",
        "resident evil voice", "god of war voice", "final fantasy voice",
        "persona voice", "sonic voice", "mario voice", "zelda voice",
        "game character voice", "rvc game voice"
    ],
    "realista": [
        "movie character voice", "tv series voice", "marvel voice",
        "star wars voice", "harry potter voice", "stranger things voice",
        "breaking bad voice", "the witcher voice", "actor voice dataset",
        "english character voice", "dubbing voice dataset"
    ],
    "viloes": [
        "villain voice", "anime villain voice", "boss voice",
        "antagonist voice", "demon voice dataset", "monster character voice",
        "dark lord voice", "evil character voice"
    ]
}

for pasta in ["anime", "jogos", "realista", "viloes", "npcs"]:
    shutil.rmtree(f"mp3/{pasta}", ignore_errors=True)
    os.makedirs(f"mp3/{pasta}", exist_ok=True)

catalogo = {k: [] for k in ["anime", "jogos", "realista", "viloes", "npcs"]}
nomes_usados = set()
repos_vistos = set()

def limpar_nome(raw):
    nome = re.sub(r'\.[a-zA-Z0-9]+$', '', raw)
    nome = re.sub(r'[_\-\.]+', ' ', nome)
    nome = re.sub(r'\b(wav|mp3|ogg|flac|train|test|audio|sample|clip|v1|v2|rvc|dataset|voice|\d+)\b', '', nome, flags=re.I)
    nome = re.sub(r'\s+', ' ', nome).strip().title()
    return nome

PALAVRAS_IGNORADAS = {
    "data", "audio", "audios", "wavs", "mp3", "dataset", "train",
    "test", "files", "samples", "raw", "output", "out", "tmp", "val", "valid",
    "pikachu", "charizard", "bulbasaur", "squirtle", "charmander", "eevee",
    "mewtwo", "mew", "jigglypuff", "snorlax", "gengar", "lucario", "greninja",
    "psyduck", "meowth", "togepi", "piplup", "oshawott", "snivy", "tepig",
    "chespin", "fennekin", "froakie", "rowlet", "litten", "popplio",
    "grookey", "scorbunny", "sobble", "sprigatito", "fuecoco", "quaxly",
    "rayquaza", "lugia", "ho oh", "arceus", "gardevoir", "blaziken", "sceptile",
    "swampert", "infernape", "empoleon", "torterra", "garchomp", "zoroark"
}

for categoria, meta in METAS_REAIS.items():
    print(f"\n=== Buscando {meta} vozes reais para: {categoria.upper()} ===", flush=True)
    for termo in BUSCAS[categoria]:
        if len(catalogo[categoria]) >= meta:
            break
        try:
            datasets = list(api.list_datasets(search=termo, limit=15))
        except Exception:
            continue

        for ds in datasets:
            if len(catalogo[categoria]) >= meta:
                break
            if ds.id in repos_vistos:
                continue
            repos_vistos.add(ds.id)

            try:
                arquivos = api.list_repo_files(ds.id, repo_type="dataset")
                audios = [f for f in arquivos if f.lower().endswith((".wav", ".mp3", ".ogg", ".flac"))]
                if not audios:
                    continue

                por_personagem = {}
                for af in audios:
                    partes = af.split("/")
                    candidato = partes[-2] if len(partes) > 1 else partes[-1]
                    nome_limpo = limpar_nome(candidato)
                    if len(nome_limpo) >= 3 and nome_limpo.lower() not in PALAVRAS_IGNORADAS:
                        if nome_limpo not in por_personagem:
                            por_personagem[nome_limpo] = af

                for nome_personagem, caminho_repo in list(por_personagem.items())[:35]:
                    if len(catalogo[categoria]) >= meta:
                        break
                    chave = nome_personagem.lower()
                    if chave in nomes_usados:
                        continue

                    try:
                        local = hf_hub_download(ds.id, caminho_repo, repo_type="dataset")
                        y, sr = librosa.load(local, sr=22050, duration=6.0)
                        if len(y) < sr * 1.2:
                            continue

                        idx = len(catalogo[categoria]) + 1
                        file_id = f"{categoria}_{idx:04d}"
                        out_path = f"mp3/{categoria}/{file_id}.mp3"
                        sf.write(out_path, y, sr)

                        nomes_usados.add(chave)
                        catalogo[categoria].append({
                            "id": file_id,
                            "nome": nome_personagem,
                            "arquivo": out_path,
                            "fonte": ds.id
                        })
                        print(f"[{categoria} {idx}/{meta}] {nome_personagem} ({ds.id})", flush=True)
                    except Exception:
                        continue
            except Exception:
                continue

async def gerar_npcs():
    print("\n=== Gerando 200 vozes exclusivas para NPCs do Narrador ===", flush=True)
    papeis = [
        ("Narrador Épico", "pt-BR-AntonioNeural", "-4Hz", "-5%", "As sombras avançam sobre o reino enquanto o destino dos heróis é selado."),
        ("Narrador Sombrio", "pt-BR-FabioNeural", "-10Hz", "-10%", "Ninguém que entrou naquela masmorra voltou para contar o que viu."),
        ("Narradora Mística", "pt-BR-FranciscaNeural", "-2Hz", "-5%", "As estrelas antigas revelam um caminho oculto para quem ousa buscar."),
        ("Taverneiro Risonho", "pt-BR-AntonioNeural", "+4Hz", "+8%", "Seja bem-vindo! Puxe uma cadeira e peça uma caneca antes que esfrie."),
        ("Taverneira Acolhedora", "pt-BR-ThalitaNeural", "+3Hz", "+5%", "Temos ensopado quente e quartos livres no andar de cima, viajante."),
        ("Guarda da Cidade", "pt-BR-DonatoNeural", "-5Hz", "+0%", "Alto lá! Identifique-se e diga o que veio fazer dentro das muralhas."),
        ("Capitão da Guarda", "pt-BR-NicolauNeural", "-8Hz", "+2%", "Mantenham formação! Nenhuma criatura passará por este portão hoje."),
        ("Mercador Ambulante", "pt-BR-HumbertoNeural", "+6Hz", "+10%", "Relíquias raras, poções e mapas secretos pelo melhor preço da estrada!"),
        ("Mercadora Astuta", "pt-BR-BrendaNeural", "+5Hz", "+6%", "Tudo tem um preço por aqui, mas podemos fazer um acordo justo."),
        ("Ancião Sábio", "pt-BR-ValerioNeural", "-12Hz", "-15%", "Ouça bem minhas palavras, jovem... nem toda espada vence uma guerra."),
        ("Sacerdotisa do Templo", "pt-BR-ElzaNeural", "+2Hz", "-8%", "Que a luz antiga proteja seus passos nas terras esquecidas."),
        ("Ferreiro Veterano", "pt-BR-JulioNeural", "-9Hz", "-3%", "Esse aço foi forjado no fogo mais intenso; não vai quebrar fácil."),
        ("Bardo Viajante", "pt-BR-MacerioNeural", "+8Hz", "+10%", "Deixe-me cantar a balada da noite em que o dragão caiu!"),
        ("Mensageiro Apressado", "pt-BR-AntonioNeural", "+10Hz", "+18%", "Trago notícias urgentes da capital! O conselho convocou vocês agora!"),
        ("Nobre Arrogante", "pt-BR-FabioNeural", "+3Hz", "-4%", "Cuidado com o tom ao falar com alguém da minha linhagem."),
        ("Aldeão Assustado", "pt-BR-HumbertoNeural", "+9Hz", "+14%", "Por favor, nos ajude! Algo está rondando a floresta toda noite!"),
        ("Caçador de Recompensas", "pt-BR-NicolauNeural", "-6Hz", "+0%", "Não importa onde ele se esconda, eu sempre encontro o rastro."),
        ("Alquimista Excêntrica", "pt-BR-ManuelaNeural", "+12Hz", "+12%", "Cuidado com esse frasco azul! Ele ainda está borbulhando!"),
        ("Conselheiro Real", "pt-BR-ValerioNeural", "-4Hz", "-6%", "O rei aguarda sua resposta diante de toda a corte."),
        ("Informante das Sombras", "pt-BR-DonatoNeural", "-7Hz", "-8%", "Fale baixo... os muros deste beco têm ouvidos.")
    ]
    for i in range(1, 201):
        papel, voz, pitch, rate, texto = papeis[(i - 1) % len(papeis)]
        variante = ((i - 1) // len(papeis)) + 1
        nome_npc = f"{papel} #{variante}" if variante > 1 else papel
        file_id = f"npcs_{i:04d}"
        out_path = f"mp3/npcs/{file_id}.mp3"
        comm = edge_tts.Communicate(texto, voz, pitch=pitch, rate=rate)
        await comm.save(out_path)
        catalogo["npcs"].append({
            "id": file_id,
            "nome": nome_npc,
            "arquivo": out_path
        })
        if i % 25 == 0:
            print(f"[npcs {i}/200] {nome_npc}", flush=True)

asyncio.run(gerar_npcs())

with open("catalogo.json", "w", encoding="utf-8") as f:
    json.dump(catalogo, f, ensure_ascii=False, indent=2)

total = sum(len(v) for v in catalogo.values())
print(f"\nCONCLUÍDO! Total geral salvo: {total} vozes.", flush=True)
for k, v in catalogo.items():
    print(f" - {k}: {len(v)}", flush=True)

# pip install discord.py
# Activá "Message Content Intent" en el Developer Portal
import asyncio, os, random, re, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import aiohttp
import discord
import imageio_ffmpeg
from gtts import gTTS
from discord.ext import commands

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents,
                   allowed_mentions=discord.AllowedMentions.none())

afuera = set()  # quienes pidieron !basta

GENERAL = [
    "Callate un poco, pedazo de salame.",
    "¿Pensaste antes de mandar eso o te salió solo, boludo?",
    "Qué mensaje de mierda, felicitaciones.",
    "Leí eso y perdí dos neuronas, la puta madre.",
    "Sos más inútil que cenicero de moto.",
    "Tenés menos luces que un sótano, pelotudo.",
]

# (patrón, respuestas): el primero que coincide gana
REGLAS = [
    (r"\bfracasad[oa]s?\b", [
        "¿Fracasado? Mirá quién habla, el que discute con un bot.",
        "Fracaso es tu intento de insultar, queso.",
    ]),
    (r"\bdown\b", [
        "Usar eso como insulto es de cuarta. Buscate uno propio, pelotudo.",
    ]),
    (r"\b(haiga|aver|ola k ase|enserio|nose)\b", [
        "Escribís como el orto. El diccionario no muerde, bestia.",
    ]),
    (r"\b(perd[ií]|me equivoqu[eé]|fall[eé])\b", [
        "Obvio que la cagaste, si sos vos.",
        "Qué sorpresa, otra cagada tuya. Anotala con las demás.",
    ]),
    (r"\b(boludo|pelotudo|idiota|forro|bot de mierda)\b", [
        "¿Eso es todo lo que tenés? Mi tostadora putea mejor.",
        "Rebotó, salame. Probá de nuevo cuando tengas ingenio.",
    ]),
]

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

async def decir(guild, texto):
    vc = guild.voice_client if guild else None
    if not vc or not vc.is_connected() or vc.is_playing():
        return
    ruta = f"voz_{guild.id}.mp3"
    await asyncio.to_thread(gTTS(texto, lang="es", tld="com.ar").save, ruta)
    if vc.is_connected() and not vc.is_playing():
        vc.play(discord.FFmpegPCMAudio(ruta, executable=FFMPEG))

@bot.command()
async def vc(ctx):
    if not ctx.author.voice:
        await ctx.reply("Metete a un vc primero, pelotudo.")
        return
    canal = ctx.author.voice.channel
    if ctx.voice_client:
        await ctx.voice_client.move_to(canal)
    else:
        await canal.connect()
    await decir(ctx.guild, "Llegué, manga de salames.")

@bot.command()
async def chau(ctx):
    if ctx.voice_client:
        await ctx.voice_client.disconnect()

@bot.event
async def on_voice_state_update(miembro, antes, despues):
    vc = miembro.guild.voice_client
    if miembro.bot or miembro.id in afuera or not vc:
        return
    if despues.channel == vc.channel and antes.channel != vc.channel:
        await decir(miembro.guild, f"Uh, cayó {miembro.display_name}. Se arruinó todo.")

PERSONA = (
    "Sos barderin, un bot de Discord argentino, puteador y muy bardero. "
    "Contestá en una o dos frases, con voseo, burlándote de lo que dijo la persona. "
    "Nunca discrimines (género, raza, religión, orientación, cuerpo, discapacidad o salud), "
    "no amenaces, no hagas nada sexual ni menciones autolesiones o suicidio. "
    "Si la persona parece estar mal de verdad, dejá el bardo y contestá con respeto, "
    "sugiriendo que hable con alguien de confianza."
)

async def pensar(texto, respaldo):
    clave = os.environ.get("GROQ_API_KEY")
    if not clave:
        return respaldo
    datos = {
        "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b"),
        "reasoning_effort": "low",
        "max_completion_tokens": 500,
        "messages": [
            {"role": "system", "content": PERSONA},
            {"role": "user", "content": texto[:500]},
        ],
    }
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as web:
            async with web.post("https://api.groq.com/openai/v1/chat/completions",
                                headers={"Authorization": f"Bearer {clave}"},
                                json=datos) as r:
                r.raise_for_status()
                salida = (await r.json())["choices"][0]["message"]["content"]
        return salida.strip()[:500] or respaldo
    except Exception as e:
        print("Error de Groq:", e)
        return respaldo

async def bardear(msg, texto):
    texto = await pensar(msg.clean_content, texto)
    await msg.reply(texto)
    if msg.author.voice and msg.guild.voice_client \
            and msg.author.voice.channel == msg.guild.voice_client.channel:
        await decir(msg.guild, f"{msg.author.display_name}, {texto}")

@bot.command()
async def bardeame(ctx):
    afuera.discard(ctx.author.id)
    await ctx.reply("Volviste por más, masoquista.")

@bot.command()
async def basta(ctx):
    afuera.add(ctx.author.id)
    await ctx.reply("Listo, te dejo en paz.")

@bot.event
async def on_command_error(ctx, error):
    if ctx.author.id not in afuera:
        await ctx.reply("Ni un comando sabés escribir, animal.")

@bot.event
async def on_message(msg):
    if msg.author.bot or not msg.guild:
        return
    if msg.content.startswith("!"):
        await bot.process_commands(msg)
        return
    if msg.author.id in afuera:
        return
    for patron, respuestas in REGLAS:
        if re.search(patron, msg.content.lower()):
            await bardear(msg, random.choice(respuestas))
            return
    if bot.user in msg.mentions or random.random() < 0.6:
        await bardear(msg, random.choice(GENERAL))

class Ping(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    do_HEAD = do_GET

# Render exige un puerto abierto en los web services
puerto = int(os.environ.get("PORT", 10000))
threading.Thread(target=HTTPServer(("0.0.0.0", puerto), Ping).serve_forever,
                 daemon=True).start()

bot.run(os.environ["DISCORD_TOKEN"])

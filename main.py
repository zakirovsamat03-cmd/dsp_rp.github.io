# command_system.py
from flask import Flask, request
import discord
from discord.ext import commands
import threading
import time
from waitress import serve
import json

# ================== КОНФИГУРАЦИЯ ==================
DISCORD_BOT_TOKEN = "MTQyNTA4MjY3MzgzOTQ3MjczMQ.GZPmVu.TPWLMYCi2iAI-5reFw92J9SubHKkr9gWsERGBo"
WHITE_IP = "dsp_rp.github.io"
PORT = 5000

# ================== FLASK СЕРВЕР ==================
app = Flask(__name__)

# Хранилище команд
commands_queue = []


@app.route('/')
def home():
    return "SCP Server - Active"


@app.route('/command', methods=['GET'])
def get_command():
    if commands_queue:
        command = commands_queue.pop(0)
        response_json = json.dumps({
            "has_command": True,
            "command": {
                "command": str(command['command']),
                "user": str(command['user']),
                "type": str(command.get('type', 'announce'))  # announce или runcommand
            }
        }, ensure_ascii=False)

        print(f"Отправка команды: {command['command']} (тип: {command.get('type', 'announce')})")
        return response_json, 200, {'Content-Type': 'application/json'}
    else:
        response_json = json.dumps({"has_command": False}, ensure_ascii=False)
        return response_json, 200, {'Content-Type': 'application/json'}


@app.route('/send', methods=['POST'])
def send_command():
    data = request.json
    if not data or 'command' not in data:
        return json.dumps({"error": "Invalid data"}), 400

    # Определяем тип команды
    command_text = data['command']
    command_type = "announce"  # по умолчанию объявление

    # Если команда начинается с !run или содержит runCommand - это команда выполнения
    if command_text.startswith('!run ') or 'runCommand' in command_text:
        command_type = "runcommand"
    # Если команда для сервера (blackout, noclip и т.д.)
    elif any(cmd in command_text.lower() for cmd in ['blackout', 'noclip', 'tp', 'spawn', 'give']):
        command_type = "runcommand"

    command_data = {
        "command": command_text,
        "user": data.get('user', 'unknown'),
        "type": command_type
    }

    commands_queue.append(command_data)
    print(f"Новая команда: {command_data['command']} от {command_data['user']} (тип: {command_type})")

    return json.dumps({"status": "success", "type": command_type}), 200, {'Content-Type': 'application/json'}


@app.route('/health')
def health():
    return json.dumps({"status": "healthy"}), 200, {'Content-Type': 'application/json'}


# ================== DISCORD БОТ ==================
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)


@bot.event
async def on_ready():
    print(f'✅ Бот {bot.user} запущен!')
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name="SCP Commands"))


@bot.command()
async def send(ctx, *, command: str):
    """Отправка любой команды в SCP:RP"""
    import requests
    try:
        response = requests.post(
            f"http://{WHITE_IP}:{PORT}/send",
            json={"command": command, "user": str(ctx.author)},
            timeout=10
        )

        if response.status_code == 200:
            data = response.json()
            if data.get('type') == 'runcommand':
                await ctx.send(f"✅ Команда выполнения: `{command}`")
            else:
                await ctx.send(f"✅ Объявление: `{command}`")
        else:
            await ctx.send(f"❌ Ошибка: {response.status_code}")

    except Exception as e:
        await ctx.send(f"❌ Ошибка: {e}")


@bot.command()
async def run(ctx, *, command: str):
    """Выполнение серверной команды"""
    import requests
    try:
        response = requests.post(
            f"http://{WHITE_IP}:{PORT}/send",
            json={"command": f"!run {command}", "user": str(ctx.author)},
            timeout=10
        )

        if response.status_code == 200:
            await ctx.send(f"⚡ Выполнение: `{command}`")
        else:
            await ctx.send(f"❌ Ошибка: {response.status_code}")

    except Exception as e:
        await ctx.send(f"❌ Ошибка: {e}")


# Быстрые команды для SCP:RP
@bot.command()
async def blackout(ctx, state: str = "1"):
    """Включить/выключить blackout"""
    await run(ctx, command=f"blackout {state}")


@bot.command()
async def noclip(ctx, player: str = ""):
    """Включить noclip для игрока"""
    if player:
        await run(ctx, command=f"noclip {player}")
    else:
        await run(ctx, command="noclip")


@bot.command()
async def tp(ctx, player: str, target: str = ""):
    """Телепортировать игрока"""
    if target:
        await run(ctx, command=f"tp {player} {target}")
    else:
        await run(ctx, command=f"tp {player}")


@bot.command()
async def spawn(ctx, item: str, player: str = ""):
    """Заспавнить предмет"""
    if player:
        await run(ctx, command=f"spawn {item} {player}")
    else:
        await run(ctx, command=f"spawn {item}")


@bot.command()
async def give(ctx, item: str, player: str = ""):
    """Выдать предмет"""
    if player:
        await run(ctx, command=f"give {item} {player}")
    else:
        await run(ctx, command=f"give {item}")


@bot.command()
async def heal_all(ctx):
    """Лечить всех игроков"""
    await send(ctx, command="heal_all")


@bot.command()
async def kill_all(ctx):
    """Убить всех игроков"""
    await send(ctx, command="kill_all")


@bot.command()
async def player_list(ctx):
    """Список игроков"""
    await send(ctx, command="player_list")


@bot.command()
async def announce(ctx, *, message: str):
    """Отправить объявление"""
    await send(ctx, command=f"message {message}")


@bot.command()
async def test(ctx):
    """Тест системы"""
    await send(ctx, command="test")


@bot.command()
async def status(ctx):
    """Статус сервера"""
    import requests
    try:
        response = requests.get(f"http://{WHITE_IP}:{PORT}/health", timeout=5)
        if response.status_code == 200:
            await ctx.send("🟢 Сервер работает")
        else:
            await ctx.send("🔴 Сервер не отвечает")
    except:
        await ctx.send("🔴 Ошибка подключения")


@bot.command()
async def help_cmd(ctx):
    """Справка по командам"""
    embed = discord.Embed(title="📋 Команды SCP:RP", color=0x0099ff)

    embed.add_field(
        name="🎮 Серверные команды",
        value="""`!run <команда>` - Выполнить любую команду
`!blackout <1/0>` - Включить/выключить blackout
`!noclip [игрок]` - Включить noclip
`!tp <игрок> [цель]` - Телепортировать
`!spawn <предмет> [игрок]` - Заспавнить предмет
`!give <предмет> [игрок]` - Выдать предмет""",
        inline=False
    )

    embed.add_field(
        name="📢 Обычные команды",
        value="""`!send <текст>` - Отправить сообщение
`!heal_all` - Лечить всех
`!kill_all` - Убить всех
`!player_list` - Список игроков
`!announce <текст>` - Объявление
`!test` - Тест системы""",
        inline=False
    )

    await ctx.send(embed=embed)


# ================== ЗАПУСК СИСТЕМЫ ==================
def run_flask():
    print(f"🚀 Сервер запущен на {WHITE_IP}:{PORT}")
    serve(app, host='0.0.0.0', port=PORT)


def run_bot():
    try:
        bot.run(DISCORD_BOT_TOKEN)
    except Exception as e:
        print(f"❌ Ошибка бота: {e}")


if __name__ == '__main__':
    print("=" * 50)
    print("🚀 SCP Command System")
    print("=" * 50)
    print(f"🌍 IP: {WHITE_IP}")
    print(f"📡 Порт: {PORT}")
    print("=" * 50)

    # Добавляем тестовую команду
    commands_queue.append({
        "command": "test",
        "user": "system",
        "type": "announce"
    })

    # Запускаем
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    bot_thread = threading.Thread(target=run_bot, daemon=True)

    flask_thread.start()
    time.sleep(2)
    bot_thread.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Остановка...")
import os
import sqlite3
import secrets
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
ADMIN_USER_IDS = {
    int(value.strip())
    for value in os.getenv("ADMIN_USER_IDS", "").split(",")
    if value.strip().isdigit()
}
DB_PATH = os.getenv("DATABASE_PATH", "lyxiter.db")

PRODUCTS = {
    "proxy_android": "Proxy Android",
    "remote_android": "Remote Android",
    "proxy_iphone": "Proxy iPhone",
    "remote_iphone": "Remote iPhone",
}
DURATIONS = ("7 dias", "15 dias", "30 dias")

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                product TEXT NOT NULL,
                duration TEXT NOT NULL,
                price_cents INTEGER NOT NULL,
                PRIMARY KEY (product, duration)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                guild_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                product TEXT NOT NULL,
                duration TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                total_cents INTEGER NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        # Valores iniciais de exemplo. Altere-os pelo comando /preco.
        for product in PRODUCTS:
            for duration in DURATIONS:
                conn.execute(
                    "INSERT OR IGNORE INTO prices VALUES (?, ?, ?)",
                    (product, duration, 0),
                )


def is_admin(interaction: discord.Interaction) -> bool:
    if interaction.user.id in ADMIN_USER_IDS:
        return True
    return bool(
        isinstance(interaction.user, discord.Member)
        and interaction.user.guild_permissions.administrator
    )


def money(cents: int) -> str:
    return f"R$ {cents / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def get_setting(key: str) -> str | None:
    with db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None


def get_price(product: str, duration: str) -> int:
    with db() as conn:
        row = conn.execute(
            "SELECT price_cents FROM prices WHERE product = ? AND duration = ?",
            (product, duration),
        ).fetchone()
        return int(row["price_cents"]) if row else 0


class OrderModal(discord.ui.Modal):
    def __init__(self, product: str):
        super().__init__(title=f"Pedido: {PRODUCTS[product]}")
        self.product = product
        self.duration = discord.ui.TextInput(
            label="Duração (7 dias, 15 dias ou 30 dias)",
            placeholder="Ex.: 30 dias",
            max_length=10,
        )
        self.quantity = discord.ui.TextInput(
            label="Quantidade",
            placeholder="Ex.: 1",
            default="1",
            max_length=2,
        )
        self.add_item(self.duration)
        self.add_item(self.quantity)

    async def on_submit(self, interaction: discord.Interaction):
        duration = str(self.duration.value).strip().lower()
        duration_map = {d.lower(): d for d in DURATIONS}
        duration = duration_map.get(duration)
        try:
            quantity = int(str(self.quantity.value))
        except ValueError:
            quantity = 0

        if duration is None or not 1 <= quantity <= 20:
            await interaction.response.send_message(
                "Confira a duração e informe uma quantidade entre 1 e 20.",
                ephemeral=True,
            )
            return

        unit_price = get_price(self.product, duration)
        if unit_price <= 0:
            await interaction.response.send_message(
                "Esse plano ainda não tem preço configurado. Avise a administração.",
                ephemeral=True,
            )
            return

        guild = interaction.guild
        if guild is None:
            await interaction.response.send_message("Use este painel dentro do servidor.", ephemeral=True)
            return

        category = None
        # O canal do pedido fica na mesma categoria do painel, quando possível.
        if isinstance(interaction.channel, discord.TextChannel):
            category = interaction.channel.category

        order_id = secrets.token_hex(3).upper()
        channel_name = f"pedido-{interaction.user.name[:12]}-{order_id.lower()}"
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                attach_files=True
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                manage_channels=True
            ),
        }
        # Administradores do servidor também conseguem acompanhar o pedido.
        for member in guild.members:
            if member.guild_permissions.administrator:
                overwrites[member] = discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, read_message_history=True,
                    attach_files=True
                )

        try:
            order_channel = await guild.create_text_channel(
                channel_name, overwrites=overwrites, category=category,
                topic=f"Pedido {order_id} | {interaction.user.id}"
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                "Não consegui criar o canal privado. Confira as permissões do bot "
                "(Gerenciar canais e Ver canais).",
                ephemeral=True,
            )
            return

        total = unit_price * quantity
        with db() as conn:
            conn.execute(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    order_id, guild.id, order_channel.id, interaction.user.id,
                    self.product, duration, quantity, total, "aguardando_pagamento",
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

        pix_key = get_setting("pix_key")
        pix_name = get_setting("pix_name") or "Não informado"
        embed = discord.Embed(
            title=f"Pedido {order_id}",
            description="Confira os dados e faça o pagamento. Depois, envie o comprovante neste canal.",
            color=discord.Color.blurple(),
        )
        embed.add_field(name="Produto", value=PRODUCTS[self.product], inline=True)
        embed.add_field(name="Duração", value=duration, inline=True)
        embed.add_field(name="Quantidade", value=str(quantity), inline=True)
        embed.add_field(name="Total", value=money(total), inline=False)
        embed.add_field(name="Recebedor", value=pix_name, inline=True)
        embed.add_field(name="Chave Pix", value=pix_key or "A administração ainda não configurou o Pix.", inline=False)
        embed.set_footer(text="O pagamento será conferido manualmente pela administração.")
        await order_channel.send(
            content=f"{interaction.user.mention} — a equipe atenderá você por aqui.",
            embed=embed,
        )
        await interaction.response.send_message(
            f"Seu pedido foi criado: {order_channel.mention}", ephemeral=True
        )


class ProductButton(discord.ui.Button):
    def __init__(self, product: str):
        super().__init__(
            label=f"Comprar {PRODUCTS[product]}",
            style=discord.ButtonStyle.primary,
            custom_id=f"lyxiter:buy:{product}",
        )
        self.product = product

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(OrderModal(self.product))


class ProductPanel(discord.ui.View):
    def __init__(self, product: str):
        super().__init__(timeout=None)
        self.add_item(ProductButton(product))


@bot.event
async def on_ready():
    init_db()
    try:
        synced = await bot.tree.sync()
        print(f"Conectado como {bot.user}. {len(synced)} comandos sincronizados.")
    except Exception as exc:
        print(f"Erro ao sincronizar comandos: {exc}")


@bot.tree.command(name="painel", description="Publica o painel de compra de um produto neste canal.")
@app_commands.describe(produto="Produto que será vendido neste canal")
@app_commands.choices(produto=[
    app_commands.Choice(name=name, value=key) for key, name in PRODUCTS.items()
])
async def painel(interaction: discord.Interaction, produto: app_commands.Choice[str]):
    if not is_admin(interaction):
        await interaction.response.send_message("Apenas a administração pode publicar painéis.", ephemeral=True)
        return
    embed = discord.Embed(
        title=PRODUCTS[produto.value],
        description="Clique no botão abaixo para escolher a duração e a quantidade e abrir seu pedido privado.",
        color=discord.Color.blurple(),
    )
    await interaction.channel.send(embed=embed, view=ProductPanel(produto.value))
    await interaction.response.send_message("Painel publicado neste canal.", ephemeral=True)


@bot.tree.command(name="preco", description="Define o preço de um plano em reais.")
@app_commands.describe(produto="Produto", duracao="Duração", valor="Preço em reais. Ex.: 19,90")
@app_commands.choices(produto=[
    app_commands.Choice(name=name, value=key) for key, name in PRODUCTS.items()
])
@app_commands.choices(duracao=[
    app_commands.Choice(name=d, value=d) for d in DURATIONS
])
async def preco(
    interaction: discord.Interaction,
    produto: app_commands.Choice[str],
    duracao: app_commands.Choice[str],
    valor: str,
):
    if not is_admin(interaction):
        await interaction.response.send_message("Apenas a administração pode alterar preços.", ephemeral=True)
        return
    normalized = valor.strip().replace("R$", "").replace(" ", "").replace(".", "").replace(",", ".")
    try:
        cents = round(float(normalized) * 100)
        if cents <= 0 or cents > 10_000_000:
            raise ValueError
    except ValueError:
        await interaction.response.send_message("Valor inválido. Exemplo: 19,90", ephemeral=True)
        return
    with db() as conn:
        conn.execute(
            "INSERT INTO prices VALUES (?, ?, ?) ON CONFLICT(product, duration) "
            "DO UPDATE SET price_cents=excluded.price_cents",
            (produto.value, duracao.value, cents),
        )
    await interaction.response.send_message(
        f"Preço atualizado: **{PRODUCTS[produto.value]} / {duracao.value} = {money(cents)}**",
        ephemeral=True,
    )


@bot.tree.command(name="configurar_pix", description="Configura a chave Pix que será exibida nos pedidos.")
@app_commands.describe(chave="Sua chave Pix (não informe senha bancária)", recebedor="Nome do recebedor")
async def configurar_pix(interaction: discord.Interaction, chave: str, recebedor: str):
    if not is_admin(interaction):
        await interaction.response.send_message("Apenas a administração pode configurar o Pix.", ephemeral=True)
        return
    with db() as conn:
        conn.execute(
            "INSERT INTO settings VALUES ('pix_key', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (chave.strip(),),
        )
        conn.execute(
            "INSERT INTO settings VALUES ('pix_name', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (recebedor.strip(),),
        )
    await interaction.response.send_message(
        "Dados Pix salvos. O bot só exibirá a chave; não acessa sua conta nem confirma pagamentos.",
        ephemeral=True,
    )


async def set_order_status(interaction: discord.Interaction, status: str):
    if not is_admin(interaction):
        await interaction.response.send_message("Apenas a administração pode fazer isso.", ephemeral=True)
        return
    if not isinstance(interaction.channel, discord.TextChannel):
        await interaction.response.send_message("Use este comando dentro do canal do pedido.", ephemeral=True)
        return
    with db() as conn:
        row = conn.execute(
            "SELECT order_id, user_id, status FROM orders WHERE channel_id = ?",
            (interaction.channel.id,),
        ).fetchone()
        if not row:
            await interaction.response.send_message("Este canal não corresponde a um pedido registrado.", ephemeral=True)
            return
        conn.execute(
            "UPDATE orders SET status = ? WHERE channel_id = ?",
            (status, interaction.channel.id),
        )
    if status == "pago_aprovado":
        await interaction.channel.send(
            f"✅ Pagamento do pedido **{row['order_id']}** conferido e aprovado pela administração. "
            f"{interaction.guild.get_member(row['user_id']).mention if interaction.guild.get_member(row['user_id']) else ''} "
            "A administração fará a entrega manual do produto."
        )
    else:
        await interaction.channel.send(
            f"❌ O pedido **{row['order_id']}** foi marcado como recusado. Fale com a administração se precisar."
        )
    await interaction.response.send_message("Status do pedido atualizado.", ephemeral=True)


@bot.tree.command(name="aprovar_pagamento", description="Aprova um pagamento após conferir o extrato bancário.")
async def aprovar_pagamento(interaction: discord.Interaction):
    await set_order_status(interaction, "pago_aprovado")


@bot.tree.command(name="recusar_pagamento", description="Marca o pagamento como não confirmado.")
async def recusar_pagamento(interaction: discord.Interaction):
    await set_order_status(interaction, "pagamento_nao_confirmado")


@bot.tree.command(name="fechar_pedido", description="Fecha o canal privado de um pedido.")
async def fechar_pedido(interaction: discord.Interaction):
    if not is_admin(interaction):
        await interaction.response.send_message("Apenas a administração pode fechar pedidos.", ephemeral=True)
        return
    if not isinstance(interaction.channel, discord.TextChannel) or not interaction.channel.name.startswith("pedido-"):
        await interaction.response.send_message("Use este comando dentro de um canal de pedido.", ephemeral=True)
        return
    await interaction.response.send_message("Este canal será fechado em alguns segundos.")
    await interaction.channel.delete(reason=f"Pedido fechado por {interaction.user}")


if __name__ == "__main__":
    init_db()
    if not TOKEN:
        raise SystemExit("Configure DISCORD_TOKEN no arquivo .env antes de iniciar.")
    bot.run(TOKEN)

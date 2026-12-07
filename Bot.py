

import os
import discord
from discord.ext import commands

# CONFIGURAÇÕES
TOKEN = os.getenv("DISCORD_TOKEN")
STORE_CHANNEL_ID = int(os.getenv("STORE_CHANNEL_ID", "0"))
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))
PIX_KEY = os.getenv("PIX_KEY", "Solicite a chave Pix ao vendedor.")
PIX_NAME = os.getenv("PIX_NAME", "Vendedor")

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)


# BOTÃO DE COMPRAR
class StoreView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="COMPRAR AGORA",
        style=discord.ButtonStyle.success,
        emoji="🛒",
        custom_id="lyxiter_buy"
    )
    async def buy(self, interaction: discord.Interaction,
                  button: discord.ui.Button):

        guild = interaction.guild
        if guild is None:
            return await interaction.response.send_message(
                "Use este botão dentro do servidor.",
                ephemeral=True
            )

        # Evita abrir vários pedidos para a mesma pessoa
        for channel in guild.text_channels:
            if channel.topic == f"pedido:{interaction.user.id}":
                return await interaction.response.send_message(
                    f"Você já tem um pedido aberto: {channel.mention}",
                    ephemeral=True
                )

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False
            ),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True
            )
        }

        admin = guild.get_member(ADMIN_USER_ID)
        if admin:
            overwrites[admin] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True
            )

        bot_member = guild.get_member(bot.user.id)
        if bot_member:
            overwrites[bot_member] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True
            )

        category_id = int(os.getenv("TICKET_CATEGORY_ID", "0"))
        category = guild.get_channel(category_id) if category_id else None

        ticket = await guild.create_text_channel(
            name=f"pedido-{interaction.user.name}"[:90],
            overwrites=overwrites,
            category=category if isinstance(
                category, discord.CategoryChannel
            ) else None,
            topic=f"pedido:{interaction.user.id}"
        )

        await interaction.response.send_message(
            f"Seu atendimento foi criado: {ticket.mention}",
            ephemeral=True
        )

        embed = discord.Embed(
            title="🛒 NOVO PEDIDO — LYXITER-MOD",
            description=(
                f"Olá, {interaction.user.mention}!\n\n"
                "**Produto:** Proxy Android\n"
                "**Funções:** ESP MOCO e AIMBOT PESCOÇO\n"
                "**Duração:** Permanente\n"
                "**Valor:** R$ 5,50\n\n"
                "**Pagamento via Pix:**\n"
                f"Chave: `{PIX_KEY}`\n"
                f"Recebedor: {PIX_NAME}\n\n"
                "Após o pagamento, envie o comprovante aqui.\n"
                "A confirmação será feita manualmente pelo vendedor."
            ),
            color=discord.Color.blurple()
        )

        await ticket.send(
            content=f"{interaction.user.mention}",
            embed=embed,
            view=TicketView()
        )


# BOTÕES DO ATENDIMENTO
class TicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Pagamento conferido",
        style=discord.ButtonStyle.success,
        custom_id="lyxiter_confirm"
    )
    async def confirm(self, interaction: discord.Interaction,
                      button: discord.ui.Button):

        if interaction.user.id != ADMIN_USER_ID:
            return await interaction.response.send_message(
                "Somente o vendedor pode confirmar o pagamento.",
                ephemeral=True
            )

        await interaction.response.send_message(
            "Pagamento marcado como conferido. "
            "A entrega continua sendo manual."
        )

        button.disabled = True
        await interaction.message.edit(view=self)

    @discord.ui.button(
        label="Fechar atendimento",
        style=discord.ButtonStyle.secondary,
        custom_id="lyxiter_close"
    )
    async def close(self, interaction: discord.Interaction,
                    button: discord.ui.Button):

        if interaction.user.id != ADMIN_USER_ID:
            return await interaction.response.send_message(
                "Somente o vendedor pode fechar este atendimento.",
                ephemeral=True
            )

        await interaction.response.send_message(
            "Atendimento encerrado."
        )
        await interaction.channel.delete()


# PUBLICAÇÃO AUTOMÁTICA DA LOJA
@bot.event
async def on_ready():
    print(f"Bot conectado: {bot.user}")

    channel = bot.get_channel(STORE_CHANNEL_ID)

    if channel is None:
        print("ERRO: confira o STORE_CHANNEL_ID.")
        return

    if not isinstance(channel, discord.TextChannel):
        print("ERRO: o canal configurado não é um canal de texto.")
        return

    async for message in channel.history(limit=100):
        if (
            message.author.id == bot.user.id
            and message.embeds
            and message.embeds[0].title
            == "PROXY ANDROID | LYXITER-MOD"
        ):
            await message.edit(view=StoreView())
            print("Loja existente atualizada.")
            return

    embed = discord.Embed(
        title="PROXY ANDROID | LYXITER-MOD",
        description=(
            "🚀 **PROXY ANDROID**\n\n"
            "⚙️ **Funções:**\n"
            "• ESP MOCO\n"
            "• AIMBOT PESCOÇO\n\n"
            "♾️ **Duração:** Permanente\n"
            "💰 **Preço:** R$ 5,50\n"
            "💳 **Pagamento:** Pix manual\n"
            "📦 **Entrega:** Manual\n\n"
            "Clique no botão abaixo para fazer seu pedido!"
        ),
        color=discord.Color.blurple()
    )

    await channel.send(embed=embed, view=StoreView())
    print("Loja publicada automaticamente!")


@bot.event
async def setup_hook():
    bot.add_view(StoreView())
    bot.add_view(TicketView())


if not TOKEN:
    raise RuntimeError("Configure DISCORD_TOKEN nas variáveis secretas.")

if not STORE_CHANNEL_ID or not ADMIN_USER_ID:
    raise RuntimeError(
        "Configure STORE_CHANNEL_ID e ADMIN_USER_ID."
    )

bot.run(TOKEN)

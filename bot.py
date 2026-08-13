import json
import os
import subprocess
import asyncio
import logging
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, MessageHandler, CommandHandler, filters, ContextTypes

# ─── Configuração de Logging ───────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# ─── Carrega variáveis de ambiente ────────────────────────────────────────────
load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")

# Mapeamento de apelidos fáceis para os nomes de modelos reconhecidos pela CLI
MODEL_ALIASES = {
    "flash": "Gemini 3.6 Flash (Medium)",
    "flash36": "Gemini 3.6 Flash (Medium)",
    "flash35": "Gemini 3.5 Flash (Medium)",
    "pro": "Gemini 3.1 Pro (High)",
    "sonnet": "Claude Sonnet 4.6 (Thinking)",
    "opus": "Claude Opus 4.6 (Thinking)",
    "gpt": "GPT-OSS 120B (Medium)",
}


def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"topics": {}}


def save_config(config: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def truncate(text: str, limit: int = 3900) -> str:
    if len(text) > limit:
        return text[:limit] + "\n\n…[Resposta cortada por limite de tamanho]"
    return text


# ─── Comando /start ───────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "👋 *Antigravity Bot* ativo!\n\n"
        "📌 *Comandos disponíveis:*\n"
        "• `/bind <caminho>` — vincula o tópico atual a uma pasta de projeto\n"
        "• `/unbind` — remove o vínculo do tópico atual\n"
        "• `/status` — exibe o projeto e o modelo vinculados a este tópico\n"
        "• `/model <modelo>` — define o modelo para este tópico (ex: `pro`, `flash`)\n"
        "• `/agy <comando>` — executa um comando raw na CLI (ex: `/agy models`)\n"
        "• `/list` — lista todos os tópicos vinculados\n\n"
        "Depois de vincular, qualquer mensagem neste tópico será enviada como prompt para a Antigravity CLI no projeto correspondente.",
        parse_mode="Markdown",
    )


# ─── Comando /bind ────────────────────────────────────────────────────────────

async def bind_topic(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Vincula o tópico atual a uma pasta local.
    Uso: /bind C:\\Projetos\\MeuProjeto
    """
    thread_id = str(update.message.message_thread_id)

    if not thread_id or thread_id == "None":
        await update.message.reply_text(
            "⚠️ Execute este comando *dentro de um Tópico de Fórum*!",
            parse_mode="Markdown",
        )
        return

    if not context.args:
        await update.message.reply_text(
            "❌ Forneça o caminho da pasta.\n"
            "Exemplo: `/bind C:\\Projetos\\MeuProjeto`",
            parse_mode="Markdown",
        )
        return

    project_path = " ".join(context.args)

    if not os.path.isdir(project_path):
        await update.message.reply_text(
            f"❌ O caminho `{project_path}` *não foi encontrado* no servidor.",
            parse_mode="Markdown",
        )
        return

    config = load_config()

    # Tenta obter o nome do tópico; caso contrário usa um genérico
    topic_name = f"Tópico {thread_id}"
    if (
        update.message.reply_to_message
        and update.message.reply_to_message.forum_topic_created
    ):
        topic_name = update.message.reply_to_message.forum_topic_created.name

    config["topics"][thread_id] = {
        "name": topic_name,
        "path": project_path,
    }
    save_config(config)
    logger.info("Tópico %s vinculado a '%s'", thread_id, project_path)

    await update.message.reply_text(
        f"✅ *Tópico vinculado com sucesso!*\n"
        f"📁 Projeto: `{project_path}`\n"
        f"🏷️ Nome: _{topic_name}_",
        parse_mode="Markdown",
    )


# ─── Comando /unbind ──────────────────────────────────────────────────────────

async def unbind_topic(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    thread_id = str(update.message.message_thread_id)
    config = load_config()

    if thread_id not in config["topics"]:
        await update.message.reply_text("⚠️ Este tópico não possui vínculo.")
        return

    removed = config["topics"].pop(thread_id)
    save_config(config)
    logger.info("Tópico %s desvinculado ('%s')", thread_id, removed["path"])

    await update.message.reply_text(
        f"🗑️ Vínculo removido.\n📁 Era: `{removed['path']}`",
        parse_mode="Markdown",
    )


# ─── Comando /status ──────────────────────────────────────────────────────────

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    thread_id = str(update.message.message_thread_id)
    config = load_config()
    info = config["topics"].get(thread_id)

    if not info:
        await update.message.reply_text("❌ Nenhum projeto vinculado a este tópico.")
        return

    model_str = info.get("model", "Padrão da CLI")
    await update.message.reply_text(
        f"📌 *Status do Tópico*\n"
        f"🏷️ Nome: _{info['name']}_\n"
        f"📁 Caminho: `{info['path']}`\n"
        f"🤖 Modelo CLI: `{model_str}`",
        parse_mode="Markdown",
    )


# ─── Comando /model ───────────────────────────────────────────────────────────

async def set_model(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Configura o modelo da CLI para o tópico atual.
    Uso: /model flash
    """
    thread_id = str(update.message.message_thread_id)

    if not thread_id or thread_id == "None":
        await update.message.reply_text(
            "⚠️ Execute este comando *dentro de um Tópico de Fórum*!",
            parse_mode="Markdown",
        )
        return

    config = load_config()
    info = config["topics"].get(thread_id)

    if not info:
        await update.message.reply_text(
            "❌ Nenhum projeto vinculado a este tópico. Use `/bind` primeiro.",
            parse_mode="Markdown",
        )
        return

    if not context.args:
        current_model = info.get("model", "Padrão da CLI")
        aliases_help = "\n".join([f"• `{k}` → `{v}`" for k, v in MODEL_ALIASES.items()])
        await update.message.reply_text(
            f"🤖 *Modelo CLI para este tópico:* `{current_model}`\n\n"
            f"Para alterar, use: `/model <nome-ou-apelido>`\n\n"
            f"📋 *Apelidos suportados:*\n{aliases_help}\n\n"
            f"Ou você pode passar o nome completo de um modelo da CLI.",
            parse_mode="Markdown",
        )
        return

    # Junta todos os argumentos caso o usuário digite um nome completo (ex: Gemini 3.5 Flash (Medium))
    input_model = " ".join(context.args).strip()
    
    # Resolve apelidos (case insensitive)
    mapped_model = MODEL_ALIASES.get(input_model.lower(), input_model)

    info["model"] = mapped_model
    save_config(config)
    logger.info("Tópico %s atualizado para usar o modelo %s", thread_id, mapped_model)

    await update.message.reply_text(
        f"✅ *Modelo atualizado!*\n"
        f"🤖 Este tópico agora enviará prompts com o modelo:\n"
        f"`{mapped_model}`",
        parse_mode="Markdown",
    )


# ─── Comando /list ────────────────────────────────────────────────────────────

async def list_topics(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    config = load_config()
    topics = config.get("topics", {})

    if not topics:
        await update.message.reply_text("📭 Nenhum tópico vinculado ainda.")
        return

    lines = ["📋 *Tópicos vinculados:*\n"]
    for tid, info in topics.items():
        lines.append(f"• `{tid}` → _{info['name']}_\n  📁 `{info['path']}`")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ─── Handler principal de mensagens ───────────────────────────────────────────

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    thread_id = str(update.message.message_thread_id)
    user_prompt = update.message.text.strip()

    if not thread_id or thread_id == "None" or not user_prompt:
        return

    config = load_config()
    project_info = config["topics"].get(thread_id)

    if not project_info:
        await update.message.reply_text(
            "⚠️ Tópico não vinculado.\n"
            "Use `/bind C:\\caminho\\do\\projeto` para vincular.",
            parse_mode="Markdown",
        )
        return

    project_path = project_info["path"]
    logger.info("Prompt recebido no tópico %s (%s): %s", thread_id, project_info["name"], user_prompt[:80])

    status_msg = await update.message.reply_text(
        "🤖 *Antigravity processando comando…*",
        parse_mode="Markdown",
    )

    try:
        # Monta o comando para chamar a Antigravity CLI de forma não-interativa
        cmd = [
            r"C:\Users\Gustavo\AppData\Local\agy\bin\agy.exe",
            "--dangerously-skip-permissions",
            "--add-dir", project_path,
        ]
        
        # Adiciona flag de modelo caso configurada para o tópico
        if "model" in project_info:
            cmd.extend(["--model", project_info["model"]])
            
        cmd.extend(["--print", user_prompt])

        process = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=project_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            # shell=True não deve ser combinado com create_subprocess_exec;
            # use create_subprocess_shell se precisar de shell completo.
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=300  # 5 minutos de timeout
            )
        except asyncio.TimeoutError:
            process.kill()
            await status_msg.edit_text(
                "⏱️ *Timeout!* A operação demorou mais de 5 minutos e foi cancelada.",
                parse_mode="Markdown",
            )
            return

        if process.returncode == 0:
            output = stdout.decode("utf-8", errors="ignore").strip() or "✔️ Comando executado com sucesso (sem saída)."
            await status_msg.edit_text(
                f"✨ *Resultado:*\n\n{truncate(output)}",
                parse_mode="Markdown",
            )
        else:
            error = stderr.decode("utf-8", errors="ignore").strip() or "Erro desconhecido na execução da CLI."
            await status_msg.edit_text(
                f"❌ *Erro (código {process.returncode}):*\n```\n{truncate(error)}\n```",
                parse_mode="Markdown",
            )

    except FileNotFoundError:
        logger.error("'agy' CLI não encontrada no caminho especificado.")
        await status_msg.edit_text(
            "🚨 *CLI não encontrada!*\n"
            "Certifique-se de que o executável `agy.exe` existe em `C:\\Users\\Gustavo\\AppData\\Local\\agy\\bin\\agy.exe`.",
            parse_mode="Markdown",
        )
    except Exception as e:
        logger.exception("Erro inesperado ao processar mensagem.")
        await status_msg.edit_text(
            f"🚨 *Falha no servidor local:*\n`{str(e)}`",
            parse_mode="Markdown",
        )


# ─── Comando /agy ─────────────────────────────────────────────────────────────

async def run_agy_raw(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Executa um comando raw da Antigravity CLI.
    Exemplo: /agy models ou /agy plugin list
    """
    thread_id = str(update.message.message_thread_id)

    if not thread_id or thread_id == "None":
        await update.message.reply_text(
            "⚠️ Execute este comando *dentro de um Tópico de Fórum*!",
            parse_mode="Markdown",
        )
        return

    config = load_config()
    project_info = config["topics"].get(thread_id)

    if not project_info:
        await update.message.reply_text(
            "❌ Nenhum projeto vinculado a este tópico. Use `/bind` primeiro.",
            parse_mode="Markdown",
        )
        return

    if not context.args:
        await update.message.reply_text(
            "❌ Forneça os argumentos do comando.\n"
            "Exemplo: `/agy models` ou `/agy plugin list`",
            parse_mode="Markdown",
        )
        return

    project_path = project_info["path"]
    status_msg = await update.message.reply_text(
        "🤖 *Executando comando CLI do Antigravity…*",
        parse_mode="Markdown",
    )

    try:
        args = context.args
        cmd = [r"C:\Users\Gustavo\AppData\Local\agy\bin\agy.exe"] + args

        process = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=project_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=300
            )
        except asyncio.TimeoutError:
            process.kill()
            await status_msg.edit_text(
                "⏱️ *Timeout!* A operação demorou mais de 5 minutos.",
                parse_mode="Markdown",
            )
            return

        if process.returncode == 0:
            output = stdout.decode("utf-8", errors="ignore").strip() or "✔️ Comando executado com sucesso (sem saída)."
            await status_msg.edit_text(
                f"✨ *Resultado da CLI:*\n\n{truncate(output)}",
                parse_mode="Markdown",
            )
        else:
            error = stderr.decode("utf-8", errors="ignore").strip() or "Erro na execução da CLI."
            await status_msg.edit_text(
                f"❌ *Erro (código {process.returncode}):*\n```\n{truncate(error)}\n```",
                parse_mode="Markdown",
            )

    except Exception as e:
        await status_msg.edit_text(
            f"🚨 *Falha no servidor local:*\n`{str(e)}`",
            parse_mode="Markdown",
        )


# ─── Entry point ──────────────────────────────────────────────────────────────

def main() -> None:
    if not TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN não encontrado no .env!")

    app = Application.builder().token(TOKEN).build()

    # Comandos
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bind", bind_topic))
    app.add_handler(CommandHandler("unbind", unbind_topic))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("model", set_model))
    app.add_handler(CommandHandler("agy", run_agy_raw))
    app.add_handler(CommandHandler("list", list_topics))

    # Mensagens de texto (não-comandos)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("🚀 Antigravity Bot iniciado — aguardando mensagens…")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()

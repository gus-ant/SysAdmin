# Antigravity Telegram Bridge

Bot Telegram que conecta tópicos de fórum à **Antigravity CLI**, permitindo controlar projetos locais remotamente via Telegram.

## Estrutura de Arquivos

```
antel_bot/
├── bot.py            # Script principal do bot
├── config.json       # Mapeamento tópico → pasta do projeto
├── .env              # Token do bot (NÃO commitar!)
├── requirements.txt  # Dependências Python
└── bot.log           # Log gerado em runtime
```

## Setup Rápido

### 1. Criar e ativar ambiente virtual

```powershell
cd e:\my_projs\antel_bot
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 2. Instalar dependências

```powershell
pip install -r requirements.txt
```

### 3. Rodar o bot

```powershell
python bot.py
```

---

## Comandos do Bot

| Comando | Descrição |
|---------|-----------|
| `/start` | Exibe a ajuda e lista de comandos |
| `/bind <caminho>` | Vincula o tópico atual a uma pasta local |
| `/unbind` | Remove o vínculo do tópico atual |
| `/status` | Mostra o projeto vinculado ao tópico atual |
| `/list` | Lista todos os tópicos vinculados |

---

## Configurar como Serviço Windows (NSSM)

1. Baixe o [NSSM](https://nssm.cc/download) e coloque `nssm.exe` em `C:\Windows\System32`

2. Abra o **CMD como Administrador** e execute:
   ```cmd
   nssm install AntigravityBot
   ```

3. Preencha na interface:
   - **Path:** `e:\my_projs\antel_bot\venv\Scripts\python.exe`
   - **Startup directory:** `e:\my_projs\antel_bot`
   - **Arguments:** `bot.py`

4. Na aba **Details** → Startup type: `Automatic`

5. Clique em **Install service** e depois:
   ```cmd
   net start AntigravityBot
   ```

---

## Configurar o Telegram

1. Crie um grupo no Telegram e ative **Tópicos/Fórum** nas configurações
2. Adicione `@anhsyss_bot` ao grupo como **Administrador**
3. Crie tópicos para cada projeto
4. Dentro de cada tópico, use `/bind <caminho>` para vincular

---

## Fluxo de Funcionamento

```
[ Telegram ]  →  mensagem no tópico "Projeto X"
     ↓
[ bot.py ]    →  lê thread_id → consulta config.json → acha o caminho
     ↓
[ Antigravity CLI ]  →  executa: antigravity run "<prompt>" --cwd <caminho>
     ↓
[ Telegram ]  →  resposta/diff postada no mesmo tópico
```

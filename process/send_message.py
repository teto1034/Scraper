import os
from pathlib import Path
import requests
import pandas as pd
from dotenv import load_dotenv

# Change directory for the Python process
os.chdir(Path(__file__).parent)

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

TOKEN = os.getenv("TELEGRAM_TOKEN")
ID = os.getenv("TELEGRAM_CHAT_ID")
URL = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
payload = {
    "chat_id": ID,
    "text": None,
}

def send_messages():
    discounts = pd.read_excel("discounts.xlsx", sheet_name="Greatest Discounts")

    for discount in discounts["url"]:
        produto = discounts.loc[discounts["url"] == discount, :]
        payload["text"] = f"Produto: {produto["title"].values[0]} " \
                        f"Preço: {produto["price"].values[0]} " \
                        f"Desconto: {produto["discount"].values[0].round(4) * 100}% " \
                        f"Link: {produto["url"].values[0]}"
        response = requests.post(url=URL, json=payload, timeout=30)
        response.raise_for_status()   

if __name__ == "__main__":
    send_messages()
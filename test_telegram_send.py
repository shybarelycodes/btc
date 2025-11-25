import requests

BOT_TOKEN = "enter here"
CHAT_ID = enter here

message = "Hello from your Python bot 👋"

url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
payload = {
    "chat_id": CHAT_ID,
    "text": message,
}

response = requests.post(url, data=payload)
print(response.status_code, response.text)

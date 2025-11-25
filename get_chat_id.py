import requests

BOT_TOKEN = "enter here"

url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"

response = requests.get(url).json()
print(response)

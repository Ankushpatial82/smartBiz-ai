import os
import django
from django.test import Client
from django.urls import reverse

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'accounting_project.settings')
django.setup()

client = Client()

urls_to_test = [
    'login',
    'signup',
]

for url_name in urls_to_test:
    try:
        url = reverse(url_name)
        response = client.get(url)
        print(f"GET {url} - Status: {response.status_code}")
    except Exception as e:
        print(f"Error on {url_name}: {e}")


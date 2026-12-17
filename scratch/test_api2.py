import time, requests, sys
url='http://127.0.0.1:8000/api/health'
for i in range(10):
    try:
        r=requests.get(url, timeout=2)
        print('Status', r.status_code)
        print('Body', r.text[:200])
        sys.exit(0)
    except Exception as e:
        print('Attempt', i, 'error', e)
        time.sleep(1)
print('Failed')


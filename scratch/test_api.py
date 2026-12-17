import sys, requests, time
url='http://127.0.0.1:8000/api/health'
for i in range(5):
    try:
        r=requests.get(url, timeout=3)
        print('Status', r.status_code)
        print('Body', r.text[:200])
        sys.exit(0)
    except Exception as e:
        print('Attempt', i, 'error', e)
        time.sleep(2)
print('Failed')


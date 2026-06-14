import os
import urllib.request

urls = {
    "CAR.png": "https://raw.githubusercontent.com/twitter/twemoji/master/assets/72x72/1f697.png",
    "BIKE.png": "https://raw.githubusercontent.com/twitter/twemoji/master/assets/72x72/1f3cd.png",
    "JET.png": "https://raw.githubusercontent.com/twitter/twemoji/master/assets/72x72/1f680.png"
}

os.makedirs("assets/icons", exist_ok=True)

for name, url in urls.items():
    try:
        path = os.path.join("assets/icons", name)
        # add user agent
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response, open(path, 'wb') as out_file:
            out_file.write(response.read())
        print(f"Downloaded {name}")
    except Exception as e:
        print(f"Failed to download {name}: {e}")

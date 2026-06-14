import os
import urllib.request

def download_file(url, path):
    if not os.path.exists(path):
        print(f"Downloading {path}...")
        urllib.request.urlretrieve(url, path)
        print("Done.")

os.makedirs('assets/fonts', exist_ok=True)

# Poppins
download_file(
    "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-SemiBold.ttf", 
    "assets/fonts/Poppins-SemiBold.ttf"
)
download_file(
    "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Regular.ttf", 
    "assets/fonts/Poppins-Regular.ttf"
)

# FontAwesome Free Solid (for icons)
download_file(
    "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/webfonts/fa-solid-900.ttf",
    "assets/fonts/fa-solid-900.ttf"
)

print("All fonts downloaded successfully!")

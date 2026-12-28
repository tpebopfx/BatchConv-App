from pythonforandroid.recipes.libx264 import LibX264Recipe


class MobileRecipe(LibX264Recipe):
    version = "5db6aa6cab1b146e07b60cc1736a01f21da01154"
    url = "https://github.com/mirror/x264/archive/{version}.tar.gz"
    sha256sum = "e55e5ab8bec0897ef83ddf71b2c8969ea377a9cd4cb097ba5dca115a23e18ef9"


recipe = MobileRecipe()

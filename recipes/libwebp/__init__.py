from pythonforandroid.recipes.libwebp import LibwebpRecipe


class MobileRecipe(LibwebpRecipe):
    built_libraries = {**LibwebpRecipe.built_libraries, "libsharpyuv.so":"installation/lib"}
    version = "1.6.0"
    url = "https://storage.googleapis.com/downloads.webmproject.org/releases/webp/libwebp-1.6.0.tar.gz"
    sha256sum = "e4ab7009bf0629fd11982d4c2aa83964cf244cffba7347ecd39019a9e38c4564"


recipe = MobileRecipe()

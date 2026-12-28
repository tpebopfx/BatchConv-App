from pathlib import Path

import sh
from pythonforandroid.recipe import Recipe
from pythonforandroid.toolchain import shprint
from pythonforandroid.util import current_directory


class Codec(Recipe):
    version = "1.5.2"
    url = "https://downloads.xiph.org/releases/opus/opus-1.5.2.tar.gz"
    sha256sum = "65c1d2f78b9f2fb20082c38cbe47c951ad5839345876e46941612ee87f9a7ce1"

    def build_arch(self, arch):
        with current_directory(self.get_build_dir(arch.arch)):
            env = self.get_recipe_env(arch)
            env["CFLAGS"] += " -fPIC"
            shprint(
                sh.Command("./configure"),
                f"--host={arch.command_prefix}",
                f"--prefix={Path.cwd()}/out",
                "--disable-shared",
                "--enable-static",
                "--disable-extra-programs",
                _env=env,
            )
            shprint(sh.make, "-j4", _env=env)
            shprint(sh.make, "install", _env=env)


recipe = Codec()

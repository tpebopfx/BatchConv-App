from pathlib import Path

import sh
from pythonforandroid.recipe import Recipe
from pythonforandroid.toolchain import shprint
from pythonforandroid.util import current_directory


class Codec(Recipe):
    patches = ["vbr-unsigned.patch"]
    version = "3.100"
    url = "https://downloads.sourceforge.net/project/lame/lame/3.100/lame-3.100.tar.gz"
    sha256sum = "ddfe36cab873794038ae2c1210557ad34857a4b6bdc515785d1da9e175b1da1e"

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
                "--disable-frontend",
                _env=env,
            )
            shprint(sh.make, "-j4", _env=env)
            shprint(sh.make, "install", _env=env)


recipe = Codec()

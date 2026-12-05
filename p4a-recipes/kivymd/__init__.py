from pythonforandroid.recipe import PythonRecipe


class KivyMDRecipe(PythonRecipe):
    version = "1.2.0"
    url = (
        "https://files.pythonhosted.org/packages/20/81/"
        "0b1154f5e581d5910702d9fadb3217f56cb186f72c8b36de0271e7ff9b5c/"
        "kivymd-1.2.0.tar.gz"
    )
    sha512sum = (
        "3d1b22fc8fd2bb1626d4c553f6d70bc427a43dcab7fc4e23b0d72a9fa1feb3e9"
        "4cbbb7fec85e788e1726ae4a3ee302741abcf27096c2a9e7349c3bfeef2f2be1"
    )
    depends = ["kivy", "pillow"]
    site_packages_name = "kivymd"
    patches = ["kv.patch"]

    # KivyMD declares kivy>=2.2.0 and pillow in setup.py. Both are p4a
    # recipes, so pip must not resolve and install them from PyPI: that
    # puts host (x86_64) wheels into the Android bundle and overwrites
    # the ARM builds.
    setup_extra_args = ["--no-deps"]


recipe = KivyMDRecipe()

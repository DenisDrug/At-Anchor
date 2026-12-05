#!/usr/bin/env python3
"""Validate the contents of a Buildozer Android APK.

Buildozer can silently install a host wheel from PyPI into the Android
Python bundle.  The APK then contains x86_64 ``.so`` files even though
the APK is built for ARM, and the app dies on the device with an
``EM_X86_64 instead of EM_AARCH64`` import error.

The KivyMD recipe also has to keep its ``.kv`` assets inside the bundle:
without them KivyMD widgets fail at runtime even when all native
libraries have the correct architecture.
"""

from __future__ import annotations

import gzip
import io
import struct
import sys
import tarfile
import zipfile

EM_386 = 3
EM_ARM = 40
EM_X86_64 = 62
EM_AARCH64 = 183

EXPECTED_MACHINE = {
    "arm64-v8a": EM_AARCH64,
    "armeabi-v7a": EM_ARM,
    "x86": EM_386,
    "x86_64": EM_X86_64,
}

# KivyMD 1.2.0 ships 36 .kv files.  The recipe is pinned, so a different
# count means package_data silently dropped files during the wheel build.
EXPECTED_KIVYMD_KV = 36


def elf_machine(data: bytes) -> int | None:
    if len(data) < 20 or data[:4] != b"\x7fELF":
        return None
    endian = "<" if data[5] == 1 else ">"
    return struct.unpack(endian + "H", data[18:20])[0]


def check_apk(path: str) -> list[str]:
    errors: list[str] = []

    with zipfile.ZipFile(path) as apk:
        names = apk.namelist()
        abis = sorted(
            {
                name.split("/")[1]
                for name in names
                if name.startswith("lib/") and name.count("/") >= 2
            }
        )

        for abi in abis:
            expected = EXPECTED_MACHINE.get(abi)
            if expected is None:
                continue

            for name in names:
                if not name.startswith(f"lib/{abi}/libpython"):
                    continue
                if not name.endswith(".so"):
                    continue
                machine = elf_machine(apk.read(name))
                if machine != expected:
                    errors.append(
                        f"{abi}: {name} has ELF machine {machine}, "
                        f"expected {expected}"
                    )

            bundle_name = f"lib/{abi}/libpybundle.so"
            if bundle_name not in names:
                continue

            try:
                tar_data = gzip.decompress(apk.read(bundle_name))
            except (OSError, EOFError) as exc:
                errors.append(f"{abi}: cannot decompress {bundle_name}: {exc}")
                continue

            try:
                with tarfile.open(fileobj=io.BytesIO(tar_data)) as bundle:
                    members = bundle.getmembers()
                    kivymd_kv = [
                        member.name
                        for member in members
                        if member.isfile()
                        and member.name.endswith(".kv")
                        and "/kivymd/" in member.name
                    ]
                    if len(kivymd_kv) != EXPECTED_KIVYMD_KV:
                        errors.append(
                            f"{abi}: expected {EXPECTED_KIVYMD_KV} KivyMD .kv "
                            f"files in {bundle_name}, found {len(kivymd_kv)}"
                        )

                    for member in members:
                        if not member.isfile() or not member.name.endswith(".so"):
                            continue
                        fileobj = bundle.extractfile(member)
                        if fileobj is None:
                            continue
                        machine = elf_machine(fileobj.read(20))
                        if machine is None:
                            continue
                        if machine != expected:
                            errors.append(
                                f"{abi}: {member.name} has ELF machine "
                                f"{machine}, expected {expected}"
                            )
            except tarfile.TarError as exc:
                errors.append(f"{abi}: cannot read {bundle_name}: {exc}")

    return errors


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: check_apk.py <apk> [...]", file=sys.stderr)
        return 2

    failed = False
    for path in sys.argv[1:]:
        errors = check_apk(path)
        if errors:
            failed = True
            print(f"{path}: FAIL")
            for error in errors[:20]:
                print(f"  {error}")
            if len(errors) > 20:
                print(f"  ... and {len(errors) - 20} more")
        else:
            print(f"{path}: OK")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

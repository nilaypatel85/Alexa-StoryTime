"""oscrypto 1.3.0 (pulled in by ask-sdk) can't parse OpenSSL 3.x versions like "3.0.15".
Widen its version regex. Fails loudly if the file isn't as expected."""
import sysconfig
from pathlib import Path

f = Path(sysconfig.get_paths()["purelib"]) / "oscrypto/_openssl/_libcrypto_cffi.py"
src = f.read_text()
old = r"'\\b(\\d\\.\\d\\.\\d[a-z]*)\\b'"
new = r"'\\b(\\d+\\.\\d+\\.\\d+[a-z]*)\\b'"
if new in src:
    print("already patched")
else:
    assert old in src, "oscrypto source changed; patch needs updating"
    f.write_text(src.replace(old, new))
    print("patched oscrypto")

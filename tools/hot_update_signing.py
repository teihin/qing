#!/usr/bin/env python3
"""热更新清单离线签名工具（ECDSA P-256 + SHA-256）。

- 私钥 .hot-update-signing-key.pem 随个人私有 Git 仓库保存备份，不进入热更新 ZIP 或上传部署包；
- 生成脚本会为 project.manifest / version.manifest 各写一个同名 .sig 文件；
- 客户端（QingHotUpdateGuard）内置公钥，启动/更新前验证签名，再按签名清单校验文件。

用法：
  python3 tools/hot_update_signing.py --init        # 首次生成私钥并打印公钥 Base64
  python3 tools/hot_update_signing.py --public-key  # 打印公钥 Base64（应与客户端一致）
  python3 tools/hot_update_signing.py --sign   DIR  # 为 DIR 下两个 manifest 生成 .sig
  python3 tools/hot_update_signing.py --verify DIR  # 校验签名（使用私钥推导的公钥）
"""
from __future__ import annotations

import argparse
import base64
import os
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KEY_PATH = Path(os.environ.get("QING_HOT_UPDATE_SIGN_KEY", str(ROOT / ".hot-update-signing-key.pem")))
MANIFEST_NAMES = ("project.manifest", "version.manifest")
# 与 Android QingHotUpdateGuard.HOT_UPDATE_PUBLIC_KEY_DER_BASE64 完全一致。
# 私钥丢失时无法重新生成同一密钥，只能从备份恢复；更换密钥必须同时重发 APK。
EXPECTED_PUBLIC_KEY_DER_BASE64 = "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEDzPUziV+P+/WpKaMPIiSiPgLHb4fnZSD0pK6Y8aOSRwNWHFkANJw/tzOrLNjUbFu09/xXQPubmWkf0YggOw2/A=="


def load_private_key(path: Path = DEFAULT_KEY_PATH, enforce_pinned: bool = None):
    if not path.is_file():
        raise FileNotFoundError(
            "缺少热更新签名私钥 %s；请从安全备份恢复（客户端已固定对应公钥，不能重新生成替换）" % path
        )
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    if enforce_pinned is None:
        enforce_pinned = Path(path).resolve() == DEFAULT_KEY_PATH.resolve()
    if enforce_pinned and public_key_der_b64(key) != EXPECTED_PUBLIC_KEY_DER_BASE64:
        raise ValueError(
            "热更新签名私钥与客户端内置公钥不一致，拒绝使用；请恢复正确的私钥备份，"
            "或同步更新 QingHotUpdateGuard 公钥并重新发布 APK"
        )
    return key


def public_key_der_b64(private_key) -> str:
    der = private_key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return base64.b64encode(der).decode("ascii")


MANIFEST_CANONICAL_HEADER = b"QING-HOT-MANIFEST-V1\n"


CANONICAL_ROOT_KEYS = frozenset((
    "version", "packageUrl", "remoteManifestUrl", "remoteVersionUrl",
    "searchPaths", "assets", "updating",
))
CANONICAL_ROOT_REQUIRED = ("version", "packageUrl", "remoteManifestUrl", "remoteVersionUrl")
CANONICAL_ASSET_KEYS = frozenset(("size", "md5", "compressed", "downloadState"))
_HEX = frozenset("0123456789abcdefABCDEF")


def _canonical_string(value, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError("manifest 字段类型错误: " + label)
    return value


def canonical_manifest_bytes(manifest) -> bytes:
    """固定字段顺序的规范化文本，供 Python 签名与 Java 原生验签逐字节比对。

    安全约束：只接受生成器使用的字段。除 Cocos 运行时会写回的 updating /
    downloadState 外，出现任何未知字段（例如可改变下载路径的 path/group）都直接
    拒绝，防止攻击者往已签名 JSON 里塞入未被摘要覆盖的字段。
    """
    if not isinstance(manifest, dict):
        raise ValueError("manifest 根必须是对象")
    unknown_root = [key for key in manifest.keys() if key not in CANONICAL_ROOT_KEYS]
    if unknown_root:
        raise ValueError("manifest 含未知字段: %s" % ",".join(sorted(unknown_root)))
    for key in CANONICAL_ROOT_REQUIRED:
        if key not in manifest:
            raise ValueError("manifest 缺少字段: " + key)
    if "updating" in manifest and not isinstance(manifest["updating"], bool):
        raise ValueError("manifest.updating 必须是布尔值")

    lines = [MANIFEST_CANONICAL_HEADER.decode("ascii").rstrip("\n")]
    for key in CANONICAL_ROOT_REQUIRED:
        lines.append(key + "=" + _canonical_string(manifest[key], key))

    paths = manifest.get("searchPaths", [])
    if not isinstance(paths, list) or any(not isinstance(item, str) for item in paths):
        raise ValueError("manifest.searchPaths 必须是字符串数组")
    lines.append("searchPaths=" + "\x1f".join(paths))

    assets = manifest.get("assets", {})
    if not isinstance(assets, dict):
        raise ValueError("manifest.assets 必须是对象")
    keys = sorted(assets.keys())
    lines.append("assets=" + str(len(keys)))
    for key in keys:
        if not isinstance(key, str):
            raise ValueError("manifest asset key 必须是字符串")
        entry = assets[key]
        if not isinstance(entry, dict):
            raise ValueError("manifest asset 条目必须是对象: %s" % key)
        unknown_entry = [name for name in entry.keys() if name not in CANONICAL_ASSET_KEYS]
        if unknown_entry:
            raise ValueError("manifest asset 含未知字段 %s: %s" % (key, ",".join(sorted(unknown_entry))))
        md5 = _canonical_string(entry.get("md5"), key + ".md5")
        if len(md5) != 32 or any(ch not in _HEX for ch in md5):
            raise ValueError("manifest asset md5 非法: %s" % key)
        size = entry.get("size")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ValueError("manifest asset size 非法: %s" % key)
        compressed = entry.get("compressed", False)
        if not isinstance(compressed, bool):
            raise ValueError("manifest asset compressed 必须是布尔值: %s" % key)
        if "downloadState" in entry:
            state = entry["downloadState"]
            if isinstance(state, bool) or not isinstance(state, int):
                raise ValueError("manifest asset downloadState 非法: %s" % key)
        lines.append("%s\t%d\t%s\t%s" % (key, size, md5.lower(), "1" if compressed else "0"))
    return ("\n".join(lines) + "\n").encode("utf-8")

def sign_manifest_dict(private_key, manifest) -> str:
    return sign_bytes(private_key, canonical_manifest_bytes(manifest))


def sign_bytes(private_key, data: bytes) -> str:
    signature = private_key.sign(data, ec.ECDSA(hashes.SHA256()))
    return base64.b64encode(signature).decode("ascii")


def sign_manifest_file(path: Path, private_key) -> Path:
    import json
    manifest = json.loads(path.read_text(encoding="utf-8"))
    sig = sign_manifest_dict(private_key, manifest)
    sig_path = Path(str(path) + ".sig")
    sig_path.write_text(sig + "\n", encoding="ascii")
    return sig_path


def sign_directory(directory: Path, private_key) -> list[Path]:
    written = []
    for name in MANIFEST_NAMES:
        manifest = directory / name
        if not manifest.is_file():
            raise FileNotFoundError("缺少清单文件: %s" % manifest)
        written.append(sign_manifest_file(manifest, private_key))
    return written


def verify_manifest_file(path: Path, public_key) -> None:
    import json
    sig_path = Path(str(path) + ".sig")
    if not sig_path.is_file():
        raise FileNotFoundError("缺少签名文件: %s" % sig_path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    sig = base64.b64decode(sig_path.read_text(encoding="ascii").strip())
    try:
        public_key.verify(sig, canonical_manifest_bytes(manifest), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature as exc:
        raise ValueError("清单签名无效: %s" % path) from exc


def verify_directory(directory: Path, public_key) -> None:
    for name in MANIFEST_NAMES:
        verify_manifest_file(directory / name, public_key)


def init_key(path: Path = DEFAULT_KEY_PATH) -> str:
    is_default = Path(path).resolve() == DEFAULT_KEY_PATH.resolve()
    if path.exists():
        key = load_private_key(path, enforce_pinned=is_default)
        return public_key_der_b64(key)
    if is_default:
        raise RuntimeError(
            "固定签名私钥缺失：请从安全备份恢复 %s；客户端已固定公钥，不能用新密钥替代" % path
        )
    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(pem)
    return public_key_der_b64(key)


def ensure_signed_directory(directory: Path) -> None:
    """构建脚本调用：为已生成的清单写签名，并立即自检。私钥缺失时直接失败。"""
    key = load_private_key()
    sign_directory(directory, key)
    verify_directory(directory, key.public_key())


def verify_signed_directory(directory: Path) -> None:
    key = load_private_key() if DEFAULT_KEY_PATH.is_file() else None
    if key is None:
        raise FileNotFoundError("缺少签名私钥，无法校验签名")
    verify_directory(directory, key.public_key())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true", help="生成私钥（已存在则只打印公钥）")
    parser.add_argument("--public-key", action="store_true", help="打印公钥 Base64")
    parser.add_argument("--sign", metavar="DIR")
    parser.add_argument("--verify", metavar="DIR")
    parser.add_argument("--key", metavar="PATH", default=str(DEFAULT_KEY_PATH))
    args = parser.parse_args()
    key_path = Path(args.key)
    if args.init:
        pub = init_key(key_path)
        print("密钥文件:", key_path)
        print("公钥 DER Base64:", pub)
        return 0
    if args.public_key:
        print(public_key_der_b64(load_private_key(key_path)))
        return 0
    if args.sign:
        key = load_private_key(key_path)
        sign_directory(Path(args.sign), key)
        verify_directory(Path(args.sign), key.public_key())
        print("签名并自检通过:", args.sign)
        return 0
    if args.verify:
        key = load_private_key(key_path)
        verify_directory(Path(args.verify), key.public_key())
        print("签名校验通过:", args.verify)
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())

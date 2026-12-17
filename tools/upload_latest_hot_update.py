#!/usr/bin/env python3
"""Upload the latest generated hot-update deployment directory through SFTP."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import hot_update_signing
from pathlib import Path, PurePosixPath


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "hot-update-output"
DEFAULT_CONFIG = PROJECT_ROOT / ".hot-update-upload-config.json"
DEFAULTS = {
    "host": "154.37.155.17",
    "port": 2233,
    "user": "client_update",
    "identity_file": "~/.ssh/id_ed25519_newserver",
    "remote_dir": "/www/html/_incoming",
}
VERSION_RE = re.compile(r"^\d+(?:\.\d+)*$")
DEPLOY_VERIFY_TIMEOUT_SECONDS = 90
DEPLOY_VERIFY_INTERVAL_SECONDS = 3


def load_config(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"上传配置读取失败 {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"上传配置格式错误: {path}")
    return data


def write_config(path: Path, config: dict) -> None:
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prompt_value(label: str, current: str) -> str:
    if not sys.stdin.isatty():
        return current
    value = input(f"{label} [{current}]（直接回车保持不变）: ").strip()
    return value or current


def normalize_remote_dir(value: str) -> str:
    value = value.strip().replace("\\", "/")
    if not value.startswith("/"):
        value = "/" + value
    value = value.rstrip("/") or "/"
    if any(part in {"", ".", ".."} for part in value.split("/")[1:]):
        raise ValueError(f"服务器目录格式不正确: {value}")
    return value


def version_key(value: str) -> tuple[int, ...]:
    if not VERSION_RE.fullmatch(value):
        raise ValueError(f"版本号格式错误: {value}")
    return tuple(int(part) for part in value.split("."))


def find_latest_version(output_dir: Path) -> tuple[str, Path, dict]:
    candidates = []
    if not output_dir.is_dir():
        raise RuntimeError(f"热更新输出目录不存在，请先生成热更新包: {output_dir}")
    for directory in output_dir.iterdir():
        manifest_path = directory / "project.manifest"
        version_path = directory / "version.manifest"
        if not directory.is_dir() or not manifest_path.is_file() or not version_path.is_file():
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            version = str(manifest["version"])
            key = version_key(version)
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            continue
        if directory.name != version:
            continue
        if not (directory / "src").is_dir() or not (directory / "assets").is_dir():
            continue
        candidates.append((key, version, directory, manifest))
    if not candidates:
        raise RuntimeError(f"没有找到完整的热更新版本目录: {output_dir}")
    _, version, directory, manifest = max(candidates, key=lambda item: item[0])
    return version, directory, manifest


def sftp_quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def find_and_validate_archive(output_dir: Path, version: str) -> tuple[Path, int, int]:
    archive_path = output_dir / f"ver_{version.replace('.', '_')}.zip"
    if not archive_path.is_file():
        raise RuntimeError(f"版本 ZIP 不存在，请重新生成热更新包: {archive_path}")
    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            entries = [info for info in archive.infolist() if not info.is_dir()]
            names = {info.filename for info in entries}
            unwanted = [
                info.filename
                for info in entries
                if any(
                    part == ".DS_Store" or part.startswith("._")
                    for part in PurePosixPath(info.filename).parts
                )
            ]
            if unwanted:
                raise RuntimeError(
                    f"版本 ZIP 含有 {len(unwanted)} 个 macOS 隐藏文件，请重新生成: {archive_path}"
                )
            required = {"project.manifest", "version.manifest", "project.manifest.sig", "version.manifest.sig"}
            if not required.issubset(names) or not any(name.startswith("src/") for name in names) or not any(
                name.startswith("assets/") for name in names
            ):
                raise RuntimeError(f"版本 ZIP 内容不完整: {archive_path}")
            return archive_path, len(entries), sum(info.file_size for info in entries)
    except zipfile.BadZipFile as exc:
        raise RuntimeError(f"版本 ZIP 已损坏: {archive_path}") from exc


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f} 秒"
    minutes, remain = divmod(int(seconds), 60)
    return f"{minutes} 分 {remain} 秒"


def format_speed(byte_count: int, seconds: float) -> str:
    if seconds <= 0:
        return "0.00 MB/s"
    return f"{byte_count / seconds / 1024 / 1024:.2f} MB/s"


def build_sftp_batch(archive_path: Path, version: str, remote_dir: str) -> str:
    remote_root = PurePosixPath(remote_dir)
    remote_name = f"ver_{version.replace('.', '_')}.zip"
    final_path = remote_root / remote_name
    temporary_path = remote_root / f".{remote_name}.uploading"
    lines = [
        # 批处理模式下 sftp 默认关闭进度显示，显式打开后会输出
        # 百分比 / 已传大小 / 实时速率 / ETA。
        "progress",
        f"-rm {sftp_quote(str(temporary_path))}",
        f"put {sftp_quote(str(archive_path))} {sftp_quote(str(temporary_path))}",
        f"rename {sftp_quote(str(temporary_path))} {sftp_quote(str(final_path))}",
        "bye",
    ]
    return "\n".join(lines) + "\n"


def build_default_unzip_command(remote_dir: str, version: str) -> str:
    """脚本自带的解压命令：解压到临时目录后原子替换 /up，并把 ZIP 归档到 _processed。

    不依赖服务器上是否存在解压脚本（该机器上的 /www 根目录会被外部清理）。
    上传成功后 _processed 只保留最新两份 ZIP（当前版 + 上一版），
    留一份可回退快照，避免历史包长期堆积占用磁盘。
    """
    zip_path = f"{remote_dir.rstrip('/')}/ver_{version.replace('.', '_')}.zip"
    return (
        "set -e; cd /www/html; "
        "rm -rf .extracting/up.new .extracting/up.old; "
        "mkdir -p .extracting/up.new; "
        f"unzip -oq {zip_path} -d .extracting/up.new; "
        "if [ -d up ]; then mv up .extracting/up.old; fi; "
        "mv .extracting/up.new up; "
        "rm -rf .extracting/up.old; "
        f"mv {zip_path} _processed/; "
        "cd _processed; "
        "ls -1t ver_*.zip 2>/dev/null | sed '1,2d' | xargs -r rm -f; "
        "cd .."
    )



def upload_via_ssh_stream(host: str, port: int, user: str, identity_file: Path,
                         archive_path: Path, remote_path: str) -> None:
    """SFTP 不可用时的兜底：用 ssh 把 ZIP 流式写到远端，并显示进度。

    服务器 /dev/null 被破坏时 sftp-server 起不来（Connection closed / 255），
    这条通道只走 ssh + cat，不受影响；进度在本地按已发送字节统计。
    """
    remote_part = remote_path + ".part"
    script = (f"cat > {remote_part} && mv {remote_part} {remote_path}"
              f" && md5sum {remote_path}")
    total_bytes = archive_path.stat().st_size
    local_md5 = hashlib.md5(archive_path.read_bytes()).hexdigest()
    print("SFTP 通道不可用，改用 ssh 流式上传（显示进度）……", flush=True)
    command = [
        "ssh", "-p", str(port), "-i", str(identity_file),
        "-o", "ServerAliveInterval=15",
        f"{user}@{host}", script,
    ]
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    interactive = sys.stderr.isatty()
    started = time.monotonic()
    sent = 0
    last_render = 0.0
    last_hint = 0.0
    chunk_size = 256 * 1024
    try:
        with archive_path.open("rb") as stream:
            while True:
                chunk = stream.read(chunk_size)
                if not chunk:
                    break
                process.stdin.write(chunk)
                process.stdin.flush()
                sent += len(chunk)
                now = time.monotonic()
                percent_hint = sent * 100.0 / total_bytes if total_bytes else 100.0
                if interactive:
                    if now - last_render < 0.15 and sent < total_bytes:
                        continue
                else:
                    step_ok = sent >= total_bytes or (percent_hint - last_hint) >= 5
                    if not step_ok:
                        continue
                last_render = now
                elapsed = max(now - started, 0.001)
                speed = sent / elapsed
                percent = sent * 100.0 / total_bytes if total_bytes else 100.0
                remain = (total_bytes - sent) / speed if speed > 0 else 0
                line = (
                    f"[上传 {percent:6.2f}%] {sent / 1024 / 1024:8.2f}/"
                    f"{total_bytes / 1024 / 1024:.2f} MB  "
                    f"{format_speed(sent, elapsed)}  剩余 {format_duration(remain)}"
                )
                last_hint = percent_hint
                if interactive:
                    sys.stdout.write("\r" + line)
                else:
                    sys.stdout.write(line + "\n")
                sys.stdout.flush()
    finally:
        try:
            process.stdin.close()
        except Exception:
            pass
    stdout, stderr = process.communicate()
    if interactive:
        sys.stdout.write("\n")
    if process.returncode != 0:
        detail = stderr.decode("utf-8", "ignore").strip()[:300]
        raise RuntimeError(f"ssh 流式上传失败，退出码: {process.returncode} {detail}")
    remote_md5 = ""
    for token in stdout.decode("utf-8", "ignore").split():
        if len(token) == 32 and all(c in "0123456789abcdefABCDEF" for c in token):
            remote_md5 = token.lower()
            break
    if remote_md5 and remote_md5 != local_md5:
        raise RuntimeError(f"上传后 MD5 不一致：本地 {local_md5}，远端 {remote_md5}")
    elapsed = max(time.monotonic() - started, 0.001)
    print(f"ZIP 传输完成：{total_bytes / 1024 / 1024:.2f} MB"
          f"，耗时 {format_duration(elapsed)}，平均 {format_speed(total_bytes, elapsed)}"
          f"{ '，MD5 校验一致' if remote_md5 else '' }",
          flush=True)


def run_remote_ssh(host: str, port: int, user: str, identity_file: Path, command_text: str, purpose: str) -> None:
    """在服务器上执行一条命令（不依赖服务器端的定时任务）。"""
    command = [
        "ssh",
        "-p",
        str(port),
        "-i",
        str(identity_file),
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "ConnectTimeout=15",
        f"{user}@{host}",
        command_text,
    ]
    print(f"\n{purpose}：{command_text}", flush=True)
    result = subprocess.run(command, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"{purpose}失败，退出码: {result.returncode}")
    print(f"{purpose}完成。", flush=True)


def fetch_http(url: str, attempt: int) -> bytes:
    separator = "&" if "?" in url else "?"
    cache_busted_url = f"{url}{separator}_deploy_verify={time.time_ns()}-{attempt}"
    request = urllib.request.Request(
        cache_busted_url,
        headers={"User-Agent": "QingHotUpdateVerifier/1.0", "Cache-Control": "no-cache"},
    )
    with urllib.request.urlopen(request, timeout=12) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}: {url}")
        return response.read()


def choose_sample_assets(assets: dict, count: int = 5) -> list[str]:
    names = sorted(assets)
    if len(names) <= count:
        return names
    return [names[round(index * (len(names) - 1) / (count - 1))] for index in range(count)]


def verify_deployment(version: str, local_manifest: dict) -> None:
    package_url = str(local_manifest.get("packageUrl", "")).rstrip("/")
    if not package_url.startswith(("http://", "https://")):
        raise RuntimeError(f"Manifest packageUrl 不是有效 HTTP 地址: {package_url}")
    local_assets = local_manifest.get("assets")
    if not isinstance(local_assets, dict) or not local_assets:
        raise RuntimeError("本地 project.manifest 没有有效资源清单")

    deadline = time.monotonic() + DEPLOY_VERIFY_TIMEOUT_SECONDS
    attempt = 0
    last_error = "服务器尚未返回结果"
    print("\n开始校验服务器自动解压与文件替换：", flush=True)
    while time.monotonic() < deadline:
        attempt += 1
        try:
            version_data = json.loads(
                fetch_http(f"{package_url}/version.manifest", attempt).decode("utf-8")
            )
            if str(version_data.get("version")) != version:
                raise RuntimeError(
                    f"远端版本仍为 {version_data.get('version')}，等待替换为 {version}"
                )

            project_data = json.loads(
                fetch_http(f"{package_url}/project.manifest", attempt).decode("utf-8")
            )
            if str(project_data.get("version")) != version:
                raise RuntimeError(
                    f"远端 project.manifest 版本仍为 {project_data.get('version')}"
                )
            remote_assets = project_data.get("assets")
            if remote_assets != local_assets:
                remote_count = len(remote_assets) if isinstance(remote_assets, dict) else 0
                raise RuntimeError(
                    f"远端资源清单尚未完整替换（本地 {len(local_assets)}，远端 {remote_count}）"
                )

            sample_names = choose_sample_assets(local_assets)
            for sample_index, name in enumerate(sample_names, start=1):
                quoted_name = urllib.parse.quote(name, safe="/")
                content = fetch_http(
                    f"{package_url}/{quoted_name}", attempt * 10 + sample_index
                )
                expected = local_assets[name]
                actual_md5 = hashlib.md5(content).hexdigest()
                if len(content) != int(expected["size"]) or actual_md5 != expected["md5"]:
                    raise RuntimeError(f"远端抽检文件不一致: {name}")

            print(f"  版本清单: {version} ✓")
            print(f"  项目清单: {len(local_assets)} 项资源完全一致 ✓")
            print(f"  远端资源: 抽检 {len(sample_names)} 项大小与 MD5 一致 ✓")
            return
        except (
            OSError,
            RuntimeError,
            ValueError,
            KeyError,
            json.JSONDecodeError,
            urllib.error.URLError,
        ) as exc:
            last_error = str(exc)
            remaining = max(0, int(deadline - time.monotonic()))
            print(f"\r  等待服务器处理（剩余约 {remaining}s）：{last_error[:100]:<100}", end="", flush=True)
            time.sleep(min(DEPLOY_VERIFY_INTERVAL_SECONDS, max(0, deadline - time.monotonic())))

    print()
    raise RuntimeError(
        f"上传完成，但服务器在 {DEPLOY_VERIFY_TIMEOUT_SECONDS} 秒内未通过部署校验: {last_error}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="通过 SFTP 上传最新热更新部署文件")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--host")
    parser.add_argument("--port", type=int)
    parser.add_argument("--user")
    parser.add_argument("--identity-file")
    parser.add_argument("--remote-dir")
    args = parser.parse_args()

    config_path = args.config.resolve()
    stored = {**DEFAULTS, **load_config(config_path)}
    host = args.host or prompt_value("SFTP 服务器", str(stored["host"]))
    port_text = str(args.port) if args.port is not None else prompt_value("SFTP 端口", str(stored["port"]))
    user = args.user or prompt_value("SFTP 用户", str(stored["user"]))
    identity_text = args.identity_file or prompt_value("SSH 密钥", str(stored["identity_file"]))
    configured_remote_dir = str(stored["remote_dir"])
    if args.remote_dir is None and configured_remote_dir in {"/up", "/_incoming", "/html/_incoming"}:
        configured_remote_dir = "/www/html/_incoming"
    remote_dir = normalize_remote_dir(args.remote_dir or prompt_value("服务器上传目录", configured_remote_dir))

    try:
        port = int(port_text)
    except ValueError as exc:
        raise ValueError(f"SFTP 端口必须是数字: {port_text}") from exc
    if not 1 <= port <= 65535:
        raise ValueError(f"SFTP 端口超出范围: {port}")
    identity_file = Path(os.path.expanduser(identity_text)).resolve()
    if not identity_file.is_file():
        raise RuntimeError(f"SSH 密钥不存在: {identity_file}")

    version, version_dir, manifest = find_latest_version(args.output_dir.resolve())
    # 未签名/签名损坏的热更新禁止上传（客户端只信任离线签名清单）。
    try:
        hot_update_signing.verify_directory(version_dir, hot_update_signing.load_private_key().public_key())
    except Exception as exc:
        raise RuntimeError(f"热更新清单签名校验失败，拒绝上传: {exc}") from exc
    package_url = manifest.get("packageUrl", "")

    raw_config = load_config(config_path)
    # 解压方式的优先级：显式命令 > 内置解压（remote_unzip=true）> 交给服务器端自行解压。
    remote_unzip_command = str(raw_config.get("remote_unzip_command") or "").strip()
    if not remote_unzip_command and raw_config.get("remote_unzip"):
        remote_unzip_command = build_default_unzip_command(remote_dir, version)
    config = {
        "host": host,
        "port": port,
        "user": user,
        "identity_file": identity_text,
        "remote_dir": remote_dir,
    }
    # 只覆盖这几个连接参数，保留 remote_unzip_command 这类自定义键。
    write_config(config_path, {**raw_config, **config})

    batch_path = None
    try:
        archive_path, file_count, total_bytes = find_and_validate_archive(
            args.output_dir.resolve(), version
        )
        batch_text = build_sftp_batch(archive_path, version, remote_dir)

        archive_bytes = archive_path.stat().st_size
        print("\n准备上传最新热更新压缩包：")
        print(f"  版本: {version}")
        print(f"  本地目录: {version_dir}")
        print(f"  归档文件数: {file_count}")
        print(f"  原始总大小: {total_bytes / 1024 / 1024:.2f} MB")
        print(f"  ZIP 大小: {archive_bytes / 1024 / 1024:.2f} MB")
        print(f"  Manifest 地址: {package_url}")
        print(f"  SFTP 目标: {user}@{host}:{remote_dir}")
        if remote_unzip_command:
            print(f"  解压方式: 上传后由本机触发 {remote_unzip_command}")
        else:
            print("  解压方式: 服务器端自动解压（本脚本不干预）")

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", prefix="qing-sftp-", suffix=".txt", delete=False) as stream:
            stream.write(batch_text)
            batch_path = Path(stream.name)
        command = [
            "sftp",
            "-b",
            str(batch_path),
            "-i",
            str(identity_file),
            "-P",
            str(port),
            f"{user}@{host}",
        ]
        if not sys.stderr.isatty():
            print("提示：当前输出不是交互终端，实时进度不会被刷新；请在终端窗口内运行本脚本。")
        print("\n开始上传 ZIP（下方为实时进度、速率与剩余时间）；上传完成后解压替换 /up ...\n", flush=True)
        upload_started = time.monotonic()
        result = subprocess.run(command, check=False)
        upload_elapsed = max(time.monotonic() - upload_started, 0.001)
        if result.returncode != 0:
            # 常见于服务器 /dev/null 被破坏：sftp-server 无法启动，连接直接被关。
            # 退回到 ssh 流式写入，功能等价，只是没有进度条。
            print(f"\nSFTP 失败（退出码 {result.returncode}），尝试 ssh 兜底上传……", flush=True)
            upload_via_ssh_stream(host, port, user, identity_file, archive_path,
                                  f"{remote_dir.rstrip('/')}/ver_{version.replace('.', '_')}.zip")
        print(
            f"\n[上传 1/1  100.00%] ZIP 传输完成：{archive_bytes / 1024 / 1024:.2f} MB"
            f"，耗时 {format_duration(upload_elapsed)}，平均 {format_speed(archive_bytes, upload_elapsed)}"
        )
    finally:
        if batch_path is not None:
            batch_path.unlink(missing_ok=True)

    if remote_unzip_command:
        run_remote_ssh(host, port, user, identity_file, remote_unzip_command, "服务器端解压")

    verify_deployment(version, manifest)
    print(f"\n上传并部署成功：版本 {version} 已解压并替换到 {package_url}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"\n上传失败: {exc}", file=sys.stderr)
        raise SystemExit(1)
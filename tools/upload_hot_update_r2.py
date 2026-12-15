#!/usr/bin/env python3
"""把热更资源同步到 Cloudflare R2（S3 兼容）。

用法：
  R2_ACCOUNT_ID=xxx R2_ACCESS_KEY=xxx R2_SECRET_KEY=xxx \
  R2_BUCKET=qing-hotup \
  /tmp/ossenv/bin/python tools/upload_hot_update_r2.py [--dry-run] [--prefix up]

设计：
- 只上传有变化的文件（按本地 mtime + 远端 size 粗判），避免每次全量。
- 不打印任何密钥。
- 上传后可选校验（--verify）：抽样比对 md5。
"""
import argparse
import hashlib
import os
import sys
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

CONTENT_TYPES = {
    '.json': 'application/json; charset=utf-8',
    '.manifest': 'text/cache-manifest; charset=utf-8',
    '.jsc': 'application/javascript',
    '.js': 'application/javascript',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.ttf': 'font/ttf',
    '.otf': 'font/otf',
    '.mp3': 'audio/mpeg',
    '.wav': 'audio/wav',
    '.ogg': 'audio/ogg',
    '.mp4': 'video/mp4',
}


def content_type(path: Path) -> str:
    return CONTENT_TYPES.get(path.suffix.lower(), 'application/octet-stream')


def file_md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open('rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--src', default='build/jsb-link/hot-update', help='待上传目录')
    parser.add_argument('--prefix', default='up', help='R2 上的路径前缀')
    parser.add_argument('--dry-run', action='store_true', help='只统计不上传')
    parser.add_argument('--verify', type=int, default=5, help='上传后抽样校验数量；0 表示不校验')
    args = parser.parse_args()

    account = os.environ.get('R2_ACCOUNT_ID', '')
    key = os.environ.get('R2_ACCESS_KEY', '')
    secret = os.environ.get('R2_SECRET_KEY', '')
    bucket_name = os.environ.get('R2_BUCKET', '')
    if not all([account, key, secret, bucket_name]):
        print('缺少环境变量：R2_ACCOUNT_ID / R2_ACCESS_KEY / R2_SECRET_KEY / R2_BUCKET')
        return 2

    src = Path(args.src)
    if not src.is_dir():
        print(f'源目录不存在: {src}')
        return 2

    s3 = boto3.client(
        's3',
        endpoint_url=f'https://{account}.r2.cloudflarestorage.com',
        aws_access_key_id=key,
        aws_secret_access_key=secret,
        config=Config(signature_version='s3v4', retries={'max_attempts': 3}),
        region_name='auto',
    )

    files = [p for p in src.rglob('*') if p.is_file()]
    total_bytes = sum(p.stat().st_size for p in files)
    print(f'待处理 {len(files)} 个文件，合计 {total_bytes/1024/1024:.1f} MB')

    # 远端已有对象（只列前缀，拿 size 做粗判）
    remote = {}
    try:
        paginator = s3.get_paginator('list_objects_v2')
        for page in paginator.paginate(Bucket=bucket_name, Prefix=args.prefix + '/'):
            for obj in page.get('Contents', []):
                remote[obj['Key']] = obj['Size']
    except ClientError as exc:
        print('列举远端失败:', exc.response.get('Error', {}).get('Code'))
        return 1

    uploaded = skipped = 0
    for path in files:
        rel = path.relative_to(src).as_posix()
        key_name = f'{args.prefix}/{rel}'
        size = path.stat().st_size
        if remote.get(key_name) == size:
            skipped += 1
            continue
        if args.dry_run:
            uploaded += 1
            continue
        s3.upload_file(
            str(path), bucket_name, key_name,
            ExtraArgs={'ContentType': content_type(path), 'CacheControl': 'public, max-age=60'},
        )
        uploaded += 1
        if uploaded % 200 == 0:
            print(f'  已上传 {uploaded} / {len(files)}')

    print(f'完成：上传 {uploaded}，跳过 {skipped}（大小未变）')

    if args.verify and not args.dry_run:
        print('抽样校验:')
        import random
        sample = random.sample(files, min(args.verify, len(files)))
        for path in sample:
            rel = path.relative_to(src).as_posix()
            key_name = f'{args.prefix}/{rel}'
            try:
                obj = s3.get_object(Bucket=bucket_name, Key=key_name)
                data = obj['Body'].read()
            except ClientError as exc:
                print(f'  读取失败 {key_name}: {exc.response.get("Error", {}).get("Code")}')
                continue
            local = file_md5(path)
            remote_md5 = hashlib.md5(data).hexdigest()
            flag = 'OK ' if local == remote_md5 else 'MISMATCH'
            print(f'  {flag} {key_name}  {len(data)/1024:.0f}KB')
    return 0


if __name__ == '__main__':
    sys.exit(main())

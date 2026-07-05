"""服务检查 — GPU监控、端口探测、系统统计"""
import subprocess
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import psutil
import requests

log = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=8)


def get_gpu_stats():
    """Get GPU stats via nvidia-smi (subprocess, ~100ms)."""
    try:
        out = subprocess.check_output(
            ["nvidia-smi",
             "--query-gpu=index,name,memory.used,memory.total,utilization.gpu",
             "--format=csv,noheader,nounits"],
            timeout=5, stderr=subprocess.DEVNULL,
        ).decode().strip()
        gpus = []
        for line in out.split("\n"):
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 5:
                gpus.append({
                    "idx": parts[0],
                    "name": parts[1],
                    "mem_used": int(parts[2]),
                    "mem_total": int(parts[3]),
                    "util": int(parts[4]),
                })
        return gpus
    except FileNotFoundError:
        log.debug("nvidia-smi not found")
        return []
    except Exception as e:
        log.debug("GPU stats error: %s", e)
        return []


def get_system_stats():
    """Get CPU/mem/disk stats (non-blocking after first call)."""
    cpu = psutil.cpu_percent(interval=0)  # non-blocking, uses last measurement
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    return cpu, mem.percent, disk.percent, mem.available // (1024 ** 3)


def check_service(url, timeout=2):
    """Check if a service endpoint is alive."""
    try:
        base = url.split("/v1")[0] if "/v1" in url else url.rsplit("/", 1)[0]
        r = requests.get(f"{base}/health", timeout=timeout)
        return r.status_code == 200
    except requests.RequestException:
        try:
            r = requests.get(url, timeout=timeout)
            return r.status_code == 400
        except requests.RequestException:
            return False


def check_services_parallel(model_urls, timeout=2):
    """Check multiple services in parallel. Returns {url: bool}."""
    futures = {
        _executor.submit(check_service, url, timeout): url
        for url in model_urls
    }
    results = {}
    for future in as_completed(futures):
        url = futures[future]
        try:
            results[url] = future.result()
        except Exception:
            results[url] = False
    return results


def stat_color(value):
    """Return color hex for a 0-100 stat value."""
    if value > 80:
        return "#f87171"  # red
    if value > 50:
        return "#fbbf24"  # yellow
    return "#4ade80"  # green

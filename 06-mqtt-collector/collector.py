# -*- coding: utf-8 -*-
"""
设备数据采集服务与消息上报 —— 针对码上达 ¥22000 项目需求
============================================================
需求要点：
  1. 现场设备通过 MQTT 上报状态
  2. 完成主题订阅、报文解析、异常重连
  3. 解析后的数据写入时序库，按设备编号推送到业务平台
  4. 支持断线补传和重复报文去重
  5. 交付：服务端程序、配置说明、异常处理日志

本 demo 用内存队列模拟时序库和业务平台，MQTT 用 paho-mqtt。
没有 MQTT broker 时可用内置模拟器测试。
"""
import argparse
import hashlib
import json
import logging
import signal
import sys
import time
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / f"collector_{datetime.now():%Y%m%d}.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("collector")


# ============ 1. 报文解析 ============
class PayloadParser:
    """
    支持两种报文格式：
      A. JSON: {"device_id":"D001","ts":1700000000,"temp":25.3,"status":"ok"}
      B. 自定义文本: "D001|1700000000|25.3|ok"

    生产环境按实际协议扩展 parse() 即可。
    """

    REQUIRED = ("device_id", "ts")

    @staticmethod
    def parse(raw: bytes) -> dict | None:
        """解析报文，失败返回 None（调用方记录并跳过）"""
        try:
            text = raw.decode("utf-8").strip()
        except UnicodeDecodeError as e:
            log.warning(f"报文编码错误: {e}")
            return None

        if not text:
            return None

        # 尝试 JSON
        if text.startswith("{"):
            try:
                data = json.loads(text)
            except json.JSONDecodeError as e:
                log.warning(f"JSON 解析失败: {e} | raw={text[:100]}")
                return None
        else:
            # 尝试分隔符格式
            parts = text.split("|")
            if len(parts) < 2:
                log.warning(f"未知报文格式: {text[:100]}")
                return None
            data = {
                "device_id": parts[0],
                "ts": parts[1],
                "temp": parts[2] if len(parts) > 2 else None,
                "status": parts[3] if len(parts) > 3 else None,
            }

        # 必填字段校验
        for field in PayloadParser.REQUIRED:
            if field not in data or data[field] in (None, ""):
                log.warning(f"缺少必填字段 {field}: {text[:100]}")
                return None

        return data


# ============ 2. 重复报文去重 ============
class Deduplicator:
    """
    基于 (device_id + ts + 关键字段) 的哈希去重。
    用 OrderedDict 做 LRU，避免内存无限增长。
    """

    def __init__(self, max_size=10000):
        self.max_size = max_size
        self._seen = OrderedDict()
        self.hit = 0
        self.miss = 0

    def _key(self, data: dict) -> str:
        # 只取业务关键字段做指纹，忽略可能变化的元数据
        sig = f"{data['device_id']}|{data['ts']}|{data.get('temp')}|{data.get('status')}"
        return hashlib.md5(sig.encode()).hexdigest()

    def is_duplicate(self, data: dict) -> bool:
        k = self._key(data)
        if k in self._seen:
            self._seen.move_to_end(k)
            self.hit += 1
            return True
        self._seen[k] = time.time()
        self.miss += 1
        if len(self._seen) > self.max_size:
            self._seen.popitem(last=False)   # 淘汰最旧的
        return False

    def stats(self):
        total = self.hit + self.miss
        rate = self.hit / total * 100 if total else 0
        return {"total": total, "duplicates": self.hit, "unique": self.miss, "dedup_rate": f"{rate:.1f}%"}


# ============ 3. 断线补传队列 ============
class RetryQueue:
    """
    推送业务平台失败时入队，后台重试。
    支持指数退避和最大重试次数。
    """

    def __init__(self, max_retries=5, backoff_base=2):
        self.queue = []          # [(data, attempt, next_retry_at)]
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.dropped = 0

    def add(self, data: dict):
        self.queue.append([data, 0, time.time()])

    def due_items(self):
        """取出到期该重试的"""
        now = time.time()
        due = [item for item in self.queue if item[2] <= now]
        self.queue = [item for item in self.queue if item[2] > now]
        return due

    def requeue(self, data: dict, attempt: int):
        """重试失败，放回队列（退避）"""
        if attempt >= self.max_retries:
            self.dropped += 1
            log.error(f"超过最大重试次数，丢弃: device={data.get('device_id')} ts={data.get('ts')}")
            return False
        delay = self.backoff_base ** attempt
        self.queue.append([data, attempt + 1, time.time() + delay])
        return True

    def stats(self):
        return {"pending": len(self.queue), "dropped": self.dropped}


# ============ 4. 模拟时序库 + 业务平台 ============
class MockTimeSeriesDB:
    """模拟时序库写入"""

    def __init__(self):
        self.rows = []

    def write(self, data: dict) -> bool:
        # 生产环境：INSERT INTO ts_metrics(device_id, ts, ...) VALUES (...)
        self.rows.append(data)
        return True

    def stats(self):
        devices = set(r["device_id"] for r in self.rows)
        return {"rows": len(self.rows), "devices": len(devices)}


class MockBusinessPlatform:
    """模拟业务平台推送，可配置失败率用于测试重试"""

    def __init__(self, fail_rate=0.0):
        self.fail_rate = fail_rate
        self.sent = []
        import random
        self._rng = random.Random(7)

    def push(self, data: dict) -> bool:
        if self._rng.random() < self.fail_rate:
            return False
        self.sent.append(data)
        return True

    def stats(self):
        return {"sent": len(self.sent)}


# ============ 5. 采集服务主逻辑 ============
class CollectorService:
    def __init__(self, fail_rate=0.0):
        self.parser = PayloadParser()
        self.dedup = Deduplicator()
        self.retry = RetryQueue()
        self.tsdb = MockTimeSeriesDB()
        self.platform = MockBusinessPlatform(fail_rate)
        self.running = True
        self.reconnects = 0
        self.parsed_ok = 0
        self.parsed_fail = 0

    def handle_message(self, raw: bytes, topic: str = ""):
        """处理一条消息：解析 → 去重 → 入库 → 推送"""
        # 1. 解析
        data = self.parser.parse(raw)
        if data is None:
            self.parsed_fail += 1
            return
        self.parsed_ok += 1

        # 2. 去重
        if self.dedup.is_duplicate(data):
            log.debug(f"重复报文跳过: {data['device_id']} ts={data['ts']}")
            return

        # 3. 写时序库
        self.tsdb.write(data)

        # 4. 推送业务平台，失败入重试队列
        if not self.platform.push(data):
            log.warning(f"推送失败，入重试队列: {data['device_id']}")
            self.retry.add(data)

    def process_retries(self):
        """处理重试队列（定时调用）"""
        for item in self.retry.due_items():
            data, attempt, _ = item
            if self.platform.push(data):
                log.info(f"重试成功: {data['device_id']} (第 {attempt+1} 次)")
            else:
                self.retry.requeue(data, attempt)

    def stop(self, *_):
        log.info("收到停止信号，优雅退出")
        self.running = False

    def run_simulation(self, count=200, interval=0.01):
        """无 broker 时用模拟数据测试"""
        import random
        rng = random.Random(2026)
        devices = [f"D{i:03d}" for i in range(1, 6)]

        log.info(f"模拟模式：生成 {count} 条报文（含异常报文和重复报文）")
        for i in range(count):
            dev = rng.choice(devices)
            ts = int(time.time()) - rng.randint(0, 3600)

            roll = rng.random()
            if roll < 0.05:
                # 5% 畸形报文
                raw = b"garbage!!!"
            elif roll < 0.15:
                # 10% 重复报文（模拟设备重发）
                raw = json.dumps({"device_id": dev, "ts": ts, "temp": 25.0, "status": "ok"}).encode()
                self.handle_message(raw)
                # 故意再发一次
                raw = json.dumps({"device_id": dev, "ts": ts, "temp": 25.0, "status": "ok"}).encode()
            elif roll < 0.25:
                # 10% 文本格式
                raw = f"{dev}|{ts}|{rng.uniform(20,30):.1f}|ok".encode()
            else:
                # 正常 JSON
                raw = json.dumps({
                    "device_id": dev, "ts": ts,
                    "temp": round(rng.uniform(20, 30), 1),
                    "status": rng.choice(["ok", "warn"]),
                }).encode()

            self.handle_message(raw)
            if i % 20 == 0:
                self.process_retries()
            time.sleep(interval)

        # 最后处理完所有重试
        for _ in range(20):
            self.process_retries()
            time.sleep(0.05)

    def report(self):
        """输出统计报告（需求要求交付异常处理日志）"""
        log.info("=" * 55)
        log.info("采集服务统计")
        log.info("=" * 55)
        log.info(f"报文解析: 成功 {self.parsed_ok} / 失败 {self.parsed_fail}")
        log.info(f"去重: {self.dedup.stats()}")
        log.info(f"时序库: {self.tsdb.stats()}")
        log.info(f"业务平台: {self.platform.stats()}")
        log.info(f"重试队列: {self.retry.stats()}")
        log.info(f"重连次数: {self.reconnects}")


def main():
    ap = argparse.ArgumentParser(description="设备数据采集服务")
    ap.add_argument("--simulate", action="store_true", help="模拟模式（无需 MQTT broker）")
    ap.add_argument("--count", type=int, default=200, help="模拟报文数量")
    ap.add_argument("--fail-rate", type=float, default=0.1, help="模拟平台推送失败率")
    ap.add_argument("--broker", help="MQTT broker 地址，如 localhost:1883")
    ap.add_argument("--topic", default="devices/+/status", help="订阅主题")
    args = ap.parse_args()

    svc = CollectorService(fail_rate=args.fail_rate)
    signal.signal(signal.SIGINT, svc.stop)

    if args.simulate:
        svc.run_simulation(args.count)
        svc.report()
        return

    if not args.broker:
        print("需要 --simulate 或 --broker")
        sys.exit(1)

    # 真实 MQTT 模式
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        print("需要: pip install paho-mqtt")
        sys.exit(1)

    host, _, port = args.broker.partition(":")
    port = int(port or 1883)

    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            log.info(f"已连接 {host}:{port}")
            client.subscribe(args.topic, qos=1)
            log.info(f"已订阅 {args.topic}")
        else:
            log.error(f"连接失败 rc={rc}")
            svc.reconnects += 1

    def on_disconnect(client, userdata, rc):
        if rc != 0:
            log.warning(f"意外断开 rc={rc}，将自动重连")
            svc.reconnects += 1

    def on_message(client, userdata, msg):
        svc.handle_message(msg.payload, msg.topic)

    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=30)  # 异常重连退避

    client.connect(host, port, keepalive=60)
    client.loop_start()

    try:
        while svc.running:
            svc.process_retries()
            time.sleep(1)
    finally:
        client.loop_stop()
        client.disconnect()
        svc.report()


if __name__ == "__main__":
    main()

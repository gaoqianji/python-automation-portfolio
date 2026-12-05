# 设备数据采集服务与消息上报

> 针对「MQTT 订阅、报文解析、异常重连、断线补传、重复去重」需求的完整实现。
> 附模拟模式，无 broker 也能验证全部逻辑。

## 需求对照

| 项目需求 | 本实现 |
|---|---|
| 主题订阅 | `paho-mqtt` 订阅 `devices/+/status`，QoS 1 |
| 报文解析 | 支持 JSON 和自定义分隔符两种格式，畸形报文记录并跳过 |
| 异常重连 | `reconnect_delay_set(1, 30)` 指数退避，断线自动重连 |
| 写入时序库 | `MockTimeSeriesDB`（生产替换为实际 TSDB） |
| 按设备推送到业务平台 | `MockBusinessPlatform`（生产替换为实际 HTTP/MQ） |
| 断线补传 | `RetryQueue` 指数退避重试，最大 5 次 |
| 重复报文去重 | 设备号+时间戳+关键字段 MD5 指纹，LRU 防内存膨胀 |
| 异常处理日志 | 全部写入 `logs/collector_YYYYMMDD.log` |

## 快速开始

```bash
# 无 broker，用模拟模式验证全部逻辑
python collector.py --simulate --count 200 --fail-rate 0.15

# 真实 MQTT
pip install paho-mqtt
python collector.py --broker localhost:1883 --topic "devices/+/status"
```

## 实测输出

```
$ python collector.py --simulate --count 200 --fail-rate 0.15

[WARNING] 未知报文格式: garbage!!!
[WARNING] 推送失败，入重试队列: D001
[INFO] 重试成功: D005 (第 1 次)
[INFO] 重试成功: D001 (第 2 次)

=======================================================
采集服务统计
=======================================================
报文解析: 成功 197 / 失败 12
去重: {'total': 197, 'duplicates': 9, 'unique': 188, 'dedup_rate': '4.6%'}
时序库: {'rows': 188, 'devices': 5}
业务平台: {'sent': 186}
重试队列: {'pending': 2, 'dropped': 0}
```

## 核心设计

### 1. 报文解析：宽容但有底线

支持两种格式，生产环境按实际协议扩展 `PayloadParser.parse()`：

```python
# 格式 A：JSON
{"device_id":"D001","ts":1700000000,"temp":25.3,"status":"ok"}

# 格式 B：分隔符
D001|1700000000|25.3|ok
```

**容错策略**：
- 编码错误 → 记录并跳过，不中断服务
- JSON 格式错误 → 记录原始报文前 100 字符，便于排查
- 缺少必填字段 → 记录缺哪个字段
- **绝不因为一条坏报文崩溃**

### 2. 去重：指纹 + LRU

```python
sig = f"{device_id}|{ts}|{temp}|{status}"
key = md5(sig)
```

**为什么用指纹而不是完整报文**：设备可能带随机序列号或发送时间等无关字段，完整比对会漏掉真重复。

**为什么用 LRU**：内存有上限，10000 条后淘汰最旧的。设备重发通常发生在几秒内，不需要永久记住。

### 3. 断线补传：指数退避

```python
delay = backoff_base ** attempt   # 1, 2, 4, 8, 16 秒
```

**为什么不用固定间隔**：如果平台宕机，固定 1 秒重试会疯狂打接口。指数退避给平台恢复时间。

**最大重试 5 次**：超过就丢弃并记日志——总比无限堆积好。

### 4. 异常重连

```python
client.reconnect_delay_set(min_delay=1, max_delay=30)
```

paho-mqtt 内置重连，1 秒起、最长 30 秒间隔。每次重连计数，便于监控告警。

## 生产环境改造

| 本 demo | 生产环境 |
|---|---|
| `MockTimeSeriesDB` | InfluxDB / TDengine / TimescaleDB |
| `MockBusinessPlatform` | HTTP 接口 / 另一个 MQTT topic / Kafka |
| `--simulate` | 真实设备 |
| 控制台日志 | 日志收集系统（ELK / Loki） |

## 监控建议

上线后需要盯的指标：
- **解析失败率** > 5% → 协议可能变了
- **去重率** 突增 → 设备重发频繁，可能网络不稳
- **重试队列积压** 持续增长 → 业务平台出问题了
- **重连次数** 频繁 → 网络或 broker 不稳定

## 针对项目

**码上达「设备数据采集服务与消息上报开发」**（¥22000 / 25天 / 3人投递）

---

*2026-12-05*

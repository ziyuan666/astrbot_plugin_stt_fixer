# STT修复器 + 硅基流动语音转文字

[![version](https://img.shields.io/badge/version-2.1.0-green)](./metadata.yaml)

AstrBot 语音转文字一站式解决方案。修复 QQ 语音文件路径问题，集成硅基流动免费 ASR，填 API Key 即用。

---

## 它能做什么

1. **修复 QQ 语音路径**：QQ 传来的语音只有文件名没有真实路径，本插件自动从 `url` 或 `path` 字段下载/定位音频文件
2. **强制 16000Hz 归一化**：AMR/SILK 音频转 WAV 后自动重采样为 16000Hz PCM，兼容硅基流动 TeleSpeechASR
3. **自动注册 STT 驱动**：在面板填好 API Key，重启后自动往系统配置里写入「硅基流动STT」供应商并启用

---

## 快速开始

### 1. 获取 API Key

去 [硅基流动](https://cloud.siliconflow.cn) 注册，拿到 API Key。`TeleAI/TeleSpeechASR` 模型当前免费。

### 2. 安装插件

把 `astrbot_plugin_stt_fixer` 整个目录放到 AstrBot 的 `data/plugins/` 下，重启或热重载。

### 3. 填写配置

打开 AstrBot 面板 → 插件管理 → STT修复器 → 设置：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `stt_api_key` | 硅基流动 API Key | 空（必填） |
| `stt_model` | ASR 模型 | TeleAI/TeleSpeechASR |
| `stt_api_base` | API 端点 | https://api.siliconflow.cn/v1/audio/transcriptions |
| `enable_record_patch` | 修复 QQ 语音路径 | true |
| `enable_normalize_patch` | 强制归一化采样率 | true |
| `normalize_sample_rate` | 目标采样率 Hz | 16000 |

### 4. 重启 AstrBot（两次）

- **第一次重启**：插件读取配置，自动在系统里创建「硅基流动STT」供应商，并设为全局 STT 驱动
- **第二次重启**：STT 系统加载新驱动，语音转文字生效

> 为什么是两次？AstrBot 的插件初始化和 STT 驱动加载分属不同阶段，无法在同一次启动中完成自举。

---

## 工作流程

```
QQ语音消息
  └→ Record(file="xxx.amr", url="https://...", path="/app/.../xxx.amr")
       └→ [本插件] convert_to_file_path() → 优先本地path → 否则url下载
            └→ [本插件] AMR/SILK → WAV
                 └→ [本插件] ffmpeg 归一化 16000Hz PCM
                      └→ 硅基流动 TeleAI/TeleSpeechASR
                           └→ 返回文字 → AstrBot 正常回复
```

---

## 依赖

- **ffmpeg**（必须）：用于音频格式转换和重采样。通常已预装在 Linux 系统中。
- **硅基流动账号**（必须）：提供免费 ASR 额度。

---

## 常见问题

### Q: 填了 API Key 但语音还是没反应？

检查两步：
1. 是否已经重启了两次？第一次写配置，第二次生效。
2. 去面板「模型提供商」确认「硅基流动STT」是否存在且已启用。

### Q: 能用其他 ASR 吗？

可以。修改 `stt_api_base` 和 `stt_model` 即可。只要是 OpenAI-compatible 的 `/v1/audio/transcriptions` 接口都能接。`normalize_sample_rate` 可根据目标 ASR 要求调整。

### Q: 不想用自动配置怎么办？

把 `stt_api_key` 留空，插件就不会写系统配置。Record 路径补丁和归一化补丁仍然工作，你可以手动搭配其他 STT 驱动。

---

## 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| v2.1.0 | 2026-05-23 | 自动配置：填key即写系统供应商+选为STT驱动 |
| v2.0.0 | 2026-05-23 | 独立STT Provider，不依赖core文件 |
| v1.2.0 | 2026-05-23 | 加入 `_conf_schema.json`，面板可配置 |
| v1.0.0 | 2026-05-23 | 初始版本，Record补丁+归一化补丁 |

---

## 许可

MIT

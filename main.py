"""STT修复+硅基流动语音转文字 - 独立Provider，填配置即用"""
import os
import asyncio
import subprocess
import json
import uuid

from astrbot.api import logger
from astrbot.api.star import Context, Star, register


@register(
    "astrbot_plugin_stt_fixer",
    "NONO",
    "STT修复+硅基流动语音转文字 - 自包含STT驱动，填key即自动配置",
    "v2.1.0",
)
class STTFixer(Star):
    def __init__(self, context: Context, config: dict = None):
        super().__init__(context)
        self.config = config or {}
        self._apply_record_patch()
        self._register_stt_provider()
        self._auto_configure_stt()
        logger.info("[STTFixer] v2.1 已加载 (Record补丁 + 独立STT + 自动配置)")

    # ====== Record路径补丁 ======
    def _apply_record_patch(self):
        if not self.config.get("enable_record_patch", True):
            return
        try:
            import base64
            from astrbot.core.message.components import Record
            from astrbot.core.utils.io import download_image_by_url
            from astrbot.core.utils.astrbot_path import get_astrbot_temp_path

            async def _patched(self_ref):
                if not self_ref.file:
                    raise Exception("not a valid file")
                if self_ref.file.startswith("file:///"):
                    return self_ref.file[8:]
                if self_ref.file.startswith("http"):
                    return os.path.abspath(await download_image_by_url(self_ref.file))
                if self_ref.url and self_ref.url.startswith("http"):
                    return os.path.abspath(await download_image_by_url(self_ref.url))
                if self_ref.path and os.path.exists(self_ref.path):
                    return os.path.abspath(self_ref.path)
                if self_ref.file.startswith("base64://"):
                    bs64 = self_ref.file.removeprefix("base64://")
                    fp = os.path.join(get_astrbot_temp_path(), f"rec_{uuid.uuid4().hex}.jpg")
                    with open(fp, "wb") as f:
                        f.write(base64.b64decode(bs64))
                    return os.path.abspath(fp)
                if os.path.exists(self_ref.file):
                    return os.path.abspath(self_ref.file)
                raise Exception(f"not a valid file: {self_ref.file}")

            Record.convert_to_file_path = _patched
            logger.info("[STTFixer] Record补丁已应用")
        except Exception as e:
            logger.error(f"[STTFixer] Record补丁失败: {e}")

    # ====== 自动配置STT到系统 ======
    def _auto_configure_stt(self):
        """把插件配置自动写入cmd_config.json，并在STT设置中选用"""
        api_key = self.config.get("stt_api_key", "").strip()
        if not api_key:
            logger.info("[STTFixer] 未填写stt_api_key，跳过自动配置")
            return

        model = self.config.get("stt_model", "TeleAI/TeleSpeechASR")
        api_base = self.config.get("stt_api_base", "https://api.siliconflow.cn/v1/audio/transcriptions")
        sample_rate = self.config.get("normalize_sample_rate", 16000)

        config_path = "/AstrBot/data/config/cmd_config.json"
        alt_path = "/AstrBot/data/cmd_config.json"
        if not os.path.exists(config_path):
            config_path = alt_path

        try:
            with open(config_path, "r", encoding="utf-8-sig") as f:
                cfg = json.load(f)

            # 1. 添加/更新 provider 条目
            providers = cfg.setdefault("provider", [])
            found = False
            for p in providers:
                if p.get("id") == "siliconflow_stt_plugin":
                    p["enable"] = True
                    p["api_key"] = api_key
                    p["model"] = model
                    p["api_base"] = api_base
                    p["sample_rate"] = sample_rate
                    found = True
                    break
            if not found:
                providers.append({
                    "id": "siliconflow_stt_plugin",
                    "type": "siliconflow_stt_plugin",
                    "provider": "siliconflow_stt_plugin",
                    "provider_type": "speech_to_text",
                    "enable": True,
                    "api_key": api_key,
                    "model": model,
                    "api_base": api_base,
                    "sample_rate": sample_rate,
                })

            # 2. 设置STT全局provider
            stt_settings = cfg.setdefault("provider_stt_settings", {})
            stt_settings["enable"] = True
            stt_settings["provider_id"] = "siliconflow_stt_plugin"

            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            logger.info("[STTFixer] ✅ 已自动配置STT: siliconflow_stt_plugin")
        except Exception as e:
            logger.error(f"[STTFixer] 自动配置失败: {e}")

    # ====== 注册独立STT Provider ======
    def _register_stt_provider(self):
        try:
            from astrbot.core.provider.provider import STTProvider
            from astrbot.core.provider.entities import ProviderType
            from astrbot.core.provider.register import register_provider_adapter
            from astrbot.core.utils.astrbot_path import get_astrbot_temp_path
            from astrbot.core.utils.io import download_file
            from astrbot.core.utils.tencent_record_helper import tencent_silk_to_wav, convert_to_pcm_wav

            api_key = self.config.get("stt_api_key", "")
            model = self.config.get("stt_model", "TeleAI/TeleSpeechASR")
            api_base = self.config.get("stt_api_base", "https://api.siliconflow.cn/v1/audio/transcriptions")
            sample_rate = self.config.get("normalize_sample_rate", 16000)

            @register_provider_adapter(
                "siliconflow_stt_plugin",
                "硅基流动STT",
                provider_type=ProviderType.SPEECH_TO_TEXT,
            )
            class SiliconFlowSTTProvider(STTProvider):
                def __init__(self, pconfig: dict, psettings: dict):
                    super().__init__(pconfig, psettings)
                    self._api_key = pconfig.get("api_key", api_key)
                    self._model = pconfig.get("model", model)
                    self._api_base = pconfig.get("api_base", api_base)
                    self._sr = pconfig.get("sample_rate", sample_rate)

                async def initialize(self):
                    pass

                async def get_text(self, audio_url: str) -> str:
                    import aiohttp
                    local_path = audio_url
                    if audio_url.startswith("http"):
                        tmp = os.path.join(get_astrbot_temp_path(), f"stt_in_{uuid.uuid4().hex}.dat")
                        await download_file(audio_url, tmp)
                        local_path = tmp
                    if not os.path.exists(local_path):
                        return ""
                    with open(local_path, "rb") as f:
                        hdr = f.read(8)
                    is_silk = b"SILK" in hdr or local_path.endswith(".silk")
                    is_amr = b"#!AMR" in hdr or local_path.endswith(".amr")
                    if is_silk or is_amr:
                        cv = os.path.join(get_astrbot_temp_path(), f"stt_cv_{uuid.uuid4().hex}.wav")
                        if is_silk:
                            await tencent_silk_to_wav(local_path, cv)
                        else:
                            await convert_to_pcm_wav(local_path, cv)
                        local_path = cv
                    norm = os.path.join(get_astrbot_temp_path(), f"stt_n_{uuid.uuid4().hex}.wav")
                    p = await asyncio.create_subprocess_exec(
                        "ffmpeg", "-y", "-i", local_path,
                        "-acodec", "pcm_s16le", "-ar", str(self._sr),
                        "-ac", "1", "-hide_banner", norm,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    )
                    await p.communicate()
                    if os.path.exists(norm) and os.path.getsize(norm) > 0:
                        local_path = norm
                    headers = {"Authorization": f"Bearer {self._api_key}"}
                    data = aiohttp.FormData()
                    data.add_field("model", self._model)
                    data.add_field("file", open(local_path, "rb"),
                                   filename="audio.wav", content_type="audio/wav")
                    async with aiohttp.ClientSession() as session:
                        async with session.post(self._api_base, data=data,
                                                headers=headers, timeout=60) as resp:
                            if resp.status == 200:
                                r = await resp.json()
                                return r.get("text", "").strip()
                            return ""

                async def terminate(self):
                    pass

            logger.info("[STTFixer] 独立STT Provider已注册 (硅基流动STT)")
        except Exception as e:
            logger.error(f"[STTFixer] Provider注册失败: {e}")

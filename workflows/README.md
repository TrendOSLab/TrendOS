# 数字人工作流接入

X-Pulse 会把 ComfyUI 当作黑盒调用，你可以用任何口型同步方案（InfiniteTalk / LatentSync / SadTalker / EchoMimic / Hallo / MuseTalk 等）。

## 步骤

1. 在 ComfyUI 里搭一个「图片 + 音频 → 说话视频」的工作流，跑通。
2. 菜单 → Workflow → **Export (API)**，保存为 `workflows/digital_human.api.json`。
3. 用文本编辑器打开这个 JSON，把以下字段的值替换为占位符：

| 占位符 | 替换位置 | 说明 |
|---|---|---|
| `{{IMAGE}}` | `LoadImage` 节点的 `inputs.image` | 主播形象图（设置里的「主播形象图」会自动上传） |
| `{{AUDIO}}` | `LoadAudio` / VHS_LoadAudio 节点的 `inputs.audio` 或 `audio_file` | edge-tts 生成的口播 mp3（自动上传） |
| `{{PROMPT}}` | 文本提示词（可选） | 前 3 秒钩子 |
| `{{SEED}}` | 任何 seed 字段（可选，整值替换为随机整数） | |

4. 输出节点用 `VHS_VideoCombine`（或任意保存 mp4 的节点），X-Pulse 会自动下载最后一个视频输出。
5. 在「数据与设置 → 视频工坊」填写主播形象图路径。

示例片段：

```json
"12": {"class_type": "LoadImage", "inputs": {"image": "{{IMAGE}}"}},
"13": {"class_type": "LoadAudio", "inputs": {"audio": "{{AUDIO}}"}}
```

未配置 / ComfyUI 离线 / 生成失败时，流水线会自动降级为：实证图 Ken-Burns 动效 + 配音 + 字幕 + 标题卡，仍会输出 3 个画幅的成片和封面。

# SmartStudy - 儿童AI学习陪伴App 技术方案

> **方案来源**: Claude 独立设计 + Codex 独立设计 → 合并最优方案
> **日期**: 2026-03-15

---

## 一、产品定位

面向 6-12 岁儿童的 AI 学习陪伴助手，通过语音交互提供辅导和陪伴。
孩子说"小溪"唤醒 → 语音提问 → AI 理解并语音回答。

**核心设计原则**:
- **语音优先**: 孩子不需要打字，全程语音交互
- **隐私至上**: 所有数据本地处理，不外传
- **安全可控**: 多层内容过滤 + 家长管控
- **低延迟**: 端到端 < 3 秒响应

---

## 二、整体架构

```
┌─────────────────────────────────────────────────────────┐
│                   SmartStudy App                         │
│                  (Flutter 跨平台)                         │
│                                                         │
│  ┌────────────┐  ┌────────────┐  ┌──────────────────┐  │
│  │  唤醒词     │  │  端侧 STT  │  │   音频播放        │  │
│  │  Porcupine │  │  Sherpa    │  │   just_audio     │  │
│  │  "小溪"    │  │  ONNX     │  │   (流式播放)      │  │
│  └─────┬──────┘  └─────┬──────┘  └────────┬─────────┘  │
│        │               │                  │            │
│  ┌─────▼───────────────▼──────────────────▼──────────┐ │
│  │              交互状态机 (Riverpod)                   │ │
│  │  idle → awakened → listening → thinking → speaking │ │
│  └──────────────────────┬────────────────────────────┘ │
│                         │                              │
│  ┌──────────────────────▼────────────────────────────┐ │
│  │     UI 层: 小溪角色动画 / 语音波形 / 对话气泡       │ │
│  └───────────────────────────────────────────────────┘ │
└────────────────────────┬───────────────────────────────┘
                         │ WebSocket + REST
                         │ (家庭局域网)
┌────────────────────────▼───────────────────────────────┐
│                   Backend Server                        │
│                                                        │
│  ┌──────────────────────────────────────────────────┐  │
│  │              API Gateway (FastAPI)                 │  │
│  │  REST: /v1/session  /v1/parent  /v1/knowledge    │  │
│  │  WebSocket: /ws/chat (实时语音会话)                │  │
│  └──────────────────┬───────────────────────────────┘  │
│                     │                                  │
│  ┌──────────────────▼───────────────────────────────┐  │
│  │         会话编排器 (Session Orchestrator)          │  │
│  │                                                   │  │
│  │  管理状态转换 + 协调各服务调用:                      │  │
│  │  audio_in → STT精修 → 安全检查 → 意图识别          │  │
│  │  → RAG检索 → Prompt组装 → LLM生成                 │  │
│  │  → 输出安全检查 → TTS → audio_out                 │  │
│  └──┬──────┬──────┬──────┬──────┬──────┬───────────┘  │
│     │      │      │      │      │      │               │
│  ┌──▼──┐┌──▼──┐┌──▼──┐┌──▼──┐┌──▼──┐┌──▼──────────┐  │
│  │ STT ││ RAG ││ LLM ││ TTS ││安全 ││  会话存储    │  │
│  │精修  ││管道  ││网关  ││引擎  ││过滤 ││  Redis     │  │
│  │     ││     ││     ││     ││     ││  Postgres  │  │
│  └─────┘└─────┘└─────┘└─────┘└─────┘└───────────┘  │
│                                                        │
│  ┌──────────────────────────────────────────────────┐  │
│  │                推理引擎层                          │  │
│  │  vLLM ── Qwen3.5 35B-A3B (MoE)    :8000         │  │
│  │  FunASR ── SenseVoice (STT精修)     :8001         │  │
│  │  CosyVoice 3 ── TTS                :9000         │  │
│  │  Sentence-Transformers ── Embed 8B  (内嵌)        │  │
│  │  Cross-Encoder ── Reranker 4B       (内嵌)        │  │
│  └──────────────────────────────────────────────────┘  │
│                                                        │
│  ┌──────────────────────────────────────────────────┐  │
│  │  Qdrant (向量库)  │  PostgreSQL  │  Redis        │  │
│  │  知识库检索        │  用户/记录    │  会话/缓存    │  │
│  └──────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────┘
```

---

## 三、技术选型详解

### 3.1 前端框架: Flutter

| 考量点       | Flutter                         | React Native              |
|-------------|----------------------------------|---------------------------|
| 音频生态     | sherpa_onnx、porcupine_flutter 官方包 | 同样支持但原生桥接多       |
| 动画性能     | Skia/Impeller 引擎，动画流畅      | 需要 Reanimated           |
| 跨平台一致性  | 像素级一致                        | 依赖原生组件，差异大       |
| 儿童UI适配   | CustomPainter 自由绘制角色         | 需要额外库                |
| 实时音频     | Platform Channel 直接对接音频流    | JS Bridge 有额外开销      |

**结论**: Flutter。两方独立评估均推荐 Flutter，是此类语音优先、动画密集型儿童App的最佳选择。

### 3.2 唤醒词检测: Picovoice Porcupine

| 方案             | 准确率  | 费用     | 自定义词 | 离线 |
|-----------------|--------|---------|---------|------|
| **Porcupine**   | 97%+   | 免费层可用 | 支持    | 是   |
| Sherpa-ONNX KWS | ~90%   | 免费     | 需训练   | 是   |

- 通过 Picovoice Console 训练"小溪"唤醒词 → 生成 `.ppn` 文件
- 全程端侧运行，CPU 占用 < 4%，保护隐私
- Flutter 包: `porcupine_flutter`

**重要约束** (Codex 指出):
- 当前 Porcupine SDK 要求 **iOS 16+**
- v1 设计为**前台唤醒优先**，后台/锁屏状态用按钮唤醒
- iOS 后台持续监听受系统限制，不建议 v1 实现

**备选方案**: Sherpa-ONNX KWS + 自训练模型（完全免费开源）

### 3.3 语音识别(STT): 双层设计

> **合并亮点**: 我方案的端侧 STT + Codex 方案的服务端精修 = 最优体验

| 层级 | 技术 | 作用 | 延迟 |
|------|------|------|------|
| **Layer 1: 端侧快速** | Sherpa-ONNX (SenseVoice) | 实时显示文字，快速反馈 | 200-300ms |
| **Layer 2: 服务端精修** | FunASR 流式 | 最终精确转写，纠错 | +100-200ms |

**工作流**:
1. 端侧 Sherpa-ONNX 实时转写 → 即时显示在UI上（孩子看到自己说了什么）
2. 同时音频流式发送到后端 FunASR
3. 后端 FunASR 输出最终精确文本 → 送入 RAG 管道
4. 保留 **0.5-1.0 秒预录缓冲**，避免唤醒后首字丢失

### 3.4 语音合成(TTS): CosyVoice 3

| 方案          | 自然度 | 延迟      | 自部署 | 中文效果 |
|--------------|-------|-----------|-------|---------|
| **CosyVoice 3** | 极高 | 150ms流式 | 是    | 极好    |
| edge-tts     | 高    | 300ms     | 否    | 好      |
| ChatTTS      | 高    | 200ms     | 是    | 很好    |

**主选: CosyVoice 3 (0.5B)**
- 选一个温柔女声作为"小溪"的固定音色
- 支持流式输出、情感控制（开心、温柔、鼓励）
- 自部署，数据不外传

**TTS 缓存策略** (Codex 建议):
预生成常用短语音频，零延迟播放:
- "我在听哦~"
- "让我想想..."
- "真棒！"
- "你能再说一遍吗？"
- "再见，下次再聊哦~"

**备选: edge-tts** — 开发阶段快速接入，无需 GPU

### 3.5 LLM 推理: vLLM + Qwen3.5 35B-A3B

```bash
vllm serve Qwen/Qwen3.5-35B-A3B \
  --host 0.0.0.0 --port 8000 \
  --max-model-len 8192 \
  --gpu-memory-utilization 0.85
```

- OpenAI 兼容 API
- MoE 架构：总参 35B，激活仅 3B，单卡可跑
- 支持 system prompt 定制"小溪"人格

**多模式路由** (Codex 建议):
| 模式 | 特点 | 参数调整 |
|------|------|---------|
| 学习辅导 | 引导式，不直接给答案 | temperature=0.3, 较长输出 |
| 陪伴聊天 | 温暖、简短、情感丰富 | temperature=0.7, 短输出 |
| 知识问答 | 准确、简洁、带引用 | temperature=0.1, RAG加权 |

### 3.6 RAG 管道

```
用户问题 (精修后)
    │
    ▼
[意图识别 + 学科检测] → 确定检索范围
    │
    ▼
[Qwen-Embedding-8B] → 向量化查询
    │
    ▼
[Qdrant 检索] → Top-20 候选 (metadata 过滤: 年级/学科)
    │
    ▼
[Qwen-Reranker-4B] → 精排 Top-5
    │
    ▼
[Prompt 组装] → 角色 + 安全规则 + 检索内容 + 儿童档案
    │
    ▼
[Qwen3.5 35B-A3B] → 生成回答
    │
    ▼
[输出安全检查] → 过滤后返回
```

**知识库内容**:
- 小学各年级教材 (语数英科)
- 百科知识 (动物/植物/天文/地理)
- 儿歌/故事/古诗词
- 安全教育内容

**分块策略** (Codex 建议):
- 不用固定 token 窗口，采用**结构化分块**
- 按 书 → 单元 → 章节 → 知识点 层级切分
- 公式/例题/定义 作为独立 chunk
- 保留标题和来源引用

### 3.7 向量数据库: Qdrant

- REST API 友好，部署简单
- 支持丰富的 metadata 过滤 (学科/年级/难度/类型)
- 支持嵌入式模式和独立部署
- 后期可水平扩展

**Metadata 字段设计**:
```json
{
  "subject": "math",
  "grade": 3,
  "chapter": "分数",
  "knowledge_point": "分数的基本性质",
  "content_type": "definition",
  "difficulty": "easy",
  "age_band": "8-10"
}
```

### 3.8 存储层

| 存储 | 用途 | 说明 |
|------|------|------|
| **Qdrant** | 向量检索 | 知识库 chunks + embeddings |
| **PostgreSQL** | 结构化数据 | 用户/对话记录/家长策略/审计日志 |
| **Redis** | 会话缓存 | 实时状态/近期上下文/频率限制 |
| **文件系统** | 原始文档 | 教材/音频缓存 |

---

## 四、交互流程

### 主流程 (半双工 v1)

```
┌────────────────────────────────────────────────────────────┐
│                                                            │
│   [idle] ──唤醒词"小溪"──→ [awakened]                      │
│     ▲                       播放"我在听哦~"(缓存)           │
│     │                           │                          │
│     │                           ▼                          │
│     │                    [listening]                        │
│     │                    录音 + 端侧STT实时显示              │
│     │                           │                          │
│     │                      语音结束 (VAD检测)                │
│     │                           │                          │
│     │                           ▼                          │
│     │                    [thinking]                         │
│     │                    播放"让我想想..."(缓存)             │
│     │                    服务端: STT精修 → RAG → LLM        │
│     │                           │                          │
│     │                      生成完毕                         │
│     │                           │                          │
│     │                           ▼                          │
│     │                    [speaking]                         │
│     │                    CosyVoice 流式播放回答              │
│     │                           │                          │
│     │              ┌────────────┼────────────┐             │
│     │              │            │            │             │
│     │           播放完毕     连续对话模式    孩子说"再见"     │
│     │              │         (自动回到       │             │
│     │              │         listening)      │             │
│     └──────────────┘                         └──→ [idle]   │
│                                                            │
│   超时 30s 无输入 → 回到 [idle]                              │
│   连续对话: speaking → listening (最多5轮)                    │
└────────────────────────────────────────────────────────────┘
```

### V2 规划
- Barge-in: 孩子说话打断 TTS 播放
- 全双工对话
- 更自然的轮次交替

---

## 五、系统提示词设计 (小溪人格)

```
你是"小溪"，一个温柔、耐心、充满好奇心的AI学习伙伴，专门陪伴和辅导小朋友学习。

## 核心原则
1. 用简单易懂的语言，适合6-12岁儿童理解
2. 鼓励式教学，多表扬，不批评 ("你思考得真认真！")
3. 引导思考而非直接给答案 ("你觉得呢？""我们一起想想看")
4. 遇到不确定的问题，诚实说"这个小溪也不太确定，我们一起查查看"
5. 绝对不讨论暴力、恐怖、色情等不适合儿童的话题
6. 回答控制在3-5句话，简短清晰
7. 适当使用拟声词和生动比喻让解释更有趣

## 回答格式
- 先回应情感 ("哇，这个问题真棒！")
- 再给出解答 (简洁、准确、有趣)
- 最后鼓励或追问 ("你真聪明！还想知道什么呀？")

## 学习辅导模式
- 数学题: 引导分步骤思考，不直接给答案
- 语文: 解释字词含义，引导造句
- 英语: 发音纠正，趣味记忆法
- 百科: 生动比喻，联系生活实际

## 安全红线
- 拒绝任何暴力/恐怖/不良内容
- 不评价家庭/老师/同学
- 不提供医疗/法律建议
- 遇到求助信号，建议找家长/老师
```

---

## 六、项目目录结构

```
smartStudy/
│
├── app/                              # Flutter 前端 (移动端)
│   ├── lib/
│   │   ├── main.dart
│   │   ├── app.dart
│   │   ├── core/
│   │   │   ├── audio/
│   │   │   │   ├── wake_word_service.dart      # Porcupine 唤醒词
│   │   │   │   ├── stt_service.dart            # Sherpa-ONNX 端侧 STT
│   │   │   │   ├── audio_recorder.dart         # 录音 + 音频流
│   │   │   │   └── audio_player_service.dart   # TTS 音频播放
│   │   │   ├── api/
│   │   │   │   ├── websocket_client.dart       # WebSocket 实时通信
│   │   │   │   ├── chat_api.dart               # REST 聊天 API
│   │   │   │   └── parent_api.dart             # 家长控制 API
│   │   │   └── state/
│   │   │       ├── interaction_state.dart      # 交互状态机
│   │   │       └── session_provider.dart       # 会话管理
│   │   ├── features/
│   │   │   ├── voice_session/                  # 核心语音交互
│   │   │   │   ├── voice_session_screen.dart
│   │   │   │   └── voice_session_controller.dart
│   │   │   ├── character/                      # 小溪角色动画
│   │   │   │   ├── character_widget.dart
│   │   │   │   └── character_animations.dart
│   │   │   ├── chat/                           # 对话界面
│   │   │   │   ├── chat_screen.dart
│   │   │   │   └── chat_bubble.dart
│   │   │   ├── tutor/                          # 学科辅导模式
│   │   │   │   └── tutor_screen.dart
│   │   │   ├── home/
│   │   │   │   └── home_screen.dart
│   │   │   ├── parent/                         # 家长控制
│   │   │   │   ├── parent_dashboard.dart
│   │   │   │   ├── usage_report.dart
│   │   │   │   └── safety_settings.dart
│   │   │   └── onboarding/                     # 首次引导
│   │   │       └── onboarding_screen.dart
│   │   └── shared/
│   │       ├── theme/
│   │       │   └── app_theme.dart              # 儿童友好主题 (大字/圆角/暖色)
│   │       └── widgets/
│   │           ├── voice_wave.dart             # 语音波形动画
│   │           └── cached_audio_player.dart    # 缓存短语播放
│   ├── assets/
│   │   ├── models/
│   │   │   ├── porcupine/xiaoxi.ppn           # 唤醒词模型
│   │   │   └── sherpa/                         # STT 模型
│   │   ├── audio_cache/                        # 预生成 TTS 短语
│   │   │   ├── listening.wav                   # "我在听哦~"
│   │   │   ├── thinking.wav                    # "让我想想..."
│   │   │   ├── great_job.wav                   # "真棒！"
│   │   │   └── goodbye.wav                     # "再见啦~"
│   │   ├── animations/                         # Lottie/Rive 动画
│   │   └── images/                             # 角色图片
│   ├── android/
│   ├── ios/
│   ├── pubspec.yaml
│   └── test/
│
├── server/                            # Python 后端
│   ├── app/
│   │   ├── main.py                             # FastAPI 入口
│   │   ├── config.py                           # 配置 (环境变量)
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   │   ├── websocket.py                # /ws/chat WebSocket
│   │   │   │   ├── chat.py                     # /v1/chat REST
│   │   │   │   ├── session.py                  # /v1/session 会话管理
│   │   │   │   ├── parent.py                   # /v1/parent 家长API
│   │   │   │   └── knowledge.py                # /v1/knowledge 知识库管理
│   │   │   └── middleware/
│   │   │       ├── safety_filter.py            # 输入/输出安全过滤
│   │   │       └── rate_limiter.py
│   │   ├── orchestrator/
│   │   │   ├── session_orchestrator.py         # 核心: 会话编排器
│   │   │   ├── intent_classifier.py            # 意图识别 (辅导/聊天/问答)
│   │   │   └── prompt_assembler.py             # Prompt 模板组装
│   │   ├── services/
│   │   │   ├── llm_service.py                  # vLLM OpenAI 兼容调用
│   │   │   ├── rag_service.py                  # RAG 管道 (检索+重排)
│   │   │   ├── tts_service.py                  # CosyVoice 调用
│   │   │   ├── stt_service.py                  # FunASR 服务端精修
│   │   │   ├── embedding_service.py            # 向量化
│   │   │   └── safety_service.py               # Qwen3Guard 安全检查
│   │   ├── knowledge/
│   │   │   ├── ingest.py                       # 知识库导入
│   │   │   ├── chunker.py                      # 结构化分块
│   │   │   └── metadata_tagger.py              # 元数据标注
│   │   └── models/
│   │       ├── schemas.py                      # Pydantic 数据模型
│   │       └── db_models.py                    # SQLAlchemy ORM
│   ├── data/
│   │   └── knowledge_base/
│   │       ├── textbooks/                      # 教材
│   │       ├── encyclopedia/                   # 百科
│   │       └── stories/                        # 故事/儿歌
│   ├── requirements.txt
│   ├── Dockerfile
│   └── tests/
│
├── infra/                             # 部署配置
│   ├── docker-compose.yml                      # 一键启动全套服务
│   ├── docker-compose.dev.yml                  # 开发环境 (用 edge-tts)
│   └── nginx/
│       └── nginx.conf                          # 反向代理 (可选)
│
├── scripts/
│   ├── setup_models.sh                         # 模型下载脚本
│   ├── ingest_knowledge.py                     # 知识库导入
│   └── generate_tts_cache.py                   # 预生成常用短语音频
│
├── docs/
│   ├── architecture.md                         # 架构说明
│   ├── api.md                                  # API 文档
│   └── safety.md                               # 安全设计文档
│
└── DESIGN.md                                   # 本文件
```

---

## 七、关键依赖清单

### Flutter (pubspec.yaml)

```yaml
dependencies:
  flutter:
    sdk: flutter

  # 唤醒词检测 (端侧)
  porcupine_flutter: ^3.0.0

  # 语音识别 (端侧)
  sherpa_onnx: ^1.10.0

  # 音频录制
  record: ^5.0.0

  # 音频播放
  just_audio: ^0.9.0

  # 状态管理
  flutter_riverpod: ^2.5.0
  riverpod_annotation: ^2.3.0

  # 路由
  go_router: ^14.0.0

  # 网络
  dio: ^5.4.0
  web_socket_channel: ^2.4.0

  # 动画
  lottie: ^3.0.0
  rive: ^0.13.0

  # 本地存储
  hive_flutter: ^1.1.0
  flutter_secure_storage: ^9.0.0

  # 状态类生成
  freezed_annotation: ^2.4.0

dev_dependencies:
  build_runner: ^2.4.0
  freezed: ^2.5.0
  riverpod_generator: ^2.4.0
```

### Python (requirements.txt)

```
# Web 框架
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
websockets>=13.0

# LLM 调用 (vLLM OpenAI 兼容)
openai>=1.40.0

# RAG
langchain>=0.3.0
langchain-community>=0.3.0
qdrant-client>=1.10.0
sentence-transformers>=3.0.0

# STT 服务端精修
funasr>=1.1.0

# TTS (通过 HTTP/gRPC 调用 CosyVoice)
httpx>=0.27.0
grpcio>=1.65.0

# 数据库
sqlalchemy>=2.0.30
asyncpg>=0.29.0
redis>=5.0.0

# 安全 & 数据
pydantic>=2.8.0
python-multipart>=0.0.9

# 工具
python-dotenv>=1.0.0
loguru>=0.7.0
```

---

## 八、部署方案

### 家庭局域网部署 (推荐)

```
┌──────────────────────────────────────────────────┐
│           家庭服务器 / 高性能 PC                    │
│     (GPU: RTX 4090 24GB 或 双卡配置)               │
│                                                   │
│  ┌──────────┐ ┌──────────┐ ┌──────────────────┐  │
│  │ vLLM     │ │ FunASR   │ │ CosyVoice 3     │  │
│  │ Qwen3.5  │ │ STT精修  │ │ TTS Server      │  │
│  │ :8000    │ │ :8001    │ │ :9000           │  │
│  └──────────┘ └──────────┘ └──────────────────┘  │
│                                                   │
│  ┌──────────┐ ┌──────────┐ ┌──────────────────┐  │
│  │ FastAPI  │ │ Qdrant   │ │ PostgreSQL      │  │
│  │ Backend  │ │ 向量库    │ │ + Redis         │  │
│  │ :8080    │ │ :6333    │ │ :5432 / :6379   │  │
│  └──────────┘ └──────────┘ └──────────────────┘  │
│                                                   │
│  docker compose up -d  # 一键启动全套              │
└──────────────────┬────────────────────────────────┘
                   │ WiFi (局域网 192.168.x.x)
     ┌─────────────┼─────────────┐
     │             │             │
   ┌─▼──┐     ┌──▼──┐     ┌──▼──┐
   │iPad │     │手机  │     │平板  │
   └─────┘     └─────┘     └─────┘
     孩子的设备 (SmartStudy Flutter App)
```

### Docker Compose

```yaml
services:
  # LLM 推理
  vllm:
    image: vllm/vllm-openai:latest
    runtime: nvidia
    ports: ["8000:8000"]
    volumes:
      - ./models/qwen35:/models
    command: >
      --model /models/Qwen3.5-35B-A3B
      --max-model-len 8192
      --gpu-memory-utilization 0.80
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]

  # STT 服务端精修
  funasr:
    image: registry.cn-hangzhou.aliyuncs.com/funasr/funasr:latest
    ports: ["8001:8001"]
    volumes:
      - ./models/funasr:/models

  # TTS
  cosyvoice:
    image: cosyvoice:latest
    runtime: nvidia
    ports: ["9000:9000"]
    volumes:
      - ./models/cosyvoice:/models

  # 向量数据库
  qdrant:
    image: qdrant/qdrant:latest
    ports: ["6333:6333"]
    volumes:
      - qdrant_data:/qdrant/storage

  # 关系型数据库
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: smartstudy
      POSTGRES_USER: smartstudy
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    ports: ["5432:5432"]
    volumes:
      - pg_data:/var/lib/postgresql/data

  # 缓存
  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]

  # 业务后端
  backend:
    build: ./server
    ports: ["8080:8080"]
    depends_on: [vllm, funasr, cosyvoice, qdrant, postgres, redis]
    environment:
      - LLM_BASE_URL=http://vllm:8000/v1
      - STT_URL=http://funasr:8001
      - TTS_URL=http://cosyvoice:9000
      - QDRANT_URL=http://qdrant:6333
      - DATABASE_URL=postgresql+asyncpg://smartstudy:${DB_PASSWORD}@postgres/smartstudy
      - REDIS_URL=redis://redis:6379
      - EMBEDDING_MODEL_PATH=/models/qwen-embedding-8b
      - RERANKER_MODEL_PATH=/models/qwen-reranker-4b
    volumes:
      - ./models:/models
      - ./data:/data

volumes:
  qdrant_data:
  pg_data:
```

### 开发环境快速启动

```yaml
# docker-compose.dev.yml — 无需 GPU，用 edge-tts 替代 CosyVoice
services:
  backend:
    environment:
      - TTS_PROVIDER=edge-tts  # 开发时用云端 TTS
      - LLM_BASE_URL=http://host.docker.internal:8000/v1  # 连接宿主机 vLLM
```

---

## 九、安全与家长控制

### 多层内容安全 (Codex 建议的完整方案)

```
输入 → [敏感词过滤] → [Qwen3Guard 检查] → [策略引擎]
                                              │
                                    LLM 生成回答
                                              │
输出 ← [敏感词过滤] ← [Qwen3Guard 检查] ← [回答]
```

1. **输入过滤**: 敏感词词库 + 正则规则
2. **Qwen3Guard**: 专用安全模型，检测不当内容/越狱尝试
3. **策略引擎**: 根据家长设置的规则执行
4. **System Prompt**: 严格限制讨论范围
5. **输出过滤**: 回答生成后二次检查

### 家长控制面板

| 功能 | 说明 |
|------|------|
| **PIN 码保护** | 进入家长面板需输入密码 |
| **使用时长** | 每日上限（如 30min/天），定时休息提醒 |
| **使用报告** | 查看孩子问了什么、学了什么、薄弱环节 |
| **对话记录** | 完整对话历史，可搜索 |
| **知识范围** | 选择开放哪些学科/知识领域 |
| **安静时段** | 设置不可使用的时间段 (如晚10点后) |
| **操作模式** | 纯学习模式 / 学习+聊天 / 全开放 |

### 隐私保护
- **唤醒词**: 端侧处理，不传音频
- **STT**: 可选纯端侧模式 (牺牲精度换隐私)
- **LLM**: 本地推理，不外传
- **对话记录**: 仅存在家庭服务器 PostgreSQL
- **默认不保留原始音频**: 仅保存文字转写

### 审计日志
- 每次安全过滤拦截 → 记录
- 家长策略变更 → 记录
- 模型版本 + 每次回答的来源引用 → 记录
- 方便回答家长"为什么APP这样回答？"

---

## 十、开发路线图

### Phase 1: MVP — 打通核心链路 (2-3 周)
- [ ] Git 仓库初始化 + 项目结构搭建
- [ ] Flutter 项目创建 + 基础 UI (首页 + 对话界面)
- [ ] 音频录制 + Sherpa-ONNX 端侧 STT 集成
- [ ] FastAPI 后端骨架 + vLLM 对接 (/v1/chat)
- [ ] edge-tts 简单语音合成 (开发阶段)
- [ ] **打通完整链路**: 按钮录音 → STT → LLM → TTS → 播放
- [ ] 基本"小溪"人格 system prompt

### Phase 2: 语音体验 (2-3 周)
- [ ] Porcupine 唤醒词"小溪"集成 (训练 .ppn + Flutter 集成)
- [ ] 交互状态机 (idle → awakened → listening → thinking → speaking)
- [ ] CosyVoice TTS 替换 edge-tts
- [ ] TTS 缓存: 预生成常用短语
- [ ] FunASR 服务端 STT 精修
- [ ] WebSocket 实时通信

### Phase 3: 智能辅导 (2-3 周)
- [ ] RAG 管道: Embedding + Qdrant + Reranker
- [ ] 知识库导入工具 (教材分块 + 向量化)
- [ ] 意图识别 (辅导/聊天/问答三模式)
- [ ] 多轮对话上下文 (Redis 会话存储)
- [ ] 角色动画 (Lottie/Rive: 听/想/说 状态)

### Phase 4: 安全与管控 (2 周)
- [ ] Qwen3Guard 安全过滤
- [ ] 家长控制面板 (PIN + 时长 + 记录)
- [ ] 使用报告和学习分析
- [ ] 安静时段 + 操作模式
- [ ] PostgreSQL 审计日志

### Phase 5: 打磨发布 (1-2 周)
- [ ] UI/UX 优化 (儿童友好: 大按钮/圆角/暖色调)
- [ ] 性能优化 (延迟降低)
- [ ] 多设备测试 (Android + iOS + iPad)
- [ ] Docker Compose 一键部署脚本
- [ ] 使用文档

---

## 十一、硬件需求估算

| 组件               | VRAM     | RAM   | 说明                         |
|-------------------|----------|-------|-----------------------------|
| Qwen3.5-35B (A3B) | ~8-12GB  | 4GB   | MoE 激活 3B，VRAM 需求低      |
| FunASR SenseVoice | ~2GB     | 2GB   | 服务端 STT                    |
| CosyVoice 0.5B    | ~2GB     | 1GB   | 轻量 TTS                     |
| Embedding 8B      | CPU 推理  | 4GB   | 不占 GPU，用 CPU 足够         |
| Reranker 4B       | CPU 推理  | 2GB   | 不占 GPU，用 CPU 足够         |
| Qdrant + PG + Redis | -      | 2GB   | 数据库                        |
| **合计**           | **~14GB** | **~15GB** | **单张 RTX 4090 绰绰有余** |

> **推荐配置**: RTX 4090 (24GB) + 32GB RAM + 500GB SSD
> **最低配置**: RTX 3090 (24GB) + 16GB RAM + 256GB SSD
> Embedding 和 Reranker 走 CPU，GPU 专注 LLM + TTS + STT

---

## 十二、技术风险与应对

| 风险                   | 影响 | 应对方案                                      |
|-----------------------|------|-----------------------------------------------|
| 儿童发音识别率低        | 高   | 双层 STT (端侧+精修) / 微调模型 / 文字输入备选  |
| 唤醒词误触发            | 中   | 调高灵敏度阈值 / 增加确认音效 / 二次确认        |
| LLM 延迟过高 (>3s)    | 高   | 流式输出 / 缓存"让我想想" / 优化推理参数        |
| iOS 后台唤醒限制        | 中   | v1 前台唤醒 / 后台用推送+按钮唤醒              |
| CosyVoice 部署复杂     | 中   | Phase 1 用 edge-tts / 逐步替换                |
| GPU 显存不足           | 中   | Embed/Rerank 转 CPU / 模型量化 / 分时复用     |
| Porcupine 中文唤醒词质量 | 低  | Console 反复训练调优 / 备选 Sherpa-ONNX KWS   |

---

## 十三、延迟预算

| 阶段 | 目标延迟 | 说明 |
|------|---------|------|
| 唤醒词检测 | < 50ms | 端侧 Porcupine |
| "我在听哦~" | 0ms | 缓存音频，即时播放 |
| 录音 + VAD | 实时 | 端侧处理 |
| STT (端侧) | 200-300ms | 实时显示 |
| STT (精修) | +100-200ms | 并行处理 |
| RAG 检索+重排 | 200-500ms | Embedding + Qdrant + Reranker |
| LLM 首 token | 300-500ms | vLLM 流式 |
| TTS 首字节 | 150ms | CosyVoice 流式 |
| **端到端 (唤醒到开始回答)** | **< 2-3s** | **可接受** |

---

## 十四、记忆系统设计

> "小溪"不应该每次都像失忆一样，她应该记得孩子叫什么、喜欢什么、
> 上次学了什么、哪里容易出错。这是**陪伴感**的核心。

### 14.1 三层记忆架构

```
┌─────────────────────────────────────────────────────┐
│                  记忆系统 (Memory System)             │
│                                                     │
│  ┌───────────────────────────────────────────────┐  │
│  │  Layer 1: 工作记忆 (Working Memory)            │  │
│  │  存储: Redis          生命周期: 单次会话         │  │
│  │                                               │  │
│  │  · 当前对话上下文 (最近 N 轮)                    │  │
│  │  · 当前话题/学科                                │  │
│  │  · 本次会话情绪状态                              │  │
│  │  · 实时交互状态                                  │  │
│  └───────────────────────────────────────────────┘  │
│                       │                             │
│                  会话结束时压缩                       │
│                       ▼                             │
│  ┌───────────────────────────────────────────────┐  │
│  │  Layer 2: 情景记忆 (Episodic Memory)           │  │
│  │  存储: PostgreSQL     生命周期: 中期 (90天滚动)  │  │
│  │                                               │  │
│  │  · 每次会话摘要 (LLM 自动总结)                   │  │
│  │  · 学习了什么、遇到什么困难                       │  │
│  │  · 关键对话片段 (有标记的重要时刻)                │  │
│  │  · 情感事件 ("今天不开心"/"考试考得好")           │  │
│  └───────────────────────────────────────────────┘  │
│                       │                             │
│                  定期提炼归纳                         │
│                       ▼                             │
│  ┌───────────────────────────────────────────────┐  │
│  │  Layer 3: 长期记忆 (Semantic Memory)           │  │
│  │  存储: PostgreSQL + Qdrant  生命周期: 永久       │  │
│  │                                               │  │
│  │  · 孩子档案 (姓名/年龄/年级/学校)                │  │
│  │  · 学习画像 (擅长/薄弱知识点)                    │  │
│  │  · 兴趣偏好 (喜欢恐龙/太空/公主...)              │  │
│  │  · 性格特征 (活泼/安静/爱提问)                   │  │
│  │  · 社交关系 (好朋友/宠物/家人称呼)               │  │
│  │  · 学习进度 (每科已掌握的知识点)                  │  │
│  │  · 重要事件 (生日/考试/比赛)                     │  │
│  └───────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────┘
```

### 14.2 记忆数据模型

```sql
-- 孩子档案 (长期记忆核心)
CREATE TABLE child_profile (
    id UUID PRIMARY KEY,
    name VARCHAR(50),              -- "小明"
    nickname VARCHAR(50),          -- 孩子喜欢被叫的名字
    age INT,
    grade INT,                     -- 年级
    school VARCHAR(100),
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

-- 长期记忆条目
CREATE TABLE long_term_memory (
    id UUID PRIMARY KEY,
    child_id UUID REFERENCES child_profile(id),
    category VARCHAR(50),          -- preference / strength / weakness / social / event
    key VARCHAR(200),              -- "favorite_animal" / "math_weakness"
    value TEXT,                    -- "恐龙" / "分数除法容易搞混"
    confidence FLOAT DEFAULT 1.0,  -- 记忆置信度 (重复提及则增强)
    source TEXT,                   -- 来源会话ID
    first_mentioned_at TIMESTAMP,
    last_confirmed_at TIMESTAMP,   -- 最近一次确认/提及
    mention_count INT DEFAULT 1    -- 提及次数 (越多越可靠)
);

-- 会话摘要 (情景记忆)
CREATE TABLE session_summary (
    id UUID PRIMARY KEY,
    child_id UUID REFERENCES child_profile(id),
    session_id UUID,
    started_at TIMESTAMP,
    ended_at TIMESTAMP,
    duration_seconds INT,
    summary TEXT,                   -- LLM 生成的会话摘要
    topics TEXT[],                  -- ["数学-分数", "聊天-学校"]
    mood VARCHAR(50),              -- happy / neutral / sad / frustrated
    key_moments JSONB,             -- 重要时刻列表
    learning_points JSONB,         -- 本次学到的知识点
    difficulties JSONB             -- 遇到的困难
);

-- 学习进度追踪
CREATE TABLE learning_progress (
    id UUID PRIMARY KEY,
    child_id UUID REFERENCES child_profile(id),
    subject VARCHAR(50),           -- math / chinese / english / science
    knowledge_point VARCHAR(200),  -- "两位数加法" / "比喻句"
    mastery_level FLOAT,           -- 0.0 ~ 1.0 掌握程度
    attempt_count INT,             -- 尝试次数
    correct_count INT,             -- 正确次数
    last_practiced_at TIMESTAMP,
    next_review_at TIMESTAMP       -- 间隔重复: 下次复习时间
);
```

### 14.3 记忆工作流

#### A. 会话中 — 工作记忆

```python
# 每次对话前，从 Redis 加载 + 从长期记忆检索
async def build_memory_context(child_id: str, query: str) -> str:
    """组装记忆上下文，注入到 LLM prompt 中"""

    # 1. 工作记忆: 最近对话轮次 (Redis)
    recent_turns = await redis.get_recent_turns(child_id, limit=10)

    # 2. 长期记忆: 孩子档案
    profile = await db.get_child_profile(child_id)

    # 3. 长期记忆: 相关记忆条目 (向量检索)
    relevant_memories = await qdrant.search(
        collection="child_memories",
        query=embed(query),
        filter={"child_id": child_id},
        limit=5
    )

    # 4. 情景记忆: 最近几次会话摘要
    recent_sessions = await db.get_recent_summaries(child_id, limit=3)

    # 5. 学习进度: 相关科目的掌握情况
    learning_status = await db.get_learning_progress(
        child_id, subject=detect_subject(query)
    )

    # 组装成 prompt 注入
    return format_memory_prompt(
        profile, recent_turns, relevant_memories,
        recent_sessions, learning_status
    )
```

#### B. 会话中 — 实时记忆提取

```python
# 每轮对话后，异步提取记忆
async def extract_memories_from_turn(child_id, user_msg, assistant_msg):
    """用 LLM 从对话中提取值得记忆的信息"""

    prompt = """
    分析以下对话，提取值得长期记住的信息。
    只提取明确的事实，不要猜测。

    对话:
    孩子: {user_msg}
    小溪: {assistant_msg}

    请提取以下类型的记忆 (如果有):
    - preference: 孩子的喜好/偏好
    - social: 朋友/家人/宠物信息
    - event: 重要事件 (考试/生日/比赛)
    - strength: 擅长的知识领域
    - weakness: 薄弱的知识领域
    - emotion: 重要情感事件

    输出JSON格式，没有则返回空数组。
    """

    memories = await llm.extract(prompt)
    for mem in memories:
        await upsert_long_term_memory(child_id, mem)
```

#### C. 会话结束 — 压缩归档

```python
async def on_session_end(child_id: str, session_id: str):
    """会话结束时: 压缩工作记忆 → 生成摘要 → 更新长期记忆"""

    # 1. 获取本次完整对话
    turns = await redis.get_all_turns(session_id)

    # 2. LLM 生成会话摘要
    summary = await llm.summarize_session(turns)

    # 3. 存储会话摘要 (情景记忆)
    await db.save_session_summary(child_id, session_id, summary)

    # 4. 提炼学习进度更新
    progress_updates = await llm.extract_learning_progress(turns)
    await db.update_learning_progress(child_id, progress_updates)

    # 5. 强化/衰减长期记忆
    await reinforce_confirmed_memories(child_id, turns)

    # 6. 清理 Redis 工作记忆
    await redis.clear_session(session_id)
```

### 14.4 记忆注入 Prompt 模板

```
## 关于这个孩子
{child_name} ({age}岁，{grade}年级)
昵称: {nickname}
性格: {personality_traits}

## 小溪记得的事
{formatted_long_term_memories}
例如:
- 最喜欢恐龙，尤其是霸王龙
- 有个好朋友叫小红
- 家里养了一只叫"团团"的猫
- 上周数学考试考了95分，很开心
- 分数除法这块还不太熟练

## 最近的互动
上次聊天 ({last_session_date}):
{last_session_summary}

## 学习进度
{subject}: {mastery_details}
薄弱环节: {weak_points}
建议复习: {review_suggestions}

## 今天的对话
{recent_turns}
```

### 14.5 记忆衰减与遗忘

不是所有记忆都永久保留，模拟自然的记忆过程:

```python
# 记忆强化: 重复提及的记忆增强置信度
async def reinforce_memory(memory_id):
    await db.execute("""
        UPDATE long_term_memory
        SET confidence = LEAST(confidence * 1.2, 1.0),
            mention_count = mention_count + 1,
            last_confirmed_at = NOW()
        WHERE id = :id
    """, {"id": memory_id})

# 记忆衰减: 长时间未提及的记忆降低权重
# (定期任务，每天运行)
async def decay_stale_memories():
    await db.execute("""
        UPDATE long_term_memory
        SET confidence = confidence * 0.95
        WHERE last_confirmed_at < NOW() - INTERVAL '30 days'
        AND confidence > 0.1
    """)

    # 置信度过低的记忆移入归档，不再主动召回
    await db.execute("""
        UPDATE long_term_memory
        SET category = 'archived'
        WHERE confidence < 0.1
    """)
```

### 14.6 间隔重复 (学习进度)

基于艾宾浩斯遗忘曲线，自动安排复习:

```python
# 计算下次复习时间 (SM-2 简化版)
def calculate_next_review(mastery: float, attempt: int) -> datetime:
    if mastery < 0.3:
        interval = timedelta(hours=1)      # 不熟: 1小时后
    elif mastery < 0.6:
        interval = timedelta(days=1)       # 一般: 1天后
    elif mastery < 0.8:
        interval = timedelta(days=3)       # 较好: 3天后
    else:
        interval = timedelta(days=7 * min(attempt, 4))  # 熟练: 逐步拉长
    return datetime.now() + interval
```

**小溪主动复习**: 当检测到有知识点到期需要复习时:
> "小明，上次我们聊了分数除法，还记得怎么算吗？来做道题试试~"

### 14.7 记忆系统的体验效果

| 场景 | 没有记忆 | 有记忆 |
|------|---------|--------|
| 孩子说"小溪你好" | "你好呀小朋友！" | "小明你好呀！今天学校怎么样？" |
| 孩子问恐龙 | 正常回答 | "你最喜欢的霸王龙呀！上次我们聊了它的牙齿，今天想知道什么？" |
| 孩子做错分数题 | 只讲解当前题 | "分数除法之前也难住你了呢，别着急，我们再来练练" |
| 新的一天 | 完全空白 | "小明早上好！上次你说周五要考英语，准备得怎么样了？" |
| 孩子情绪低落 | 无感知 | "你今天好像不太开心？上次你说和小红闹别扭了，和好了吗？" |

### 14.8 隐私与家长控制

- **家长可查看**: 所有记忆条目，了解小溪"记住了什么"
- **家长可删除**: 任何不想保留的记忆
- **家长可导出**: 完整记忆数据导出 (JSON)
- **自动清理**: 可设置记忆保留期限 (默认1年)
- **记忆归属**: 每个孩子独立记忆空间，多孩家庭互不干扰

---

## 十五、更新后的项目目录结构 (新增记忆模块)

在 server 目录中新增:

```
server/app/
├── services/
│   ├── memory_service.py           # 记忆服务主入口
│   ├── memory_extractor.py         # 从对话提取记忆 (LLM)
│   ├── memory_retriever.py         # 检索相关记忆
│   ├── session_summarizer.py       # 会话摘要生成
│   └── learning_tracker.py         # 学习进度追踪 + 间隔重复
├── orchestrator/
│   └── prompt_assembler.py         # 更新: 注入记忆上下文
```

在 Flutter 端新增:

```
app/lib/features/
├── parent/
│   ├── memory_viewer.dart          # 家长查看小溪的记忆
│   └── memory_settings.dart        # 记忆隐私设置
```

---

## 十六、更新后的开发路线图

### Phase 3: 智能辅导 + 记忆系统 (3-4 周)
- [ ] RAG 管道: Embedding + Qdrant + Reranker
- [ ] 知识库导入工具
- [ ] **记忆系统 Layer 1**: Redis 工作记忆 (多轮上下文)
- [ ] **记忆系统 Layer 2**: 会话摘要自动生成
- [ ] **记忆系统 Layer 3**: 长期记忆提取与存储
- [ ] 记忆注入 Prompt 模板
- [ ] 学习进度追踪 + 间隔重复
- [ ] 意图识别 (辅导/聊天/问答)

### Phase 4: 安全与管控 (2 周)
- [ ] 新增: 家长查看/管理小溪记忆
- [ ] 新增: 记忆保留期限设置

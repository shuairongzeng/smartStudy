# SmartStudy - 儿童AI学习陪伴App

> "小溪" - 温柔、耐心的AI学习伙伴，专门陪伴和辅导小朋友学习

## 功能特性

- 语音唤醒："小溪"唤醒词，免手操作
- 语音交互：孩子说话提问，小溪语音回答
- 智能辅导：数学、语文、英语、百科全科辅导
- 记忆系统：记住孩子的喜好、进度、薄弱环节
- 间隔复习：基于艾宾浩斯遗忘曲线的智能复习
- 家长管控：使用时长、内容安全、学习报告
- 完全本地：所有数据本地处理，隐私零泄露

## 技术栈

- **前端**: Flutter (跨平台 Android/iOS)
- **后端**: FastAPI + Python
- **LLM**: Qwen3.5 35B-A3B (vLLM)
- **STT**: Sherpa-ONNX (端侧) + FunASR (服务端)
- **TTS**: CosyVoice 3 / edge-tts
- **RAG**: Qwen Embedding 8B + Reranker 4B + Qdrant

## 快速开始

详见 [DESIGN.md](./DESIGN.md)

## 项目结构

```
smartStudy/
├── app/          # Flutter 前端
├── server/       # Python 后端
├── infra/        # Docker 部署配置
├── scripts/      # 工具脚本
└── docs/         # 文档
```

/// Interaction state machine for voice sessions.
enum InteractionState {
  idle,       // Waiting for wake word or tap
  awakened,   // Wake word detected, playing "我在听哦~"
  listening,  // Recording user speech
  thinking,   // Processing: STT → LLM
  speaking,   // Playing TTS response
}

/// Interaction mode
enum InteractionMode {
  tutor,      // 学习辅导
  companion,  // 陪伴聊天
  qa,         // 知识问答
}

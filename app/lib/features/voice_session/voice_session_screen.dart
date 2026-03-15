import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:smart_study/core/state/interaction_state.dart';
import 'package:smart_study/core/state/session_provider.dart';
import 'package:smart_study/shared/widgets/voice_wave.dart';
import 'package:smart_study/features/chat/chat_bubble.dart';

/// Main voice interaction screen
class VoiceSessionScreen extends ConsumerStatefulWidget {
  const VoiceSessionScreen({super.key});

  @override
  ConsumerState<VoiceSessionScreen> createState() => _VoiceSessionScreenState();
}

class _VoiceSessionScreenState extends ConsumerState<VoiceSessionScreen> {
  final TextEditingController _textController = TextEditingController();
  final ScrollController _scrollController = ScrollController();

  @override
  void initState() {
    super.initState();
    // Start session on screen enter
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(sessionProvider.notifier).startSession('default_child');
    });
  }

  @override
  void dispose() {
    _textController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _sendMessage() {
    final text = _textController.text.trim();
    if (text.isEmpty) return;
    _textController.clear();
    ref.read(sessionProvider.notifier).sendMessage(text);

    // Scroll to bottom
    Future.delayed(const Duration(milliseconds: 100), () {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(sessionProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('和小溪聊天'),
        centerTitle: true,
        backgroundColor: Theme.of(context).colorScheme.primary,
        foregroundColor: Colors.white,
        elevation: 0,
        actions: [
          IconButton(
            icon: const Icon(Icons.close),
            onPressed: () {
              ref.read(sessionProvider.notifier).endSession();
              Navigator.of(context).pop();
            },
          ),
        ],
      ),
      body: Column(
        children: [
          // Character + state indicator
          _buildStateIndicator(session.interactionState),

          // Chat messages
          Expanded(
            child: ListView.builder(
              controller: _scrollController,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              itemCount: session.messages.length,
              itemBuilder: (context, index) {
                final msg = session.messages[index];
                return ChatBubble(
                  message: msg.content,
                  isUser: msg.role == 'user',
                );
              },
            ),
          ),

          // Input area
          _buildInputArea(session.interactionState),
        ],
      ),
    );
  }

  Widget _buildStateIndicator(InteractionState state) {
    String statusText;
    Color statusColor;
    IconData statusIcon;

    switch (state) {
      case InteractionState.idle:
        statusText = '点击麦克风或输入文字';
        statusColor = Colors.grey;
        statusIcon = Icons.mic_none;
      case InteractionState.awakened:
        statusText = '我在听哦~';
        statusColor = Colors.green;
        statusIcon = Icons.hearing;
      case InteractionState.listening:
        statusText = '正在听你说...';
        statusColor = Colors.green;
        statusIcon = Icons.mic;
      case InteractionState.thinking:
        statusText = '让我想想...';
        statusColor = Colors.orange;
        statusIcon = Icons.psychology;
      case InteractionState.speaking:
        statusText = '小溪正在回答~';
        statusColor = Colors.blue;
        statusIcon = Icons.volume_up;
    }

    return Container(
      padding: const EdgeInsets.symmetric(vertical: 16),
      color: Theme.of(context).colorScheme.primary.withValues(alpha: 0.05),
      child: Column(
        children: [
          // Animated character (simplified)
          AnimatedContainer(
            duration: const Duration(milliseconds: 300),
            width: 80,
            height: 80,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: statusColor.withValues(alpha: 0.2),
              border: Border.all(color: statusColor, width: 3),
            ),
            child: Icon(statusIcon, size: 36, color: statusColor),
          ),
          const SizedBox(height: 8),
          Text(
            statusText,
            style: TextStyle(
              fontSize: 16,
              color: statusColor,
              fontWeight: FontWeight.w500,
            ),
          ),
          if (state == InteractionState.listening ||
              state == InteractionState.speaking)
            const Padding(
              padding: EdgeInsets.only(top: 8),
              child: VoiceWave(),
            ),
        ],
      ),
    );
  }

  Widget _buildInputArea(InteractionState state) {
    final isProcessing = state == InteractionState.thinking;

    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.05),
            blurRadius: 10,
            offset: const Offset(0, -2),
          ),
        ],
      ),
      child: SafeArea(
        child: Row(
          children: [
            // Mic button (for voice input - Phase 2)
            Container(
              width: 48,
              height: 48,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: Theme.of(context).colorScheme.primary,
              ),
              child: IconButton(
                icon: const Icon(Icons.mic, color: Colors.white),
                onPressed: isProcessing
                    ? null
                    : () {
                        // TODO: Voice recording (Phase 2)
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('语音输入 - Phase 2 实现')),
                        );
                      },
              ),
            ),
            const SizedBox(width: 8),
            // Text input
            Expanded(
              child: TextField(
                controller: _textController,
                enabled: !isProcessing,
                decoration: InputDecoration(
                  hintText: '输入你想问的问题...',
                  hintStyle: TextStyle(color: Colors.grey[400], fontSize: 16),
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(24),
                    borderSide: BorderSide.none,
                  ),
                  filled: true,
                  fillColor: Colors.grey[100],
                  contentPadding: const EdgeInsets.symmetric(
                    horizontal: 20,
                    vertical: 12,
                  ),
                ),
                onSubmitted: (_) => _sendMessage(),
              ),
            ),
            const SizedBox(width: 8),
            // Send button
            Container(
              width: 48,
              height: 48,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: isProcessing
                    ? Colors.grey
                    : Theme.of(context).colorScheme.secondary,
              ),
              child: IconButton(
                icon: isProcessing
                    ? const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Icon(Icons.send, color: Colors.white),
                onPressed: isProcessing ? null : _sendMessage,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

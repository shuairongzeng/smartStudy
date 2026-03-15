import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:smart_study/core/state/interaction_state.dart';
import 'package:smart_study/core/api/api_client.dart';

/// Session state managed by Riverpod
class SessionState {
  final String? sessionId;
  final String childId;
  final InteractionState interactionState;
  final List<ChatMessage> messages;
  final String? partialText;

  const SessionState({
    this.sessionId,
    this.childId = 'default_child',
    this.interactionState = InteractionState.idle,
    this.messages = const [],
    this.partialText,
  });

  SessionState copyWith({
    String? sessionId,
    String? childId,
    InteractionState? interactionState,
    List<ChatMessage>? messages,
    String? partialText,
  }) {
    return SessionState(
      sessionId: sessionId ?? this.sessionId,
      childId: childId ?? this.childId,
      interactionState: interactionState ?? this.interactionState,
      messages: messages ?? this.messages,
      partialText: partialText,
    );
  }
}

class ChatMessage {
  final String role; // "user" or "assistant"
  final String content;
  final DateTime timestamp;

  ChatMessage({
    required this.role,
    required this.content,
    DateTime? timestamp,
  }) : timestamp = timestamp ?? DateTime.now();
}

/// Session notifier
class SessionNotifier extends StateNotifier<SessionState> {
  final ApiClient _api;

  SessionNotifier(this._api) : super(const SessionState());

  Future<void> startSession(String childId) async {
    final result = await _api.startSession(childId);
    state = state.copyWith(
      sessionId: result['session_id'],
      childId: childId,
      interactionState: InteractionState.idle,
      messages: [],
    );
  }

  Future<void> sendMessage(String text) async {
    if (state.sessionId == null) return;

    // Add user message
    final userMsg = ChatMessage(role: 'user', content: text);
    state = state.copyWith(
      messages: [...state.messages, userMsg],
      interactionState: InteractionState.thinking,
    );

    // Call API
    try {
      final reply = await _api.chat(
        childId: state.childId,
        message: text,
        sessionId: state.sessionId,
      );

      final assistantMsg = ChatMessage(role: 'assistant', content: reply);
      state = state.copyWith(
        messages: [...state.messages, assistantMsg],
        interactionState: InteractionState.speaking,
      );
    } catch (e) {
      state = state.copyWith(interactionState: InteractionState.idle);
    }
  }

  void setInteractionState(InteractionState newState) {
    state = state.copyWith(interactionState: newState);
  }

  Future<void> endSession() async {
    if (state.sessionId != null) {
      await _api.endSession(state.sessionId!);
    }
    state = const SessionState();
  }
}

// Providers
final apiClientProvider = Provider<ApiClient>((ref) {
  return ApiClient();
});

final sessionProvider =
    StateNotifierProvider<SessionNotifier, SessionState>((ref) {
  final api = ref.watch(apiClientProvider);
  return SessionNotifier(api);
});

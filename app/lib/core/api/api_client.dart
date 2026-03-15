import 'package:dio/dio.dart';

/// API client for communicating with SmartStudy backend.
class ApiClient {
  late final Dio _dio;

  // Default to localhost - user should configure for their server IP
  String baseUrl;

  ApiClient({this.baseUrl = 'http://192.168.1.100:8080'}) {
    _dio = Dio(BaseOptions(
      baseUrl: baseUrl,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 30),
      headers: {'Content-Type': 'application/json'},
    ));
  }

  /// Start a new session
  Future<Map<String, dynamic>> startSession(String childId) async {
    final response = await _dio.post('/v1/session/start', data: {
      'child_id': childId,
    });
    return response.data;
  }

  /// Send a chat message (REST, non-streaming)
  Future<String> chat({
    required String childId,
    required String message,
    String? sessionId,
    String mode = 'companion',
  }) async {
    final response = await _dio.post('/v1/chat', data: {
      'child_id': childId,
      'message': message,
      'session_id': sessionId,
      'mode': mode,
    });
    return response.data['reply'] ?? '';
  }

  /// End a session
  Future<void> endSession(String sessionId) async {
    await _dio.post('/v1/session/$sessionId/end');
  }

  /// Request TTS audio for text
  Future<List<int>> requestTTS(String text) async {
    final response = await _dio.post(
      '/v1/tts',
      data: {'text': text},
      options: Options(responseType: ResponseType.bytes),
    );
    return response.data;
  }

  /// Get session info
  Future<Map<String, dynamic>> getSession(String sessionId) async {
    final response = await _dio.get('/v1/session/$sessionId');
    return response.data;
  }

  /// Health check
  Future<bool> healthCheck() async {
    try {
      final response = await _dio.get('/health');
      return response.data['status'] == 'ok';
    } catch (_) {
      return false;
    }
  }

  /// Update base URL (for server discovery)
  void updateBaseUrl(String newUrl) {
    baseUrl = newUrl;
    _dio.options.baseUrl = newUrl;
  }
}

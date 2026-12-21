/// Safe logging utility that strips tokens, OTPs, and PII before emitting logs.
class SafeLogger {
  SafeLogger({void Function(String line)? sink}) : _sink = sink;

  final void Function(String line)? _sink;
  final List<String> _buffer = <String>[];

  List<String> get recordedLogs => List.unmodifiable(_buffer);

  static const Set<String> _sensitiveKeys = <String>{
    'authorization',
    'access_token',
    'accesstoken',
    'refresh_token',
    'refreshtoken',
    'session_id',
    'sessionid',
    'otp',
    'code',
    'password',
    'phone',
    'phone_number',
    'email',
    'token',
    'secret',
  };

  static final RegExp _bearerRegex = RegExp(
    r'Bearer\s+[A-Za-z0-9\-._~+/]+=*',
    caseSensitive: false,
  );
  static final RegExp _phoneRegex = RegExp(r'\+?[0-9]{10,15}');

  void info(String message, {Map<String, Object?> context = const {}}) {
    _emit('INFO', message, context);
  }

  void warn(String message, {Map<String, Object?> context = const {}}) {
    _emit('WARN', message, context);
  }

  void error(String message, {Map<String, Object?> context = const {}}) {
    _emit('ERROR', message, context);
  }

  void _emit(String level, String message, Map<String, Object?> context) {
    final sanitizedMessage = sanitizeString(message);
    final sanitizedContext = sanitizeMap(context);
    final line = '[$level] $sanitizedMessage ${sanitizedContext.isEmpty ? '' : sanitizedContext}';
    _buffer.add(line.trim());
    _sink?.call(line.trim());
  }

  static String sanitizeString(String input) {
    return input
        .replaceAll(_bearerRegex, 'Bearer [REDACTED]')
        .replaceAll(_phoneRegex, '[REDACTED_PHONE]');
  }

  static Map<String, Object?> sanitizeMap(Map<String, Object?> input) {
    final result = <String, Object?>{};
    for (final entry in input.entries) {
      final normalizedKey = entry.key.toLowerCase();
      if (_sensitiveKeys.contains(normalizedKey)) {
        result[entry.key] = '[REDACTED]';
      } else if (entry.value is Map<String, Object?>) {
        result[entry.key] = sanitizeMap(entry.value! as Map<String, Object?>);
      } else if (entry.value is String) {
        result[entry.key] = sanitizeString(entry.value! as String);
      } else {
        result[entry.key] = entry.value;
      }
    }
    return result;
  }
}

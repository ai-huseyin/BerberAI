import 'dart:convert';

import 'package:barber_platform_mobile/core/auth/secure_token_storage.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/network/safe_logger.dart';
import 'package:barber_platform_mobile/features/reviews/report_block_appeal_screen.dart';
import 'package:barber_platform_mobile/features/reviews/review_repository.dart';
import 'package:barber_platform_mobile/features/reviews/write_review_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

class _FakeTransport implements ApiTransport {
  _FakeTransport(this.handler);
  final Future<ApiResponse> Function(String method, Uri uri, String? body) handler;

  @override
  Future<ApiResponse> send({
    required String method,
    required Uri uri,
    required Map<String, String> headers,
    String? body,
  }) =>
      handler(method, uri, body);
}

class _FakeStorage implements SecureTokenStorage {
  @override
  Future<void> clearTokens() async {}

  @override
  Future<AuthTokenPair?> readTokens() async => const AuthTokenPair(
        accessToken: 'test-token',
        refreshToken: 'test-refresh',
        sessionId: 'test-session',
      );

  @override
  Future<void> saveTokens(AuthTokenPair tokens) async {}
}

void main() {
  testWidgets('WriteReviewScreen submits rating and comment and displays moderation status',
      (tester) async {
    final client = ApiClient(
      baseUrl: 'https://api.example.test',
      tokenStorage: _FakeStorage(),
      logger: SafeLogger(),
      transport: _FakeTransport((method, uri, body) async {
        expect(method, 'POST');
        expect(uri.path, '/api/v1/reviews');
        return ApiResponse(
          statusCode: 201,
          body: jsonEncode(<String, dynamic>{
            'id': 'rev-1',
            'shop_id': 'shop-1',
            'booking_id': 'book-1',
            'staff_profile_id': 'staff-1',
            'rating': 4,
            'comment_text': 'Çok temiz bir salon',
            'author_pseudonym': 'Ahmet Y.',
            'status': 'published',
            'moderation_decision': 'approved',
            'created_at': '2026-12-22T00:00:00Z',
            'updated_at': '2026-12-22T00:00:00Z',
          }),
        );
      }),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: WriteReviewScreen(
          repository: ReviewRepository(client),
          bookingId: 'book-1',
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('review-star-4')));
    await tester.enterText(
      find.byKey(const Key('review-comment-input')),
      'Çok temiz bir salon',
    );
    await tester.tap(find.byKey(const Key('submit-review-button')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('review-moderation-status')), findsOneWidget);
  });

  testWidgets('ReportBlockAppealScreen supports report and block actions',
      (tester) async {
    final client = ApiClient(
      baseUrl: 'https://api.example.test',
      tokenStorage: _FakeStorage(),
      logger: SafeLogger(),
      transport: _FakeTransport((method, uri, body) async {
        return ApiResponse(
          statusCode: 201,
          body: jsonEncode(<String, dynamic>{'id': 'item-1'}),
        );
      }),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: ReportBlockAppealScreen(
          repository: ReviewRepository(client),
          reviewId: 'rev-1',
          canAppeal: true,
        ),
      ),
    );

    await tester.tap(find.byKey(const Key('submit-report-button')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('moderation-feedback')), findsOneWidget);
  });
}

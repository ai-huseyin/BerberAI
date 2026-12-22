import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/customer/customer_models.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';

class CustomerRepository {
  CustomerRepository({required ApiClient apiClient}) : _apiClient = apiClient;

  final ApiClient _apiClient;

  Future<List<ShopSummary>> listPublicShops({
    String? city,
    String? district,
    int page = 1,
    int pageSize = 20,
  }) async {
    final json = await _apiClient.getJson(
      '/shops',
      authenticated: false,
      queryParameters: <String, dynamic>{
        'page': page,
        'page_size': pageSize,
        if (city != null && city.trim().isNotEmpty) 'city': city.trim(),
        if (district != null && district.trim().isNotEmpty)
          'district': district.trim(),
      },
    );
    final items = json['items'] as List<dynamic>? ?? const [];
    return items
        .map((e) => ShopSummary.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<ShopDetail> getShopDetail(String shopId) async {
    final json = await _apiClient.getJson(
      '/shops/$shopId',
      authenticated: false,
    );
    return ShopDetail.fromJson(json);
  }

  Future<List<ServiceItem>> listShopServices(String shopId) async {
    final list = await _apiClient.getJsonList(
      '/shops/$shopId/services',
      authenticated: false,
    );
    return list
        .map((e) => ServiceItem.fromJson(e as Map<String, dynamic>))
        .where((s) => s.isActive)
        .toList();
  }

  Future<ShopSlotsAvailability> getAvailableSlots({
    required String shopId,
    required String dateIso,
    required List<String> serviceIds,
    String? staffProfileId,
  }) async {
    final json = await _apiClient.getJson(
      '/shops/$shopId/availability/slots',
      authenticated: false,
      queryParameters: <String, dynamic>{
        'date': dateIso,
        'service_ids': serviceIds,
        if (staffProfileId != null) 'staff_profile_id': staffProfileId,
      },
    );
    return ShopSlotsAvailability.fromJson(json);
  }

  Future<BookingRecord> createBooking({
    required String shopId,
    required List<String> serviceIds,
    required DateTime startAtUtc,
    required String idempotencyKey,
    String? staffProfileId,
    HairModelBookingDraft? hairModel,
  }) async {
    final json = await _apiClient.postJson(
      '/bookings',
      extraHeaders: <String, String>{'Idempotency-Key': idempotencyKey},
      body: <String, dynamic>{
        'shop_id': shopId,
        'service_ids': serviceIds,
        'start_at': startAtUtc.toUtc().toIso8601String(),
        'booking_source': 'app',
        if (staffProfileId != null) 'staff_profile_id': staffProfileId,
        if (hairModel != null) 'hair_model': hairModel.toJson(),
      },
    );
    return BookingRecord.fromJson(json);
  }

  Future<List<BookingRecord>> listMyBookings({
    bool upcomingOnly = false,
    bool historyOnly = false,
  }) async {
    final json = await _apiClient.getJson(
      '/bookings/me',
      queryParameters: <String, dynamic>{
        if (upcomingOnly) 'upcoming_only': true,
        if (historyOnly) 'history_only': true,
      },
    );
    final items = json['items'] as List<dynamic>? ?? const [];
    return items
        .map((e) => BookingRecord.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<BookingRecord> cancelBooking({
    required String bookingId,
    String? reason,
  }) async {
    final json = await _apiClient.postJson(
      '/bookings/$bookingId/cancel',
      body: reason != null && reason.trim().isNotEmpty
          ? <String, dynamic>{'reason': reason.trim()}
          : null,
    );
    return BookingRecord.fromJson(json);
  }
}

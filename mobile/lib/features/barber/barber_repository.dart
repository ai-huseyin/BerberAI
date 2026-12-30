import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/customer/customer_models.dart';

class ShopStaffMember {
  const ShopStaffMember({
    required this.membershipId,
    required this.userId,
    required this.role,
    required this.status,
    this.staffProfileId,
    this.displayName,
  });

  factory ShopStaffMember.fromJson(Map<String, dynamic> json) {
    return ShopStaffMember(
      membershipId: json['membership_id'] as String,
      userId: json['user_id'] as String,
      role: json['role'] as String,
      status: json['status'] as String,
      staffProfileId: json['staff_profile_id'] as String?,
      displayName: json['display_name'] as String?,
    );
  }

  final String membershipId;
  final String userId;
  final String role;
  final String status;
  final String? staffProfileId;
  final String? displayName;
}

class BarberRepository {
  BarberRepository({
    required ApiClient apiClient,
    bool Function()? isDemoMode,
    DemoDataStore? demoStore,
  })  : _apiClient = apiClient,
        _isDemoMode = isDemoMode ?? (() => false),
        _demoStore = demoStore ?? DemoDataStore.instance;

  final ApiClient _apiClient;
  final bool Function() _isDemoMode;
  final DemoDataStore _demoStore;

  Future<List<ShopStaffMember>> listShopMembers(String shopId) async {
    if (_isDemoMode()) {
      final shop = _demoStore.getShopDetail(shopId);
      return shop.staff
          .map(
            (s) => ShopStaffMember(
              membershipId: 'mem-${s.id}',
              userId: 'user-${s.id}',
              role: 'staff',
              status: 'active',
              staffProfileId: s.id,
              displayName: s.displayName,
            ),
          )
          .toList();
    }
    final list = await _apiClient.getJsonList('/shops/$shopId/members');
    return list
        .map((e) => ShopStaffMember.fromJson(e as Map<String, dynamic>))
        .where((m) => m.status == 'active')
        .toList();
  }

  Future<List<BookingRecord>> listShopBookings({
    required String shopId,
    String? staffProfileId,
    String? statusFilter,
    DateTime? fromAt,
    DateTime? toAt,
  }) async {
    if (_isDemoMode()) {
      return _demoStore.listBookings().where((b) => b.shopId == shopId).toList();
    }
    final json = await _apiClient.getJson(
      '/shops/$shopId/bookings',
      queryParameters: <String, dynamic>{
        if (staffProfileId != null) 'staff_profile_id': staffProfileId,
        if (statusFilter != null) 'status': statusFilter,
        if (fromAt != null) 'from_at': fromAt.toUtc().toIso8601String(),
        if (toAt != null) 'to_at': toAt.toUtc().toIso8601String(),
      },
    );
    final items = json['items'] as List<dynamic>? ?? const [];
    return items
        .map((e) => BookingRecord.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<BookingRecord> confirmBooking(String bookingId) async {
    final json = await _apiClient.postJson('/bookings/$bookingId/confirm');
    return BookingRecord.fromJson(json);
  }

  Future<BookingRecord> rejectBooking(String bookingId, {String? reason}) async {
    final json = await _apiClient.postJson(
      '/bookings/$bookingId/reject',
      body: reason != null && reason.trim().isNotEmpty
          ? <String, dynamic>{'reason': reason.trim()}
          : null,
    );
    return BookingRecord.fromJson(json);
  }

  Future<BookingRecord> completeBooking(String bookingId) async {
    final json = await _apiClient.postJson('/bookings/$bookingId/complete');
    return BookingRecord.fromJson(json);
  }

  Future<BookingRecord> markNoShow(String bookingId) async {
    final json = await _apiClient.postJson('/bookings/$bookingId/no-show');
    return BookingRecord.fromJson(json);
  }
}

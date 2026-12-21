class MoneyValue {
  const MoneyValue({required this.amount, required this.currency});

  factory MoneyValue.fromJson(Map<String, dynamic> json) {
    return MoneyValue(
      amount: json['amount'].toString(),
      currency: json['currency'] as String? ?? 'TRY',
    );
  }

  final String amount;
  final String currency;

  String get formatted => '$amount $currency';
}

class ShopSummary {
  const ShopSummary({
    required this.id,
    required this.name,
    required this.slug,
    required this.city,
    required this.district,
    required this.timezone,
    this.latitude,
    this.longitude,
    this.distanceMeters,
  });

  factory ShopSummary.fromJson(Map<String, dynamic> json) {
    return ShopSummary(
      id: json['id'] as String,
      name: json['name'] as String,
      slug: json['slug'] as String,
      city: json['city'] as String,
      district: json['district'] as String,
      timezone: json['timezone'] as String? ?? 'Europe/Istanbul',
      latitude: _parseDouble(json['latitude']),
      longitude: _parseDouble(json['longitude']),
      distanceMeters: _parseDouble(json['distance_meters']),
    );
  }

  final String id;
  final String name;
  final String slug;
  final String city;
  final String district;
  final String timezone;
  final double? latitude;
  final double? longitude;
  final double? distanceMeters;
}

class StaffSummary {
  const StaffSummary({
    required this.id,
    required this.displayName,
    this.bio,
  });

  factory StaffSummary.fromJson(Map<String, dynamic> json) {
    return StaffSummary(
      id: json['id'] as String,
      displayName: json['display_name'] as String,
      bio: json['bio'] as String?,
    );
  }

  final String id;
  final String displayName;
  final String? bio;
}

class ShopDetail extends ShopSummary {
  const ShopDetail({
    required super.id,
    required super.name,
    required super.slug,
    required super.city,
    required super.district,
    required super.timezone,
    super.latitude,
    super.longitude,
    super.distanceMeters,
    required this.addressLine,
    this.description,
    this.staff = const [],
  });

  factory ShopDetail.fromJson(Map<String, dynamic> json) {
    final staffJson = json['staff'] as List<dynamic>? ?? const [];
    return ShopDetail(
      id: json['id'] as String,
      name: json['name'] as String,
      slug: json['slug'] as String,
      city: json['city'] as String,
      district: json['district'] as String,
      timezone: json['timezone'] as String? ?? 'Europe/Istanbul',
      latitude: _parseDouble(json['latitude']),
      longitude: _parseDouble(json['longitude']),
      distanceMeters: _parseDouble(json['distance_meters']),
      addressLine: json['address_line'] as String? ?? '',
      description: json['description'] as String?,
      staff: staffJson
          .map((e) => StaffSummary.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  final String addressLine;
  final String? description;
  final List<StaffSummary> staff;
}

class ServiceItem {
  const ServiceItem({
    required this.id,
    required this.name,
    required this.category,
    required this.durationMinutes,
    required this.bufferMinutes,
    required this.priceAmount,
    required this.currency,
    required this.isActive,
  });

  factory ServiceItem.fromJson(Map<String, dynamic> json) {
    return ServiceItem(
      id: json['id'] as String,
      name: json['name'] as String,
      category: json['category'] as String? ?? 'general',
      durationMinutes: json['duration_minutes'] as int,
      bufferMinutes: json['buffer_minutes'] as int? ?? 0,
      priceAmount: json['price_amount'].toString(),
      currency: json['currency'] as String? ?? 'TRY',
      isActive: json['is_active'] as bool? ?? true,
    );
  }

  final String id;
  final String name;
  final String category;
  final int durationMinutes;
  final int bufferMinutes;
  final String priceAmount;
  final String currency;
  final bool isActive;
}

class AvailabilitySlot {
  const AvailabilitySlot({
    required this.staffProfileId,
    required this.staffDisplayName,
    required this.startAtUtc,
    required this.endAtUtc,
    required this.localStart,
    required this.localEnd,
  });

  factory AvailabilitySlot.fromJson(Map<String, dynamic> json) {
    return AvailabilitySlot(
      staffProfileId: json['staff_profile_id'] as String,
      staffDisplayName: json['staff_display_name'] as String,
      startAtUtc: DateTime.parse(json['start_at_utc'] as String),
      endAtUtc: DateTime.parse(json['end_at_utc'] as String),
      localStart: DateTime.parse(json['local_start'] as String),
      localEnd: DateTime.parse(json['local_end'] as String),
    );
  }

  final String staffProfileId;
  final String staffDisplayName;
  final DateTime startAtUtc;
  final DateTime endAtUtc;
  final DateTime localStart;
  final DateTime localEnd;

  String get localTimeRange {
    String two(int n) => n.toString().padLeft(2, '0');
    return '${two(localStart.hour)}:${two(localStart.minute)} - ${two(localEnd.hour)}:${two(localEnd.minute)}';
  }
}

class ShopSlotsAvailability {
  const ShopSlotsAvailability({
    required this.shopId,
    required this.shopTimezone,
    required this.totalServiceMinutes,
    required this.bufferMinutes,
    required this.subtotal,
    required this.slots,
  });

  factory ShopSlotsAvailability.fromJson(Map<String, dynamic> json) {
    final slotsJson = json['slots'] as List<dynamic>? ?? const [];
    return ShopSlotsAvailability(
      shopId: json['shop_id'] as String,
      shopTimezone: json['shop_timezone'] as String? ?? 'Europe/Istanbul',
      totalServiceMinutes: json['total_service_minutes'] as int,
      bufferMinutes: json['buffer_minutes'] as int? ?? 0,
      subtotal: MoneyValue.fromJson(json['subtotal'] as Map<String, dynamic>),
      slots: slotsJson
          .map((e) => AvailabilitySlot.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  final String shopId;
  final String shopTimezone;
  final int totalServiceMinutes;
  final int bufferMinutes;
  final MoneyValue subtotal;
  final List<AvailabilitySlot> slots;
}

class BookingLineItem {
  const BookingLineItem({
    required this.id,
    required this.serviceId,
    required this.serviceNameSnapshot,
    required this.durationMinutesSnapshot,
    required this.unitPrice,
  });

  factory BookingLineItem.fromJson(Map<String, dynamic> json) {
    return BookingLineItem(
      id: json['id'] as String,
      serviceId: json['service_id'] as String,
      serviceNameSnapshot: json['service_name_snapshot'] as String,
      durationMinutesSnapshot: json['duration_minutes_snapshot'] as int,
      unitPrice: MoneyValue.fromJson(json['unit_price'] as Map<String, dynamic>),
    );
  }

  final String id;
  final String serviceId;
  final String serviceNameSnapshot;
  final int durationMinutesSnapshot;
  final MoneyValue unitPrice;
}

class BookingRecord {
  const BookingRecord({
    required this.id,
    required this.shopId,
    required this.staffProfileId,
    required this.status,
    required this.startAt,
    required this.endAt,
    required this.shopTimezone,
    required this.totalServiceMinutes,
    required this.subtotal,
    this.staffDisplayNameSnapshot,
    this.cancellationReason,
    this.items = const [],
  });

  factory BookingRecord.fromJson(Map<String, dynamic> json) {
    final itemsJson = json['items'] as List<dynamic>? ?? const [];
    return BookingRecord(
      id: json['id'] as String,
      shopId: json['shop_id'] as String,
      staffProfileId: json['staff_profile_id'] as String,
      staffDisplayNameSnapshot: json['staff_display_name_snapshot'] as String?,
      status: json['status'] as String,
      startAt: DateTime.parse(json['start_at'] as String),
      endAt: DateTime.parse(json['end_at'] as String),
      shopTimezone: json['shop_timezone'] as String? ?? 'Europe/Istanbul',
      totalServiceMinutes: json['total_service_minutes'] as int,
      subtotal: MoneyValue.fromJson(json['subtotal'] as Map<String, dynamic>),
      cancellationReason: json['cancellation_reason'] as String?,
      items: itemsJson
          .map((e) => BookingLineItem.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }

  final String id;
  final String shopId;
  final String staffProfileId;
  final String? staffDisplayNameSnapshot;
  final String status;
  final DateTime startAt;
  final DateTime endAt;
  final String shopTimezone;
  final int totalServiceMinutes;
  final MoneyValue subtotal;
  final String? cancellationReason;
  final List<BookingLineItem> items;

  bool get canCustomerCancel =>
      status == 'pending_confirmation' || status == 'confirmed';
}

double? _parseDouble(Object? raw) {
  if (raw == null) return null;
  if (raw is num) return raw.toDouble();
  return double.tryParse(raw.toString());
}

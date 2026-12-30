import 'package:barber_platform_mobile/features/customer/customer_models.dart';
import 'package:flutter/foundation.dart';

class DemoBreakItem {
  const DemoBreakItem({
    required this.id,
    required this.title,
    required this.startTime,
    required this.endTime,
    required this.isAllDay,
  });

  final String id;
  final String title;
  final String startTime;
  final String endTime;
  final bool isAllDay;
}

class DemoReviewItem {
  const DemoReviewItem({
    required this.id,
    required this.shopId,
    required this.rating,
    required this.comment,
    required this.isAnonymous,
    required this.authorName,
    required this.createdAt,
    this.moderationStatus = 'approved',
  });

  final String id;
  final String shopId;
  final int rating;
  final String comment;
  final bool isAnonymous;
  final String authorName;
  final DateTime createdAt;
  final String moderationStatus;
}

class DemoPaymentMethod {
  const DemoPaymentMethod({
    required this.id,
    required this.label,
    required this.brand,
    required this.last4,
    required this.expiry,
    this.isDefault = false,
  });

  final String id;
  final String label;
  final String brand;
  final String last4;
  final String expiry;
  final bool isDefault;
}

class DemoPaymentTransaction {
  const DemoPaymentTransaction({
    required this.id,
    required this.bookingId,
    required this.customerName,
    required this.methodLabel,
    required this.amountFormatted,
    required this.status,
    required this.createdAt,
  });

  final String id;
  final String bookingId;
  final String customerName;
  final String methodLabel;
  final String amountFormatted;
  final String status;
  final DateTime createdAt;
}

/// In-memory local store used when the user is in Demo Mode (or offline demo fallback).
/// Supports full read/write across customer and barber flows without requiring a backend.
class DemoDataStore extends ChangeNotifier {
  DemoDataStore._internal() {
    _seed();
  }

  static final DemoDataStore instance = DemoDataStore._internal();

  final List<ShopDetail> _shops = [];
  final Map<String, List<ServiceItem>> _servicesByShop = {};
  final List<BookingRecord> _bookings = [];
  final Map<String, String> _paymentMethodByBooking = {};
  final Map<String, String?> _coverPhotos = {};
  final Map<String, List<String>> _galleryPhotos = {};
  final List<DemoReviewItem> _reviews = [];
  final List<DemoPaymentMethod> _savedCards = [];
  final List<DemoPaymentTransaction> _transactions = [];

  // Barber shop owner state
  String shopLocationSource = 'manual';
  String shopAddressLine = 'Moda Caddesi No: 42, Kat: 1';
  String shopCity = 'İstanbul';
  String shopDistrict = 'Kadıköy';
  final List<Map<String, String>> staffInvitations = [];
  final Map<int, Map<String, Object>> workingHoursByDay = {};
  final List<DemoBreakItem> breaks = [];

  // Barber IBAN & Payout settings
  String iban = 'TR330006100519786457841326';
  String accountHolder = 'Kemal Usta Berberlik Hizmetleri';
  String bankName = 'Ziraat Bankası';
  bool acceptOnlinePayments = true;
  bool acceptDepositPayments = true;

  void _seed() {
    const shop1 = ShopDetail(
      id: 'demo-shop-1',
      name: 'Moda Blade Studio',
      slug: 'moda-blade-studio',
      city: 'İstanbul',
      district: 'Kadıköy',
      timezone: 'Europe/Istanbul',
      latitude: 40.9862,
      longitude: 29.0285,
      addressLine: 'Moda Caddesi No: 42, Kadıköy',
      description: 'Modern erkek bakımı, fade kesim ve sıcak havlu tıraş deneyimi.',
      staff: [
        StaffSummary(
          id: 'demo-staff-1',
          displayName: 'Kemal Usta',
          bio: '14 yıllık deneyim • Skin Fade & Klasik Makas Uzmanı',
        ),
        StaffSummary(
          id: 'demo-staff-2',
          displayName: 'Arda Kaya',
          bio: 'Sakal tasarımı ve modern stil danışmanı',
        ),
      ],
    );

    const shop2 = ShopDetail(
      id: 'demo-shop-2',
      name: 'Nişantaşı Grooming Club',
      slug: 'nisantasi-grooming-club',
      city: 'İstanbul',
      district: 'Şişli',
      timezone: 'Europe/Istanbul',
      latitude: 41.0505,
      longitude: 28.9936,
      addressLine: 'Teşvikiye Caddesi No: 18, Nişantaşı',
      description: 'Kişiye özel yüz analizi, VIP bakım ve premium saç tasarımı.',
      staff: [
        StaffSummary(
          id: 'demo-staff-3',
          displayName: 'Serkan Demir',
          bio: 'Master Barber • Yüz Şekline Göre Stil Tasarımı',
        ),
      ],
    );

    const shop3 = ShopDetail(
      id: 'demo-shop-3',
      name: 'Beşiktaş Makas Atölyesi',
      slug: 'besiktas-makas-atolyesi',
      city: 'İstanbul',
      district: 'Beşiktaş',
      timezone: 'Europe/Istanbul',
      latitude: 41.0422,
      longitude: 29.0067,
      addressLine: 'Sinanpaşa Mahallesi Şair Nedim Cd. No: 9',
      description: 'Hızlı, titiz ve modern kesimler.',
      staff: [
        StaffSummary(
          id: 'demo-staff-4',
          displayName: 'Mert Can',
          bio: 'Taper Fade & Texture Uzmanı',
        ),
      ],
    );

    _shops.addAll([shop1, shop2, shop3]);

    _servicesByShop['demo-shop-1'] = [
      const ServiceItem(
        id: 'srv-1',
        name: 'Saç Kesimi & Yıkama',
        category: 'haircut',
        durationMinutes: 40,
        bufferMinutes: 5,
        priceAmount: '450',
        currency: 'TRY',
        isActive: true,
      ),
      const ServiceItem(
        id: 'srv-2',
        name: 'Sakal Tıraşı & Buhar Bakımı',
        category: 'beard',
        durationMinutes: 25,
        bufferMinutes: 5,
        priceAmount: '250',
        currency: 'TRY',
        isActive: true,
      ),
      const ServiceItem(
        id: 'srv-3',
        name: 'VIP Saç + Sakal + Maske Paketi',
        category: 'combo',
        durationMinutes: 65,
        bufferMinutes: 10,
        priceAmount: '650',
        currency: 'TRY',
        isActive: true,
      ),
    ];

    _servicesByShop['demo-shop-2'] = [
      const ServiceItem(
        id: 'srv-4',
        name: 'Executive Saç Tasarımı',
        category: 'haircut',
        durationMinutes: 45,
        bufferMinutes: 10,
        priceAmount: '750',
        currency: 'TRY',
        isActive: true,
      ),
      const ServiceItem(
        id: 'srv-5',
        name: 'Klasik Ustura & Sıcak Havlu',
        category: 'beard',
        durationMinutes: 30,
        bufferMinutes: 5,
        priceAmount: '400',
        currency: 'TRY',
        isActive: true,
      ),
    ];

    _servicesByShop['demo-shop-3'] = [
      const ServiceItem(
        id: 'srv-6',
        name: 'Modern Fade Kesim',
        category: 'haircut',
        durationMinutes: 35,
        bufferMinutes: 5,
        priceAmount: '400',
        currency: 'TRY',
        isActive: true,
      ),
    ];

    final now = DateTime.now();
    _bookings.addAll([
      BookingRecord(
        id: 'demo-bk-1',
        shopId: 'demo-shop-1',
        staffProfileId: 'demo-staff-1',
        status: 'confirmed',
        startAt: now.add(const Duration(days: 1, hours: 2)).toUtc(),
        endAt: now.add(const Duration(days: 1, hours: 2, minutes: 40)).toUtc(),
        shopTimezone: 'Europe/Istanbul',
        totalServiceMinutes: 40,
        subtotal: const MoneyValue(amount: '450', currency: 'TRY'),
        staffDisplayNameSnapshot: 'Kemal Usta',
        items: const [
          BookingLineItem(
            id: 'bli-1',
            serviceId: 'srv-1',
            serviceNameSnapshot: 'Saç Kesimi & Yıkama',
            durationMinutesSnapshot: 40,
            unitPrice: MoneyValue(amount: '450', currency: 'TRY'),
          ),
        ],
      ),
      BookingRecord(
        id: 'demo-bk-2',
        shopId: 'demo-shop-1',
        staffProfileId: 'demo-staff-2',
        status: 'completed',
        startAt: now.subtract(const Duration(days: 6)).toUtc(),
        endAt: now.subtract(const Duration(days: 6)).add(const Duration(minutes: 65)).toUtc(),
        shopTimezone: 'Europe/Istanbul',
        totalServiceMinutes: 65,
        subtotal: const MoneyValue(amount: '650', currency: 'TRY'),
        staffDisplayNameSnapshot: 'Arda Kaya',
        items: const [
          BookingLineItem(
            id: 'bli-2',
            serviceId: 'srv-3',
            serviceNameSnapshot: 'VIP Saç + Sakal + Maske Paketi',
            durationMinutesSnapshot: 65,
            unitPrice: MoneyValue(amount: '650', currency: 'TRY'),
          ),
        ],
      ),
    ]);

    _reviews.addAll([
      DemoReviewItem(
        id: 'rev-1',
        shopId: 'demo-shop-1',
        rating: 5,
        comment: 'Kemal Usta fade geçişini kusursuz yaptı, ortam çok temiz ve hijyenik.',
        isAnonymous: false,
        authorName: 'Burak T.',
        createdAt: now.subtract(const Duration(days: 3)),
      ),
      DemoReviewItem(
        id: 'rev-2',
        shopId: 'demo-shop-1',
        rating: 5,
        comment: 'Randevu tam saatinde başladı, bekleme yok. Kesinlikle tavsiye ederim.',
        isAnonymous: true,
        authorName: 'Anonim Müşteri',
        createdAt: now.subtract(const Duration(days: 8)),
      ),
    ]);

    _savedCards.add(
      const DemoPaymentMethod(
        id: 'card-1',
        label: 'Bonus Mastercard',
        brand: 'Mastercard',
        last4: '4821',
        expiry: '08/28',
        isDefault: true,
      ),
    );

    _transactions.addAll([
      DemoPaymentTransaction(
        id: 'tx-1',
        bookingId: 'demo-bk-2',
        customerName: 'Emre Yılmaz',
        methodLabel: 'Online Kart (•••• 4821)',
        amountFormatted: '650 TRY',
        status: 'Tamamlandı',
        createdAt: now.subtract(const Duration(days: 6)),
      ),
      DemoPaymentTransaction(
        id: 'tx-2',
        bookingId: 'demo-bk-1',
        customerName: 'Emre Yılmaz',
        methodLabel: 'Ön Ödeme / Kapora (%20)',
        amountFormatted: '90 TRY',
        status: 'Onaylandı',
        createdAt: now.subtract(const Duration(hours: 4)),
      ),
    ]);

    for (var day = 1; day <= 6; day++) {
      workingHoursByDay[day] = {
        'isWorking': true,
        'start': '09:00',
        'end': '20:00',
      };
    }
    workingHoursByDay[7] = {
      'isWorking': false,
      'start': '10:00',
      'end': '17:00',
    };

    breaks.add(
      const DemoBreakItem(
        id: 'brk-1',
        title: 'Öğle Arası',
        startTime: '13:00',
        endTime: '14:00',
        isAllDay: false,
      ),
    );
  }

  List<ShopSummary> get shops => List.unmodifiable(_shops);

  ShopDetail getShopDetail(String shopId) {
    return _shops.firstWhere(
      (s) => s.id == shopId,
      orElse: () => _shops.first,
    );
  }

  String? getCoverPhoto(String shopId) => _coverPhotos[shopId];

  List<String> getGalleryPhotos(String shopId) =>
      List.unmodifiable(_galleryPhotos[shopId] ?? const []);

  void setCoverPhoto(String shopId, String dataUrl) {
    _coverPhotos[shopId] = dataUrl;
    notifyListeners();
  }

  void addGalleryPhoto(String shopId, String dataUrl) {
    final list = _galleryPhotos.putIfAbsent(shopId, () => []);
    list.insert(0, dataUrl);
    notifyListeners();
  }

  void removeGalleryPhoto(String shopId, int index) {
    final list = _galleryPhotos[shopId];
    if (list != null && index >= 0 && index < list.length) {
      list.removeAt(index);
      notifyListeners();
    }
  }

  List<ServiceItem> listServices(String shopId) {
    return List.unmodifiable(_servicesByShop[shopId] ?? const []);
  }

  ServiceItem upsertService({
    required String shopId,
    String? id,
    required String name,
    required String category,
    required int durationMinutes,
    required int bufferMinutes,
    required String priceAmount,
  }) {
    final list = _servicesByShop.putIfAbsent(shopId, () => []);
    final item = ServiceItem(
      id: id ?? 'srv-${DateTime.now().millisecondsSinceEpoch}',
      name: name,
      category: category,
      durationMinutes: durationMinutes,
      bufferMinutes: bufferMinutes,
      priceAmount: priceAmount,
      currency: 'TRY',
      isActive: true,
    );
    final idx = list.indexWhere((s) => s.id == item.id);
    if (idx >= 0) {
      list[idx] = item;
    } else {
      list.add(item);
    }
    notifyListeners();
    return item;
  }

  void deleteService(String shopId, String serviceId) {
    _servicesByShop[shopId]?.removeWhere((s) => s.id == serviceId);
    notifyListeners();
  }

  ShopSlotsAvailability getSlots({
    required String shopId,
    required String dateIso,
    required List<String> serviceIds,
    String? staffProfileId,
  }) {
    final detail = getShopDetail(shopId);
    final services = listServices(shopId)
        .where((s) => serviceIds.contains(s.id))
        .toList();
    final totalMinutes =
        services.fold<int>(0, (sum, s) => sum + s.durationMinutes);
    final totalBuffer = services.fold<int>(0, (sum, s) => sum + s.bufferMinutes);
    final totalAmount = services.fold<double>(
      0,
      (sum, s) => sum + (double.tryParse(s.priceAmount) ?? 0),
    );
    final date = DateTime.tryParse(dateIso) ?? DateTime.now();
    final staff = staffProfileId != null
        ? detail.staff.where((s) => s.id == staffProfileId).toList()
        : detail.staff;
    final chosenStaff = staff.isNotEmpty
        ? staff.first
        : const StaffSummary(id: 'demo-staff-1', displayName: 'Kemal Usta');

    final slots = <AvailabilitySlot>[];
    for (final hour in [10, 11, 12, 14, 15, 16, 17, 18]) {
      final localStart = DateTime(date.year, date.month, date.day, hour, 0);
      final localEnd = localStart.add(
        Duration(minutes: totalMinutes > 0 ? totalMinutes : 30),
      );
      slots.add(
        AvailabilitySlot(
          staffProfileId: chosenStaff.id,
          staffDisplayName: chosenStaff.displayName,
          startAtUtc: localStart.toUtc(),
          endAtUtc: localEnd.toUtc(),
          localStart: localStart,
          localEnd: localEnd,
        ),
      );
    }

    return ShopSlotsAvailability(
      shopId: shopId,
      shopTimezone: detail.timezone,
      totalServiceMinutes: totalMinutes,
      bufferMinutes: totalBuffer,
      subtotal: MoneyValue(
        amount: totalAmount.toStringAsFixed(0),
        currency: 'TRY',
      ),
      slots: slots,
    );
  }

  BookingRecord createBooking({
    required String shopId,
    required List<String> serviceIds,
    required DateTime startAtUtc,
    String? staffProfileId,
    String paymentMethod = 'in_shop',
  }) {
    final detail = getShopDetail(shopId);
    final services = listServices(shopId)
        .where((s) => serviceIds.contains(s.id))
        .toList();
    final totalMinutes =
        services.fold<int>(0, (sum, s) => sum + s.durationMinutes);
    final totalAmount = services.fold<double>(
      0,
      (sum, s) => sum + (double.tryParse(s.priceAmount) ?? 0),
    );
    final staff = detail.staff.where((s) => s.id == staffProfileId).firstOrNull ??
        (detail.staff.isNotEmpty
            ? detail.staff.first
            : const StaffSummary(id: 'demo-staff-1', displayName: 'Kemal Usta'));

    final id = 'demo-bk-${DateTime.now().millisecondsSinceEpoch}';
    final record = BookingRecord(
      id: id,
      shopId: shopId,
      staffProfileId: staff.id,
      status: 'confirmed',
      startAt: startAtUtc,
      endAt: startAtUtc.add(Duration(minutes: totalMinutes > 0 ? totalMinutes : 30)),
      shopTimezone: detail.timezone,
      totalServiceMinutes: totalMinutes,
      subtotal: MoneyValue(
        amount: totalAmount.toStringAsFixed(0),
        currency: 'TRY',
      ),
      staffDisplayNameSnapshot: staff.displayName,
      items: services
          .map(
            (s) => BookingLineItem(
              id: 'bli-${s.id}',
              serviceId: s.id,
              serviceNameSnapshot: s.name,
              durationMinutesSnapshot: s.durationMinutes,
              unitPrice: MoneyValue(amount: s.priceAmount, currency: s.currency),
            ),
          )
          .toList(),
    );
    _bookings.insert(0, record);
    _paymentMethodByBooking[id] = paymentMethod;

    final methodLabel = switch (paymentMethod) {
      'online_card' => 'Online Kredi / Banka Kartı',
      'deposit' => 'Ön Ödeme / Kapora (%20)',
      _ => 'Dükkanda Nakit / Kart',
    };
    final txAmount = paymentMethod == 'deposit'
        ? (totalAmount * 0.2).toStringAsFixed(0)
        : totalAmount.toStringAsFixed(0);
    _transactions.insert(
      0,
      DemoPaymentTransaction(
        id: 'tx-${DateTime.now().millisecondsSinceEpoch}',
        bookingId: id,
        customerName: 'Emre Yılmaz',
        methodLabel: methodLabel,
        amountFormatted: '$txAmount TRY',
        status: paymentMethod == 'in_shop' ? 'Dükkanda Ödenecek' : 'Onaylandı',
        createdAt: DateTime.now(),
      ),
    );

    notifyListeners();
    return record;
  }

  String paymentMethodForBooking(String bookingId) =>
      _paymentMethodByBooking[bookingId] ?? 'in_shop';

  List<BookingRecord> listBookings({
    bool upcomingOnly = false,
    bool historyOnly = false,
  }) {
    final now = DateTime.now().toUtc();
    return _bookings.where((b) {
      if (upcomingOnly) {
        return b.status != 'cancelled_by_customer' &&
            b.status != 'cancelled_by_shop' &&
            b.status != 'completed' &&
            b.startAt.isAfter(now.subtract(const Duration(hours: 2)));
      }
      if (historyOnly) {
        return b.status == 'cancelled_by_customer' ||
            b.status == 'cancelled_by_shop' ||
            b.status == 'completed' ||
            b.startAt.isBefore(now.subtract(const Duration(hours: 2)));
      }
      return true;
    }).toList();
  }

  BookingRecord cancelBooking(String bookingId, String? reason) {
    final idx = _bookings.indexWhere((b) => b.id == bookingId);
    if (idx >= 0) {
      final old = _bookings[idx];
      final updated = BookingRecord(
        id: old.id,
        shopId: old.shopId,
        staffProfileId: old.staffProfileId,
        status: 'cancelled_by_customer',
        startAt: old.startAt,
        endAt: old.endAt,
        shopTimezone: old.shopTimezone,
        totalServiceMinutes: old.totalServiceMinutes,
        subtotal: old.subtotal,
        staffDisplayNameSnapshot: old.staffDisplayNameSnapshot,
        cancellationReason: reason,
        items: old.items,
      );
      _bookings[idx] = updated;
      notifyListeners();
      return updated;
    }
    throw StateError('Randevu bulunamadı');
  }

  void updateShopLocation({
    required String source,
    required String addressLine,
    required String city,
    required String district,
  }) {
    shopLocationSource = source;
    shopAddressLine = addressLine;
    shopCity = city;
    shopDistrict = district;
    final idx = _shops.indexWhere((s) => s.id == 'demo-shop-1');
    if (idx >= 0) {
      final old = _shops[idx];
      _shops[idx] = ShopDetail(
        id: old.id,
        name: old.name,
        slug: old.slug,
        city: city,
        district: district,
        timezone: old.timezone,
        latitude: old.latitude,
        longitude: old.longitude,
        addressLine: addressLine,
        description: old.description,
        staff: old.staff,
      );
    }
    notifyListeners();
  }

  Map<String, String> createStaffInvite({required String role}) {
    final token =
        'INV-${DateTime.now().millisecondsSinceEpoch.toString().substring(7)}';
    final url = 'https://app.bladeandcrown.tr/davet/$token';
    final item = {
      'token': token,
      'role': role,
      'url': url,
      'expires': '72 saat',
    };
    staffInvitations.insert(0, item);
    notifyListeners();
    return item;
  }

  void saveWorkingHours(int day, bool isWorking, String start, String end) {
    workingHoursByDay[day] = {
      'isWorking': isWorking,
      'start': start,
      'end': end,
    };
    notifyListeners();
  }

  void addBreak(String title, String startTime, String endTime, bool isAllDay) {
    breaks.insert(
      0,
      DemoBreakItem(
        id: 'brk-${DateTime.now().millisecondsSinceEpoch}',
        title: title,
        startTime: startTime,
        endTime: endTime,
        isAllDay: isAllDay,
      ),
    );
    notifyListeners();
  }

  void removeBreak(String id) {
    breaks.removeWhere((b) => b.id == id);
    notifyListeners();
  }

  List<DemoReviewItem> reviewsForShop(String shopId) =>
      _reviews.where((r) => r.shopId == shopId).toList();

  DemoReviewItem addReview({
    required String shopId,
    required int rating,
    required String comment,
    required bool isAnonymous,
    String authorName = 'Emre Yılmaz',
  }) {
    final item = DemoReviewItem(
      id: 'rev-${DateTime.now().millisecondsSinceEpoch}',
      shopId: shopId,
      rating: rating,
      comment: comment,
      isAnonymous: isAnonymous,
      authorName: isAnonymous ? 'Anonim Müşteri' : authorName,
      createdAt: DateTime.now(),
    );
    _reviews.insert(0, item);
    notifyListeners();
    return item;
  }

  List<DemoPaymentMethod> get savedCards => List.unmodifiable(_savedCards);

  void addCard({
    required String label,
    required String cardNumber,
    required String expiry,
  }) {
    final digits = cardNumber.replaceAll(RegExp(r'\D'), '');
    final last4 = digits.length >= 4 ? digits.substring(digits.length - 4) : '0000';
    final brand = digits.startsWith('4') ? 'Visa' : 'Mastercard';
    _savedCards.add(
      DemoPaymentMethod(
        id: 'card-${DateTime.now().millisecondsSinceEpoch}',
        label: label.isEmpty ? '$brand Kartım' : label,
        brand: brand,
        last4: last4,
        expiry: expiry,
        isDefault: _savedCards.isEmpty,
      ),
    );
    notifyListeners();
  }

  void removeCard(String id) {
    _savedCards.removeWhere((c) => c.id == id);
    notifyListeners();
  }

  List<DemoPaymentTransaction> get transactions => List.unmodifiable(_transactions);

  void saveIbanSettings({
    required String newIban,
    required String holder,
    required String bank,
    required bool onlineEnabled,
    required bool depositEnabled,
  }) {
    iban = newIban;
    accountHolder = holder;
    bankName = bank;
    acceptOnlinePayments = onlineEnabled;
    acceptDepositPayments = depositEnabled;
    notifyListeners();
  }
}

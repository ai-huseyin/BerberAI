import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/features/style_assistant/style_assistant_models.dart';

class StyleCatalogueBundle {
  const StyleCatalogueBundle({
    required this.items,
    required this.privacyNotice,
  });

  final List<HairStyleModel> items;
  final StylePrivacyNotice privacyNotice;
}

class StyleAssistantRepository {
  StyleAssistantRepository({ApiClient? apiClient}) : _apiClient = apiClient;

  final ApiClient? _apiClient;

  Future<StyleCatalogueBundle> loadCatalogue() async {
    final client = _apiClient;
    if (client == null) {
      return const StyleCatalogueBundle(
        items: fallbackCatalogue,
        privacyNotice: StylePrivacyNotice.defaultNotice,
      );
    }
    try {
      final json = await client.getJson(
        '/style-assistant/catalogue',
        authenticated: false,
      );
      final itemsJson = json['items'] as List<dynamic>? ?? const [];
      final noticeJson = json['privacy_notice'] as Map<String, dynamic>?;
      return StyleCatalogueBundle(
        items: itemsJson
            .map((e) => HairStyleModel.fromJson(e as Map<String, dynamic>))
            .toList(),
        privacyNotice: noticeJson != null
            ? StylePrivacyNotice.fromJson(noticeJson)
            : StylePrivacyNotice.defaultNotice,
      );
    } on ApiException {
      return const StyleCatalogueBundle(
        items: fallbackCatalogue,
        privacyNotice: StylePrivacyNotice.defaultNotice,
      );
    }
  }

  Future<List<StyleRecommendation>> fetchManualRecommendations({
    FaceShape? faceShape,
    HairTexture? hairTexture,
    HairLength? preferredLength,
    MaintenanceLevel? maintenanceLevel,
    int limit = 5,
  }) async {
    final client = _apiClient;
    if (client == null) {
      return const [];
    }
    final json = await client.postJson(
      '/style-assistant/recommendations',
      authenticated: false,
      body: <String, dynamic>{
        if (faceShape != null) 'face_shape': faceShape.apiValue,
        if (hairTexture != null) 'hair_texture': hairTexture.apiValue,
        if (preferredLength != null)
          'preferred_length': preferredLength.apiValue,
        if (maintenanceLevel != null)
          'maintenance_level': maintenanceLevel.apiValue,
        'limit': limit,
      },
    );
    final items = json['recommendations'] as List<dynamic>? ?? const [];
    return items
        .map((e) => StyleRecommendation.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<bool> submitFeedback({
    required String styleCode,
    required StyleInputMode inputMode,
    required bool helpful,
    FeedbackIssueCategory issueCategory = FeedbackIssueCategory.none,
    HairTexture? hairTexture,
    LightingCondition? lightingCondition,
    int? onDeviceLatencyMs,
  }) async {
    final client = _apiClient;
    if (client == null) return true;
    await client.postJson(
      '/style-assistant/feedback',
      body: <String, dynamic>{
        'style_code': styleCode,
        'input_mode': inputMode.apiValue,
        'helpful': helpful,
        'issue_category': issueCategory.apiValue,
        if (hairTexture != null) 'hair_texture': hairTexture.apiValue,
        if (lightingCondition != null)
          'lighting_condition': lightingCondition.apiValue,
        if (onDeviceLatencyMs != null)
          'on_device_latency_ms': onDeviceLatencyMs,
      },
    );
    return true;
  }

  static const List<HairStyleModel> fallbackCatalogue = [
    HairStyleModel(
      styleCode: 'taper_fade_textured',
      name: 'Textured Taper Fade',
      shortDescription:
          'Üstte dokulu katlar, yanlarda ve ensede yumuşak kademeli geçiş.',
      suitableFaceShapes: [
        FaceShape.oval,
        FaceShape.round,
        FaceShape.square,
        FaceShape.heart,
      ],
      suitableHairTextures: [
        HairTexture.straight,
        HairTexture.wavy,
        HairTexture.curly,
      ],
      hairLength: HairLength.short,
      maintenanceLevel: MaintenanceLevel.low,
      estimatedDurationMinutes: 40,
      suggestedServiceCategory: 'Saç Kesimi',
      barberNotesTemplate:
          'Yanlar low-mid taper fade, üst kısım makasla dokulu bırakılsın.',
      tags: ['modern', 'kolay_bakim', 'ofis'],
    ),
    HairStyleModel(
      styleCode: 'curly_top_undercut',
      name: 'Curly Top Undercut',
      shortDescription:
          'Doğal bukleleri üstte belirgin bırakan, yanları kısa tutan kesim.',
      suitableFaceShapes: [FaceShape.oval, FaceShape.round, FaceShape.square],
      suitableHairTextures: [
        HairTexture.curly,
        HairTexture.coily,
        HairTexture.wavy,
      ],
      hairLength: HairLength.medium,
      maintenanceLevel: MaintenanceLevel.medium,
      estimatedDurationMinutes: 45,
      suggestedServiceCategory: 'Saç Kesimi',
      barberNotesTemplate:
          'Üst bukle boyu korunarak katlandırılsın, yanlar temiz fade.',
      tags: ['kivircik', 'hacimli', 'dinamik'],
    ),
    HairStyleModel(
      styleCode: 'high_skin_fade_coily',
      name: 'Coily High Fade & Sponge',
      shortDescription:
          'Sıkı kıvırcık/afro dokuda üstte belirgin doku ve keskin yan geçiş.',
      suitableFaceShapes: [FaceShape.oval, FaceShape.round, FaceShape.diamond],
      suitableHairTextures: [HairTexture.coily, HairTexture.curly],
      hairLength: HairLength.short,
      maintenanceLevel: MaintenanceLevel.low,
      estimatedDurationMinutes: 45,
      suggestedServiceCategory: 'Saç Kesimi',
      barberNotesTemplate:
          'Yanlar high fade, üst doku doğal hacmiyle dengelensin.',
      tags: ['afro', 'coily', 'keskin_hat'],
    ),
    HairStyleModel(
      styleCode: 'buzz_cut_lineup',
      name: 'Buzz Cut & Line-Up',
      shortDescription:
          'Eşit kısa kesim ve temiz alın/şakak hattı ile sıfır zahmet.',
      suitableFaceShapes: [FaceShape.oval, FaceShape.square, FaceShape.diamond],
      suitableHairTextures: [
        HairTexture.straight,
        HairTexture.wavy,
        HairTexture.curly,
        HairTexture.coily,
      ],
      hairLength: HairLength.short,
      maintenanceLevel: MaintenanceLevel.low,
      estimatedDurationMinutes: 25,
      suggestedServiceCategory: 'Saç Kesimi',
      barberNotesTemplate:
          'Makine ile eşit kısa kesim, ense ve şakak çizgileri doğal temizlensin.',
      tags: ['pratik', 'kisa', 'spor'],
    ),
  ];
}

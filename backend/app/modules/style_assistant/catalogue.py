"""Curated hair style catalogue and privacy notice for Phase 13."""

from __future__ import annotations

from app.modules.style_assistant.schemas import (
    FaceShape,
    HairLength,
    HairTexture,
    MaintenanceLevel,
    StyleCatalogueItem,
    StylePrivacyNotice,
)

STYLE_PRIVACY_NOTICE = StylePrivacyNotice(
    purpose="Yalnızca saç modeli önerisi ve randevu notu önizlemesi sunmak.",
    data_processed=(
        "Cihaz içi analiz seçilirse yalnızca geçici yüz oranı ve ışık/doku kalitesi "
        "hesaplanır; manuel seçimde yalnızca kullanıcı tercihleri kullanılır."
    ),
    server_photo_retention_seconds=0,
    face_recognition_enabled=False,
    sensitive_attribute_inference_enabled=False,
    disclaimer=(
        "Bu öneriler yalnızca ilham amaçlı yardımcı araçtır; kesin uygunluk veya "
        "profesyonel sonuç garantisi vermez. Son kararı berberinizle birlikte siz verirsiniz."
    ),
)

STYLE_CATALOGUE: tuple[StyleCatalogueItem, ...] = (
    StyleCatalogueItem(
        style_code="taper_fade_textured",
        name="Textured Taper Fade",
        short_description="Üstte dokulu katlar, yanlarda ve ensede yumuşak kademeli geçiş.",
        suitable_face_shapes=[
            FaceShape.OVAL,
            FaceShape.ROUND,
            FaceShape.SQUARE,
            FaceShape.HEART,
        ],
        suitable_hair_textures=[HairTexture.STRAIGHT, HairTexture.WAVY, HairTexture.CURLY],
        hair_length=HairLength.SHORT,
        maintenance_level=MaintenanceLevel.LOW,
        estimated_duration_minutes=40,
        suggested_service_category="Saç Kesimi",
        barber_notes_template="Yanlar low-mid taper fade, üst kısım makasla dokulu bırakılsın.",
        tags=["modern", "kolay_bakim", "ofis"],
    ),
    StyleCatalogueItem(
        style_code="french_crop",
        name="Textured French Crop",
        short_description="Kısa yanlar ve alna doğru hafif dokulu kâkül ile dengeli görünüm.",
        suitable_face_shapes=[FaceShape.OVAL, FaceShape.OBLONG, FaceShape.DIAMOND],
        suitable_hair_textures=[HairTexture.STRAIGHT, HairTexture.WAVY],
        hair_length=HairLength.SHORT,
        maintenance_level=MaintenanceLevel.LOW,
        estimated_duration_minutes=35,
        suggested_service_category="Saç Kesimi",
        barber_notes_template="Üstte kısa doku, önde doğal kâkül hattı, yanlarda mid fade.",
        tags=["kisa", "dogal", "minimal"],
    ),
    StyleCatalogueItem(
        style_code="classic_side_part",
        name="Classic Side Part",
        short_description="Yandan ayrılmış zamansız, temiz ve düzenli kesim.",
        suitable_face_shapes=[FaceShape.OVAL, FaceShape.SQUARE, FaceShape.HEART],
        suitable_hair_textures=[HairTexture.STRAIGHT, HairTexture.WAVY],
        hair_length=HairLength.MEDIUM,
        maintenance_level=MaintenanceLevel.MEDIUM,
        estimated_duration_minutes=45,
        suggested_service_category="Saç Kesimi",
        barber_notes_template="Doğal ayrım çizgisi korunarak makas kesimi, yanlar klasik inceltme.",
        tags=["klasik", "resmi", "zamansiz"],
    ),
    StyleCatalogueItem(
        style_code="curly_top_undercut",
        name="Curly Top Undercut",
        short_description="Doğal bukleleri üstte belirgin bırakan, yanları kısa tutan kesim.",
        suitable_face_shapes=[FaceShape.OVAL, FaceShape.ROUND, FaceShape.SQUARE],
        suitable_hair_textures=[HairTexture.CURLY, HairTexture.COILY, HairTexture.WAVY],
        hair_length=HairLength.MEDIUM,
        maintenance_level=MaintenanceLevel.MEDIUM,
        estimated_duration_minutes=45,
        suggested_service_category="Saç Kesimi",
        barber_notes_template="Üst bukle boyu korunarak katlandırılsın, yanlar temiz fade.",
        tags=["kivircik", "hacimli", "dinamik"],
    ),
    StyleCatalogueItem(
        style_code="high_skin_fade_coily",
        name="Coily High Fade & Sponge",
        short_description="Sıkı kıvırcık/afro dokuda üstte belirgin doku ve keskin yan geçiş.",
        suitable_face_shapes=[FaceShape.OVAL, FaceShape.ROUND, FaceShape.DIAMOND],
        suitable_hair_textures=[HairTexture.COILY, HairTexture.CURLY],
        hair_length=HairLength.SHORT,
        maintenance_level=MaintenanceLevel.LOW,
        estimated_duration_minutes=45,
        suggested_service_category="Saç Kesimi",
        barber_notes_template="Yanlar high fade, üst doku doğal hacmiyle dengelensin.",
        tags=["afro", "coily", "keskin_hat"],
    ),
    StyleCatalogueItem(
        style_code="modern_pompadour",
        name="Modern Pompadour",
        short_description="Önde hacimli kalkış, yanlarda kontrollü kısalık ile belirgin silüet.",
        suitable_face_shapes=[FaceShape.ROUND, FaceShape.OVAL, FaceShape.HEART],
        suitable_hair_textures=[HairTexture.STRAIGHT, HairTexture.WAVY],
        hair_length=HairLength.MEDIUM,
        maintenance_level=MaintenanceLevel.HIGH,
        estimated_duration_minutes=50,
        suggested_service_category="Saç Kesimi & Şekillendirme",
        barber_notes_template="Ön kısım hacimli bırakılsın, yanlar tapered fade ile toplansın.",
        tags=["hacimli", "stil", "ozel_gun"],
    ),
    StyleCatalogueItem(
        style_code="buzz_cut_lineup",
        name="Buzz Cut & Line-Up",
        short_description="Eşit kısa kesim ve temiz alın/şakak hattı ile sıfır zahmet.",
        suitable_face_shapes=[FaceShape.OVAL, FaceShape.SQUARE, FaceShape.DIAMOND],
        suitable_hair_textures=[
            HairTexture.STRAIGHT,
            HairTexture.WAVY,
            HairTexture.CURLY,
            HairTexture.COILY,
        ],
        hair_length=HairLength.SHORT,
        maintenance_level=MaintenanceLevel.LOW,
        estimated_duration_minutes=25,
        suggested_service_category="Saç Kesimi",
        barber_notes_template=(
            "Makine ile eşit kısa kesim, ense ve şakak çizgileri doğal temizlensin."
        ),
        tags=["pratik", "kisa", "spor"],
    ),
    StyleCatalogueItem(
        style_code="layered_medium_flow",
        name="Layered Medium Flow",
        short_description="Orta-uzun katlı yapı; doğal dalga ve hareketi öne çıkaran model.",
        suitable_face_shapes=[
            FaceShape.SQUARE,
            FaceShape.HEART,
            FaceShape.OBLONG,
            FaceShape.OVAL,
        ],
        suitable_hair_textures=[HairTexture.WAVY, HairTexture.CURLY, HairTexture.STRAIGHT],
        hair_length=HairLength.LONG,
        maintenance_level=MaintenanceLevel.MEDIUM,
        estimated_duration_minutes=50,
        suggested_service_category="Saç Kesimi",
        barber_notes_template=(
            "Katlar makasla hafifletilsin, ense uzunluğu doğal akışta bırakılsın."
        ),
        tags=["uzun", "dalga", "dogal"],
    ),
)

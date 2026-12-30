import 'dart:convert';

import 'package:barber_platform_mobile/core/demo/demo_data_store.dart';
import 'package:barber_platform_mobile/core/media/photo_picker.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:flutter/material.dart';

class ShopGalleryScreen extends StatefulWidget {
  const ShopGalleryScreen({
    super.key,
    required this.shopId,
    this.apiClient,
    this.isDemoMode = true,
  });

  final String shopId;
  final ApiClient? apiClient;
  final bool isDemoMode;

  @override
  State<ShopGalleryScreen> createState() => _ShopGalleryScreenState();
}

class _ShopGalleryScreenState extends State<ShopGalleryScreen> {
  final PhotoPickerGateway _photoPicker = createPlatformPhotoPicker();
  bool _uploading = false;

  Future<void> _pickCoverPhoto() async {
    final picked = await _photoPicker.pickImage(fromCamera: false);
    if (picked == null || !mounted) return;
    setState(() => _uploading = true);
    final dataUrl =
        'data:${picked.mimeType};base64,${base64Encode(picked.bytes)}';
    if (widget.isDemoMode || widget.apiClient == null) {
      DemoDataStore.instance.setCoverPhoto(widget.shopId, dataUrl);
    } else {
      try {
        await widget.apiClient!.postJson(
          '/shops/${widget.shopId}/media/cover',
          body: <String, dynamic>{
            'file_name': picked.fileName,
            'mime_type': picked.mimeType,
            'data_url': dataUrl,
          },
        );
      } on ApiException {
        DemoDataStore.instance.setCoverPhoto(widget.shopId, dataUrl);
      }
    }
    if (!mounted) return;
    setState(() => _uploading = false);
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Dükkan kapak fotoğrafı güncellendi.')),
    );
  }

  Future<void> _addGalleryPhoto() async {
    final picked = await _photoPicker.pickImage(fromCamera: false);
    if (picked == null || !mounted) return;
    setState(() => _uploading = true);
    final dataUrl =
        'data:${picked.mimeType};base64,${base64Encode(picked.bytes)}';
    if (widget.isDemoMode || widget.apiClient == null) {
      DemoDataStore.instance.addGalleryPhoto(widget.shopId, dataUrl);
    } else {
      try {
        await widget.apiClient!.postJson(
          '/shops/${widget.shopId}/media/gallery',
          body: <String, dynamic>{
            'file_name': picked.fileName,
            'mime_type': picked.mimeType,
            'data_url': dataUrl,
          },
        );
      } on ApiException {
        DemoDataStore.instance.addGalleryPhoto(widget.shopId, dataUrl);
      }
    }
    if (!mounted) return;
    setState(() => _uploading = false);
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Fotoğraf salon galerisine eklendi.')),
    );
  }

  @override
  Widget build(BuildContext context) {
    final store = DemoDataStore.instance;
    return Scaffold(
      appBar: AppBar(title: const Text('Dükkan Fotoğrafları ve Galeri')),
      body: AnimatedBuilder(
        animation: store,
        builder: (context, _) {
          final cover = store.getCoverPhoto(widget.shopId);
          final gallery = store.getGalleryPhotos(widget.shopId);

          return ListView(
            padding: const EdgeInsets.all(AppSpacing.md),
            children: [
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.md),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        'Dükkan Kapak Fotoğrafı',
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      const SizedBox(height: AppSpacing.xs),
                      Text(
                        'Keşfet listesinde ve dükkan detay sayfanızda müşterilerin göreceği ana görsel.',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                      const SizedBox(height: AppSpacing.md),
                      if (cover != null)
                        ClipRRect(
                          borderRadius: BorderRadius.circular(12),
                          child: _buildDataImage(cover, height: 180),
                        )
                      else
                        Container(
                          height: 140,
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(12),
                            color: Theme.of(context).colorScheme.surfaceContainerHighest,
                          ),
                          child: const Center(
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Icon(Icons.storefront_outlined, size: 36),
                                SizedBox(height: 6),
                                Text('Henüz kapak fotoğrafı yüklenmedi'),
                              ],
                            ),
                          ),
                        ),
                      const SizedBox(height: AppSpacing.md),
                      ElevatedButton.icon(
                        onPressed: _uploading ? null : _pickCoverPhoto,
                        icon: const Icon(Icons.upload_outlined),
                        label: Text(
                          cover == null
                              ? 'Kapak Fotoğrafı Yükle'
                              : 'Kapak Fotoğrafını Değiştir',
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: AppSpacing.md),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.md),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              'Çalışma ve Salon Galerisi (${gallery.length})',
                              style: Theme.of(context).textTheme.titleMedium,
                            ),
                          ),
                          FilledButton.icon(
                            onPressed: _uploading ? null : _addGalleryPhoto,
                            icon: const Icon(Icons.add_photo_alternate_outlined),
                            label: const Text('Fotoğraf Ekle'),
                          ),
                        ],
                      ),
                      const SizedBox(height: AppSpacing.md),
                      if (gallery.isEmpty)
                        const Padding(
                          padding: EdgeInsets.symmetric(vertical: 20),
                          child: Center(
                            child: Text('Henüz galeri fotoğrafı eklenmedi.'),
                          ),
                        )
                      else
                        GridView.builder(
                          shrinkWrap: true,
                          physics: const NeverScrollableScrollPhysics(),
                          itemCount: gallery.length,
                          gridDelegate:
                              const SliverGridDelegateWithFixedCrossAxisCount(
                            crossAxisCount: 2,
                            crossAxisSpacing: 8,
                            mainAxisSpacing: 8,
                          ),
                          itemBuilder: (context, index) {
                            return Stack(
                              fit: StackFit.expand,
                              children: [
                                ClipRRect(
                                  borderRadius: BorderRadius.circular(10),
                                  child: _buildDataImage(gallery[index]),
                                ),
                                Positioned(
                                  top: 4,
                                  right: 4,
                                  child: IconButton.filled(
                                    iconSize: 18,
                                    onPressed: () => store.removeGalleryPhoto(
                                      widget.shopId,
                                      index,
                                    ),
                                    icon: const Icon(Icons.delete_outline),
                                  ),
                                ),
                              ],
                            );
                          },
                        ),
                    ],
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

Widget _buildDataImage(String dataUrl, {double? height}) {
  final comma = dataUrl.indexOf(',');
  if (comma >= 0) {
    final bytes = base64Decode(dataUrl.substring(comma + 1));
    return Image.memory(bytes, height: height, width: double.infinity, fit: BoxFit.cover);
  }
  return Image.network(dataUrl, height: height, width: double.infinity, fit: BoxFit.cover);
}

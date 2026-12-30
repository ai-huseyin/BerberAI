import 'dart:typed_data';

export 'photo_picker_stub.dart'
    if (dart.library.html) 'photo_picker_web.dart';

class PickedPhotoResult {
  const PickedPhotoResult({
    required this.bytes,
    required this.fileName,
    this.mimeType = 'image/jpeg',
  });

  final Uint8List bytes;
  final String fileName;
  final String mimeType;
}

abstract interface class PhotoPickerGateway {
  Future<PickedPhotoResult?> pickImage({required bool fromCamera});
}
